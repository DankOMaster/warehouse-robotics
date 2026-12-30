"""Predictive fleet health orchestration, recommendations, and maintenance tracking.

Composes ``HealthTelemetryStore``, ``compute_health_score``, pluggable
``AnomalyDetector`` instances, and evidence-backed maintenance recommendations.
Delegates maintenance lifecycle storage to an existing ``MaintenanceManager``
when one is attached so no duplicate maintenance store is created.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Mapping, Sequence

from .health_anomaly import (
    ANOMALY_BATTERY_DISCHARGE,
    ANOMALY_COMM_INSTABILITY,
    ANOMALY_MOTOR_OVERTEMP,
    ANOMALY_NAV_FAILURES,
    ANOMALY_PERFORMANCE_DROP,
    ANOMALY_SENSOR_DEGRADATION,
    AnomalyAlert,
    AnomalyDetector,
    StatisticalAnomalyDetector,
)
from .health_scoring import (
    HealthAssessment,
    HealthStatus,
    HealthThresholds,
    HealthWeights,
    compute_health_score,
)
from .health_telemetry import (
    HealthTelemetryStore,
    RobotHealthSample,
    sample_from_maintenance_profile,
)
from .maintenance import MaintenanceManager

_RECOMMENDATION_TEMPLATES: dict[str, tuple[str, str]] = {
    ANOMALY_BATTERY_DISCHARGE: (
        "Abnormal battery discharge trend",
        "Inspect battery health, cell balance, and charger contact resistance.",
    ),
    ANOMALY_NAV_FAILURES: (
        "Repeated navigation failures",
        "Investigate repeated localization/navigation failures and check route obstacles.",
    ),
    ANOMALY_MOTOR_OVERTEMP: (
        "Persistent high motor temperature",
        "Inspect motor temperature trends, cooling vents, and wheel/drivetrain drag.",
    ),
    ANOMALY_SENSOR_DEGRADATION: (
        "Sensor or localization degradation",
        "Check navigation sensors (LiDAR/odometry), cleanliness, and calibration.",
    ),
    ANOMALY_COMM_INSTABILITY: (
        "Communication instability",
        "Check Wi-Fi/MQTT link stability, access-point handoffs, and packet latency.",
    ),
    ANOMALY_PERFORMANCE_DROP: (
        "Unexpected compute performance deterioration",
        "Inspect onboard CPU/memory usage, log verbosity, and background processes.",
    ),
}

# Finished jobs are dropped first once the job list reaches this size.
_MAX_SCHEDULED_JOBS = 200

_SEVERITY_RANK = {"HEALTHY": 0, "WARNING": 1, "DEGRADED": 2, "CRITICAL": 3}


@dataclass(frozen=True)
class HealthPolicyConfig:
    """Policy controlling how health status affects dispatch and coordinator state."""

    allow_degraded_dispatch: bool = False
    degraded_max_priority: int = 0
    health_aware_selection: bool = True
    health_penalty_weight: float = 0.65
    auto_degrade_lifecycle: bool = False
    critical_triggers_reassignment: bool = False
    max_samples_per_robot: int = 120
    weights: HealthWeights = field(default_factory=HealthWeights)
    thresholds: HealthThresholds = field(default_factory=HealthThresholds)

    def to_dict(self) -> dict[str, Any]:
        return {
            "allow_degraded_dispatch": self.allow_degraded_dispatch,
            "degraded_max_priority": self.degraded_max_priority,
            "health_aware_selection": self.health_aware_selection,
            "health_penalty_weight": self.health_penalty_weight,
            "auto_degrade_lifecycle": self.auto_degrade_lifecycle,
            "critical_triggers_reassignment": self.critical_triggers_reassignment,
            "max_samples_per_robot": self.max_samples_per_robot,
            "weights": self.weights.to_dict(),
            "thresholds": self.thresholds.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> HealthPolicyConfig:
        if not data:
            return cls()
        return cls(
            allow_degraded_dispatch=bool(data.get("allow_degraded_dispatch", False)),
            degraded_max_priority=int(data.get("degraded_max_priority", 0)),
            health_aware_selection=bool(data.get("health_aware_selection", True)),
            health_penalty_weight=float(data.get("health_penalty_weight", 0.65)),
            auto_degrade_lifecycle=bool(data.get("auto_degrade_lifecycle", False)),
            critical_triggers_reassignment=bool(data.get("critical_triggers_reassignment", False)),
            max_samples_per_robot=int(data.get("max_samples_per_robot", 120)),
            weights=HealthWeights.from_dict(data.get("weights")),
            thresholds=HealthThresholds.from_dict(data.get("thresholds")),
        )


@dataclass(frozen=True)
class MaintenanceRecommendation:
    """Actionable, evidence-backed recommendation (never a physical failure claim)."""

    robot_id: str
    issue: str
    severity: str
    evidence: str
    timestamp: float
    suggested_action: str
    confidence: float
    simulated: bool
    kind: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MaintenanceRecommendation:
        return cls(
            robot_id=str(data["robot_id"]),
            issue=str(data["issue"]),
            severity=str(data["severity"]),
            evidence=str(data["evidence"]),
            timestamp=float(data["timestamp"]),
            suggested_action=str(data["suggested_action"]),
            confidence=float(data.get("confidence", 0.5)),
            simulated=bool(data.get("simulated", True)),
            kind=str(data.get("kind", "GENERAL")),
        )


class FleetHealthEngine:
    """Tracks robot telemetry, scores, anomalies, recommendations, and maintenance."""

    def __init__(
        self,
        policy: HealthPolicyConfig | None = None,
        *,
        detectors: Sequence[AnomalyDetector] | None = None,
        maintenance_manager: MaintenanceManager | None = None,
    ) -> None:
        self.policy = policy or HealthPolicyConfig()
        self.store = HealthTelemetryStore(max_samples_per_robot=self.policy.max_samples_per_robot)
        self.detectors: list[AnomalyDetector] = (
            list(detectors) if detectors is not None else [StatisticalAnomalyDetector()]
        )
        self.maintenance_manager = maintenance_manager
        self.assessments: dict[str, HealthAssessment] = {}
        self.score_history: dict[str, deque[dict[str, Any]]] = {}
        self.active_anomalies: dict[str, list[AnomalyAlert]] = {}
        self.recommendations: dict[str, list[MaintenanceRecommendation]] = {}
        self._scheduled: list[dict[str, Any]] = []
        self._history: deque[dict[str, Any]] = deque(maxlen=120)
        self._in_maintenance: set[str] = set()
        # Last reported values of the signals behind a DEGRADED or CRITICAL status, per robot.
        self._held_signals: dict[str, dict[str, Any]] = {}
        self._seq = 0
        self._scoring_latencies_us: deque[float] = deque(maxlen=500)
        self._anomaly_latencies_us: deque[float] = deque(maxlen=500)

    def register_detector(self, detector: AnomalyDetector) -> None:
        """Register an additional anomaly detector (e.g. a future ML model)."""
        self.detectors.append(detector)

    def ingest(self, sample: RobotHealthSample) -> dict[str, Any]:
        """Store ``sample``, recompute score/anomalies/recommendations, return summary.

        A sample need not carry every signal. A signal that caused a DEGRADED or CRITICAL
        status is scored with its last reported value until it is reported again, so a
        sample that leaves it out cannot lift the restriction.
        """
        if not sample.present_signals():
            raise ValueError("a health sample needs at least one telemetry signal")
        self.store.record(sample)
        held = {
            name: value
            for name, value in self._held_signals.get(sample.robot_id, {}).items()
            if getattr(sample, name) is None
        }
        scored = replace(sample, **held) if held else sample

        t0 = time.perf_counter()
        assessment = compute_health_score(
            scored, weights=self.policy.weights, thresholds=self.policy.thresholds
        )
        if held:
            names = ", ".join(sorted(held))
            assessment = replace(
                assessment,
                missing_signals=sample.missing_signals(),
                reasons=(*assessment.reasons, f"not in this sample, last reported value used: {names}"),
            )
        self._scoring_latencies_us.append((time.perf_counter() - t0) * 1e6)
        self.assessments[sample.robot_id] = assessment
        if assessment.status in (HealthStatus.DEGRADED, HealthStatus.CRITICAL):
            self._held_signals[sample.robot_id] = {
                name: getattr(scored, name) for name in assessment.deductions
            }
        else:
            self._held_signals.pop(sample.robot_id, None)

        hist = self.score_history.get(sample.robot_id)
        if hist is None:
            hist = deque(maxlen=self.policy.max_samples_per_robot)
            self.score_history[sample.robot_id] = hist
        hist.append({
            "timestamp": round(sample.timestamp, 3),
            "score": assessment.score,
            "status": assessment.status.value,
            "confidence": assessment.confidence,
        })

        t1 = time.perf_counter()
        alerts: list[AnomalyAlert] = []
        for det in self.detectors:
            alerts.extend(det.evaluate(sample.robot_id, sample, self.store))
        self._anomaly_latencies_us.append((time.perf_counter() - t1) * 1e6)

        # Keep highest-severity alert per kind so multiple detectors don't duplicate noise.
        by_kind: dict[str, AnomalyAlert] = {}
        for alert in alerts:
            prev = by_kind.get(alert.kind)
            if prev is None or _SEVERITY_RANK.get(alert.severity, 0) > _SEVERITY_RANK.get(prev.severity, 0):
                by_kind[alert.kind] = alert
        deduped = list(by_kind.values())
        self.active_anomalies[sample.robot_id] = deduped
        recs = self._build_recommendations(sample.robot_id, deduped, assessment)
        self.recommendations[sample.robot_id] = recs
        return {
            "assessment": assessment.to_dict(),
            "anomalies": [a.to_dict() for a in deduped],
            "recommendations": [r.to_dict() for r in recs],
        }

    def _build_recommendations(
        self,
        robot_id: str,
        alerts: list[AnomalyAlert],
        assessment: HealthAssessment,
    ) -> list[MaintenanceRecommendation]:
        recs: list[MaintenanceRecommendation] = []
        for alert in alerts:
            issue, action = _RECOMMENDATION_TEMPLATES.get(
                alert.kind,
                (f"Detected {alert.kind}", "Inspect telemetry logs and verify robot subsystems."),
            )
            prefix = "[Simulated signal] " if alert.simulated else ""
            recs.append(
                MaintenanceRecommendation(
                    robot_id=robot_id,
                    issue=issue,
                    severity=alert.severity,
                    evidence=f"{prefix}{alert.evidence}",
                    timestamp=alert.timestamp,
                    suggested_action=action,
                    confidence=alert.confidence,
                    simulated=alert.simulated,
                    kind=alert.kind,
                )
            )
        if not recs and assessment.status in (HealthStatus.DEGRADED, HealthStatus.CRITICAL):
            prefix = "[Simulated signal] " if assessment.simulated_data else ""
            recs.append(
                MaintenanceRecommendation(
                    robot_id=robot_id,
                    issue=f"Composite health score {assessment.status.value} ({assessment.score:.1f})",
                    severity=assessment.status.value,
                    evidence=f"{prefix}{'; '.join(assessment.reasons)}",
                    timestamp=assessment.timestamp,
                    suggested_action="Schedule preventive inspection and verify reported telemetry before next shift.",
                    confidence=assessment.confidence,
                    simulated=assessment.simulated_data,
                    kind="COMPOSITE_HEALTH",
                )
            )
        return recs

    def ingest_maintenance_manager(
        self,
        manager: MaintenanceManager,
        timestamp: float,
        *,
        battery_by_robot: Mapping[str, float] | None = None,
        nav_failures_by_robot: Mapping[str, int] | None = None,
    ) -> list[dict[str, Any]]:
        """Sync profiles from an existing ``MaintenanceManager`` without duplicating state."""
        results: list[dict[str, Any]] = []
        for rid, profile in sorted(manager.profiles.items()):
            batt = None if not battery_by_robot or rid not in battery_by_robot else battery_by_robot[rid] * 100.0
            nav_f = None if not nav_failures_by_robot else nav_failures_by_robot.get(rid)
            sample = sample_from_maintenance_profile(
                profile, timestamp, battery_pct=batt, nav_failure_count=nav_f
            )
            results.append(self.ingest(sample))
        return results

    def forget_robot(self, robot_id: str) -> None:
        """Drop the state of a robot that left the fleet; the maintenance history stays."""
        self.store.forget(robot_id)
        for table in (
            self.assessments, self.score_history, self.active_anomalies,
            self.recommendations, self._held_signals,
        ):
            table.pop(robot_id, None)  # type: ignore[attr-defined]
        self._in_maintenance.discard(robot_id)
        self._scheduled = [job for job in self._scheduled if job["robot_id"] != robot_id]

    def robot_status(self, robot_id: str) -> HealthStatus:
        a = self.assessments.get(robot_id)
        return HealthStatus.HEALTHY if a is None else a.status

    def is_in_maintenance(self, robot_id: str) -> bool:
        if self.maintenance_manager is not None:
            return self.maintenance_manager.is_in_maintenance(robot_id)
        return robot_id in self._in_maintenance

    def schedule_maintenance(
        self, robot_id: str, task_type: str, note: str, timestamp: float
    ) -> dict[str, Any]:
        if self.maintenance_manager is not None:
            return self.maintenance_manager.schedule_service(robot_id, task_type, note, timestamp)
        self._seq += 1
        job = {
            "job_id": f"MNT-{self._seq:04d}",
            "robot_id": robot_id,
            "task_type": task_type.strip() or "preventive_inspection",
            "note": note.strip() or "Scheduled maintenance",
            "status": "SCHEDULED",
            "created_at": round(timestamp, 2),
        }
        self._scheduled.append(job)
        if len(self._scheduled) > _MAX_SCHEDULED_JOBS:
            done = next((i for i, j in enumerate(self._scheduled) if j["status"] == "COMPLETED"), 0)
            del self._scheduled[done]
        self._history.appendleft({
            "event_id": job["job_id"],
            "robot_id": robot_id,
            "kind": "MAINTENANCE_SCHEDULED",
            "detail": f"{job['task_type']}: {job['note']}",
            "sim_time": round(timestamp, 2),
            "ts": round(time.time(), 2),
        })
        return job

    def start_maintenance(self, robot_id: str, timestamp: float) -> dict[str, Any]:
        if self.maintenance_manager is not None:
            return self.maintenance_manager.start_maintenance(robot_id, timestamp)
        if robot_id in self._in_maintenance:
            raise ValueError(f"robot {robot_id!r} is already in maintenance")
        self._in_maintenance.add(robot_id)
        self._seq += 1
        entry = {
            "event_id": f"MNT-{self._seq:04d}",
            "robot_id": robot_id,
            "kind": "MAINTENANCE_START",
            "detail": "Robot pulled from new dispatch for maintenance inspection",
            "sim_time": round(timestamp, 2),
            "ts": round(time.time(), 2),
        }
        self._history.appendleft(entry)
        return {"robot_id": robot_id, "in_maintenance": True, "event": entry}

    def complete_maintenance(self, robot_id: str, timestamp: float) -> dict[str, Any]:
        if self.maintenance_manager is not None:
            return self.maintenance_manager.complete_maintenance(robot_id, timestamp)
        if robot_id not in self._in_maintenance:
            raise ValueError(f"robot {robot_id!r} is not in maintenance")
        self._in_maintenance.discard(robot_id)
        for job in self._scheduled:
            if job["robot_id"] == robot_id and job["status"] == "SCHEDULED":
                job["status"] = "COMPLETED"
        self._seq += 1
        entry = {
            "event_id": f"MNT-{self._seq:04d}",
            "robot_id": robot_id,
            "kind": "MAINTENANCE_COMPLETE",
            "detail": "Maintenance completed; telemetry verification required before full return",
            "sim_time": round(timestamp, 2),
            "ts": round(time.time(), 2),
        }
        self._history.appendleft(entry)
        return {"robot_id": robot_id, "in_maintenance": False, "event": entry}

    def snapshot(self, robot_ids: Sequence[str] | None = None) -> dict[str, Any]:
        ids = sorted(robot_ids) if robot_ids is not None else sorted(
            set(self.assessments) | set(self._in_maintenance) | set(self.store.robot_ids())
        )
        robots_view: list[dict[str, Any]] = []
        all_anomalies: list[dict[str, Any]] = []
        all_recs: list[dict[str, Any]] = []
        counts = {s.value: 0 for s in HealthStatus}
        scores: list[float] = []

        for rid in ids:
            assessment = self.assessments.get(rid)
            latest = self.store.latest(rid)
            anomalies = self.active_anomalies.get(rid, [])
            recs = self.recommendations.get(rid, [])
            status_val = assessment.status.value if assessment is not None else HealthStatus.HEALTHY.value
            counts[status_val] = counts.get(status_val, 0) + 1
            if assessment is not None:
                scores.append(assessment.score)
            all_anomalies.extend(a.to_dict() for a in anomalies)
            all_recs.extend(r.to_dict() for r in recs)
            robots_view.append({
                "robot_id": rid,
                "score": assessment.score if assessment is not None else None,
                "status": status_val,
                "confidence": assessment.confidence if assessment is not None else 0.0,
                "simulated_data": assessment.simulated_data if assessment is not None else True,
                "data_origin": assessment.data_origin if assessment is not None else "unknown",
                "in_maintenance": self.is_in_maintenance(rid),
                "reasons": list(assessment.reasons) if assessment is not None else ["no telemetry ingested"],
                "missing_signals": list(assessment.missing_signals) if assessment is not None else [],
                "latest_sample": None if latest is None else latest.to_dict(),
                "score_history": list(self.score_history.get(rid, ()))[-30:],
                "anomaly_count": len(anomalies),
            })

        scheduled = (
            list(reversed(self.maintenance_manager.scheduled[-25:]))
            if self.maintenance_manager is not None
            else list(reversed(self._scheduled[-25:]))
        )
        history = (
            list(self.maintenance_manager.history)[:30]
            if self.maintenance_manager is not None
            else list(self._history)[:30]
        )
        avg_score = round(sum(scores) / len(scores), 1) if scores else None
        avg_score_us = (
            round(sum(self._scoring_latencies_us) / len(self._scoring_latencies_us), 2)
            if self._scoring_latencies_us
            else 0.0
        )
        avg_anom_us = (
            round(sum(self._anomaly_latencies_us) / len(self._anomaly_latencies_us), 2)
            if self._anomaly_latencies_us
            else 0.0
        )
        return {
            "disclaimer": "Telemetry may include simulated or unverified signals; not certified hardware diagnostics.",
            "policy": self.policy.to_dict(),
            "summary": {
                "tracked_robots": len(scores),
                "avg_health_score": avg_score,
                "healthy_count": counts[HealthStatus.HEALTHY.value],
                "warning_count": counts[HealthStatus.WARNING.value],
                "degraded_count": counts[HealthStatus.DEGRADED.value],
                "critical_count": counts[HealthStatus.CRITICAL.value],
                "in_maintenance_count": sum(1 for rid in ids if self.is_in_maintenance(rid)),
                "active_anomalies": len(all_anomalies),
                "open_recommendations": len(all_recs),
                "avg_scoring_latency_us": avg_score_us,
                "avg_anomaly_latency_us": avg_anom_us,
            },
            "robots": robots_view,
            "anomalies": all_anomalies,
            "recommendations": all_recs,
            "scheduled": scheduled,
            "history": history,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy": self.policy.to_dict(),
            "store": self.store.to_dict(),
            "assessments": {rid: a.to_dict() for rid, a in sorted(self.assessments.items())},
            "score_history": {rid: list(buf) for rid, buf in sorted(self.score_history.items())},
            "active_anomalies": {
                rid: [a.to_dict() for a in alerts]
                for rid, alerts in sorted(self.active_anomalies.items())
            },
            "recommendations": {
                rid: [r.to_dict() for r in recs]
                for rid, recs in sorted(self.recommendations.items())
            },
            "scheduled": list(self._scheduled),
            "history": list(self._history),
            "in_maintenance": sorted(self._in_maintenance),
            "held_signals": {rid: dict(v) for rid, v in sorted(self._held_signals.items())},
            "seq": self._seq,
        }

    def load_dict(self, data: Mapping[str, Any] | None) -> None:
        if not data:
            return
        if "policy" in data:
            self.policy = HealthPolicyConfig.from_dict(data.get("policy"))
        self.store.load_dict(data.get("store"))
        self.assessments.clear()
        for rid, raw in (data.get("assessments") or {}).items():
            self.assessments[str(rid)] = HealthAssessment(
                robot_id=str(raw["robot_id"]),
                timestamp=float(raw["timestamp"]),
                score=float(raw["score"]),
                status=HealthStatus(str(raw["status"])),
                confidence=float(raw.get("confidence", 0.0)),
                simulated_data=bool(raw.get("simulated_data", True)),
                data_origin=str(raw.get("data_origin", "unknown")),
                factor_scores={str(k): float(v) for k, v in (raw.get("factor_scores") or {}).items()},
                deductions={str(k): float(v) for k, v in (raw.get("deductions") or {}).items()},
                missing_signals=tuple(str(s) for s in (raw.get("missing_signals") or ())),
                reasons=tuple(str(r) for r in (raw.get("reasons") or ())),
            )
        self.score_history.clear()
        for rid, items in (data.get("score_history") or {}).items():
            self.score_history[str(rid)] = deque(
                list(items), maxlen=self.policy.max_samples_per_robot
            )
        self.active_anomalies = {
            str(rid): [AnomalyAlert.from_dict(a) for a in alerts]
            for rid, alerts in (data.get("active_anomalies") or {}).items()
        }
        self.recommendations = {
            str(rid): [MaintenanceRecommendation.from_dict(r) for r in recs]
            for rid, recs in (data.get("recommendations") or {}).items()
        }
        self._scheduled = list(data.get("scheduled") or [])
        self._history = deque(list(data.get("history") or []), maxlen=120)
        self._in_maintenance = set(str(r) for r in (data.get("in_maintenance") or ()))
        self._held_signals = {
            str(rid): {str(k): v for k, v in signals.items()}
            for rid, signals in (data.get("held_signals") or {}).items()
        }
        self._seq = int(data.get("seq", 0))
