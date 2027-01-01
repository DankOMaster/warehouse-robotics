"""Unified robot health classification, statistical anomaly checks, and incident RCA.

Complements ``health_scoring.py``, ``health_anomaly.py``, ``reliability_alerts.py``,
and ``reliability_intelligence.py`` without duplicating telemetry storage or alerts.
Every output is deterministic, explainable, and distinguishes candidate contributing
factors from confirmed root causes.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class UnifiedHealthState(str, Enum):
    """Canonical robot health classification."""

    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class RobotTelemetrySample:
    """Validated structured telemetry snapshot for one robot."""

    robot_id: str
    timestamp: float
    connected: bool = True
    battery_pct: float | None = None
    comms_latency_ms: float | None = None
    nav_failure_rate: float | None = None  # [0.0, 1.0]
    task_success_rate: float | None = None  # [0.0, 1.0]
    cpu_pct: float | None = None  # [0.0, 100.0]
    memory_pct: float | None = None  # [0.0, 100.0]
    error_count_window: int = 0


def validate_telemetry_sample(sample: RobotTelemetrySample) -> list[str]:
    """Return validation error strings; empty list means the sample is valid."""
    errors: list[str] = []
    if not sample.robot_id or not sample.robot_id.strip():
        errors.append("robot_id is required")
    if not math.isfinite(sample.timestamp):
        errors.append("timestamp must be finite")
    for name, val, lo, hi in (
        ("battery_pct", sample.battery_pct, 0.0, 100.0),
        ("comms_latency_ms", sample.comms_latency_ms, 0.0, 600_000.0),
        ("nav_failure_rate", sample.nav_failure_rate, 0.0, 1.0),
        ("task_success_rate", sample.task_success_rate, 0.0, 1.0),
        ("cpu_pct", sample.cpu_pct, 0.0, 100.0),
        ("memory_pct", sample.memory_pct, 0.0, 100.0),
    ):
        if val is None:
            continue
        if isinstance(val, bool) or not math.isfinite(val) or not (lo <= float(val) <= hi):
            errors.append(f"{name} must be finite and in [{lo}, {hi}], got {val!r}")
    if isinstance(sample.error_count_window, bool) or sample.error_count_window < 0:
        errors.append("error_count_window must be an integer >= 0")
    return errors


def _load_score(pct: float) -> float:
    """100 up to 75 % load, then down to 0 at 95 %; a busy computer is not a fault."""
    return round(max(0.0, min(100.0, (95.0 - pct) * 5.0)), 1)


def evaluate_robot_health(sample: RobotTelemetrySample) -> dict[str, Any]:
    """Deterministically classify robot health with per-component explanations."""
    errors = validate_telemetry_sample(sample)
    if errors:
        raise ValueError(f"invalid telemetry sample: {'; '.join(errors)}")
    if not sample.connected:
        return {
            "robot_id": sample.robot_id,
            "state": UnifiedHealthState.OFFLINE.value,
            "score": 0.0,
            "components": {"connectivity": 0.0},
            "reasons": ["robot is disconnected / offline"],
        }

    has_measurement = any(
        val is not None
        for val in (
            sample.battery_pct,
            sample.comms_latency_ms,
            sample.nav_failure_rate,
            sample.task_success_rate,
            sample.cpu_pct,
            sample.memory_pct,
        )
    ) or sample.error_count_window > 0
    if not has_measurement:
        return {
            "robot_id": sample.robot_id,
            "state": UnifiedHealthState.UNKNOWN.value,
            "score": None,
            "components": {},
            "reasons": ["insufficient telemetry data (no measurements)"],
        }

    # Normalize weights over measured signals so absent optional telemetry does not penalize healthy robots.
    components: dict[str, float] = {}
    weights: dict[str, float] = {}
    reasons: list[str] = []

    if sample.comms_latency_ms is not None:
        lat = sample.comms_latency_ms
        score = max(0.0, min(100.0, 100.0 - max(0.0, lat - 100.0) * 0.1))
        components["communication"] = round(score, 1)
        weights["communication"] = 0.25
        if lat >= 500.0:
            reasons.append(f"high comms latency ({lat:.0f} ms)")

    if sample.battery_pct is not None:
        components["battery"] = round(float(sample.battery_pct), 1)
        weights["battery"] = 0.20
        if sample.battery_pct <= 15.0:
            reasons.append(f"critical battery ({sample.battery_pct:.1f}%)")
        elif sample.battery_pct <= 25.0:
            reasons.append(f"low battery ({sample.battery_pct:.1f}%)")

    if sample.nav_failure_rate is not None:
        components["navigation"] = round((1.0 - sample.nav_failure_rate) * 100.0, 1)
        weights["navigation"] = 0.25
        if sample.nav_failure_rate >= 0.60:
            reasons.append(f"critical nav failure rate ({sample.nav_failure_rate:.0%})")
        elif sample.nav_failure_rate >= 0.30:
            reasons.append(f"elevated nav failure rate ({sample.nav_failure_rate:.0%})")

    if sample.task_success_rate is not None:
        components["task_execution"] = round(sample.task_success_rate * 100.0, 1)
        weights["task_execution"] = 0.20
        if sample.task_success_rate <= 0.25:
            reasons.append(f"critical task success rate ({sample.task_success_rate:.0%})")
        elif sample.task_success_rate < 0.80:
            reasons.append(f"reduced task success rate ({sample.task_success_rate:.0%})")

    if sample.cpu_pct is not None:
        components["cpu"] = _load_score(sample.cpu_pct)
        weights["cpu"] = 0.10
        if sample.cpu_pct >= 95.0:
            reasons.append(f"critical CPU usage ({sample.cpu_pct:.1f}%)")
        elif sample.cpu_pct >= 85.0:
            reasons.append(f"high CPU usage ({sample.cpu_pct:.1f}%)")

    if sample.memory_pct is not None:
        components["memory"] = _load_score(sample.memory_pct)
        weights["memory"] = 0.10
        if sample.memory_pct >= 95.0:
            reasons.append(f"critical memory usage ({sample.memory_pct:.1f}%)")
        elif sample.memory_pct >= 85.0:
            reasons.append(f"high memory usage ({sample.memory_pct:.1f}%)")

    err_score = max(0.0, 100.0 - sample.error_count_window * 15.0)
    components["error_rate"] = round(err_score, 1)
    weights["error_rate"] = 0.10
    if sample.error_count_window >= 3:
        reasons.append(f"{sample.error_count_window} errors in window")

    total_w = sum(weights.values()) or 1.0
    overall = sum(components[k] * weights[k] for k in components) / total_w
    overall = round(max(0.0, min(100.0, overall)), 1)

    if (
        overall < 45.0
        or (sample.battery_pct is not None and sample.battery_pct <= 15.0)
        or (sample.nav_failure_rate is not None and sample.nav_failure_rate >= 0.60)
        or (sample.task_success_rate is not None and sample.task_success_rate <= 0.25)
        or (sample.cpu_pct is not None and sample.cpu_pct >= 95.0)
        or (sample.memory_pct is not None and sample.memory_pct >= 95.0)
    ):
        state = UnifiedHealthState.CRITICAL
    elif overall < 65.0 or (sample.task_success_rate is not None and sample.task_success_rate < 0.50):
        state = UnifiedHealthState.WARNING
    elif overall < 82.0:
        state = UnifiedHealthState.DEGRADED
    else:
        state = UnifiedHealthState.HEALTHY

    return {
        "robot_id": sample.robot_id,
        "state": state.value,
        "score": overall,
        "components": components,
        "reasons": reasons or ["all measured signals within nominal bounds"],
    }


def detect_statistical_anomalies(
    values: list[float],
    *,
    metric_name: str,
    z_threshold: float = 2.5,
    min_samples: int = 5,
) -> dict[str, Any]:
    """Deterministic z-score anomaly detector that refuses small-sample false alarms."""
    clean = [float(v) for v in values if not isinstance(v, bool) and math.isfinite(float(v))]
    if len(clean) < min_samples:
        return {
            "metric": metric_name,
            "data_sufficient": False,
            "sample_count": len(clean),
            "anomalies": [],
            "reason": f"need at least {min_samples} finite samples",
        }
    mean = sum(clean) / len(clean)
    variance = sum((x - mean) ** 2 for x in clean) / len(clean)
    std = math.sqrt(variance)
    if std == 0.0:
        return {
            "metric": metric_name,
            "data_sufficient": True,
            "sample_count": len(clean),
            "mean": round(mean, 4),
            "std": 0.0,
            "anomalies": [],
        }
    anomalies = []
    for idx, val in enumerate(clean):
        z = (val - mean) / std
        if abs(z) >= z_threshold:
            anomalies.append({
                "index": idx,
                "value": round(val, 4),
                "z_score": round(z, 3),
                "direction": "high" if z > 0 else "low",
            })
    return {
        "metric": metric_name,
        "data_sufficient": True,
        "sample_count": len(clean),
        "mean": round(mean, 4),
        "std": round(std, 4),
        "anomalies": anomalies,
    }


@dataclass(frozen=True)
class IncidentEvent:
    """One correlated operational event feeding root-cause candidate analysis."""

    timestamp: float
    category: str  # comms | navigation | battery | deadlock | recovery | task | state
    robot_id: str
    summary: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def correlate_incident_root_cause(
    events: list[IncidentEvent],
    *,
    incident_time: float,
    robot_id: str = "",
    window_s: float = 60.0,
) -> dict[str, Any]:
    """Correlate events preceding ``incident_time`` into evidence-backed factors.

    Never claims a candidate factor is a confirmed root cause; every factor is
    explicitly labelled ``certainty='contributing_factor_candidate'``.
    """
    relevant = [
        e
        for e in events
        if (incident_time - window_s) <= e.timestamp <= incident_time
        and (not robot_id or e.robot_id == robot_id)
    ]
    relevant.sort(key=lambda e: (e.timestamp, e.category, e.robot_id))
    by_cat: dict[str, list[IncidentEvent]] = {}
    for evt in relevant:
        by_cat.setdefault(evt.category, []).append(evt)

    # Rank categories by count and temporal proximity to incident_time.
    factors: list[dict[str, Any]] = []
    for cat, items in by_cat.items():
        latest_gap = max(0.0, incident_time - items[-1].timestamp)
        factors.append({
            "category": cat,
            "event_count": len(items),
            "earliest_t": round(items[0].timestamp, 3),
            "latest_t": round(items[-1].timestamp, 3),
            "seconds_before_incident": round(latest_gap, 3),
            "certainty": "contributing_factor_candidate",
            "evidence": [e.summary for e in items[-3:]],
        })
    factors.sort(key=lambda f: (-f["event_count"], f["seconds_before_incident"], f["category"]))
    return {
        "robot_id": robot_id or "fleet",
        "incident_time": round(incident_time, 3),
        "window_s": window_s,
        "correlated_event_count": len(relevant),
        "contributing_factors": factors,
        "note": "Candidates are derived from temporal correlation only, not confirmed physical root causes.",
    }
