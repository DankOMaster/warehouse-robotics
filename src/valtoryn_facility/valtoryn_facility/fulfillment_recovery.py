#!/usr/bin/env python3
"""Recovery, task-timeout reassignment, and metrics helpers for fulfillment."""
from __future__ import annotations

from collections import Counter
from typing import Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import OrderRequest
from .fulfillment_optimizer import select_reassignment_target
from .pathfinding import aisle_label_for_node


def try_reassign_pending_task(pipeline: Any, task: Any, coid: str, now: float) -> bool:
    """Reassign a stalled or timed-out pending task to the best available robot."""
    coord: FleetCoordinator = pipeline.twin.service.coordinator
    unavail = pipeline._unavailable_robots()
    waited = now - task.created_at
    last_re = pipeline._task_reassigned_at.get(task.order_id, -999.0)
    if not (task.request.robot_id in unavail or waited >= pipeline.task_timeout_s):
        return False
    if now - last_re < 1.0:
        return False

    workload = Counter(
        o.robot_id for o in coord.orders if o.state is OrderState.IN_PROGRESS and o.robot_id
    )
    replacement = select_reassignment_target(
        pipeline.twin.facility,
        coord.robots,
        pickup_node=task.request.pickup_node,
        dropoff_node=task.request.dropoff_node,
        priority=task.request.priority,
        exclude_robot_id=task.request.robot_id,
        workload_by_robot=dict(workload),
        min_battery=coord.min_battery,
        unavailable_robots=unavail,
        blocked_nodes=pipeline.twin.obstacles.active_blocked_nodes() | set(coord.node_owner),
        blocked_edges=pipeline.twin.obstacles.active_blocked_edges() | set(coord.edge_owner),
    )
    if not replacement:
        return False

    old_rid = task.request.robot_id
    task.request = OrderRequest(
        order_id=task.order_id,
        idempotency_key=task.idempotency_key,
        task_type=task.request.task_type,
        required_capabilities=task.request.required_capabilities,
        pickup_node=task.request.pickup_node,
        dropoff_node=task.request.dropoff_node,
        require_verified=task.request.require_verified,
        priority=task.request.priority,
        robot_id=replacement,
    )
    pipeline._reassignment_count += 1
    pipeline._task_reassigned_at[task.order_id] = now
    reason = "task timeout" if waited >= pipeline.task_timeout_s else "robot unavailable"
    pipeline.twin.coordination.record_reassignment(now, task.order_id, old_rid, replacement, reason)
    pipeline.events.emit(
        "TaskReassigned",
        timestamp=now,
        order_id=coid,
        task_id=task.order_id,
        robot_id=replacement,
        payload={"from_robot": old_rid, "to_robot": replacement, "reason": reason},
    )
    return True


def handle_packing_completions(pipeline: Any, finished_jobs: list[Any], now: float) -> None:
    """Finalize or fail parent orders based on completed packing station jobs."""
    for job in finished_jobs:
        co = pipeline.twin.oms.orders.get(job.customer_order_id)
        if co is None or co.status == "CANCELLED":
            continue
        if not job.verified_ok:
            co.failure_reason = job.failure_reason
            pipeline.twin.oms.transition_order(job.customer_order_id, "FAILED", now, job.failure_reason)
            pipeline.events.emit(
                "OrderFailed",
                timestamp=now,
                order_id=job.customer_order_id,
                task_id=job.task_id,
                station_id=job.station_id,
                payload={"reason": job.failure_reason},
            )
            continue
        all_done = all(it.status == "COMPLETED" for it in co.items)
        with pipeline._lock:
            still_queued = any(e["coid"] == job.customer_order_id for e in pipeline._dispatch_queue)
        verified_tasks = {j.task_id for j in pipeline.packing.completed_jobs if j.verified_ok}
        if not still_queued and all_done and all(it.task_id in verified_tasks for it in co.items if it.task_id):
            pipeline.twin.oms.transition_order(
                job.customer_order_id, "FULFILLED", now, f"packed & verified at {job.station_id}"
            )
            pipeline.events.emit(
                "OrderFulfilled",
                timestamp=now,
                event_id=f"{job.customer_order_id}:fulfilled",
                order_id=job.customer_order_id,
                station_id=job.station_id,
                payload={"fulfillment_time_s": co.fulfillment_time_s},
            )


def compute_zone_occupancy(pipeline: Any) -> list[dict[str, Any]]:
    """Compute live robot occupancy and utilization per warehouse zone."""
    coord: FleetCoordinator = pipeline.twin.service.coordinator
    counts: Counter[str] = Counter()
    active: Counter[str] = Counter()
    for rid, robot in coord.robots.items():
        if not robot.at_node:
            continue
        zone = aisle_label_for_node(robot.at_node)
        counts[zone] += 1
        if not robot.available or rid in coord.routes:
            active[zone] += 1
    zones = sorted({aisle_label_for_node(nid) for nid in pipeline.twin.facility.nodes})
    return [
        {
            "zone": z,
            "robots_present": counts[z],
            "robots_active": active[z],
            "utilization_pct": round((active[z] / max(1, counts[z])) * 100.0, 1) if counts[z] else 0.0,
        }
        for z in zones
    ]


def compute_fulfillment_metrics(pipeline: Any) -> dict[str, Any]:
    """Compute complete fulfillment dashboard KPIs from real simulation state."""
    now = max(1.0, pipeline.twin.now())
    oms_sum = pipeline.twin.oms.summary()
    pack_snap = pipeline.packing.snapshot(now)
    cons = pipeline.reservations.check_consistency(set(pipeline.twin.facility.nodes))
    an = pipeline.twin.v2_analytics()
    avg_pick_s = (
        round(sum(pipeline._pick_durations) / len(pipeline._pick_durations), 2)
        if pipeline._pick_durations
        else 0.0
    )
    orders_per_hour = round((oms_sum["fulfilled"] / now) * 3600.0, 1) if oms_sum["fulfilled"] else 0.0
    return {
        "sim_time": round(pipeline.twin.now(), 2),
        "total_orders": oms_sum["total"],
        "pending_orders": oms_sum["queued"],
        "orders_in_fulfillment": oms_sum["picking"] + oms_sum["packing"],
        "picking_orders": oms_sum["picking"],
        "packing_orders": oms_sum["packing"],
        "completed_orders": oms_sum["fulfilled"],
        "failed_orders": oms_sum["failed"],
        "cancelled_orders": oms_sum["cancelled"],
        "avg_fulfillment_time_s": oms_sum["avg_fulfillment_time_s"] or 0.0,
        "avg_picking_time_s": avg_pick_s,
        "picking_efficiency_pct": an["route_efficiency_pct"],
        "inventory_utilization_pct": cons["inventory_utilization_pct"],
        "inventory_accuracy_pct": cons["accuracy_pct"],
        "packing_station_utilization_pct": pack_snap["utilization_pct"],
        "orders_per_hour": orders_per_hour,
        "robot_utilization_pct": an["fleet_utilization_pct"],
        "failed_order_rate_pct": oms_sum["failed_rate_pct"],
        "task_reassignment_count": pipeline._reassignment_count,
        "active_reservations": len(pipeline.reservations.list_reservations(status="ACTIVE")),
        "queued_dispatch_items": len(pipeline._dispatch_queue),
        "consistency_ok": cons["ok"],
        "packing": pack_snap,
        "events": pipeline.events.stats(),
        "dependencies": pipeline.dependencies.snapshot(),
    }
