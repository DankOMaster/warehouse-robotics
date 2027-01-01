"""Snapshots, maintenance and optimization of the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import RobotState
from .optimization import analyze_warehouse
from .twin_core import (
    DEFAULT_ROBOT_CAPS,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class OperationsMixin(_Host):
    """Snapshots, maintenance and optimization, mixed into ``TwinEngine``."""

    def save_snapshot(self, name: str = "") -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            payload = {
                "sim_time": self.now(),
                "algorithm": self.algorithm,
                "active_scenario": self.active_scenario,
                "auto_assign": self.auto_assign,
                "global_estop": self.global_estop,
                "warehouse_dims": dict(self.warehouse_dims),
                "custom_shelves": list(self.custom_shelves),
                "robots": [
                    {"robot_id": rid, "at_node": r.at_node, "battery": r.battery}
                    for rid, r in sorted(coord.robots.items())
                ],
                "orders": [
                    {
                        "pickup_node": o.request.pickup_node,
                        "dropoff_node": o.request.dropoff_node,
                        "priority": o.request.priority,
                        "sku": self._order_sku.get(o.order_id, ""),
                    }
                    for o in coord.orders
                    if o.state in (OrderState.PENDING, OrderState.IN_PROGRESS)
                ],
                "obstacles": self.obstacles.list(),
            }
            meta = self.snapshots.save_snapshot(name, payload)
            self._log("snapshot", f"Saved snapshot '{meta['name']}' at t={meta['sim_time']}s")
            return meta

    def restore_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        snap = self.snapshots.get_snapshot(snapshot_id)
        p = snap.payload
        self.reset_simulation(robot_count=max(1, len(p.get("robots", []))))
        with self.service._lock:
            with self._lock:
                self.algorithm = p.get("algorithm", "astar")
                self.active_scenario = p.get("active_scenario", "normal")
                self.auto_assign = bool(p.get("auto_assign", True))
                self.warehouse_dims = dict(p.get("warehouse_dims", self.warehouse_dims))
                self.custom_shelves = list(p.get("custom_shelves", []))
                coord: FleetCoordinator = self.service.coordinator
                coord.robots.clear()
                for r in p.get("robots", []):
                    nid = r["at_node"] if r["at_node"] in self.facility.nodes else self._next_free_spawn_node()
                    coord.robots[r["robot_id"]] = RobotState(
                        robot_id=r["robot_id"],
                        at_node=nid,
                        capabilities=dict(DEFAULT_ROBOT_CAPS),
                        available=True,
                        battery=float(r.get("battery", 0.9)),
                    )
                    self._ensure_robot_meta(r["robot_id"], float(r.get("battery", 0.9)))
                for obs in p.get("obstacles", []):
                    if obs.get("edge_ids") or obs.get("node_ids"):
                        self.add_obstacle(obs)
                if self.service._sim_controller is not None:
                    self.service._sim_controller.simulator.time = float(p.get("sim_time", 0.0))
        for o in p.get("orders", []):
            saved = o.get("sku") or ""
            known = saved in self.inventory.items
            # Under the locks, so that no tick runs before the item name is corrected.
            with self.service._lock, self._lock:
                order = self.create_v2_task(
                    pickup_node=o["pickup_node"],
                    dropoff_node=o["dropoff_node"],
                    priority=int(o.get("priority", 1)),
                    sku=saved if known else None,
                )
                if saved and not known:
                    # The reset removed this item. The task keeps its name, because a task without
                    # one takes the stock of the item at its pickup place.
                    self._order_sku[order["order_id"]] = saved
        if p.get("global_estop"):
            self.trigger_estop("Restored from snapshot")
        self._log("snapshot", f"Restored snapshot '{snap.name}'")
        return {"restored": snap.meta(), "state": self.v2_state()}

    def maintenance_snapshot(self) -> dict[str, Any]:
        return self.maintenance.snapshot(sorted(self.service.coordinator.robots))

    def start_robot_maintenance(self, robot_id: str) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            if robot_id not in coord.robots:
                raise KeyError(f"unknown robot {robot_id!r}")
            prof = self.maintenance.start_maintenance(robot_id, self.now())
            # Remember a non-estop pause (such as an operator pause) so completing maintenance
            # restores it instead of resuming the robot.
            if robot_id in coord.paused and (
                robot_id not in self.robot_estops or robot_id in self._paused_before_estop
            ):
                self._paused_before_maintenance.add(robot_id)
            # A robot may enter the bay mid-shift, even holding an order: like an operator pause it
            # stops in place with its reservations. Completion below only makes it available again
            # if it holds no order, so it can never be handed a second one.
            coord.paused.add(robot_id)
            coord.robots[robot_id].available = False
            self._log("maintenance", f"{robot_id} entered maintenance bay", robot_id)
            return prof

    def complete_robot_maintenance(self, robot_id: str) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            if robot_id not in coord.robots:
                raise KeyError(f"unknown robot {robot_id!r}")
            prof = self.maintenance.complete_maintenance(robot_id, self.now())
            was_paused = robot_id in self._paused_before_maintenance
            self._paused_before_maintenance.discard(robot_id)
            # Keep a pause that existed before maintenance, or an e-stop that arrived during it.
            if not was_paused:
                self._paused_before_estop.discard(robot_id)
                if not self.global_estop and robot_id not in self.robot_estops:
                    coord.paused.discard(robot_id)
            idle = (
                coord.active_order(robot_id) is None
                and robot_id not in coord.charge_tasks
                and robot_id not in coord.yield_tasks
            )
            if idle:
                coord.robots[robot_id].available = True
            self._log("maintenance", f"{robot_id} returned to service after maintenance", robot_id)
            return prof

    def optimization_report(self) -> dict[str, Any]:
        an = self.v2_analytics()
        avg_h = self.maintenance_snapshot()["summary"]["avg_health_score"]
        return analyze_warehouse(
            self.facility,
            self.inventory,
            self.service.coordinator.orders,
            an,
            avg_health_score=avg_h,
        )

    def apply_priority_optimization(self) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            pending = [o for o in coord.orders if o.state == OrderState.PENDING]
            # Sort pending by priority desc, then oldest created_at first.
            pending.sort(key=lambda o: (-o.request.priority, o.created_at))
            coord._pending = list(pending)
            self.set_routing_algorithm("congestion_astar")
            coord.assign_pending(self.now())
            self._log("optimization", f"Applied priority optimization & congestion_astar to {len(pending)} pending task(s)")
            return {"optimized_pending": len(pending), "algorithm": self.algorithm}
