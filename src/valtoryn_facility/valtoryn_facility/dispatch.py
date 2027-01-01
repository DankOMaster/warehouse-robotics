#!/usr/bin/env python3
"""Capability-matching task dispatch with default-deny semantics (FR-F5).

A task is only assignable to a robot that *declares* every capability the task
requires, and — when ``require_verified`` is set — whose capability was
confirmed by a recorded verification method. A task that declares no
requirements is denied rather than treated as "anything can do it".

Verification here means a recorded verification reference exists in the
capability profile. It is not a physical-safety claim; the reference strings
this project can honestly produce today point at simulation evidence.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .facility_model import FacilityMap, Route

# Rejection reasons (stable strings; reported in order records and the CLI).
DENY_UNDECLARED_TASK = "UNDECLARED_TASK_REQUIREMENTS"
INVALID_ORDER = "INVALID_ORDER"
NO_ELIGIBLE_ROBOT = "NO_ELIGIBLE_ROBOT"
NO_ROUTE = "NO_ROUTE"

ROBOT_LOW_BATTERY = "LOW_BATTERY"
ROBOT_UNAVAILABLE = "UNAVAILABLE"
ROBOT_OFFLINE = "OFFLINE"
ROBOT_PAUSED = "PAUSED"
ROBOT_HEALTH_RESTRICTED = "HEALTH_RESTRICTED"
ROBOT_INSUFFICIENT_ENERGY = "INSUFFICIENT_ENERGY"
ROBOT_OVERWEIGHT = "EXCEEDS_PAYLOAD_CAPACITY"
ROBOT_MISSING_CAPABILITY = "MISSING_CAPABILITY"
ROBOT_UNVERIFIED_CAPABILITY = "UNVERIFIED_CAPABILITY"

DEFAULT_MIN_BATTERY = 0.25


@dataclass(frozen=True)
class Capability:
    """A capability declaration (mirrors valtoryn_interfaces/msg/Capability.msg)."""

    name: str
    kind: str
    verified: bool = False
    verification_ref: str = ""


@dataclass
class RobotState:
    robot_id: str
    capabilities: dict[str, Capability] = field(default_factory=dict)
    at_node: str = ""
    available: bool = True
    battery: float = 1.0
    payload_capacity_kg: float = 50.0


@dataclass(frozen=True)
class OrderRequest:
    order_id: str
    idempotency_key: str
    task_type: str
    required_capabilities: tuple[str, ...]
    pickup_node: str
    dropoff_node: str
    require_verified: bool = True
    priority: int = 0
    # When set, only this robot may take the order (e.g. a VDA 5050 order
    # addressed to one vehicle). Empty means any eligible robot.
    robot_id: str = ""
    payload_kg: float = 0.0
    deadline_s: float | None = None


@dataclass(frozen=True)
class Assignment:
    order_id: str
    robot_id: str
    route_to_pickup: Route
    route_to_dropoff: Route

    @property
    def node_ids(self) -> tuple[str, ...]:
        pickup = self.route_to_pickup.node_ids
        return pickup + self.route_to_dropoff.node_ids[1:]

    @property
    def edge_ids(self) -> tuple[str, ...]:
        # One entry per node-to-node transition, so a route that retraces a
        # lane keeps the same length as its node list minus one. Deduplicating
        # here would break the index alignment the coordinator and simulator
        # rely on when they release lanes as the robot advances.
        return self.route_to_pickup.edge_ids + self.route_to_dropoff.edge_ids

    @property
    def duration(self) -> float:
        return self.route_to_pickup.duration + self.route_to_dropoff.duration


@dataclass(frozen=True)
class Rejection:
    order_id: str
    reason: str
    detail: str
    retryable: bool = False
    """True when the denial is transient (e.g. the only routes are reserved by
    another robot) and the order should stay queued rather than be rejected."""


def select_robot(
    order: OrderRequest,
    robots: dict[str, RobotState],
    facility: FacilityMap,
    min_battery: float = DEFAULT_MIN_BATTERY,
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
    low_battery_retryable: bool = False,
    recovering: Iterable[str] = (),
    offline: Iterable[str] = (),
    occupied_nodes: dict[str, str] | None = None,
    paused: Iterable[str] = (),
    health_restricted: Iterable[str] = (),
    energy_restricted: Iterable[str] = (),
    score_penalties: dict[str, float] | None = None,
) -> Assignment | Rejection:
    """Pick the closest eligible robot, or explain why dispatch must deny.

    ``blocked_nodes``/``blocked_edges`` carry the coordinator's current lane
    reservations: routing must go around them, and a robot that is only
    unreachable *because* of reservations produces a retryable rejection so the
    order stays queued instead of being permanently denied.

    ``low_battery_retryable`` is set by the coordinator when the facility has
    charging stations: a low-battery robot can recover, so the order queues
    until it does instead of being permanently rejected.

    ``recovering`` lists robot ids that are temporarily unavailable but will
    return on their own (e.g. docked at a charger); denials caused only by
    them are retryable. A robot busy with an order is NOT recovering — order
    completion depends on external execution, so saturation stays a permanent
    rejection as documented."""
    if not order.required_capabilities:
        return Rejection(
            order.order_id,
            DENY_UNDECLARED_TASK,
            "task declares no required capabilities; dispatch defaults to deny",
        )
    if order.pickup_node not in facility.nodes:
        return Rejection(
            order.order_id, INVALID_ORDER, f"unknown pickup node {order.pickup_node!r}"
        )
    if order.dropoff_node not in facility.nodes:
        return Rejection(
            order.order_id, INVALID_ORDER, f"unknown dropoff node {order.dropoff_node!r}"
        )

    offline_robots = set(offline)
    paused_robots = set(paused)
    health_blocked = set(health_restricted)
    energy_blocked = set(energy_restricted)
    reasons: list[str] = []
    retryable = False
    best: tuple[float, str, Assignment] | None = None
    if order.robot_id and order.robot_id not in robots:
        return Rejection(
            order.order_id, INVALID_ORDER, f"unknown robot {order.robot_id!r}"
        )
    for robot_id in sorted(robots):
        if order.robot_id and robot_id != order.robot_id:
            continue  # addressed to a different vehicle
        robot = robots[robot_id]
        # The capability gate is intrinsic to the robot and is reported before
        # transient state: a task no robot could ever perform must read as a
        # capability gap, not as "everyone happens to be busy right now".
        capability_failure: str | None = None
        for name in order.required_capabilities:
            capability = robot.capabilities.get(name)
            if capability is None:
                capability_failure = (
                    f"{robot_id}: {ROBOT_MISSING_CAPABILITY} {name!r} not declared"
                )
                break
            if order.require_verified and not capability.verified:
                capability_failure = (
                    f"{robot_id}: {ROBOT_UNVERIFIED_CAPABILITY} {name!r} is declared only"
                )
                break
        if capability_failure is not None:
            reasons.append(capability_failure)
            continue
        if robot_id in offline_robots:
            # No new work for a robot the coordinator cannot reach: it could
            # not be told about the route it would hold reservations for.
            # Connectivity can return, so the denial is retryable.
            reasons.append(f"{robot_id}: {ROBOT_OFFLINE}")
            retryable = True
            continue
        if robot_id in paused_robots:
            # Paused robots hold their place and must not start new orders (#278).
            reasons.append(f"{robot_id}: {ROBOT_PAUSED}")
            retryable = True
            continue
        if robot_id in health_blocked:
            reasons.append(f"{robot_id}: {ROBOT_HEALTH_RESTRICTED}")
            retryable = True
            continue
        if robot_id in energy_blocked:
            reasons.append(f"{robot_id}: {ROBOT_INSUFFICIENT_ENERGY}")
            retryable = True
            continue
        if not robot.available:
            reasons.append(f"{robot_id}: {ROBOT_UNAVAILABLE}")
            if robot_id in recovering:
                retryable = True
            continue
        if robot.battery < min_battery:
            reasons.append(
                f"{robot_id}: {ROBOT_LOW_BATTERY} ({robot.battery:.0%} < {min_battery:.0%})"
            )
            if low_battery_retryable:
                retryable = True
            continue
        if order.payload_kg > 0.0 and robot.payload_capacity_kg < order.payload_kg:
            reasons.append(
                f"{robot_id}: {ROBOT_OVERWEIGHT} ({order.payload_kg:.1f}kg > {robot.payload_capacity_kg:.1f}kg)"
            )
            continue
        if robot.at_node not in facility.nodes:
            reasons.append(f"{robot_id}: {NO_ROUTE} (unknown position {robot.at_node!r})")
            continue

        robot_blocked_nodes = set(blocked_nodes)
        if occupied_nodes:
            robot_blocked_nodes.update(
                node_id
                for node_id, occ_rid in occupied_nodes.items()
                if occ_rid != robot_id
            )
        to_pickup = facility.shortest_path(
            robot.at_node,
            order.pickup_node,
            blocked_nodes=robot_blocked_nodes,
            blocked_edges=blocked_edges,
        )
        if to_pickup is None:
            free = facility.shortest_path(robot.at_node, order.pickup_node)
            if free is not None:
                retryable = True
                reasons.append(
                    f"{robot_id}: {NO_ROUTE} to pickup {order.pickup_node!r} "
                    "(route held by another robot)"
                )
            else:
                reasons.append(
                    f"{robot_id}: {NO_ROUTE} to pickup {order.pickup_node!r}"
                )
            continue
        to_dropoff = facility.shortest_path(
            order.pickup_node,
            order.dropoff_node,
            blocked_nodes=robot_blocked_nodes,
            blocked_edges=blocked_edges,
        )
        if to_dropoff is None:
            free = facility.shortest_path(order.pickup_node, order.dropoff_node)
            if free is not None:
                retryable = True
                reasons.append(
                    f"{robot_id}: {NO_ROUTE} from {order.pickup_node!r} to "
                    f"{order.dropoff_node!r} (route held by another robot)"
                )
            else:
                reasons.append(
                    f"{robot_id}: {NO_ROUTE} from {order.pickup_node!r} to {order.dropoff_node!r}"
                )
            continue

        assignment = Assignment(
            order_id=order.order_id,
            robot_id=robot_id,
            route_to_pickup=to_pickup,
            route_to_dropoff=to_dropoff,
        )
        penalty = 0.0 if not score_penalties else max(0.0, float(score_penalties.get(robot_id, 0.0)))
        score = to_pickup.duration + penalty
        if best is None or (score, robot_id) < (best[0], best[1]):
            best = (score, robot_id, assignment)

    if best is None:
        detail = "; ".join(reasons) if reasons else "no robots registered"
        return Rejection(
            order.order_id, NO_ELIGIBLE_ROBOT, detail, retryable=retryable
        )
    return best[2]
