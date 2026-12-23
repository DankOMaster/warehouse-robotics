"""Order, hold and progress records of the fleet coordinator.

Split out of ``coordinator.py`` (roadmap step 4.2); the code is unchanged.
"""
from __future__ import annotations


import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .dispatch import (
    OrderRequest,
)


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different request."""

class OrderState(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    NEEDS_VERIFICATION = "NEEDS_VERIFICATION"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"

TERMINAL_STATES = {
    OrderState.COMPLETED,
    OrderState.FAILED,
    OrderState.REJECTED,
    OrderState.CANCELLED,
}

def _finite_non_negative(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number >= 0")
    number = float(value)
    if not math.isfinite(number) or number < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    return number

# A delay reason is free text from a robot gateway, so it is bounded before it
# enters responses, events and logs.
MAX_DELAY_REASON = 200

@dataclass
class ChargeTask:
    """Internal charge dispatch for one robot (not a WMS order).

    The robot reserves a lane route to the nearest reachable charging station,
    docks on arrival, and recharges only while ``tick`` advances simulated
    time. It is released back to the available pool once battery reaches
    ``charge_resume`` (hysteresis above ``charge_threshold`` so a robot does
    not oscillate between charging and dispatch)."""

    robot_id: str
    charge_node: str
    node_ids: tuple[str, ...]
    started_at: float = 0.0
    docked: bool = False
    docked_at: float | None = None

@dataclass
class RobotHold:
    """A robot whose position/payload state is unconfirmed after a failed or
    ambiguous outcome reported mid-route.

    The robot stays unavailable and keeps reserving the node it last
    confirmed and the lane it was driving, so no other robot can be routed
    into where it may physically be, until a positive position confirmation
    (:meth:`FleetCoordinator.clear_hold`)."""

    robot_id: str
    reason: str
    since: float
    order_id: str
    node_ids: tuple[str, ...]
    edge_ids: tuple[str, ...]

@dataclass
class ProgressReport:
    """A timestamped progress/ETA report from one robot gateway (ADR-015).

    The robot states where it is on its reserved route and how many seconds it
    still needs. The coordinator stores that statement; it does not verify it
    and does not extrapolate it. A report adds no time window to any
    reservation. ``reported_at`` is coordinator time ``t`` supplied by the
    caller, not a wall-clock reading."""

    robot_id: str
    order_id: str | None
    node_id: str
    route_index: int
    route_length: int
    eta_seconds: float | None
    delay_reason: str
    reported_at: float

    @property
    def fraction(self) -> float:
        """Route index as a fraction of the nodes left behind (0..1)."""
        if self.route_length <= 1:
            return 1.0
        return min(1.0, max(0.0, self.route_index / (self.route_length - 1)))

    def snapshot(self, now: float | None = None, stale_after: float = 0.0) -> dict[str, Any]:
        age = None if now is None else round(max(0.0, now - self.reported_at), 3)
        return {
            "robot_id": self.robot_id,
            "order_id": self.order_id,
            "node_id": self.node_id,
            "route_index": self.route_index,
            "route_length": self.route_length,
            "fraction": round(self.fraction, 3),
            "eta_seconds": (
                None if self.eta_seconds is None else round(self.eta_seconds, 3)
            ),
            "delay_reason": self.delay_reason,
            "reported_at": round(self.reported_at, 3),
            "age_seconds": age,
            "stale": None if age is None else age > stale_after,
        }

@dataclass
class Order:
    order_id: str
    idempotency_key: str
    request: OrderRequest
    state: OrderState = OrderState.PENDING
    robot_id: str | None = None
    route_nodes: tuple[str, ...] = ()
    route_edges: tuple[str, ...] = ()
    rejection_reason: str = ""
    rejection_detail: str = ""
    queue_detail: str = ""
    comms_lost: bool = False
    created_at: float = 0.0
    started_at: float | None = None
    completed_at: float | None = None
    history: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float | None:
        if self.started_at is None or self.completed_at is None:
            return None
        return self.completed_at - self.started_at

    def snapshot(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "idempotency_key": self.idempotency_key,
            "task_type": self.request.task_type,
            "pickup_node": self.request.pickup_node,
            "dropoff_node": self.request.dropoff_node,
            "state": self.state.value,
            "robot_id": self.robot_id,
            "comms_lost": self.comms_lost,
            "rejection_reason": self.rejection_reason,
            "rejection_detail": self.rejection_detail,
            "queue_detail": self.queue_detail,
            "created_at": round(self.created_at, 3),
            "started_at": None if self.started_at is None else round(self.started_at, 3),
            "completed_at": (
                None if self.completed_at is None else round(self.completed_at, 3)
            ),
            "duration": None if self.duration is None else round(self.duration, 3),
        }

def _request_differences(old: OrderRequest, new: OrderRequest) -> list[str]:
    """Names of the fields that differ between two requests (``order_id`` excluded:
    the API generates a fresh one for every call, so a replay legitimately differs)."""
    fields = (
        "task_type",
        "required_capabilities",
        "pickup_node",
        "dropoff_node",
        "require_verified",
        "priority",
        "robot_id",
    )
    return [f for f in fields if getattr(old, f) != getattr(new, f)]
