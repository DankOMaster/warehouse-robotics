"""Fleet management and emergency stops of the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator
from .dispatch import RobotState
from .twin_core import (
    DEFAULT_ROBOT_CAPS,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class FleetMixin(_Host):
    """Adding and removing robots, and emergency stops, mixed into ``TwinEngine``."""

    def _next_free_spawn_node(self) -> str:
        coord: FleetCoordinator = self.service.coordinator
        occupied = {r.at_node for r in coord.robots.values()} | set(coord.node_owner)
        # Prefer charging bays, junctions, waypoints, then any node
        ordered = sorted(
            self.facility.nodes.values(),
            key=lambda n: (
                0 if n.id not in occupied else 1,
                0 if n.node_type == "charging" else (1 if n.node_type == "junction" else (2 if n.node_type == "waypoint" else 3)),
                n.id,
            ),
        )
        return ordered[0].id

    def add_v2_robot(
        self,
        *,
        robot_id: str | None = None,
        at_node: str | None = None,
        battery: float = 0.95,
    ) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if robot_id is not None and (not isinstance(robot_id, str) or not robot_id):
                    # Other ids are compared and sorted with this one; a number breaks every reader.
                    raise ValueError("'robot_id' must be a non-empty string")
                if len(coord.robots) >= 30:
                    raise ValueError("maximum fleet size of 30 robots reached")
                if robot_id is None:
                    while True:
                        self._robot_seq += 1
                        cand = f"amr_{self._robot_seq:02d}"
                        if cand not in coord.robots:
                            robot_id = cand
                            break
                elif robot_id in coord.robots:
                    raise ValueError(f"robot {robot_id!r} already exists")
                spawn = (
                    at_node
                    if at_node is not None and at_node in self.facility.nodes
                    else self._next_free_spawn_node()
                )
                batt = max(0.05, min(1.0, float(battery)))
                coord.robots[robot_id] = RobotState(
                    robot_id=robot_id,
                    at_node=spawn,
                    capabilities=dict(DEFAULT_ROBOT_CAPS),
                    available=True,
                    battery=batt,
                )
                self._ensure_robot_meta(robot_id, batt)
                if self.global_estop:
                    # A robot that joins during a global e-stop is stopped like the rest.
                    coord.paused.add(robot_id)
                    self.robot_estops.add(robot_id)
                self._log("fleet", f"Added robot {robot_id} at {spawn} ({round(batt * 100)}% battery)", robot_id)
                return {"robot_id": robot_id, "at_node": spawn, "battery": batt, "fleet_size": len(coord.robots)}

    def remove_v2_robot(self, robot_id: str | None = None) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if len(coord.robots) <= 1:
                    raise ValueError("cannot remove the last robot from the fleet")
                target = robot_id
                if not target:
                    # Remove the idle robot with the highest ID. Never pick a busy one
                    # implicitly: that would cancel a customer's delivery by accident.
                    idle = [
                        rid for rid, r in sorted(coord.robots.items(), reverse=True)
                        if r.available and coord.active_order(rid) is None
                        and rid not in coord.routes and rid not in coord.charge_tasks
                    ]
                    if not idle:
                        raise ValueError(
                            "no idle robot to remove; name a robot_id to remove a busy one "
                            "(its current order is cancelled)"
                        )
                    target = idle[0]
                if target not in coord.robots:
                    raise KeyError(f"unknown robot {target!r}")
                # An order in flight on this robot is cancelled through the coordinator's own
                # path, so it ends CANCELLED with a reason instead of staying IN_PROGRESS on a
                # robot that no longer exists.
                active = coord.active_order(target)
                if active is not None:
                    coord.cancel_order(active.order_id, self.now(), reason=f"robot {target} removed from fleet")
                coord.progress.pop(target, None)
                coord.yield_tasks.pop(target, None)
                coord.offline.discard(target)
                self._paused_before_estop.discard(target)
                self._paused_before_maintenance.discard(target)
                self.maintenance.remove_robot(target)
                coord.health_engine.forget_robot(target)
                coord.charging_scheduler.release_robot(target, self.now())
                coord.charging_scheduler.dequeue_robot(target)
                coord.battery_monitor.records.pop(target, None)
                coord._energy_blocked_robots.discard(target)
                self._robot_avoiding_until.pop(target, None)
                # Release any reservations held by this robot cleanly
                coord.paused.discard(target)
                coord.routes.pop(target, None)
                coord.route_edges.pop(target, None)
                coord.route_index.pop(target, None)
                coord.charge_tasks.pop(target, None)
                coord.holds.pop(target, None)
                for nid in [k for k, v in coord.node_owner.items() if v == target]:
                    coord.node_owner.pop(nid, None)
                for eid in [k for k, v in coord.edge_owner.items() if v == target]:
                    coord.edge_owner.pop(eid, None)
                if self.service._sim_controller is not None:
                    self.service._sim_controller.simulator.movers.pop(target, None)
                coord.robots.pop(target, None)
                self.robot_estops.discard(target)
                self._log("fleet", f"Removed robot {target}", target)
                return {"removed": target, "fleet_size": len(coord.robots)}

    def _engage_robot_estop(self, coord: FleetCoordinator, rid: str) -> None:
        if rid not in self.robot_estops and rid in coord.paused:
            self._paused_before_estop.add(rid)
        coord.paused.add(rid)
        self.robot_estops.add(rid)

    def _clear_robot_estop(self, coord: FleetCoordinator, rid: str) -> None:
        self.robot_estops.discard(rid)
        if rid in self._paused_before_estop:
            self._paused_before_estop.discard(rid)  # someone else's pause: leave it in place
        elif self.maintenance.is_in_maintenance(rid):
            pass  # still in maintenance bay: keep paused until maintenance completes
        else:
            coord.paused.discard(rid)

    def trigger_estop(self, reason: str = "Operator Emergency Stop") -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                self.global_estop = True
                self.estop_reason = reason
                for rid in coord.robots:
                    self._engage_robot_estop(coord, rid)
                self._log("safety", f"GLOBAL EMERGENCY STOP: {reason}")
                return {"global_estop": True, "reason": reason, "robots_halted": len(coord.robots)}

    def release_estop(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                self.global_estop = False
                self.estop_reason = ""
                for rid in list(self.robot_estops):
                    self._clear_robot_estop(coord, rid)
                self._log("safety", "Emergency stop released — fleet resumed.")
                return {"global_estop": False, "robots_active": len(coord.robots)}

    def set_robot_estop(self, robot_id: str, active: bool) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if robot_id not in coord.robots:
                    raise KeyError(f"unknown robot {robot_id!r}")
                if active:
                    self._engage_robot_estop(coord, robot_id)
                    self._log("safety", f"E-Stop engaged for {robot_id}", robot_id)
                elif self.global_estop:
                    # The global e-stop owns every robot until it is released.
                    self._log("safety", f"E-Stop for {robot_id} stays engaged: global e-stop active", robot_id)
                    return {"robot_id": robot_id, "estop": True, "detail": "global e-stop is active"}
                else:
                    self._clear_robot_estop(coord, robot_id)
                    self._log("safety", f"E-Stop cleared for {robot_id}", robot_id)
                return {"robot_id": robot_id, "estop": active}
