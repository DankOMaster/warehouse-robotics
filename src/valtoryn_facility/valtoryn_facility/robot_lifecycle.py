"""Robot lifecycle state machine and structured reassignment event records.

Reused by ``FleetCoordinator`` to track operational availability transitions
(``AVAILABLE``, ``BUSY``, ``DEGRADED``, ``UNAVAILABLE``, ``RECOVERING``) and to
emit structured, auditable failure/reassignment/recovery events without
replacing existing hold, pause, or offline safety state.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class RobotLifecycleState(str, Enum):
    """Validated lifecycle state of a robot managed by the fleet coordinator."""

    AVAILABLE = "AVAILABLE"
    BUSY = "BUSY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    RECOVERING = "RECOVERING"
    CHARGING = "CHARGING"
    MAINTENANCE = "MAINTENANCE"


class FailureKind(str, Enum):
    """Reason codes for robot failure or degradation signals."""

    HEARTBEAT_TIMEOUT = "HEARTBEAT_TIMEOUT"
    NAVIGATION_FAILURE = "NAV_FAILURE"
    ROBOT_OFFLINE = "ROBOT_OFFLINE"
    STUCK_DETECTED = "STUCK_DETECTED"
    COMMS_LOSS = "COMMS_LOSS"
    DEGRADED_HEALTH = "DEGRADED_HEALTH"
    TASK_EXECUTION_TIMEOUT = "TASK_EXECUTION_TIMEOUT"
    REPEATED_RECOVERY_FAILURE = "REPEATED_RECOVERY_FAILURE"


# Allowed lifecycle transitions.
# UNAVAILABLE can never jump straight to AVAILABLE or BUSY; it must enter
# RECOVERING first so health, communication, task ownership, and reservations
# are reconciled before returning to service.
VALID_LIFECYCLE_TRANSITIONS: dict[RobotLifecycleState, frozenset[RobotLifecycleState]] = {
    RobotLifecycleState.AVAILABLE: frozenset(
        {
            RobotLifecycleState.AVAILABLE,
            RobotLifecycleState.BUSY,
            RobotLifecycleState.DEGRADED,
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.CHARGING,
            RobotLifecycleState.MAINTENANCE,
        }
    ),
    RobotLifecycleState.BUSY: frozenset(
        {
            RobotLifecycleState.BUSY,
            RobotLifecycleState.AVAILABLE,
            RobotLifecycleState.DEGRADED,
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.CHARGING,
        }
    ),
    RobotLifecycleState.DEGRADED: frozenset(
        {
            RobotLifecycleState.DEGRADED,
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.CHARGING,
            RobotLifecycleState.MAINTENANCE,
        }
    ),
    RobotLifecycleState.UNAVAILABLE: frozenset(
        {
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.MAINTENANCE,
        }
    ),
    RobotLifecycleState.RECOVERING: frozenset(
        {
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.AVAILABLE,
            RobotLifecycleState.DEGRADED,
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.CHARGING,
            RobotLifecycleState.MAINTENANCE,
        }
    ),
    RobotLifecycleState.CHARGING: frozenset(
        {
            RobotLifecycleState.CHARGING,
            RobotLifecycleState.AVAILABLE,
            RobotLifecycleState.DEGRADED,
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.MAINTENANCE,
        }
    ),
    RobotLifecycleState.MAINTENANCE: frozenset(
        {
            RobotLifecycleState.MAINTENANCE,
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.UNAVAILABLE,
        }
    ),
}


class InvalidLifecycleTransition(ValueError):
    """Raised when a robot lifecycle transition violates the transition table."""


class StaleStateUpdateError(ValueError):
    """Raised when an out-of-order or stale lifecycle state update is received."""


class VersionedLifecycleTracker:
    """Monotonic sequence/timestamp guard preventing stale lifecycle state updates."""

    def __init__(self) -> None:
        self._versions: dict[str, int] = {}
        self._timestamps: dict[str, float] = {}
        self._states: dict[str, RobotLifecycleState] = {}

    def apply(
        self,
        robot_id: str,
        target: RobotLifecycleState,
        *,
        version: int,
        timestamp: float,
    ) -> tuple[RobotLifecycleState, RobotLifecycleState]:
        """Validate monotonic version, timestamp, and transition table before applying."""
        last_ver = self._versions.get(robot_id, -1)
        last_ts = self._timestamps.get(robot_id, float("-inf"))
        if version <= last_ver:
            raise StaleStateUpdateError(
                f"stale version for {robot_id!r}: got {version}, current {last_ver}"
            )
        if timestamp < last_ts:
            raise StaleStateUpdateError(
                f"stale timestamp for {robot_id!r}: got {timestamp}, current {last_ts}"
            )
        current = self._states.get(robot_id, RobotLifecycleState.AVAILABLE)
        nxt = transition_lifecycle_state(current, target, robot_id=robot_id)
        self._states[robot_id] = nxt
        self._versions[robot_id] = version
        self._timestamps[robot_id] = float(timestamp)
        return current, nxt

    def get(self, robot_id: str) -> RobotLifecycleState:
        return self._states.get(robot_id, RobotLifecycleState.AVAILABLE)

    def version(self, robot_id: str) -> int:
        return self._versions.get(robot_id, -1)


def validate_lifecycle_transition(
    current: RobotLifecycleState, target: RobotLifecycleState
) -> bool:
    """Return True when ``current -> target`` is permitted."""
    allowed = VALID_LIFECYCLE_TRANSITIONS.get(current)
    return allowed is not None and target in allowed


def transition_lifecycle_state(
    current: RobotLifecycleState, target: RobotLifecycleState, robot_id: str = ""
) -> RobotLifecycleState:
    """Validate and return ``target``, or raise ``InvalidLifecycleTransition``."""
    if not validate_lifecycle_transition(current, target):
        who = f" for {robot_id!r}" if robot_id else ""
        raise InvalidLifecycleTransition(
            f"invalid lifecycle transition{who}: {current.value} -> {target.value}"
        )
    return target


# Structured event type names for failure detection, reassignment, reservation
# cleanup, and recovery.
EVENT_ROBOT_UNAVAILABLE = "ROBOT_UNAVAILABLE"
EVENT_TASK_INTERRUPTED = "TASK_INTERRUPTED"
EVENT_TASK_REQUEUED = "TASK_REQUEUED"
EVENT_TASK_REASSIGNED = "TASK_REASSIGNED"
EVENT_RESERVATION_RELEASED = "RESERVATION_RELEASED"
EVENT_ROBOT_RECOVERING = "ROBOT_RECOVERING"
EVENT_ROBOT_AVAILABLE = "ROBOT_AVAILABLE"

REASSIGNMENT_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_ROBOT_UNAVAILABLE,
        EVENT_TASK_INTERRUPTED,
        EVENT_TASK_REQUEUED,
        EVENT_TASK_REASSIGNED,
        EVENT_RESERVATION_RELEASED,
        EVENT_ROBOT_RECOVERING,
        EVENT_ROBOT_AVAILABLE,
    }
)


@dataclass(frozen=True)
class ReassignmentEvent:
    """Immutable structured event emitted by the coordinator reassignment engine."""

    event_type: str
    timestamp: float
    robot_id: str
    task_id: str = ""
    reason_code: str = ""
    detail: str = ""
    previous_robot_id: str = ""
    replacement_robot_id: str = ""
    state_from: str = ""
    state_to: str = ""
    released_nodes: tuple[str, ...] = ()
    released_edges: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["timestamp"] = round(float(self.timestamp), 4)
        data["released_nodes"] = list(self.released_nodes)
        data["released_edges"] = list(self.released_edges)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReassignmentEvent:
        return cls(
            event_type=str(data["event_type"]),
            timestamp=float(data.get("timestamp", 0.0)),
            robot_id=str(data.get("robot_id", "")),
            task_id=str(data.get("task_id", "")),
            reason_code=str(data.get("reason_code", "")),
            detail=str(data.get("detail", "")),
            previous_robot_id=str(data.get("previous_robot_id", "")),
            replacement_robot_id=str(data.get("replacement_robot_id", "")),
            state_from=str(data.get("state_from", "")),
            state_to=str(data.get("state_to", "")),
            released_nodes=tuple(data.get("released_nodes", ())),
            released_edges=tuple(data.get("released_edges", ())),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass
class FailureRecord:
    """Active failure or degradation record for one robot."""

    robot_id: str
    reason_code: str
    detail: str
    detected_at: float
    fault_injected_at: float | None = None
    detection_latency_s: float | None = None
    preserved_hold: bool = False
    interrupted_task_id: str = ""
    recovery_status: str = "UNAVAILABLE"

    def to_dict(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "reason_code": self.reason_code,
            "detail": self.detail,
            "detected_at": round(self.detected_at, 4),
            "fault_injected_at": (
                None if self.fault_injected_at is None else round(self.fault_injected_at, 4)
            ),
            "detection_latency_s": (
                None
                if self.detection_latency_s is None
                else round(self.detection_latency_s, 4)
            ),
            "preserved_hold": self.preserved_hold,
            "interrupted_task_id": self.interrupted_task_id,
            "recovery_status": self.recovery_status,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FailureRecord:
        f_inj = data.get("fault_injected_at")
        det_lat = data.get("detection_latency_s")
        return cls(
            robot_id=str(data["robot_id"]),
            reason_code=str(data.get("reason_code", "")),
            detail=str(data.get("detail", "")),
            detected_at=float(data.get("detected_at", 0.0)),
            fault_injected_at=None if f_inj is None else float(f_inj),
            detection_latency_s=None if det_lat is None else float(det_lat),
            preserved_hold=bool(data.get("preserved_hold", False)),
            interrupted_task_id=str(data.get("interrupted_task_id", "")),
            recovery_status=str(data.get("recovery_status", "UNAVAILABLE")),
        )


@dataclass
class ReassignmentRecord:
    """Lifecycle progress and audit entry for one interrupted task reassignment."""

    task_id: str
    from_robot: str
    reason_code: str
    priority: int
    status: str  # INTERRUPTED | REQUEUED | WAITING_FOR_ROBOT | WAITING_FOR_PATH | REASSIGNED | SKIPPED_UNSAFE
    interrupted_at: float
    to_robot: str | None = None
    detail: str = ""
    requeued_at: float | None = None
    reassigned_at: float | None = None
    attempt_count: int = 0
    released_nodes: tuple[str, ...] = ()
    released_edges: tuple[str, ...] = ()
    preserved_hold: bool = False
    candidate_score: float | None = None

    @property
    def reassignment_latency_s(self) -> float | None:
        if self.reassigned_at is None:
            return None
        return max(0.0, self.reassigned_at - self.interrupted_at)

    def to_dict(self) -> dict[str, Any]:
        lat = self.reassignment_latency_s
        return {
            "task_id": self.task_id,
            "from_robot": self.from_robot,
            "to_robot": self.to_robot,
            "reason_code": self.reason_code,
            "detail": self.detail,
            "priority": self.priority,
            "status": self.status,
            "interrupted_at": round(self.interrupted_at, 4),
            "requeued_at": None if self.requeued_at is None else round(self.requeued_at, 4),
            "reassigned_at": (
                None if self.reassigned_at is None else round(self.reassigned_at, 4)
            ),
            "reassignment_latency_s": None if lat is None else round(lat, 4),
            "attempt_count": self.attempt_count,
            "released_nodes": list(self.released_nodes),
            "released_edges": list(self.released_edges),
            "preserved_hold": self.preserved_hold,
            "candidate_score": (
                None if self.candidate_score is None else round(self.candidate_score, 4)
            ),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReassignmentRecord:
        req_at = data.get("requeued_at")
        rea_at = data.get("reassigned_at")
        score = data.get("candidate_score")
        return cls(
            task_id=str(data["task_id"]),
            from_robot=str(data.get("from_robot", "")),
            reason_code=str(data.get("reason_code", "")),
            priority=int(data.get("priority", 0)),
            status=str(data.get("status", "REQUEUED")),
            interrupted_at=float(data.get("interrupted_at", 0.0)),
            to_robot=data.get("to_robot"),
            detail=str(data.get("detail", "")),
            requeued_at=None if req_at is None else float(req_at),
            reassigned_at=None if rea_at is None else float(rea_at),
            attempt_count=int(data.get("attempt_count", 0)),
            released_nodes=tuple(data.get("released_nodes", ())),
            released_edges=tuple(data.get("released_edges", ())),
            preserved_hold=bool(data.get("preserved_hold", False)),
            candidate_score=None if score is None else float(score),
        )
