"""The simulation tick hook of the twin: telemetry, energy, collisions and deadlock events.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING


import math

from .coordinator import FleetCoordinator, Order, OrderState
from .pathfinding import (
    aisle_label_for_node,
    detect_deadlock_cycles,
)
from .twin_core import (
    BATTERY_CAPACITY_WH,
    ENERGY_WH_PER_M_EMPTY,
    ENERGY_WH_PER_M_LOADED,
    ENERGY_WH_PER_S_IDLE,
    NEAR_MISS_DIST_M,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class TickMixin(_Host):
    """What the twin does on every simulation tick, mixed into ``TwinEngine``."""

    def on_tick(self, dt: float) -> None:
        """Advance telemetry, energy, collision detection, and obstacle checks."""
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            sim = self.service._sim_controller
            t = self.now()
            elapsed = max(0.0, t - self._last_tick_time) if self._last_tick_time > 0 else dt
            self._last_tick_time = t

            active_orders_by_robot: dict[str, Order] = {
                o.robot_id: o
                for o in coord.orders
                if o.state == OrderState.IN_PROGRESS and o.robot_id
            }

            blocked_edges = self.obstacles.active_blocked_edges()
            poses_now: dict[str, tuple[float, float]] = {}

            for rid, robot in coord.robots.items():
                self._ensure_robot_meta(rid, robot.battery)
                pose = self._current_pose(rid)
                poses_now[rid] = (pose["x"], pose["y"])
                trail = self._trails[rid]
                if not trail or math.hypot(pose["x"] - trail[-1][0], pose["y"] - trail[-1][1]) >= 0.25:
                    trail.append((pose["x"], pose["y"]))

                # Distance & energy accounting
                mover = sim.simulator.movers.get(rid) if sim is not None else None
                cur_dist = mover.distance if mover is not None else self._prev_dist[rid]
                if cur_dist >= self._prev_dist[rid]:
                    delta_d = cur_dist - self._prev_dist[rid]
                else:
                    # A new mission gives the robot a fresh mover whose
                    # counter starts at zero. The distance driven since the
                    # restart is the whole current value, not a negative
                    # difference to clamp away (issue #473).
                    delta_d = max(0.0, cur_dist)
                self._prev_dist[rid] = cur_dist
                self._total_dist[rid] = self._total_dist.get(rid, 0.0) + delta_d

                order = active_orders_by_robot.get(rid)
                carrying = False
                if order is not None:
                    self._order_actual_dist[order.order_id] = (
                        self._order_actual_dist.get(order.order_id, 0.0) + delta_d
                    )
                    route = coord.routes.get(rid, ())
                    r_idx = coord.route_index.get(rid, 0)
                    # Determine whether robot has reached pickup node
                    if order.request.pickup_node in route:
                        pickup_pos = route.index(order.request.pickup_node)
                        if r_idx >= pickup_pos or robot.at_node == order.request.pickup_node:
                            carrying = True
                            if order.order_id not in self._order_pickup_node_done:
                                self._order_pickup_node_done.add(order.order_id)
                                if not self.fulfillment.manages_task(order.order_id):
                                    sku = self._order_sku.get(order.order_id)
                                    mov = self.inventory.record_pickup_verification(
                                        order_id=order.order_id,
                                        robot_id=rid,
                                        pickup_node=order.request.pickup_node,
                                        sku=sku,
                                        timestamp=t,
                                    )
                                    if mov:
                                        self._order_sku[order.order_id] = mov.sku
                                        self._log(
                                            "inventory",
                                            f"{rid} verified pickup {mov.sku} ({mov.barcode_scanned}) at {order.request.pickup_node}",
                                            rid,
                                        )

                if delta_d > 1e-6:
                    rate = ENERGY_WH_PER_M_LOADED if carrying else ENERGY_WH_PER_M_EMPTY
                    self._energy_wh[rid] += delta_d * rate
                    # Track edge utilization for congestion analytics
                    if mover is not None and mover.index < len(mover.edge_ids):
                        self._edge_traversals[mover.edge_ids[mover.index]] += 1
                else:
                    standby_wh = elapsed * ENERGY_WH_PER_S_IDLE
                    self._energy_wh[rid] += standby_wh
                    self._idle_energy_wh[rid] += standby_wh

                # Track charging energy recovered
                prev_b = self._last_battery.get(rid, robot.battery)
                if robot.battery > prev_b + 1e-6:
                    self._charged_wh[rid] += (robot.battery - prev_b) * BATTERY_CAPACITY_WH
                self._last_battery[rid] = robot.battery

                # Simulated robot health model tick
                maint_alerts = self.maintenance.update_tick(
                    rid,
                    delta_dist_m=delta_d,
                    carrying=carrying,
                    charging=rid in coord.charge_tasks,
                    estopped=(self.global_estop or rid in self.robot_estops),
                    dt=elapsed,
                )
                for ma in maint_alerts:
                    self._log("maintenance", ma, rid)
                    self.coordination.emit_maintenance_alert(t, rid, ma)

                # Check if active route intersects a dynamic obstacle
                if blocked_edges and rid in coord.route_edges:
                    r_idx = coord.route_index.get(rid, 0)
                    remaining = coord.route_edges[rid][r_idx:]
                    if any(eid in blocked_edges for eid in remaining):
                        if self._robot_avoiding_until.get(rid, 0.0) < t:
                            self._robot_avoiding_until[rid] = t + 3.0
                            self._log(
                                "obstacle",
                                f"{rid} detected dynamic obstacle on remaining route — avoiding/rerouting",
                                rid,
                            )

                # Track wait events for aisle congestion
                if order is None and not robot.available and rid not in coord.charge_tasks:
                    aisle = aisle_label_for_node(robot.at_node)
                    self._aisle_waits[aisle] += 1

            # Track newly completed orders -> verify delivery & robot task history
            for order in coord.orders:
                if order.state == OrderState.COMPLETED and order.order_id not in self._order_delivered_done:
                    self._order_delivered_done.add(order.order_id)
                    rid = order.robot_id or ""
                    if rid:
                        self._ensure_robot_meta(rid)
                        self._robot_last_completed_at[rid] = t
                        planned_d = self._order_planned_dist.get(order.order_id, 0.0)
                        actual_d = self._order_actual_dist.get(order.order_id, planned_d)
                        eff = (
                            round(min(100.0, (planned_d / max(actual_d, 1e-6)) * 100.0), 1)
                            if planned_d > 0
                            else 100.0
                        )
                        self._robot_history[rid].appendleft(
                            {
                                "order_id": order.order_id,
                                "sku": self._order_sku.get(order.order_id, ""),
                                "pickup_node": order.request.pickup_node,
                                "dropoff_node": order.request.dropoff_node,
                                "duration_s": round(order.duration or 0.0, 2),
                                "distance_m": round(actual_d, 2),
                                "efficiency_pct": eff,
                                "completed_at": round(t, 2),
                                "state": "COMPLETED",
                            }
                        )
                    mov = self.inventory.record_delivery_verification(
                        order_id=order.order_id,
                        robot_id=rid,
                        dropoff_node=order.request.dropoff_node,
                        sku=self._order_sku.get(order.order_id),
                        timestamp=t,
                    )
                    bucket = int(t // 60)
                    self._throughput_buckets[bucket] += 1
                    sku_txt = f" [{mov.sku}]" if mov else ""
                    self._log(
                        "delivery",
                        f"Order {order.order_id}{sku_txt} delivered by {rid or '-'} to {order.request.dropoff_node}",
                        rid,
                    )

            # Near-miss proximity / collision detection
            rids = sorted(poses_now)
            for i in range(len(rids)):
                for j in range(i + 1, len(rids)):
                    a, b = rids[i], rids[j]
                    ax, ay = poses_now[a]
                    bx, by = poses_now[b]
                    d = math.hypot(ax - bx, ay - by)
                    if d < NEAR_MISS_DIST_M:
                        last_t = self._last_near_miss_pair.get((a, b), -99.0)
                        if t - last_t >= 5.0:
                            self._last_near_miss_pair[(a, b)] = t
                            evt = {
                                "t": round(t, 2),
                                "robot_a": a,
                                "robot_b": b,
                                "distance_m": round(d, 2),
                                "x": round((ax + bx) / 2.0, 2),
                                "y": round((ay + by) / 2.0, 2),
                                "severity": "collision_alert" if d < 0.6 else "near_miss",
                            }
                            self._collision_events.appendleft(evt)
                            self._log(
                                "safety",
                                f"Proximity alert ({d:.2f}m) between {a} and {b}",
                                a,
                            )

            # Deadlock wait-for graph sampling
            if int(t * 4) % 8 == 0:
                self._check_deadlocks(t)

            # Capture robot wait events for pending orders
            for order in coord.pending_orders():
                aisle = aisle_label_for_node(order.request.pickup_node)
                self._aisle_waits[aisle] += 1

            # Cooperative horizon, intersection monitor and simulated robot-to-robot messages
            priorities = {
                rid: active_orders_by_robot[rid].request.priority
                for rid in active_orders_by_robot
            }
            self.coordination.step(
                t,
                coord.routes,
                coord.route_index,
                priorities,
                coord.node_owner,
            )

            # Sync customer OMS orders with robot task states
            task_states = {o.order_id: o.state.value for o in coord.orders}
            self.oms.sync_with_tasks(
                task_states,
                t,
                hold_order_ids=self.fulfillment.managed_order_ids(),
            )
            self.fulfillment.on_tick(elapsed)
            self.intelligence.on_tick(elapsed)

            # Record a replay frame periodically
            if int(t * 4) % 3 == 0:
                self.snapshots.record_frame(self.v2_state(), min_interval_s=0.75)
            self.platform.on_tick(elapsed)

    def _check_deadlocks(self, t: float) -> None:
        coord: FleetCoordinator = self.service.coordinator
        wait_for: dict[str, set[str]] = {}
        for rid, route in coord.routes.items():
            idx = coord.route_index.get(rid, 0)
            if idx + 1 >= len(route):
                continue
            next_node = route[idx + 1]
            owner = coord.node_owner.get(next_node)
            if owner and owner != rid:
                wait_for.setdefault(rid, set()).add(owner)
        cycles = detect_deadlock_cycles(wait_for)
        for cycle in cycles:
            if not self._deadlock_events or (t - self._deadlock_events[0]["t"]) > 4.0:
                self._deadlock_events.appendleft(
                    {
                        "t": round(t, 2),
                        "cycle": cycle,
                        "action": "yield_to_siding",
                    }
                )
                self._log("deadlock", f"Wait-for cycle detected: {' → '.join(cycle)} — yielding", cycle[0])
