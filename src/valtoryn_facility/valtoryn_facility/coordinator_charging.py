"""Battery monitoring, energy estimation, and intelligent charging scheduling.

Mixed into ``FleetCoordinator`` to preserve existing ``set_battery`` and
``consume_distance`` validation contracts while coordinating charging stations,
queues, reservation expiry, station failover, and energy-aware decisions.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from .battery_energy import (
    BatteryChargeState,
    EnergyEstimate,
    estimate_energy_for_route,
)
from .coordinator_models import ChargeTask, OrderState, RobotHold
from .energy_optimizer import compute_fleet_energy_analytics

if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{name} must be a finite number, got {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return number


class ChargingMixin(_Host):
    """Battery state, energy checks, and charge station coordination."""

    def _has_chargers(self) -> bool:
        return self.charging_scheduler.has_healthy_stations()

    def _sync_battery_record(
        self,
        robot_id: str,
        t: float,
        *,
        charging: bool = False,
        discharging: bool = False,
        charge_rate: float = 0.0,
    ) -> Any:
        robot = self.robots[robot_id]
        if isinstance(robot.battery, bool) or not isinstance(robot.battery, (int, float)) or not math.isfinite(robot.battery):
            return self.battery_monitor.record_invalid(robot_id, "invalid_battery_reading", t)
        return self.battery_monitor.record_level(
            robot_id,
            robot.battery,
            t,
            charging=charging,
            discharging=discharging,
            charge_rate=charge_rate,
            target_soc=self.charge_resume,
        )

    def estimate_task_energy(
        self,
        robot_id: str,
        *,
        route_to_pickup: Any = None,
        route_to_dropoff: Any = None,
        remaining_route: Any = None,
        carrying: bool = False,
    ) -> EnergyEstimate:
        """Deterministically estimate energy sufficiency for ``robot_id``."""
        robot = self.robots[robot_id]
        rec = self.battery_monitor.records.get(robot_id)
        if rec is not None and not rec.valid:
            return estimate_energy_for_route(None, self.facility, config=self.battery_config)
        return estimate_energy_for_route(
            robot.battery,
            self.facility,
            route_to_pickup=route_to_pickup,
            route_to_dropoff=route_to_dropoff,
            remaining_route=remaining_route,
            charger_nodes=self.charging_scheduler.healthy_charger_nodes(),
            config=self.battery_config,
            carrying=carrying,
        )

    def maybe_send_to_charge(
        self, robot_id: str, t: float = 0.0, *, priority: int = 0, force: bool = False
    ) -> bool:
        """Dispatch an idle, low-battery robot to the best healthy charger or queue it."""
        robot = self.robots.get(robot_id)
        if robot is None:
            return False
        if (
            not robot.available
            or robot_id in self.offline
            or robot_id in self.paused
            or robot_id in self.yield_tasks
            or robot_id in self._active
            or robot_id in self.charge_tasks
        ):
            return False
        if isinstance(robot.battery, bool) or not isinstance(robot.battery, (int, float)) or not math.isfinite(robot.battery):
            self.battery_monitor.record_invalid(robot_id, "invalid_battery_reading", t)
            return False
        if not force and not (0.0 < robot.battery < self.charge_threshold):
            return False
        if robot.battery <= 0.0:
            self._sync_battery_record(robot_id, t)
            return False

        # Keep compatibility with charger contention checks while using scheduler registry.
        claimed = {
            task.charge_node
            for rid, task in self.charge_tasks.items()
            if rid != robot_id
        }
        blocked_nodes = dict(self.node_owner)
        for ch_node in claimed:
            blocked_nodes.setdefault(ch_node, "__claimed_charger__")

        selection = self.charging_scheduler.select_station(
            robot_id,
            robot.at_node,
            robot.battery,
            priority=priority,
            blocked_nodes=blocked_nodes,
            blocked_edges=self.edge_owner,
            allow_busy=False,
        )
        if selection is None:
            # Queue behind the best busy healthy station so promotion happens on release.
            busy_sel = self.charging_scheduler.select_station(
                robot_id,
                robot.at_node,
                robot.battery,
                priority=priority,
                allow_busy=True,
            )
            critical = robot.battery <= self.battery_config.critical_threshold
            self.charging_scheduler.enqueue_robot(
                robot_id,
                t,
                robot.battery,
                priority=priority,
                critical=critical,
                station_id=None if busy_sel is None else busy_sel.station.station_id,
            )
            self._sync_battery_record(robot_id, t)
            return False

        station = selection.station
        route = selection.route
        if not self._try_reserve(robot_id, route.node_ids, route.edge_ids, t=t):
            return False

        self.charging_scheduler.reserve_station(station.station_id, robot_id, t)
        self._touch_time(t)
        self._charge_cycles[robot_id] = self._charge_cycles.get(robot_id, 0) + 1
        robot.available = False
        self.routes[robot_id] = route.node_ids
        self.route_edges[robot_id] = route.edge_ids
        self.route_index[robot_id] = 0
        docked = not route.edge_ids
        if docked:
            self.charging_scheduler.mark_occupied(station.station_id, robot_id, t)
        task = ChargeTask(
            robot_id=robot_id,
            charge_node=station.node_id,
            node_ids=route.node_ids,
            started_at=t,
            docked=docked,
            docked_at=t if docked else None,
        )
        self.charge_tasks[robot_id] = task
        self._sync_battery_record(
            robot_id, t, charging=docked, discharging=not docked, charge_rate=station.charge_rate
        )
        self._log(
            t,
            f"{robot_id} dispatched to charger {station.station_id} at {station.node_id} "
            f"(battery {robot.battery:.0%})",
        )
        return True

    def _finish_charge(self, robot_id: str, t: float) -> None:
        robot = self.robots[robot_id]
        self._release(robot_id, t=t)
        robot.available = True
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        task = self.charge_tasks.pop(robot_id, None)
        if task is not None:
            self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
                0.0, t - task.started_at
            )
        self.charging_scheduler.release_robot(robot_id, t, completed=True)
        self._sync_battery_record(robot_id, t, charging=False, discharging=False)
        self._log(t, f"{robot_id} charged to {robot.battery:.0%}; back in service")

    def _dock(self, robot_id: str, node_id: str, t: float) -> None:
        """Start charging on arrival, or free the robot if its station cannot be used."""
        task = self.charge_tasks[robot_id]
        st = self.charging_scheduler.station_for_node(node_id)
        if st is not None and (not st.is_healthy or st.occupied_by not in (None, robot_id)):
            self.abort_charge(robot_id, t, f"station {st.station_id} is not usable")
            return
        task.docked = True
        task.docked_at = t
        if st is not None:
            self.charging_scheduler.mark_occupied(st.station_id, robot_id, t)
        self._sync_battery_record(
            robot_id, t, charging=True, charge_rate=self.charge_rate if st is None else st.charge_rate
        )
        self._log(t, f"{robot_id} docked at charger node {node_id}")

    def set_battery(self, robot_id: str, level: float, t: float = 0.0) -> None:
        """Record a reported SoC (0..1), monitor quality, and react to thresholds."""
        numeric_level = _finite_number(level, "battery level")
        if not (0.0 <= numeric_level <= 1.0):
            raise ValueError(f"battery level must be within 0..1, got {level!r}")
        robot = self.robots[robot_id]
        gained = numeric_level - robot.battery
        robot.battery = numeric_level
        self.last_heartbeat[robot_id] = float(t)
        task = self.charge_tasks.get(robot_id)
        st = self.charging_scheduler.station_for_robot(robot_id)
        if st is not None and st.occupied_by == robot_id and gained > 0.0:
            st.energy_delivered_soc += gained
        rate = self.charge_rate if st is None else st.charge_rate
        if task is not None:
            self._sync_battery_record(
                robot_id, t, charging=task.docked, discharging=not task.docked, charge_rate=rate
            )
            if task.docked and robot.battery >= self.charge_resume:
                self._finish_charge(robot_id, t)
        else:
            self._sync_battery_record(robot_id, t, discharging=robot_id in self._active)
            self.maybe_send_to_charge(robot_id, t)

    def consume_distance(self, robot_id: str, distance: float, *, carrying: bool = False) -> None:
        """Drain battery according to distance travelled (metres) and load factor."""
        travel = _finite_number(distance, "distance")
        if travel < 0.0:
            raise ValueError(f"distance must be >= 0, got {distance!r}")
        robot = self.robots[robot_id]
        factor = self.battery_config.loaded_factor if carrying else 1.0
        drain = (travel / self.battery_range_m) * factor
        robot.battery = min(1.0, max(0.0, robot.battery - drain))
        self._sync_battery_record(robot_id, self.last_t, discharging=travel > 0.0)

    def abort_charge(self, robot_id: str, t: float = 0.0, reason: str = "charge route failed") -> bool:
        """Abort an uncompleted charge task safely, releasing or holding as appropriate."""
        task = self.charge_tasks.get(robot_id)
        if task is None:
            return False
        route = self.routes.get(robot_id, ())
        index = self.route_index.get(robot_id, 0)
        edges = self.route_edges.get(robot_id, ())
        del self.charge_tasks[robot_id]
        self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
            0.0, t - task.started_at
        )
        self.charging_scheduler.release_robot(robot_id, t, completed=False)
        self._release(robot_id, t=t)
        robot = self.robots[robot_id]
        for container in (self.routes, self.route_edges, self.route_index):
            container.pop(robot_id, None)
        if not route or index >= len(route) - 1:
            robot.available = True
            self._sync_battery_record(robot_id, t)
            self._log(t, f"{robot_id} charge task aborted at {robot.at_node} ({reason})")
            return True
        keep_nodes = tuple(route[index : index + 2])
        keep_edges = tuple(edges[index : index + 1])
        for node_id in keep_nodes:
            self._set_node_owner(node_id, robot_id, t)
        for edge_id in keep_edges:
            self._set_edge_owner(edge_id, robot_id, t)
        robot.available = False
        self.holds[robot_id] = RobotHold(robot_id, reason, t, "", keep_nodes, keep_edges)
        self._sync_battery_record(robot_id, t)
        self._log(t, f"{robot_id} held at {route[index]} ({reason})")
        return True

    # ---- station management & periodic scheduler ----------------------
    def register_charging_station(
        self,
        station_id: str,
        node_id: str,
        *,
        charge_rate: float | None = None,
        available: bool = True,
    ) -> dict[str, Any]:
        return self.charging_scheduler.register_station(
            station_id, node_id, charge_rate=charge_rate, available=available
        ).to_dict()

    def fail_charging_station(
        self, station_id: str, t: float = 0.0, reason: str = "station fault"
    ) -> dict[str, Any]:
        """Mark a charging station faulted and fail over displaced/queued robots."""
        now = self._touch_time(t)
        affected = self.charging_scheduler.set_station_failed(station_id, now, reason=reason)
        rerouted: list[str] = []
        for rid in affected:
            task = self.charge_tasks.get(rid)
            if task is not None and not task.docked:
                # Still driving: it keeps the lanes it is in and is sent elsewhere on arrival.
                continue
            if task is not None:
                st = self.charging_scheduler.station_for_node(task.charge_node)
                if st is not None and st.station_id == station_id:
                    self._release(rid, t=now)
                    for container in (self.routes, self.route_edges, self.route_index):
                        container.pop(rid, None)
                    self.charge_tasks.pop(rid, None)
                    self.robots[rid].available = rid not in self.holds and rid not in self.paused
            if rid in self.robots and self.maybe_send_to_charge(rid, now, force=True):
                rerouted.append(rid)
        self._log(now, f"charging station {station_id} faulted ({reason}); affected={affected}")
        return {"station_id": station_id, "affected": affected, "rerouted": rerouted}

    def recover_charging_station(self, station_id: str, t: float = 0.0) -> dict[str, Any]:
        """Restore a faulted charging station and immediately dispatch queued robots."""
        now = self._touch_time(t)
        st = self.charging_scheduler.recover_station(station_id, now)
        eval_res = self.evaluate_charging_and_energy(now)
        self._log(now, f"charging station {station_id} recovered")
        return {"station": st.to_dict(), "dispatched": eval_res["dispatched"]}

    def evaluate_charging_and_energy(self, t: float = 0.0) -> dict[str, Any]:
        """Expire stale reservations, check active energy, and promote queued robots."""
        now = self._touch_time(t)
        # A robot that is still driving to its station keeps the station and its lanes, however
        # long the drive takes. Only a reservation without a charge task can run out.
        for rid, task in self.charge_tasks.items():
            if not task.docked:
                self.charging_scheduler.renew_reservation(rid, now)
        expired = self.charging_scheduler.expire_reservations(now)

        emergency: list[str] = []
        for rid in sorted(self.robots):
            if rid not in self.battery_monitor.records:
                self._sync_battery_record(rid, now, charging=rid in self.charge_tasks, discharging=rid in self._active)
            else:
                self.battery_monitor.mark_stale_if_needed(rid, now)

            if self.battery_config.enforce_energy_checks and self.battery_config.allow_emergency_reassignment:
                active = self._active.get(rid)
                if active is not None and rid not in self.charge_tasks:
                    rem_nodes, rem_edges = self._remaining_route(rid)
                    if rem_nodes and len(rem_nodes) > 1:
                        est_dist = sum(
                            self.facility.edge_length(self.facility.edges[e])
                            for e in rem_edges if e in self.facility.edges
                        )
                        needed = est_dist * self.battery_config.energy_per_m_loaded + self.battery_config.emergency_reserve
                        if self.robots[rid].battery < needed and self.robots[rid].battery <= self.battery_config.critical_threshold:
                            self.mark_robot_unavailable(
                                rid,
                                "LOW_BATTERY_EMERGENCY",
                                now,
                                detail=f"battery {self.robots[rid].battery:.0%} < emergency threshold",
                                reassign_now=True,
                            )
                            emergency.append(rid)

        dispatched: list[str] = []
        for entry in self.charging_scheduler.all_queued(now=now):
            waiting = self.robots.get(entry.robot_id)
            if waiting is None or (
                waiting.battery >= self.charge_threshold
                and entry.robot_id not in self._energy_blocked_robots
            ):
                self.charging_scheduler.dequeue_robot(entry.robot_id)
        queued = self.charging_scheduler.all_queued(now=now)
        seen: set[str] = set()
        for entry in queued:
            seen.add(entry.robot_id)
            needs_proactive = (
                entry.robot_id in self._energy_blocked_robots
                and entry.robot_id in self.robots
                and self.robots[entry.robot_id].battery < self.charge_resume
            )
            if self.maybe_send_to_charge(entry.robot_id, now, priority=entry.priority, force=needs_proactive):
                self._energy_blocked_robots.discard(entry.robot_id)
                dispatched.append(entry.robot_id)
        for rid in sorted(self.robots):
            if rid in seen or rid in self.charge_tasks:
                continue
            needs_proactive = (
                rid in self._energy_blocked_robots
                and self.robots[rid].battery < self.charge_resume
            )
            if self.maybe_send_to_charge(rid, now, force=needs_proactive):
                self._energy_blocked_robots.discard(rid)
                dispatched.append(rid)
        return {
            "expired_reservations": [{"station_id": s, "robot_id": r} for s, r in expired],
            "emergency_reassignments": emergency,
            "dispatched": dispatched,
        }

    def charging_snapshot(self, now: float | None = None) -> dict[str, Any]:
        """Return fleet battery telemetry, station occupancy, queues, and alerts."""
        ts = self._now(now)
        robots_view: list[dict[str, Any]] = []
        alerts: list[dict[str, Any]] = []
        for rid in sorted(self.robots):
            robot = self.robots[rid]
            rec = self.battery_monitor.records.get(rid)
            if rec is None:
                rec = self._sync_battery_record(
                    rid, ts, charging=rid in self.charge_tasks, discharging=rid in self._active
                )
            d = rec.to_dict(now=ts, stale_after_s=self.battery_config.stale_after_s)
            d["at_node"] = robot.at_node
            d["charging_task"] = (
                None if rid not in self.charge_tasks else {
                    "charge_node": self.charge_tasks[rid].charge_node,
                    "docked": self.charge_tasks[rid].docked,
                }
            )
            robots_view.append(d)
            if d["charge_state"] in (
                BatteryChargeState.LOW_BATTERY.value,
                BatteryChargeState.CRITICAL_BATTERY.value,
                BatteryChargeState.UNKNOWN.value,
            ):
                alerts.append({
                    "robot_id": rid,
                    "severity": "CRITICAL" if d["charge_state"] == BatteryChargeState.CRITICAL_BATTERY.value else "WARNING",
                    "charge_state": d["charge_state"],
                    "battery_pct": d["battery_pct"],
                })
        st_snap = self.charging_scheduler.snapshot()
        completed_orders = sum(1 for o in self.orders if o.state is OrderState.COMPLETED)
        active_charge_s = sum(
            max(0.0, ts - task.docked_at)
            for task in self.charge_tasks.values()
            if task.docked and task.docked_at is not None
        )
        total_charge_s = sum(self._robot_charging_s.values()) + active_charge_s
        origin = getattr(self, "_started_at", None)
        if origin is None:
            origin = min((o.created_at for o in self.orders), default=0.0)
            active_starts = [t.started_at for t in self.charge_tasks.values()]
            if active_starts:
                origin = min(origin, min(active_starts))
        window_s = max(0.0, ts - origin)
        energy_analytics = compute_fleet_energy_analytics(
            robots_view=robots_view,
            stations_view=st_snap["stations"],
            orders_completed=completed_orders,
            sim_time_s=window_s,
            total_charging_time_s=total_charge_s,
            queue_wait_times_s=self.charging_scheduler.queue_wait_times_s,
            telemetry_source="SIMULATED",
        )
        return {
            "disclaimer": "Deterministic simulated battery/energy model; not certified BMS predictions.",
            "config": self.battery_config.to_dict(),
            "summary": {
                **st_snap["summary"],
                "low_battery_count": sum(1 for r in robots_view if r["charge_state"] == BatteryChargeState.LOW_BATTERY.value),
                "critical_battery_count": sum(1 for r in robots_view if r["charge_state"] == BatteryChargeState.CRITICAL_BATTERY.value),
                "charging_robots": len(self.charge_tasks),
                "alert_count": len(alerts),
            },
            "energy_analytics": energy_analytics,
            "robots": robots_view,
            "stations": st_snap["stations"],
            "waiting_queue": st_snap["waiting_queue"],
            "alerts": alerts,
            "events": st_snap["events"],
        }
