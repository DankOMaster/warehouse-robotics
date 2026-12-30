"""Right-of-way policies, traffic incidents, safe backtracking, and recovery advice.

Complements ``traffic_reservations``, ``traffic_deadlock``, and ``traffic_recovery``
with explicit selectable scheduling policies, safety-first tie-breaking, temporary
incident overlays, validated free-space backtracking checks, and structured
deadlock recovery recommendations.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from .traffic_deadlock import DeadlockFinding, DeadlockKind


class RightOfWayPolicy(str, Enum):
    """Selectable right-of-way policies for shared intersections and narrow aisles."""

    FCFS = "FCFS"
    TASK_PRIORITY = "TASK_PRIORITY"
    EMERGENCY_SAFETY = "EMERGENCY_SAFETY"
    DEADLINE = "DEADLINE"
    CAPABILITY = "CAPABILITY"
    AGING = "AGING"


@dataclass(frozen=True)
class RightOfWayRequest:
    """One robot's request to enter a shared resource."""

    robot_id: str
    resource_id: str
    requested_at: float
    task_priority: int = 0
    emergency_safety: bool = False
    deadline_t: float | None = None
    capability_rank: int = 0
    wait_duration_s: float = 0.0
    aging_per_s: float = 0.25


def select_right_of_way(
    requests: list[RightOfWayRequest],
    policy: RightOfWayPolicy = RightOfWayPolicy.AGING,
    *,
    starvation_threshold_s: float = 30.0,
) -> list[RightOfWayRequest]:
    """Order competing requests deterministically under ``policy``.

    Safety invariant: ``emergency_safety=True`` always wins over business priority,
    deadlines, arrival order, and aging under every policy.
    """

    def key(req: RightOfWayRequest) -> tuple[Any, ...]:
        safety_rank = 0 if req.emergency_safety else 1
        starved_rank = 0 if req.wait_duration_s >= starvation_threshold_s else 1
        if policy is RightOfWayPolicy.FCFS:
            return (safety_rank, req.requested_at, req.robot_id)
        if policy is RightOfWayPolicy.TASK_PRIORITY:
            return (safety_rank, -req.task_priority, req.requested_at, req.robot_id)
        if policy is RightOfWayPolicy.EMERGENCY_SAFETY:
            return (safety_rank, -req.task_priority, req.requested_at, req.robot_id)
        if policy is RightOfWayPolicy.DEADLINE:
            dl = float("inf") if req.deadline_t is None else float(req.deadline_t)
            return (safety_rank, dl, -req.task_priority, req.requested_at, req.robot_id)
        if policy is RightOfWayPolicy.CAPABILITY:
            return (safety_rank, -req.capability_rank, -req.task_priority, req.requested_at, req.robot_id)
        # AGING: prevents indefinite starvation of low-priority robots
        eff = float(req.task_priority) + max(0.0, req.wait_duration_s) * req.aging_per_s
        return (safety_rank, starved_rank, -eff, req.requested_at, req.robot_id)

    return sorted(requests, key=key)


@dataclass
class TrafficIncident:
    """Temporary obstacle blockage, lane closure, or congestion incident."""

    incident_id: str
    resource_id: str
    resource_kind: str  # node | edge
    severity: str  # low | medium | high | blocking
    reason: str
    reported_at: float
    expires_at: float | None = None
    active: bool = True
    cost_penalty: float = 10.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["reported_at"] = round(self.reported_at, 3)
        data["expires_at"] = None if self.expires_at is None else round(self.expires_at, 3)
        return data


class TrafficIncidentRegistry:
    """Thread-safe registry of active traffic incidents feeding congestion-aware routing."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._incidents: dict[str, TrafficIncident] = {}
        self._seq = 0

    def report(
        self,
        resource_id: str,
        *,
        resource_kind: str = "edge",
        severity: str = "blocking",
        reason: str = "temporary obstacle",
        now: float = 0.0,
        expires_at: float | None = None,
        cost_penalty: float = 10.0,
    ) -> TrafficIncident:
        with self._lock:
            self._seq += 1
            inc = TrafficIncident(
                incident_id=f"inc-{self._seq:04d}",
                resource_id=resource_id,
                resource_kind=resource_kind,
                severity=severity,
                reason=reason,
                reported_at=float(now),
                expires_at=None if expires_at is None else float(expires_at),
                active=True,
                cost_penalty=max(0.0, float(cost_penalty)),
            )
            self._incidents[inc.incident_id] = inc
            return inc

    def resolve(self, incident_id: str) -> TrafficIncident | None:
        with self._lock:
            inc = self._incidents.get(incident_id)
            if inc is not None:
                inc.active = False
            return inc

    def active_incidents(self, now: float | None = None) -> list[TrafficIncident]:
        with self._lock:
            items: list[TrafficIncident] = []
            for inc in self._incidents.values():
                if not inc.active:
                    continue
                if now is not None and inc.expires_at is not None and now >= inc.expires_at:
                    inc.active = False
                    continue
                items.append(inc)
            return items

    def blocked_resources(self, now: float | None = None) -> tuple[set[str], set[str]]:
        nodes: set[str] = set()
        edges: set[str] = set()
        for inc in self.active_incidents(now):
            if inc.severity == "blocking":
                if inc.resource_kind == "node":
                    nodes.add(inc.resource_id)
                else:
                    edges.add(inc.resource_id)
        return nodes, edges

    def congestion_penalties(self, now: float | None = None) -> tuple[dict[str, float], dict[str, float]]:
        node_penalties: dict[str, float] = {}
        edge_penalties: dict[str, float] = {}
        for inc in self.active_incidents(now):
            target = node_penalties if inc.resource_kind == "node" else edge_penalties
            target[inc.resource_id] = target.get(inc.resource_id, 0.0) + inc.cost_penalty
        return edge_penalties, node_penalties

    def snapshot(self, now: float | None = None) -> dict[str, Any]:
        active = self.active_incidents(now)
        return {
            "active_count": len(active),
            "active": [i.to_dict() for i in active],
            "total_recorded": len(self._incidents),
        }


def validate_safe_backtrack(
    coord: Any,
    robot_id: str,
    target_node: str,
) -> tuple[bool, str]:
    """Validate that backtracking ``robot_id`` to ``target_node`` uses free, safe space.

    Never blindly reverses a robot: checks that the robot exists, is not in a
    hold/unavailable state, ``target_node`` is adjacent in the facility graph,
    and neither another robot nor an active reservation occupies it.
    """
    robot = coord.robots.get(robot_id)
    if robot is None:
        return False, f"unknown robot {robot_id!r}"
    if robot_id in coord.holds or robot_id in coord.offline:
        return False, f"robot {robot_id!r} is held or offline; backtracking refused"
    cur = robot.at_node
    if cur not in coord.facility.nodes or target_node not in coord.facility.nodes:
        return False, "invalid current or target node"
    if target_node == cur:
        return False, "target node equals current node"
    # Verify direct adjacency in the facility graph.
    adjacent = any(
        (e.start_node == cur and e.end_node == target_node)
        or (e.bidirectional and e.end_node == cur and e.start_node == target_node)
        for e in coord.facility.edges.values()
    )
    if not adjacent:
        return False, f"{target_node!r} is not directly adjacent to {cur!r}"
    owner = coord.node_owner.get(target_node)
    if owner is not None and owner != robot_id:
        return False, f"{target_node!r} is reserved by {owner!r}"
    for other_id, other_robot in coord.robots.items():
        if other_id != robot_id and other_robot.at_node == target_node:
            return False, f"{target_node!r} is physically occupied by {other_id!r}"
    return True, "safe_free_space"


def recommend_deadlock_recovery(finding: DeadlockFinding, coord: Any) -> dict[str, Any]:
    """Generate a deterministic, actionable recovery recommendation for ``finding``."""
    involved = list(finding.robots)
    if not involved:
        return {"action": "OPERATOR_INTERVENTION", "reason": "no robots identified"}
    movable = [
        rid
        for rid in involved
        if rid in coord.robots
        and rid not in coord.holds
        and rid not in coord.offline
        and rid not in coord.paused
    ]
    if not movable:
        return {
            "action": "OPERATOR_INTERVENTION",
            "reason": "all involved robots are held, offline, or paused",
            "robots": involved,
        }
    victim = movable[0]
    if finding.kind is DeadlockKind.NARROW_AISLE_DEADLOCK:
        return {
            "action": "YIELD_TO_SIDING",
            "victim_robot": victim,
            "reason": "opposing robots in narrow aisle; yield lower-priority robot to siding",
        }
    if finding.kind is DeadlockKind.INTERSECTION_BLOCKING:
        return {
            "action": "REROUTE",
            "victim_robot": victim,
            "reason": "intersection blocked; attempt congestion-aware bypass reroute",
        }
    if finding.kind in (DeadlockKind.TWO_ROBOT_DEADLOCK, DeadlockKind.MULTI_ROBOT_CYCLE):
        return {
            "action": "RELEASE_AND_REACQUIRE",
            "victim_robot": victim,
            "reason": "circular wait-for cycle detected; reroute or yield one robot to break cycle",
        }
    return {
        "action": "WAIT_AND_RETRY",
        "victim_robot": victim,
        "reason": "shared resource contention; apply bounded adaptive wait-and-retry",
    }
