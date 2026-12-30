#!/usr/bin/env python3
"""Fleet reliability scoring, risk classification, and maintenance scheduling.

Extends existing health scoring (``health_scoring.py``) and fault tracking
(``fault_detector.py``) without duplicating raw telemetry storage. Explicitly
guards against misleading scores when historical data is insufficient and never
fabricates Remaining Useful Life (RUL) estimates without validated models.
"""
from __future__ import annotations

import threading
import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .reliability_alerts import AlertSeverity, PredictiveAlertManager


class MaintenanceRiskLevel(str, Enum):
    NORMAL = "NORMAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class MaintenanceTaskStatus(str, Enum):
    PENDING = "PENDING"
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class ReliabilityWeights:
    fault_frequency: float = 0.22
    nav_reliability: float = 0.16
    recovery_success: float = 0.12
    battery_health: float = 0.16
    comm_stability: float = 0.12
    uptime: float = 0.12
    task_reliability: float = 0.10

    def total(self) -> float:
        return (
            self.fault_frequency
            + self.nav_reliability
            + self.recovery_success
            + self.battery_health
            + self.comm_stability
            + self.uptime
            + self.task_reliability
        )


@dataclass(frozen=True)
class ReliabilityInputs:
    robot_id: str
    sample_count: int
    operating_hours: float = 0.0
    fault_count: int = 0
    nav_failure_count: int = 0
    recovery_attempts: int = 0
    recovery_successes: int = 0
    battery_health_pct: float | None = None
    comm_interruptions: int = 0
    uptime_pct: float | None = None
    tasks_attempted: int = 0
    tasks_completed: int = 0


@dataclass(frozen=True)
class ReliabilityAssessment:
    robot_id: str
    score: float | None
    risk_level: MaintenanceRiskLevel
    data_sufficient: bool
    confidence: float
    factors: dict[str, float]
    reasons: list[str]
    timestamp: float
    rul_estimate_hours: float | None = None
    rul_status: str = "insufficient_validated_data"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["risk_level"] = self.risk_level.value
        data["timestamp"] = round(self.timestamp, 3)
        return data


def classify_risk(score: float | None) -> MaintenanceRiskLevel:
    if score is None:
        return MaintenanceRiskLevel.NORMAL
    if score >= 85.0:
        return MaintenanceRiskLevel.NORMAL
    if score >= 70.0:
        return MaintenanceRiskLevel.LOW
    if score >= 55.0:
        return MaintenanceRiskLevel.MEDIUM
    if score >= 40.0:
        return MaintenanceRiskLevel.HIGH
    return MaintenanceRiskLevel.CRITICAL


def compute_reliability_score(
    inp: ReliabilityInputs,
    now: float,
    *,
    weights: ReliabilityWeights | None = None,
    min_samples: int = 3,
) -> ReliabilityAssessment:
    """Compute an explainable 0-100 reliability score from real operational indicators."""
    w = weights or ReliabilityWeights()
    if inp.sample_count < min_samples:
        return ReliabilityAssessment(
            robot_id=inp.robot_id,
            score=None,
            risk_level=MaintenanceRiskLevel.NORMAL,
            data_sufficient=False,
            confidence=round(inp.sample_count / max(1, min_samples), 2),
            factors={},
            reasons=[f"insufficient data ({inp.sample_count}/{min_samples} samples)"],
            timestamp=float(now),
        )

    factors: dict[str, float] = {}
    weight_map: dict[str, float] = {}
    reasons: list[str] = []

    hours = max(1.0, inp.operating_hours)
    fault_rate = inp.fault_count / hours
    factors["fault_frequency"] = round(max(0.0, 100.0 - fault_rate * 25.0), 1)
    weight_map["fault_frequency"] = w.fault_frequency
    if inp.fault_count >= 2:
        reasons.append(f"{inp.fault_count} recorded fault(s)")

    nav_rate = inp.nav_failure_count / hours
    factors["nav_reliability"] = round(max(0.0, 100.0 - nav_rate * 20.0), 1)
    weight_map["nav_reliability"] = w.nav_reliability
    if inp.nav_failure_count >= 2:
        reasons.append(f"{inp.nav_failure_count} navigation failure(s)")

    if inp.recovery_attempts > 0:
        factors["recovery_success"] = round((inp.recovery_successes / inp.recovery_attempts) * 100.0, 1)
        weight_map["recovery_success"] = w.recovery_success
        if factors["recovery_success"] < 70.0:
            reasons.append(f"recovery success rate {factors['recovery_success']:.0f}%")

    if inp.battery_health_pct is not None:
        factors["battery_health"] = round(max(0.0, min(100.0, inp.battery_health_pct)), 1)
        weight_map["battery_health"] = w.battery_health
        if inp.battery_health_pct < 75.0:
            reasons.append(f"battery health {inp.battery_health_pct:.1f}%")

    comm_rate = inp.comm_interruptions / hours
    factors["comm_stability"] = round(max(0.0, 100.0 - comm_rate * 22.0), 1)
    weight_map["comm_stability"] = w.comm_stability
    if inp.comm_interruptions >= 2:
        reasons.append(f"{inp.comm_interruptions} communication interruption(s)")

    if inp.uptime_pct is not None:
        factors["uptime"] = round(max(0.0, min(100.0, inp.uptime_pct)), 1)
        weight_map["uptime"] = w.uptime

    if inp.tasks_attempted > 0:
        factors["task_reliability"] = round((inp.tasks_completed / inp.tasks_attempted) * 100.0, 1)
        weight_map["task_reliability"] = w.task_reliability

    total_w = sum(weight_map.values())
    score = round(sum(factors[k] * weight_map[k] for k in factors) / max(1e-6, total_w), 1)
    confidence = round(min(1.0, total_w / max(1e-6, w.total())), 2)
    risk = classify_risk(score)
    if not reasons:
        reasons.append("nominal operational indicators")

    return ReliabilityAssessment(
        robot_id=inp.robot_id,
        score=score,
        risk_level=risk,
        data_sufficient=True,
        confidence=confidence,
        factors=factors,
        reasons=reasons,
        timestamp=float(now),
    )


@dataclass
class MaintenanceTask:
    task_id: str
    robot_id: str
    category: str
    priority: int
    reason: str
    suggested_action: str
    created_at: float
    status: MaintenanceTaskStatus = MaintenanceTaskStatus.PENDING
    approved_by: str = ""
    scheduled_for: float | None = None
    updated_at: float = 0.0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["created_at"] = round(self.created_at, 3)
        data["updated_at"] = round(self.updated_at, 3)
        if self.scheduled_for is not None:
            data["scheduled_for"] = round(self.scheduled_for, 3)
        return data


class MaintenanceScheduler:
    """Fleet-capacity-aware maintenance scheduler requiring manual approval."""

    def __init__(self, *, max_concurrent_maintenance: int = 2) -> None:
        self.max_concurrent_maintenance = max(1, int(max_concurrent_maintenance))
        self._lock = threading.RLock()
        self._tasks: dict[str, MaintenanceTask] = {}

    def create_task(
        self,
        robot_id: str,
        category: str,
        reason: str,
        suggested_action: str,
        now: float,
        *,
        priority: int = 1,
    ) -> MaintenanceTask:
        tid = f"mnt-{uuid.uuid4().hex[:8]}"
        task = MaintenanceTask(
            task_id=tid,
            robot_id=robot_id,
            category=category,
            priority=priority,
            reason=reason,
            suggested_action=suggested_action,
            created_at=float(now),
            updated_at=float(now),
        )
        with self._lock:
            self._tasks[tid] = task
        return task

    def approve_and_schedule(
        self,
        task_id: str,
        approved_by: str,
        scheduled_for: float,
        now: float,
        *,
        robot_available: bool = True,
        has_active_task: bool = False,
    ) -> MaintenanceTask:
        if not approved_by.strip():
            raise ValueError("manual approval (approved_by) is required before scheduling")
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                raise KeyError(f"unknown maintenance task {task_id!r}")
            if task.status is not MaintenanceTaskStatus.PENDING:
                raise ValueError(f"task {task_id!r} must be PENDING to schedule (currently {task.status.value})")
            if not robot_available:
                raise ValueError(f"robot {task.robot_id!r} is unavailable for scheduling")
            if has_active_task:
                raise ValueError(f"robot {task.robot_id!r} has an active task; complete or reassign first")
            scheduled_cnt = sum(
                1
                for t in self._tasks.values()
                if t.status in (MaintenanceTaskStatus.SCHEDULED, MaintenanceTaskStatus.IN_PROGRESS)
            )
            if scheduled_cnt >= self.max_concurrent_maintenance:
                raise ValueError(
                    f"fleet maintenance capacity reached ({self.max_concurrent_maintenance} concurrent)"
                )
            task.status = MaintenanceTaskStatus.SCHEDULED
            task.approved_by = approved_by.strip()
            task.scheduled_for = float(scheduled_for)
            task.updated_at = float(now)
            task.notes.append(f"approved by {task.approved_by}")
            return task

    def set_status(self, task_id: str, status: MaintenanceTaskStatus, now: float, *, note: str = "") -> MaintenanceTask:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                raise KeyError(f"unknown maintenance task {task_id!r}")
            if status in (MaintenanceTaskStatus.SCHEDULED, MaintenanceTaskStatus.IN_PROGRESS) and not task.approved_by:
                raise ValueError("manual approval is required before starting or scheduling maintenance")
            task.status = status
            task.updated_at = float(now)
            if note:
                task.notes.append(note)
            return task

    def list_tasks(self, *, status: MaintenanceTaskStatus | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._tasks.values())
            if status is not None:
                items = [t for t in items if t.status is status]
            items.sort(key=lambda t: (-t.priority, t.created_at))
            return [t.to_dict() for t in items]


class FleetReliabilityEngine:
    """Unified reliability scorer, risk recommender, alert driver, and analytics hub."""

    def __init__(
        self,
        *,
        weights: ReliabilityWeights | None = None,
        min_samples: int = 3,
        alert_cooldown_s: float = 60.0,
        max_concurrent_maintenance: int = 2,
    ) -> None:
        self.weights = weights or ReliabilityWeights()
        self.min_samples = max(1, int(min_samples))
        self.alerts = PredictiveAlertManager(dedup_cooldown_s=alert_cooldown_s)
        self.scheduler = MaintenanceScheduler(max_concurrent_maintenance=max_concurrent_maintenance)
        self._lock = threading.RLock()
        self._latest: dict[str, ReliabilityAssessment] = {}
        self._history: dict[str, deque[dict[str, Any]]] = {}
        self._recommendations: deque[dict[str, Any]] = deque(maxlen=100)

    def evaluate_robot(self, inp: ReliabilityInputs, now: float) -> ReliabilityAssessment:
        assessment = compute_reliability_score(
            inp, now, weights=self.weights, min_samples=self.min_samples
        )
        with self._lock:
            self._latest[inp.robot_id] = assessment
            hist = self._history.setdefault(inp.robot_id, deque(maxlen=120))
            hist.append({"t": round(now, 2), "score": assessment.score, "risk": assessment.risk_level.value})

        if assessment.data_sufficient and assessment.risk_level in (
            MaintenanceRiskLevel.MEDIUM,
            MaintenanceRiskLevel.HIGH,
            MaintenanceRiskLevel.CRITICAL,
        ):
            sev = AlertSeverity(assessment.risk_level.value)
            alert, is_new = self.alerts.raise_alert(
                inp.robot_id,
                "RELIABILITY_DETERIORATION",
                sev,
                f"Reliability score {assessment.score} ({assessment.risk_level.value}): {'; '.join(assessment.reasons)}",
                now,
                evidence={"score": assessment.score, "factors": assessment.factors, "confidence": assessment.confidence},
            )
            if is_new and alert is not None:
                rec = {
                    "robot_id": inp.robot_id,
                    "category": "reliability_inspection",
                    "risk_level": assessment.risk_level.value,
                    "evidence": assessment.factors,
                    "reason": "; ".join(assessment.reasons),
                    "suggested_action": "Schedule robot inspection and reduce workload until score recovers.",
                    "timestamp": round(now, 3),
                    "confidence": assessment.confidence,
                    "data_sufficient": assessment.data_sufficient,
                    "auto_executed": False,
                }
                with self._lock:
                    self._recommendations.append(rec)
        return assessment

    def analytics(
        self,
        *,
        total_operating_hours: float = 0.0,
        failure_timestamps_s: list[float] | None = None,
        recovery_durations_s: list[float] | None = None,
        unavailable_robots: int = 0,
        total_robots: int = 1,
    ) -> dict[str, Any]:
        """Compute fleet reliability analytics strictly from recorded events."""
        with self._lock:
            dist = {lvl.value: 0 for lvl in MaintenanceRiskLevel}
            for a in self._latest.values():
                dist[a.risk_level.value] += 1
            recs = list(self._recommendations)[-20:]

        mtbf_s: float | None = None
        if failure_timestamps_s and len(failure_timestamps_s) >= 2:
            ordered = sorted(failure_timestamps_s)
            gaps = [ordered[i] - ordered[i - 1] for i in range(1, len(ordered))]
            mtbf_s = round(sum(gaps) / len(gaps), 3)

        mttr_s: float | None = None
        if recovery_durations_s:
            mttr_s = round(sum(recovery_durations_s) / len(recovery_durations_s), 3)

        avail_pct = round(max(0.0, (total_robots - unavailable_robots) / max(1, total_robots)) * 100.0, 1)
        return {
            "evidence": "measured_from_events",
            "fleet_availability_pct": avail_pct,
            "total_operating_hours": round(total_operating_hours, 3),
            "mtbf_s": mtbf_s,
            "mttr_s": mttr_s,
            "risk_distribution": dist,
            "alerts": self.alerts.summary(),
            "maintenance_tasks": self.scheduler.list_tasks(),
            "recommendations": recs,
            "rul_policy": "disabled_until_validated_data",
        }
