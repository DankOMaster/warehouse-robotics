#!/usr/bin/env python3
"""Multi-robot picking optimization: batching, scoring, route order, dependencies.

Deterministic algorithmic heuristics (not ML-trained):
  - Multi-factor robot assignment scorer (distance, workload, battery, priority)
  - Duplicate-free multi-order pick batching by shared pickup node / capacity
  - Nearest-neighbor + 2-opt pick-location route sequencing
  - Task dependency graph ensuring packing waits on all upstream picks
  - Dynamic task reassignment selector for unavailable or timed-out robots
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

from .dispatch import RobotState
from .facility_model import FacilityMap
from .inventory import InventoryManager


@dataclass(frozen=True)
class PickRequest:
    """One SKU pick obligation linked to a customer order."""

    customer_order_id: str
    sku: str
    quantity: int
    pickup_node: str
    dropoff_node: str
    priority: int
    unit_weight_kg: float = 1.0


@dataclass(frozen=True)
class PickBatch:
    """Grouped pick requests sharing a pickup node within robot capacity."""

    batch_id: str
    pickup_node: str
    dropoff_nodes: tuple[str, ...]
    order_ids: tuple[str, ...]
    skus: tuple[str, ...]
    total_units: int
    total_weight_kg: float
    priority: int
    estimated_saving_m: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _graph_distance(facility: FacilityMap, a: str, b: str) -> float:
    if a == b:
        return 0.0
    if a not in facility.nodes or b not in facility.nodes:
        return float("inf")
    route = facility.shortest_path(a, b)
    return route.length if route is not None else float("inf")


def _graph_duration(
    facility: FacilityMap,
    a: str,
    b: str,
    *,
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
) -> float:
    if a == b:
        return 0.0
    if a not in facility.nodes or b not in facility.nodes:
        return float("inf")
    route = facility.shortest_path(
        a, b, blocked_nodes=set(blocked_nodes), blocked_edges=set(blocked_edges)
    )
    return route.duration if route is not None else float("inf")


def score_robot_candidates(
    facility: FacilityMap,
    robots: dict[str, RobotState],
    *,
    pickup_node: str,
    dropoff_node: str,
    priority: int = 1,
    workload_by_robot: dict[str, int] | None = None,
    min_battery: float = 0.25,
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
    unavailable_robots: Iterable[str] = (),
    required_capabilities: tuple[str, ...] = ("navigation.autonomous", "traffic.route_following"),
    node_congestion: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Score eligible robots (lower cost = better). Returns sorted candidate list."""
    workloads = workload_by_robot or {}
    unavail = set(unavailable_robots)
    cong = node_congestion or {}
    prio_bonus = max(0.0, min(3, int(priority))) * 0.08
    pickup_cong = min(20.0, float(cong.get(pickup_node, 0.0)))

    candidates: list[dict[str, Any]] = []
    for rid in sorted(robots):
        robot = robots[rid]
        if rid in unavail or not robot.available or robot.battery < min_battery:
            continue
        if any(
            (cap := robot.capabilities.get(name)) is None or not cap.verified
            for name in required_capabilities
        ):
            continue
        dur_to_pick = _graph_duration(
            facility,
            robot.at_node,
            pickup_node,
            blocked_nodes=blocked_nodes,
            blocked_edges=blocked_edges,
        )
        dur_to_drop = _graph_duration(
            facility,
            pickup_node,
            dropoff_node,
            blocked_nodes=blocked_nodes,
            blocked_edges=blocked_edges,
        )
        if dur_to_pick == float("inf") or dur_to_drop == float("inf"):
            continue
        # Normalized cost components in ~[0, 1+].
        dist_cost = min(2.0, dur_to_pick / 30.0)
        load_cost = min(2.0, workloads.get(rid, 0) / 4.0)
        batt_headroom = max(0.0, min(1.0, (robot.battery - min_battery) / max(0.1, 1.0 - min_battery)))
        batt_cost = 1.0 - batt_headroom
        cong_cost = pickup_cong / 20.0

        total_cost = (
            0.40 * dist_cost
            + 0.20 * load_cost
            + 0.25 * batt_cost
            + 0.15 * cong_cost
            - prio_bonus
        )
        candidates.append(
            {
                "robot_id": rid,
                "score": round(total_cost, 4),
                "eta_to_pickup_s": round(dur_to_pick, 2),
                "trip_duration_s": round(dur_to_pick + dur_to_drop, 2),
                "battery_pct": round(robot.battery * 100.0, 1),
                "workload": workloads.get(rid, 0),
                "priority_bonus": round(prio_bonus, 3),
            }
        )
    candidates.sort(key=lambda c: (c["score"], c["eta_to_pickup_s"], c["robot_id"]))
    return candidates


def select_reassignment_target(
    facility: FacilityMap,
    robots: dict[str, RobotState],
    *,
    pickup_node: str,
    dropoff_node: str,
    priority: int,
    exclude_robot_id: str,
    workload_by_robot: dict[str, int] | None = None,
    min_battery: float = 0.25,
    unavailable_robots: Iterable[str] = (),
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
) -> str | None:
    """Pick the best replacement robot excluding ``exclude_robot_id``."""
    excluded = set(unavailable_robots) | {exclude_robot_id}
    ranked = score_robot_candidates(
        facility,
        robots,
        pickup_node=pickup_node,
        dropoff_node=dropoff_node,
        priority=priority,
        workload_by_robot=workload_by_robot,
        min_battery=min_battery,
        unavailable_robots=excluded,
        blocked_nodes=blocked_nodes,
        blocked_edges=blocked_edges,
    )
    return ranked[0]["robot_id"] if ranked else None


def plan_pick_batches(
    facility: FacilityMap,
    requests: list[PickRequest],
    *,
    max_batch_size: int = 4,
    max_weight_kg: float = 100.0,
) -> dict[str, Any]:
    """Group pick requests sharing a pickup node while eliminating duplicates.

    Identical ``(customer_order_id, sku, pickup_node, dropoff_node)`` entries are
    deduplicated so duplicate tasks are never generated.
    """
    deduped: list[PickRequest] = []
    seen_keys: set[tuple[str, str, str, str]] = set()
    duplicates_removed = 0
    for req in requests:
        key = (req.customer_order_id, req.sku.upper(), req.pickup_node, req.dropoff_node)
        if key in seen_keys:
            duplicates_removed += 1
            continue
        seen_keys.add(key)
        deduped.append(req)

    by_pickup: dict[str, list[PickRequest]] = {}
    for req in deduped:
        by_pickup.setdefault(req.pickup_node, []).append(req)

    batches: list[PickBatch] = []
    total_saving = 0.0
    batch_seq = 0
    for pnode in sorted(by_pickup):
        group = sorted(by_pickup[pnode], key=lambda r: (-r.priority, r.customer_order_id, r.sku))
        current: list[PickRequest] = []
        cur_weight = 0.0

        def _flush(items: list[PickRequest], pickup: str = pnode) -> None:
            nonlocal batch_seq, total_saving
            if not items:
                return
            batch_seq += 1
            drops = tuple(dict.fromkeys(r.dropoff_node for r in items))
            # Exact travel saving estimate vs independent round-trips from dropoff back to pickup.
            solo_dist = sum(
                _graph_distance(facility, r.pickup_node, r.dropoff_node)
                for r in items
            )
            if len(items) > 1 and solo_dist != float("inf"):
                opt = optimize_pick_sequence(facility, pickup, list(drops))
                batched_dist = opt["optimized_distance_m"]
                saving = max(0.0, solo_dist - batched_dist)
            else:
                saving = 0.0
            total_saving += saving
            batches.append(
                PickBatch(
                    batch_id=f"PB-{batch_seq:04d}",
                    pickup_node=pickup,
                    dropoff_nodes=drops,
                    order_ids=tuple(dict.fromkeys(r.customer_order_id for r in items)),
                    skus=tuple(r.sku.upper() for r in items),
                    total_units=sum(r.quantity for r in items),
                    total_weight_kg=round(sum(r.unit_weight_kg * r.quantity for r in items), 2),
                    priority=max(r.priority for r in items),
                    estimated_saving_m=round(saving, 2),
                )
            )

        for req in group:
            req_w = req.unit_weight_kg * req.quantity
            if current and (len(current) >= max_batch_size or cur_weight + req_w > max_weight_kg):
                _flush(current)
                current = []
                cur_weight = 0.0
            current.append(req)
            cur_weight += req_w
        _flush(current)

    return {
        "batch_count": len(batches),
        "request_count": len(deduped),
        "duplicates_removed": duplicates_removed,
        "estimated_distance_saving_m": round(total_saving, 2),
        "batches": [b.to_dict() for b in batches],
    }


def optimize_pick_sequence(
    facility: FacilityMap,
    start_node: str,
    stops: list[str],
) -> dict[str, Any]:
    """Order multi-stop pick/drop locations using nearest-neighbor + 2-opt refinement."""
    unique_stops = list(dict.fromkeys(s for s in stops if s != start_node))
    if len(unique_stops) <= 1:
        seq = [start_node] + unique_stops
        dist = _graph_distance(facility, start_node, unique_stops[0]) if unique_stops else 0.0
        dist_clean = 0.0 if dist == float("inf") else round(dist, 2)
        return {
            "baseline_order": seq,
            "optimized_order": seq,
            "baseline_distance_m": dist_clean,
            "optimized_distance_m": dist_clean,
            "saving_m": 0.0,
        }

    def _tour_len(order: list[str]) -> float:
        total = 0.0
        prev = start_node
        for s in order:
            d = _graph_distance(facility, prev, s)
            if d == float("inf"):
                return float("inf")
            total += d
            prev = s
        return total

    baseline_dist = _tour_len(unique_stops)

    # Nearest neighbor construction
    remaining = set(unique_stops)
    route: list[str] = []
    cur = start_node
    while remaining:
        nxt = min(remaining, key=lambda s: (_graph_distance(facility, cur, s), s))
        route.append(nxt)
        remaining.remove(nxt)
        cur = nxt

    # Bounded deterministic 2-opt refinement
    best_dist = _tour_len(route)
    improved = True
    iters = 0
    while improved and iters < 20:
        improved = False
        iters += 1
        for i in range(len(route) - 1):
            for j in range(i + 1, len(route)):
                cand = route[:i] + list(reversed(route[i : j + 1])) + route[j + 1 :]
                cand_dist = _tour_len(cand)
                if cand_dist + 1e-6 < best_dist:
                    route = cand
                    best_dist = cand_dist
                    improved = True

    base_out = 0.0 if baseline_dist == float("inf") else round(baseline_dist, 2)
    opt_out = 0.0 if best_dist == float("inf") else round(best_dist, 2)
    return {
        "baseline_order": [start_node] + unique_stops,
        "optimized_order": [start_node] + route,
        "baseline_distance_m": base_out,
        "optimized_distance_m": opt_out,
        "saving_m": round(max(0.0, base_out - opt_out), 2),
    }


@dataclass
class TaskDependencyTracker:
    """Tracks prerequisite pick tasks before downstream packing/order closure."""

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _deps: dict[str, set[str]] = field(default_factory=dict)
    _done: set[str] = field(default_factory=set)

    def register(self, target_id: str, prerequisites: Iterable[str]) -> None:
        with self._lock:
            self._deps[target_id] = set(prerequisites)

    def mark_done(self, task_id: str) -> None:
        with self._lock:
            self._done.add(task_id)

    def is_ready(self, target_id: str) -> bool:
        with self._lock:
            return self._deps.get(target_id, set()).issubset(self._done)

    def pending_for(self, target_id: str) -> list[str]:
        with self._lock:
            return sorted(self._deps.get(target_id, set()) - self._done)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "tracked_targets": len(self._deps),
                "completed_tasks": len(self._done),
                "ready_targets": sum(1 for k, v in self._deps.items() if v.issubset(self._done)),
            }

    def reset(self) -> None:
        with self._lock:
            self._deps.clear()
            self._done.clear()


def build_batch_report(
    facility: FacilityMap,
    inventory: InventoryManager,
    pending_orders: list[Any],
) -> dict[str, Any]:
    """Compute a live batching plan from currently queued order/task entries."""
    reqs: list[PickRequest] = []
    for o in pending_orders:
        item = inventory.find_by_node(o.request.pickup_node)
        reqs.append(
            PickRequest(
                customer_order_id=o.order_id,
                sku=item.sku if item else o.request.pickup_node,
                quantity=1,
                pickup_node=o.request.pickup_node,
                dropoff_node=o.request.dropoff_node,
                priority=o.request.priority,
                unit_weight_kg=item.unit_weight_kg if item else 1.0,
            )
        )
    return plan_pick_batches(facility, reqs)
