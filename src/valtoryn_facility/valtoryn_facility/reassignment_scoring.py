"""Configurable weighted replacement-robot selection for task reassignment.

Evaluates distance (travel duration to pickup), availability/lifecycle state,
battery headroom, current workload, capability compatibility (default-deny),
and task priority. Robots with insufficient battery, incompatible/unverified
capabilities, or unavailable states are strictly excluded.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Iterable

from .dispatch import (
    DEFAULT_MIN_BATTERY,
    NO_ROUTE,
    ROBOT_LOW_BATTERY,
    ROBOT_MISSING_CAPABILITY,
    ROBOT_OFFLINE,
    ROBOT_PAUSED,
    ROBOT_UNAVAILABLE,
    ROBOT_UNVERIFIED_CAPABILITY,
    OrderRequest,
    RobotState,
)
from .facility_model import FacilityMap, Route
from .robot_lifecycle import RobotLifecycleState


def _check_weight(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"weight {name!r} must be a finite number >= 0")
    number = float(value)
    if not math.isfinite(number) or number < 0.0:
        raise ValueError(f"weight {name!r} must be a finite number >= 0, got {value!r}")
    return number


@dataclass(frozen=True)
class ReassignmentWeights:
    """Configurable weights for replacement-robot scoring (lower cost wins).

    All weights must be finite and non-negative. High-priority tasks amplify
    distance responsiveness and penalize degraded/low-battery candidates more
    strongly so urgent work finishes quickly and reliably.
    """

    distance: float = 0.35
    battery: float = 0.25
    workload: float = 0.20
    availability: float = 0.10
    priority: float = 0.10
    distance_scale_s: float = 30.0
    workload_scale: float = 4.0

    def __post_init__(self) -> None:
        _check_weight(self.distance, "distance")
        _check_weight(self.battery, "battery")
        _check_weight(self.workload, "workload")
        _check_weight(self.availability, "availability")
        _check_weight(self.priority, "priority")
        if not math.isfinite(self.distance_scale_s) or self.distance_scale_s <= 0.0:
            raise ValueError("distance_scale_s must be finite and > 0")
        if not math.isfinite(self.workload_scale) or self.workload_scale <= 0.0:
            raise ValueError("workload_scale must be finite and > 0")

    def to_dict(self) -> dict[str, float]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, float] | None) -> ReassignmentWeights:
        if not data:
            return cls()
        return cls(
            distance=float(data.get("distance", 0.35)),
            battery=float(data.get("battery", 0.25)),
            workload=float(data.get("workload", 0.20)),
            availability=float(data.get("availability", 0.10)),
            priority=float(data.get("priority", 0.10)),
            distance_scale_s=float(data.get("distance_scale_s", 30.0)),
            workload_scale=float(data.get("workload_scale", 4.0)),
        )


@dataclass(frozen=True)
class CandidateScore:
    """Scored eligible replacement robot with a conflict-free route."""

    robot_id: str
    score: float
    route_to_pickup: Route
    route_to_dropoff: Route
    eta_to_pickup_s: float
    total_duration_s: float
    total_distance_m: float
    battery: float
    workload: int
    lifecycle_state: str
    priority: int

    @property
    def node_ids(self) -> tuple[str, ...]:
        return self.route_to_pickup.node_ids + self.route_to_dropoff.node_ids[1:]

    @property
    def edge_ids(self) -> tuple[str, ...]:
        return self.route_to_pickup.edge_ids + self.route_to_dropoff.edge_ids

    def to_dict(self) -> dict[str, object]:
        return {
            "robot_id": self.robot_id,
            "score": round(self.score, 4),
            "eta_to_pickup_s": round(self.eta_to_pickup_s, 3),
            "total_duration_s": round(self.total_duration_s, 3),
            "total_distance_m": round(self.total_distance_m, 3),
            "battery": round(self.battery, 4),
            "workload": self.workload,
            "lifecycle_state": self.lifecycle_state,
            "priority": self.priority,
        }


@dataclass(frozen=True)
class CandidateSelectionResult:
    """Outcome of evaluating all fleet robots for a task reassignment."""

    candidates: tuple[CandidateScore, ...]
    exclusions: dict[str, str]
    path_temporarily_blocked: bool = False

    @property
    def best(self) -> CandidateScore | None:
        return self.candidates[0] if self.candidates else None


def rank_replacement_candidates(
    order: OrderRequest,
    robots: dict[str, RobotState],
    facility: FacilityMap,
    *,
    weights: ReassignmentWeights | None = None,
    min_battery: float = DEFAULT_MIN_BATTERY,
    battery_range_m: float = 0.0,
    exclude_robot_ids: Iterable[str] = (),
    lifecycle_states: dict[str, RobotLifecycleState] | None = None,
    offline: Iterable[str] = (),
    paused: Iterable[str] = (),
    unavailable: Iterable[str] = (),
    workload_by_robot: dict[str, int] | None = None,
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
    occupied_nodes: dict[str, str] | None = None,
    allow_degraded: bool = False,
    health_penalties: dict[str, float] | None = None,
) -> CandidateSelectionResult:
    """Score and rank eligible replacement robots for ``order``.

    Default-deny semantics match :func:`valtoryn_facility.dispatch.select_robot`:
    an order with no declared ``required_capabilities`` yields zero candidates.
    """
    if not order.required_capabilities:
        return CandidateSelectionResult((), {"*": "UNDECLARED_TASK_REQUIREMENTS"})
    if order.pickup_node not in facility.nodes or order.dropoff_node not in facility.nodes:
        return CandidateSelectionResult((), {"*": "INVALID_ORDER"})

    cfg = weights or ReassignmentWeights()
    excluded = set(exclude_robot_ids)
    offline_set = set(offline)
    paused_set = set(paused)
    unavail_set = set(unavailable)
    states = lifecycle_states or {}
    workloads = workload_by_robot or {}
    base_blocked_nodes = set(blocked_nodes)
    base_blocked_edges = set(blocked_edges)
    path_temp_blocked = False
    exclusions: dict[str, str] = {}
    ranked: list[CandidateScore] = []

    # High-priority tasks scale distance and battery sensitivity gently upward.
    prio_factor = 1.0 + max(0, min(10, int(order.priority))) * 0.10 * cfg.priority
    prio_discount = max(0, min(10, int(order.priority))) * 0.02 * cfg.priority

    for robot_id in sorted(robots):
        if robot_id in excluded:
            exclusions[robot_id] = "EXCLUDED_PREVIOUS_OWNER"
            continue
        robot = robots[robot_id]
        # 1. Capability gate (intrinsic; checked before transient state).
        cap_error: str | None = None
        for name in order.required_capabilities:
            cap = robot.capabilities.get(name)
            if cap is None:
                cap_error = f"{ROBOT_MISSING_CAPABILITY}:{name}"
                break
            if order.require_verified and not cap.verified:
                cap_error = f"{ROBOT_UNVERIFIED_CAPABILITY}:{name}"
                break
        if cap_error is not None:
            exclusions[robot_id] = cap_error
            continue

        # 2. Availability and lifecycle gates.
        state = states.get(robot_id, RobotLifecycleState.AVAILABLE)
        if state in (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.RECOVERING):
            exclusions[robot_id] = state.value
            continue
        if state is RobotLifecycleState.DEGRADED and not allow_degraded:
            exclusions[robot_id] = RobotLifecycleState.DEGRADED.value
            continue
        if robot_id in offline_set:
            exclusions[robot_id] = ROBOT_OFFLINE
            continue
        if robot_id in paused_set:
            exclusions[robot_id] = ROBOT_PAUSED
            continue
        if robot_id in unavail_set or not robot.available:
            exclusions[robot_id] = ROBOT_UNAVAILABLE
            continue

        # 3. Minimum battery gate.
        if robot.battery < min_battery:
            exclusions[robot_id] = f"{ROBOT_LOW_BATTERY}:{robot.battery:.2f}"
            continue

        # 4. Graph position and conflict-free path check.
        if robot.at_node not in facility.nodes:
            exclusions[robot_id] = f"{NO_ROUTE}:unknown_node"
            continue

        r_blocked_nodes = set(base_blocked_nodes)
        if occupied_nodes:
            r_blocked_nodes.update(
                nid for nid, occ_rid in occupied_nodes.items() if occ_rid != robot_id
            )
        leg1 = facility.shortest_path(
            robot.at_node,
            order.pickup_node,
            blocked_nodes=r_blocked_nodes,
            blocked_edges=base_blocked_edges,
        )
        if leg1 is None:
            if facility.shortest_path(robot.at_node, order.pickup_node) is not None:
                path_temp_blocked = True
                exclusions[robot_id] = f"{NO_ROUTE}:path_temporarily_blocked"
            else:
                exclusions[robot_id] = f"{NO_ROUTE}:pickup_unreachable"
            continue
        leg2 = facility.shortest_path(
            order.pickup_node,
            order.dropoff_node,
            blocked_nodes=r_blocked_nodes,
            blocked_edges=base_blocked_edges,
        )
        if leg2 is None:
            if facility.shortest_path(order.pickup_node, order.dropoff_node) is not None:
                path_temp_blocked = True
                exclusions[robot_id] = f"{NO_ROUTE}:path_temporarily_blocked"
            else:
                exclusions[robot_id] = f"{NO_ROUTE}:dropoff_unreachable"
            continue

        total_dist = leg1.length + leg2.length
        # Verify battery can also cover the route distance when range is modelled.
        if battery_range_m > 0.0:
            required_soc = max(min_battery, total_dist / battery_range_m)
            if robot.battery < required_soc:
                exclusions[robot_id] = (
                    f"{ROBOT_LOW_BATTERY}:range({robot.battery:.2f}<{required_soc:.2f})"
                )
                continue

        # 5. Weighted scoring (lower total cost = better candidate).
        dist_cost = min(4.0, leg1.duration / cfg.distance_scale_s) * prio_factor
        batt_headroom = max(
            0.0,
            min(1.0, (robot.battery - min_battery) / max(0.1, 1.0 - min_battery)),
        )
        batt_cost = (1.0 - batt_headroom) * prio_factor
        workload = max(0, int(workloads.get(robot_id, 0)))
        load_cost = min(4.0, workload / cfg.workload_scale)
        avail_cost = 0.0
        if state is RobotLifecycleState.DEGRADED:
            avail_cost = 1.0 * prio_factor
        elif workload > 0:
            avail_cost = 0.25

        health_cost = 0.0 if not health_penalties else max(0.0, float(health_penalties.get(robot_id, 0.0)))
        score = (
            cfg.distance * dist_cost
            + cfg.battery * batt_cost
            + cfg.workload * load_cost
            + cfg.availability * avail_cost
            + health_cost
            - prio_discount
        )
        ranked.append(
            CandidateScore(
                robot_id=robot_id,
                score=score,
                route_to_pickup=leg1,
                route_to_dropoff=leg2,
                eta_to_pickup_s=leg1.duration,
                total_duration_s=leg1.duration + leg2.duration,
                total_distance_m=total_dist,
                battery=robot.battery,
                workload=workload,
                lifecycle_state=state.value,
                priority=int(order.priority),
            )
        )

    ranked.sort(key=lambda c: (c.score, c.eta_to_pickup_s, -c.battery, c.robot_id))
    return CandidateSelectionResult(
        candidates=tuple(ranked),
        exclusions=exclusions,
        path_temporarily_blocked=path_temp_blocked,
    )
