#!/usr/bin/env python3
"""Autonomous end-to-end warehouse order fulfillment orchestrator.

Connects the existing ``TwinEngine``, ``FleetCoordinator``, ``OrderManagementSystem``,
and ``InventoryManager`` with:
  - Transactional stock reservations (``ReservationLedger``)
  - Idempotent domain event bus (``WarehouseEventBus``)
  - Multi-factor robot scoring, batching, route ordering, and task dependencies
  - Deterministic ABC slotting recommendations
  - Simulated packing stations with verification and station failover
  - Automated failure recovery (robot unavailable, timeout, low stock, offline station)
  - Live digital-twin zone occupancy, inventory heatmap, and KPI telemetry
"""
from __future__ import annotations

import threading
from collections import Counter
from typing import Any

from .coordinator import FleetCoordinator, OrderState
from .fulfillment_optimizer import (
    PickRequest,
    TaskDependencyTracker,
    build_batch_report,
    optimize_pick_sequence,
    plan_pick_batches,
    select_reassignment_target,
)
from .fulfillment_recovery import (
    compute_fulfillment_metrics,
    compute_zone_occupancy,
    handle_packing_completions,
    try_reassign_pending_task,
)
from .inventory_ops import InsufficientStockError, ReservationLedger
from .orders_oms import PRIORITY_MAP, OrderLineItem, normalize_priority
from .order_orchestrator import OrderOrchestrator
from .packing_stations import PackingStationManager
from .pathfinding import aisle_label_for_node
from .slotting import optimize_slotting
from .warehouse_events import WarehouseEventBus


class FulfillmentPipeline:
    """Thread-safe warehouse operations controller attached to ``TwinEngine``."""

    def __init__(
        self,
        twin: Any,
        *,
        task_timeout_s: float = 120.0,
        pack_time_per_unit_s: float = 2.0,
        packing_capacity: int = 2,
    ) -> None:
        self.twin = twin
        self._lock = threading.RLock()
        self.task_timeout_s = float(task_timeout_s)
        self.reservations = ReservationLedger(twin.inventory)
        self.events = WarehouseEventBus()
        self.packing = PackingStationManager(
            twin.facility,
            default_capacity=packing_capacity,
            pack_time_per_unit_s=pack_time_per_unit_s,
        )
        self.dependencies = TaskDependencyTracker()
        self.orchestrator = OrderOrchestrator()
        self._task_to_order: dict[str, tuple[str, OrderLineItem]] = {}
        self._dispatch_queue: list[dict[str, Any]] = []
        self._dispatch_seq = 0
        self._order_created_events: set[str] = set()
        self._task_pick_started: set[str] = set()
        self._task_pick_done: set[str] = set()
        self._task_delivered: set[str] = set()
        self._task_failed: set[str] = set()
        self._reassignment_count = 0
        self._orders_per_hour_completed = 0
        self._pick_durations: list[float] = []
        self._task_pick_start_t: dict[str, float] = {}
        self._task_reassigned_at: dict[str, float] = {}
        self._last_task_robot: dict[str, str] = {}
        self._last_consistency_ok = True

    def _unavailable_robots(self) -> set[str]:
        coord: FleetCoordinator = self.twin.service.coordinator
        out = set(coord.offline) | set(coord.paused) | set(coord.holds) | set(self.twin.robot_estops)
        if self.twin.global_estop:
            out.update(coord.robots.keys())
        for rid in coord.robots:
            if self.twin.maintenance.ensure_robot(rid).in_maintenance:
                out.add(rid)
        return out

    def create_order(
        self,
        payload: dict[str, Any],
        *,
        use_optimizer: bool = True,
        auto_dispatch: bool | None = None,
    ) -> dict[str, Any]:
        """Validate, atomically reserve stock, generate tasks, and dispatch an order."""
        customer = str(payload.get("customer_name") or "Walk-in Fulfillment")
        prio_str = normalize_priority(payload.get("priority", "NORMAL"))
        prio_int = PRIORITY_MAP[prio_str]
        idem_key = str(payload.get("idempotency_key") or "").strip()
        drop_nodes = [
            a.parent_node for a in self.twin.facility.assets_of_type("drop_station")
            if a.parent_node in self.twin.facility.nodes
        ]
        default_drop = str(
            payload.get("dropoff_node")
            or (drop_nodes[0] if drop_nodes else sorted(self.twin.facility.nodes)[-1])
        )
        raw_items = payload.get("items") or []
        if not isinstance(raw_items, list) or not raw_items:
            raise ValueError("order must include at least one item")

        planned: list[tuple[str, Any, str, str, int]] = []
        for idx, entry in enumerate(raw_items, start=1):
            if not isinstance(entry, dict):
                raise ValueError(f"item {idx} must be an object")
            sku = str(entry.get("sku") or "").strip().upper()
            if not sku:
                raise ValueError(f"item {idx}: sku is required")
            inv = self.twin.inventory.items.get(sku)
            if inv is None:
                raise ValueError(f"item {idx}: unknown sku {sku!r}")
            pickup = str(entry.get("pickup_node") or inv.location_node)
            drop = str(entry.get("dropoff_node") or default_drop)
            for label, node in (("pickup_node", pickup), ("dropoff_node", drop)):
                if node not in self.twin.facility.nodes:
                    raise ValueError(f"item {idx}: unknown {label} {node!r}")
            try:
                qty_raw = entry.get("quantity", 1)
                if isinstance(qty_raw, bool):
                    raise ValueError("bool")
                qty = int(qty_raw)
            except (TypeError, ValueError):
                raise ValueError(f"item {idx}: quantity must be a whole number") from None
            if qty <= 0:
                raise ValueError(f"item {idx}: quantity must be positive")
            planned.append((sku, inv, pickup, drop, qty))

        now = self.twin.now()
        # Check idempotency replay before reserving stock again.
        if idem_key:
            with self.twin.oms._lock:
                existing_id = self.twin.oms._by_key.get(idem_key)
                if existing_id and existing_id in self.twin.oms.orders:
                    return self.twin.oms.orders[existing_id].to_dict()

        line_items = [
            OrderLineItem(
                sku=sku,
                name=inv.name,
                quantity=qty,
                pickup_node=pickup,
                dropoff_node=drop,
                reserved_qty=qty,
                zone=aisle_label_for_node(pickup),
            )
            for sku, inv, pickup, drop, qty in planned
        ]
        # Atomic order creation followed by all-or-nothing stock reservation.
        co = self.twin.oms.create_order(
            customer_name=customer,
            priority=prio_str,
            dropoff_node=default_drop,
            items=line_items,
            sim_time=now,
            notes=str(payload.get("notes") or ""),
            idempotency_key=idem_key,
            zone=aisle_label_for_node(planned[0][2]),
        )
        coid = co.customer_order_id
        self.events.emit(
            "OrderCreated",
            timestamp=now,
            event_id=f"{coid}:created",
            order_id=coid,
            payload={"priority": prio_str, "item_count": len(line_items)},
        )
        self.twin.oms.transition_order(coid, "VALIDATED", now, "schema and nodes verified")
        self.events.emit("OrderValidated", timestamp=now, event_id=f"{coid}:validated", order_id=coid)

        reserve_lines = [(sku, qty, pickup) for sku, _inv, pickup, _drop, qty in planned]
        try:
            self.reservations.reserve_order(coid, reserve_lines, timestamp=now)
        except InsufficientStockError as exc:
            co.failure_reason = str(exc)
            self.twin.oms.transition_order(coid, "FAILED", now, str(exc))
            self.events.emit(
                "InventoryReservationFailed",
                timestamp=now,
                event_id=f"{coid}:rsv_fail",
                order_id=coid,
                payload={"shortages": exc.shortages},
            )
            self.events.emit(
                "OrderFailed",
                timestamp=now,
                event_id=f"{coid}:failed",
                order_id=coid,
                payload={"reason": "INSUFFICIENT_STOCK", "detail": str(exc)},
            )
            raise

        self.events.emit(
            "InventoryReserved",
            timestamp=now,
            event_id=f"{coid}:reserved",
            order_id=coid,
            payload={"lines": [{"sku": s, "qty": q, "node": p} for s, q, p in reserve_lines]},
        )

        # Optionally order stops using nearest-neighbor + 2-opt for multi-stop picks.
        ordered_items = list(line_items)
        if use_optimizer and len(ordered_items) > 1:
            seq = optimize_pick_sequence(
                self.twin.facility,
                default_drop,
                [it.pickup_node for it in ordered_items],
            )
            rank = {node: idx for idx, node in enumerate(seq["optimized_order"])}
            ordered_items.sort(key=lambda it: rank.get(it.pickup_node, 999))

        created_task_ids: list[str] = []
        do_dispatch = self.twin.auto_assign if auto_dispatch is None else auto_dispatch
        with self._lock:
            for item in ordered_items:
                self._dispatch_seq += 1
                self._dispatch_queue.append(
                    {
                        "seq": self._dispatch_seq,
                        "coid": coid,
                        "item": item,
                        "priority": prio_int,
                        "use_optimizer": use_optimizer,
                        "auto_dispatch": do_dispatch,
                    }
                )
            self._dispatch_queue.sort(key=lambda e: (-e["priority"], e["seq"]))

        self.twin.oms.transition_order(coid, "QUEUED", now, f"queued {len(ordered_items)} item(s)")
        if do_dispatch and not self.twin.global_estop:
            created_task_ids = self._pump_dispatch_queue(only_order=coid if len(self._dispatch_queue) == len(ordered_items) else None)
        self.dependencies.register(f"pack:{coid}", created_task_ids)
        return co.to_dict()

    def _pump_dispatch_queue(self, *, only_order: str | None = None) -> list[str]:
        """Dispatch highest-priority queued lines when an eligible idle robot is free."""
        if self.twin.global_estop:
            return []
        coord: FleetCoordinator = self.twin.service.coordinator
        now = self.twin.now()
        dispatched: list[str] = []
        with self._lock:
            self._dispatch_queue.sort(key=lambda e: (-e["priority"], e["seq"]))
            remaining: list[dict[str, Any]] = []
            for entry in self._dispatch_queue:
                if not entry["auto_dispatch"]:
                    remaining.append(entry)
                    continue
                item: OrderLineItem = entry["item"]
                coid: str = entry["coid"]
                co = self.twin.oms.orders.get(coid)
                if co is not None and co.status == "CANCELLED":
                    continue
                unavail = self._unavailable_robots()
                workload = Counter(
                    o.robot_id for o in coord.orders if o.state is OrderState.IN_PROGRESS and o.robot_id
                )
                blocked_n = self.twin.obstacles.active_blocked_nodes() | set(coord.node_owner)
                blocked_e = self.twin.obstacles.active_blocked_edges() | set(coord.edge_owner)
                chosen = select_reassignment_target(
                    self.twin.facility,
                    coord.robots,
                    pickup_node=item.pickup_node,
                    dropoff_node=item.dropoff_node,
                    priority=entry["priority"],
                    exclude_robot_id="",
                    workload_by_robot=dict(workload),
                    min_battery=coord.min_battery,
                    unavailable_robots=unavail,
                    blocked_nodes=blocked_n,
                    blocked_edges=blocked_e,
                )
                if chosen is None:
                    remaining.append(entry)
                    continue
                task = self.twin.create_v2_task(
                    pickup_node=item.pickup_node,
                    dropoff_node=item.dropoff_node,
                    priority=entry["priority"],
                    robot_id=chosen if entry["use_optimizer"] else None,
                    sku=item.sku,
                    task_type="customer_order",
                    auto_dispatch=True,
                )
                if task["state"] == "REJECTED":
                    remaining.append(entry)
                    continue
                tid = task["order_id"]
                item.task_id = tid
                self._task_to_order[tid] = (coid, item)
                dispatched.append(tid)
                self.events.emit(
                    "PickingTaskCreated",
                    timestamp=now,
                    event_id=f"{tid}:created",
                    order_id=coid,
                    task_id=tid,
                    sku=item.sku,
                    payload={"pickup_node": item.pickup_node, "dropoff_node": item.dropoff_node},
                )
                if task.get("robot_id"):
                    self._last_task_robot[tid] = task["robot_id"]
                    self.events.emit(
                        "RobotAssigned",
                        timestamp=now,
                        event_id=f"{tid}:assigned:{task['robot_id']}",
                        order_id=coid,
                        task_id=tid,
                        robot_id=task["robot_id"],
                        sku=item.sku,
                    )
            self._dispatch_queue = remaining
        return dispatched

    def cancel_order(self, coid: str, reason: str = "cancelled by operator") -> dict[str, Any]:
        """Cancel an order, free pending tasks, and release unpicked reservations."""
        with self._lock:
            self._dispatch_queue = [e for e in self._dispatch_queue if e["coid"] != coid]
            order = self.twin.oms.orders.get(coid)
            if order is not None and order.status != "FULFILLED":
                for it in order.items:
                    if not it.task_id and it.status == "PENDING":
                        it.status = "CANCELLED"
        res = self.twin.cancel_customer_order(coid)
        now = self.twin.now()
        released = self.reservations.release_order(coid, timestamp=now, reason=reason)
        if released:
            self.events.emit(
                "InventoryReleased",
                timestamp=now,
                event_id=f"{coid}:released_cancel",
                order_id=coid,
                payload={"count": len(released), "reason": reason},
            )
        self.events.emit(
            "OrderCancelled",
            timestamp=now,
            event_id=f"{coid}:cancelled",
            order_id=coid,
            payload={"reason": reason},
        )
        return res

    def retry_order(self, coid: str) -> dict[str, Any]:
        """Re-reserve stock and retry failed or cancelled line items."""
        order = self.twin.oms.orders.get(coid)
        if order is None:
            raise KeyError(f"unknown customer order {coid!r}")
        now = self.twin.now()
        to_retry = [it for it in order.items if it.status in ("FAILED", "CANCELLED")]
        if to_retry:
            self.reservations.release_order(coid, timestamp=now, reason="prepare retry")
            lines = [(it.sku, it.quantity, it.pickup_node) for it in to_retry]
            self.reservations.reserve_order(coid, lines, timestamp=now, allow_re_reserve=True)
        res = self.twin.retry_customer_order(coid)
        for it in order.items:
            if it.task_id:
                with self._lock:
                    self._task_to_order[it.task_id] = (coid, it)
        self.dependencies.register(f"pack:{coid}", [it.task_id for it in order.items if it.task_id])
        return res

    def toggle_packing_station(self, station_id: str, available: bool) -> dict[str, Any]:
        """Set packing station availability and emit recovery/failover events."""
        now = self.twin.now()
        result = self.packing.set_station_available(station_id, available, now)
        evt_type = "StationRecovered" if available else "StationUnavailable"
        self.events.emit(
            evt_type,
            timestamp=now,
            station_id=station_id,
            payload={"rerouted_jobs": result["rerouted_jobs"]},
        )
        return result

    def on_tick(self, dt: float) -> None:
        """Advance event-driven fulfillment lifecycle, packing stations, and recovery."""
        now = self.twin.now()
        if self._dispatch_queue and self.twin.auto_assign:
            self._pump_dispatch_queue()
        coord: FleetCoordinator = self.twin.service.coordinator
        orders_by_id = {o.order_id: o for o in coord.orders}

        with self._lock:
            tracked = list(self._task_to_order.items())

        # 1. Monitor active/pending customer tasks for events, picks, drops, and failures.
        for tid, (coid, item) in tracked:
            task = orders_by_id.get(tid)
            if task is None:
                continue
            if task.robot_id and task.robot_id != self._last_task_robot.get(tid):
                self._last_task_robot[tid] = task.robot_id
                self.events.emit(
                    "RobotAssigned",
                    timestamp=now,
                    event_id=f"{tid}:assigned:{task.robot_id}",
                    order_id=coid,
                    task_id=tid,
                    robot_id=task.robot_id,
                    sku=item.sku,
                )

            if task.state is OrderState.IN_PROGRESS and tid not in self._task_pick_started:
                self._task_pick_started.add(tid)
                self._task_pick_start_t[tid] = now
                self.events.emit(
                    "PickingStarted",
                    timestamp=now,
                    event_id=f"{tid}:pick_start",
                    order_id=coid,
                    task_id=tid,
                    robot_id=task.robot_id or "",
                    sku=item.sku,
                )

            if tid in self.twin._order_pickup_node_done and tid not in self._task_pick_done:
                self._task_pick_done.add(tid)
                self.reservations.commit_pick(
                    order_id=coid,
                    sku=item.sku,
                    quantity=item.quantity,
                    task_id=tid,
                    robot_id=task.robot_id or "",
                    location_node=item.pickup_node,
                    timestamp=now,
                )
                if tid in self._task_pick_start_t:
                    self._pick_durations.append(max(0.0, now - self._task_pick_start_t[tid]))
                self.events.emit(
                    "PickingCompleted",
                    timestamp=now,
                    event_id=f"{tid}:pick_done",
                    order_id=coid,
                    task_id=tid,
                    robot_id=task.robot_id or "",
                    sku=item.sku,
                )

            if task.state is OrderState.COMPLETED and tid not in self._task_delivered:
                self._task_delivered.add(tid)
                self.dependencies.mark_done(tid)
                inv_item = self.twin.inventory.items.get(item.sku)
                bc = inv_item.barcode if inv_item else ""
                job, rerouted_from = self.packing.enqueue_delivery(
                    customer_order_id=coid,
                    task_id=tid,
                    target_node=item.dropoff_node,
                    sku=item.sku,
                    quantity=item.quantity,
                    barcode_expected=bc,
                    barcode_scanned=bc,
                    priority=task.request.priority,
                    sim_time=now,
                )
                self.events.emit(
                    "PackingQueued",
                    timestamp=now,
                    event_id=f"{tid}:pack_q",
                    order_id=coid,
                    task_id=tid,
                    sku=item.sku,
                    station_id=job.station_id,
                    payload={"rerouted_from": rerouted_from},
                )
                co = self.twin.oms.orders.get(coid)
                if co is not None and co.status not in ("FULFILLED", "COMPLETED", "CANCELLED"):
                    co.packing_station = job.station_id
                    with self._lock:
                        still_queued = any(e["coid"] == coid for e in self._dispatch_queue)
                    all_dispatched = all(it.task_id for it in co.items)
                    if not still_queued and all_dispatched:
                        self.dependencies.register(f"pack:{coid}", [it.task_id for it in co.items if it.task_id])
                        if self.dependencies.is_ready(f"pack:{coid}"):
                            self.twin.oms.transition_order(
                                coid, "PACKING", now, f"queued at {job.station_id}"
                            )
                            self.events.emit(
                                "PackingStarted",
                                timestamp=now,
                                event_id=f"{coid}:pack_start",
                                order_id=coid,
                                station_id=job.station_id,
                            )

            elif task.state in (OrderState.FAILED, OrderState.REJECTED) and tid not in self._task_failed:
                self._task_failed.add(tid)
                self.reservations.release_order(coid, timestamp=now, reason=f"task {task.state.value}")
                co = self.twin.oms.orders.get(coid)
                if co is not None and co.status not in ("CANCELLED", "FULFILLED", "COMPLETED"):
                    co.failure_reason = task.rejection_detail or task.rejection_reason or task.state.value
                    self.twin.oms.transition_order(coid, "FAILED", now, co.failure_reason)
                self.events.emit(
                    "OrderFailed",
                    timestamp=now,
                    event_id=f"{coid}:fail:{tid}",
                    order_id=coid,
                    task_id=tid,
                    payload={"reason": task.rejection_reason or task.state.value},
                )

            elif task.state is OrderState.PENDING and task.request.robot_id:
                try_reassign_pending_task(self, task, coid, now)

        handle_packing_completions(self, self.packing.step(dt, now), now)
        self.events.retry_failed()

    def zone_occupancy(self) -> list[dict[str, Any]]:
        return compute_zone_occupancy(self)

    def batch_plan(self) -> dict[str, Any]:
        with self._lock:
            queued = list(self._dispatch_queue)
        if queued:
            reqs = [
                PickRequest(
                    customer_order_id=e["coid"],
                    sku=e["item"].sku,
                    quantity=e["item"].quantity,
                    pickup_node=e["item"].pickup_node,
                    dropoff_node=e["item"].dropoff_node,
                    priority=e["priority"],
                    unit_weight_kg=self.twin.inventory.items[e["item"].sku].unit_weight_kg
                    if e["item"].sku in self.twin.inventory.items
                    else 1.0,
                )
                for e in queued
            ]
            return plan_pick_batches(self.twin.facility, reqs)
        pending = [o for o in self.twin.service.coordinator.orders if o.state is OrderState.PENDING]
        return build_batch_report(self.twin.facility, self.twin.inventory, pending)

    def slotting_report(self) -> dict[str, Any]:
        extra: Counter[str] = Counter()
        for co in self.twin.oms.orders.values():
            for it in co.items:
                extra[it.sku] += it.quantity
        return optimize_slotting(self.twin.facility, self.twin.inventory, extra_demand=dict(extra))

    def metrics(self) -> dict[str, Any]:
        return compute_fulfillment_metrics(self)

    def orchestrator_snapshot(self) -> dict[str, Any]:
        return self.orchestrator.snapshot(self.twin.now())

    def manages_task(self, task_id: str) -> bool:
        with self._lock:
            return task_id in self._task_to_order

    def managed_order_ids(self) -> set[str]:
        with self._lock:
            return {coid for coid, _ in self._task_to_order.values()} | {e["coid"] for e in self._dispatch_queue}

    def reset(self) -> None:
        with self._lock:
            self.reservations.reset()
            self.events.reset()
            self.packing.reset()
            self.dependencies.reset()
            self._task_to_order.clear()
            self._dispatch_queue.clear()
            self._dispatch_seq = 0
            self._order_created_events.clear()
            self._task_pick_started.clear()
            self._task_pick_done.clear()
            self._task_delivered.clear()
            self._task_failed.clear()
            self._reassignment_count = 0
            self._pick_durations.clear()
            self._task_pick_start_t.clear()
            self._task_reassigned_at.clear()
            self._last_task_robot.clear()
            self._last_consistency_ok = True
