"""Task creation, generation and reassignment in the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


import time
from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import OrderRequest
from .pathfinding import (
    find_path,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class TaskMixin(_Host):
    """Warehouse tasks, mixed into ``TwinEngine``."""

    def _pick_and_drop_nodes(self) -> tuple[list[str], list[str]]:
        picks = [a.parent_node for a in self.facility.assets_of_type("pick_station") if a.parent_node in self.facility.nodes]
        drops = [a.parent_node for a in self.facility.assets_of_type("drop_station") if a.parent_node in self.facility.nodes]
        all_nodes = sorted(self.facility.nodes)
        if not picks:
            picks = all_nodes[: max(1, len(all_nodes) // 2)]
        if not drops:
            drops = all_nodes[len(all_nodes) // 2 :] or all_nodes
        return picks, drops

    def create_v2_task(
        self,
        *,
        pickup_node: str,
        dropoff_node: str,
        priority: int = 1,
        robot_id: str | None = None,
        sku: str | None = None,
        task_type: str = "move_pallet",
        auto_dispatch: bool | None = None,
    ) -> dict[str, Any]:
        if not isinstance(task_type, str) or not task_type.strip():
            raise ValueError("'task_type' must be non-empty text")
        if robot_id is not None:
            if not isinstance(robot_id, str):
                raise ValueError("'robot_id' must be text")
            if robot_id not in self.service.coordinator.robots:
                raise ValueError(f"unknown robot_id {robot_id!r}")
        if sku is not None:
            if not isinstance(sku, str):
                raise ValueError("'sku' must be text")
            sku = sku.strip().upper()
            if sku not in self.inventory.items:
                raise ValueError(f"unknown sku {sku!r}")
        with self.service._lock:
            with self._lock:
                self._task_seq += 1
                oid = f"task-{self._task_seq:04d}"
                key = f"v2:{oid}:{time.time_ns()}"
                req = OrderRequest(
                    order_id=oid,
                    idempotency_key=key,
                    task_type=task_type,
                    required_capabilities=("navigation.autonomous", "traffic.route_following"),
                    pickup_node=pickup_node,
                    dropoff_node=dropoff_node,
                    priority=int(priority),
                    robot_id=robot_id or "",
                )
                order = self.service.coordinator.submit(req, self.now())
                self.service._keys[key] = order.order_id
                if sku:
                    self._order_sku[order.order_id] = sku.upper()
                else:
                    found = self.inventory.find_by_node(pickup_node)
                    if found:
                        self._order_sku[order.order_id] = found.sku
                # Estimate planned route distance using selected algorithm
                res = find_path(
                    self.facility,
                    pickup_node,
                    dropoff_node,
                    algorithm=self.algorithm,
                    blocked_nodes=self.obstacles.active_blocked_nodes(),
                    blocked_edges=self.obstacles.active_blocked_edges(),
                    edge_congestion=self.edge_congestion_map(),
                    node_congestion=self.node_congestion_map(),
                )
                if res.route:
                    self._order_planned_dist[order.order_id] = res.route.length
                do_dispatch = self.auto_assign if auto_dispatch is None else auto_dispatch
                if do_dispatch and not self.global_estop:
                    self.service.coordinator.assign_pending(self.now())
                snap = self.service.coordinator.order_snapshot(order)
                snap["sku"] = self._order_sku.get(order.order_id, "")
                self._log(
                    "task",
                    f"Created {order.order_id} ({pickup_node} → {dropoff_node}, P{priority})",
                    order.robot_id or "",
                )
                return snap

    def generate_tasks(self, count: int = 5) -> list[dict[str, Any]]:
        count = max(1, min(30, int(count)))
        picks, drops = self._pick_and_drop_nodes()
        skus = list(self.inventory.items.values())
        created: list[dict[str, Any]] = []
        for _ in range(count):
            p = self._rng.choice(picks)
            d = self._rng.choice([x for x in drops if x != p] or drops)
            prio = self._rng.choice([0, 1, 1, 2, 3])
            matching = [s.sku for s in skus if s.location_node == p]
            sku = self._rng.choice(matching) if matching else (skus[0].sku if skus else None)
            created.append(
                self.create_v2_task(
                    pickup_node=p,
                    dropoff_node=d,
                    priority=prio,
                    sku=sku,
                    auto_dispatch=False,
                )
            )
        with self.service._lock:
            if self.auto_assign and not self.global_estop:
                self.service.coordinator.assign_pending(self.now())
        return created

    def clear_pending_tasks(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                pending = [o.order_id for o in coord.orders if o.state == OrderState.PENDING]
                for order_id in pending:
                    coord.cancel_order(order_id, self.now(), reason="cleared by operator")
                cancelled = len(pending)
                self._log("task", f"Cleared {cancelled} pending task(s)")
                return {"cancelled": cancelled}

    def reassign_stalled_tasks(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                idle_bots = [
                    rid for rid, r in sorted(coord.robots.items())
                    if r.available and rid not in coord.routes and r.battery >= coord.charge_threshold
                    and not self.maintenance.ensure_robot(rid).in_maintenance
                ]
                reassigned = []
                for o in list(coord.orders):
                    if o.state == OrderState.PENDING and o.request.robot_id and o.request.robot_id not in idle_bots and idle_bots:
                        old_rid = o.request.robot_id
                        new_rid = idle_bots.pop(0)
                        o.request = OrderRequest(
                            order_id=o.order_id,
                            idempotency_key=o.idempotency_key,
                            task_type=o.request.task_type,
                            required_capabilities=o.request.required_capabilities,
                            pickup_node=o.request.pickup_node,
                            dropoff_node=o.request.dropoff_node,
                            require_verified=o.request.require_verified,
                            priority=o.request.priority,
                            robot_id=new_rid,
                        )
                        self.coordination.record_reassignment(self.now(), o.order_id, old_rid, new_rid, "original robot unavailable")
                        reassigned.append({"order_id": o.order_id, "from": old_rid, "to": new_rid})
                coord.assign_pending(self.now())
                return {"reassigned": reassigned, "count": len(reassigned)}
