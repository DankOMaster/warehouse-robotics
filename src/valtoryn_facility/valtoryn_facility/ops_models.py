"""Data models, lifecycle enums, and detection thresholds for enterprise ops."""
from __future__ import annotations

import enum
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .ops_notifications import NotificationSeverity


class IncidentCategory(str, enum.Enum):
    ROBOT_UNAVAILABLE = "ROBOT_UNAVAILABLE"
    TASK_TIMEOUT = "TASK_TIMEOUT"
    REPEATED_NAV_FAILURE = "REPEATED_NAV_FAILURE"
    FLEET_CONGESTION = "FLEET_CONGESTION"
    DEADLOCK = "DEADLOCK"
    CHARGING_DELAY = "CHARGING_DELAY"
    INVENTORY_MISMATCH = "INVENTORY_MISMATCH"
    ORDER_DELAY = "ORDER_DELAY"
    SLA_BREACH = "SLA_BREACH"
    COMMUNICATION_FAILURE = "COMMUNICATION_FAILURE"
    LOW_THROUGHPUT = "LOW_THROUGHPUT"


class IncidentSeverity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


INC_SEV_RANK: dict[IncidentSeverity, int] = {
    IncidentSeverity.LOW: 0,
    IncidentSeverity.MEDIUM: 1,
    IncidentSeverity.HIGH: 2,
    IncidentSeverity.CRITICAL: 3,
}


class IncidentStatus(str, enum.Enum):
    DETECTED = "DETECTED"
    INVESTIGATING = "INVESTIGATING"
    RECOVERY_IN_PROGRESS = "RECOVERY_IN_PROGRESS"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"


VALID_INCIDENT_TRANSITIONS: dict[IncidentStatus, frozenset[IncidentStatus]] = {
    IncidentStatus.DETECTED: frozenset(
        {
            IncidentStatus.INVESTIGATING,
            IncidentStatus.RECOVERY_IN_PROGRESS,
            IncidentStatus.ESCALATED,
            IncidentStatus.RESOLVED,
        }
    ),
    IncidentStatus.INVESTIGATING: frozenset(
        {
            IncidentStatus.RECOVERY_IN_PROGRESS,
            IncidentStatus.ESCALATED,
            IncidentStatus.RESOLVED,
        }
    ),
    IncidentStatus.RECOVERY_IN_PROGRESS: frozenset(
        {
            IncidentStatus.INVESTIGATING,
            IncidentStatus.ESCALATED,
            IncidentStatus.RESOLVED,
        }
    ),
    IncidentStatus.ESCALATED: frozenset(
        {
            IncidentStatus.INVESTIGATING,
            IncidentStatus.RECOVERY_IN_PROGRESS,
            IncidentStatus.RESOLVED,
        }
    ),
    IncidentStatus.RESOLVED: frozenset(),
}


def notif_severity_for(sev: IncidentSeverity) -> NotificationSeverity:
    if sev is IncidentSeverity.MEDIUM:
        return NotificationSeverity.WARNING
    return NotificationSeverity(sev.value)


@dataclass
class OperationalIncident:
    incident_id: str
    category: IncidentCategory
    severity: IncidentSeverity
    status: IncidentStatus
    description: str
    dedup_key: str
    detected_at: float
    updated_at: float
    robot_id: str = ""
    task_id: str = ""
    order_id: str = ""
    zone: str = ""
    impact_assessment: dict[str, Any] = field(default_factory=dict)
    recommended_action: str = ""
    assignee: str = ""
    acknowledged_by: str = ""
    acknowledged_at: float | None = None
    resolved_at: float | None = None
    resolution_note: str = ""
    notes: list[dict[str, Any]] = field(default_factory=list)
    recovery_history: list[dict[str, Any]] = field(default_factory=list)
    attempts: int = 0
    max_attempts: int = 3
    next_retry_at: float = 0.0
    escalation_level: int = 0
    occurrences: int = 1

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["severity"] = self.severity.value
        data["status"] = self.status.value
        data["detected_at"] = round(self.detected_at, 3)
        data["updated_at"] = round(self.updated_at, 3)
        data["next_retry_at"] = round(self.next_retry_at, 3)
        if self.acknowledged_at is not None:
            data["acknowledged_at"] = round(self.acknowledged_at, 3)
        if self.resolved_at is not None:
            data["resolved_at"] = round(self.resolved_at, 3)
        return data


@dataclass
class DetectionThresholds:
    robot_unavailable_after_s: float = 15.0
    comms_failure_after_s: float = 20.0
    task_timeout_s: float = 120.0
    repeated_nav_failure_count: int = 2
    congestion_wait_threshold: int = 3
    charging_delay_s: float = 60.0
    min_throughput_orders_per_hour: float = 4.0
    throughput_warmup_s: float = 180.0
    max_recovery_attempts: int = 3
    recovery_retry_delay_s: float = 5.0
    recovery_backoff_multiplier: float = 2.0
    recovery_max_backoff_s: float = 60.0
    starvation_age_s: float = 120.0

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "DetectionThresholds":
        d = cls()
        return cls(
            robot_unavailable_after_s=float(raw.get("robot_unavailable_after_s", d.robot_unavailable_after_s)),
            comms_failure_after_s=float(raw.get("comms_failure_after_s", d.comms_failure_after_s)),
            task_timeout_s=float(raw.get("task_timeout_s", d.task_timeout_s)),
            repeated_nav_failure_count=max(1, int(raw.get("repeated_nav_failure_count", d.repeated_nav_failure_count))),
            congestion_wait_threshold=max(1, int(raw.get("congestion_wait_threshold", d.congestion_wait_threshold))),
            charging_delay_s=float(raw.get("charging_delay_s", d.charging_delay_s)),
            min_throughput_orders_per_hour=float(raw.get("min_throughput_orders_per_hour", d.min_throughput_orders_per_hour)),
            throughput_warmup_s=float(raw.get("throughput_warmup_s", d.throughput_warmup_s)),
            max_recovery_attempts=max(1, int(raw.get("max_recovery_attempts", d.max_recovery_attempts))),
            recovery_retry_delay_s=max(0.0, float(raw.get("recovery_retry_delay_s", d.recovery_retry_delay_s))),
            recovery_backoff_multiplier=max(1.0, float(raw.get("recovery_backoff_multiplier", d.recovery_backoff_multiplier))),
            recovery_max_backoff_s=max(1.0, float(raw.get("recovery_max_backoff_s", d.recovery_max_backoff_s))),
            starvation_age_s=max(1.0, float(raw.get("starvation_age_s", d.starvation_age_s))),
        )
