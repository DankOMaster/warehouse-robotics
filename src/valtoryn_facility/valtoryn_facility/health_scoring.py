"""Configurable normalized robot health scoring engine (0-100).

Evaluates only telemetry signals that are actually present, renormalizing
weights across available signals so missing sensors reduce ``confidence``
rather than fabricating a false critical score. Every assessment carries
``simulated_data`` so downstream dashboards and operators never confuse
synthetic or model-derived scores with certified hardware diagnostics.
"""
from __future__ import annotations

import enum
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .health_telemetry import TELEMETRY_SIGNALS, RobotHealthSample


class HealthStatus(str, enum.Enum):
    """Normalized health band derived from score and critical overrides."""

    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    DEGRADED = "DEGRADED"
    CRITICAL = "CRITICAL"


def _pos_float(value: float, name: str, *, allow_zero: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name!r} must be a finite number")
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or (not allow_zero and num == 0.0):
        raise ValueError(f"{name!r} must be finite and {'>= 0' if allow_zero else '> 0'}")
    return num


@dataclass(frozen=True)
class HealthThresholds:
    """Configurable thresholds for health scoring and status classification."""

    healthy_min: float = 80.0
    warning_min: float = 60.0
    degraded_min: float = 40.0
    battery_pct_warn: float = 35.0
    battery_pct_critical: float = 15.0
    battery_voltage_nominal_v: float = 24.0
    battery_voltage_min_v: float = 20.0
    motor_temp_warn_c: float = 55.0
    motor_temp_critical_c: float = 75.0
    motor_current_warn_a: float = 12.0
    motor_current_critical_a: float = 22.0
    cpu_warn_pct: float = 75.0
    cpu_critical_pct: float = 95.0
    memory_warn_pct: float = 75.0
    memory_critical_pct: float = 95.0
    nav_failures_warn: int = 2
    nav_failures_critical: int = 5
    loc_quality_warn: float = 0.70
    loc_quality_critical: float = 0.35
    comm_latency_warn_ms: float = 250.0
    comm_latency_critical_ms: float = 1200.0
    charging_cycles_warn: float = 500.0
    charging_cycles_critical: float = 1500.0

    def __post_init__(self) -> None:
        if not (0.0 <= self.degraded_min < self.warning_min < self.healthy_min <= 100.0):
            raise ValueError("thresholds must satisfy 0 <= degraded_min < warning_min < healthy_min <= 100")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> HealthThresholds:
        if not data:
            return cls()
        known = {f.name: data[f.name] for f in cls.__dataclass_fields__.values() if f.name in data}
        return cls(**known)


@dataclass(frozen=True)
class HealthWeights:
    """Relative weight assigned to each telemetry signal during scoring."""

    battery_pct: float = 0.16
    battery_voltage_v: float = 0.08
    charging_cycles: float = 0.04
    motor_temp_c: float = 0.14
    motor_current_a: float = 0.06
    cpu_utilization_pct: float = 0.07
    memory_utilization_pct: float = 0.06
    nav_failure_count: float = 0.14
    localization_quality: float = 0.10
    sensor_status: float = 0.08
    comm_latency_ms: float = 0.07

    def __post_init__(self) -> None:
        total = 0.0
        for name, val in asdict(self).items():
            total += _pos_float(val, name)
        if total <= 0.0:
            raise ValueError("at least one health scoring weight must be > 0")

    def as_map(self) -> dict[str, float]:
        return asdict(self)

    def to_dict(self) -> dict[str, float]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> HealthWeights:
        if not data:
            return cls()
        known = {f.name: float(data[f.name]) for f in cls.__dataclass_fields__.values() if f.name in data}
        return cls(**known)


@dataclass(frozen=True)
class HealthAssessment:
    """Normalized health score, classification, and human-readable explanation."""

    robot_id: str
    timestamp: float
    score: float
    status: HealthStatus
    confidence: float
    simulated_data: bool
    data_origin: str
    factor_scores: dict[str, float] = field(default_factory=dict)
    deductions: dict[str, float] = field(default_factory=dict)
    missing_signals: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "timestamp": round(self.timestamp, 3),
            "score": round(self.score, 2),
            "status": self.status.value,
            "confidence": round(self.confidence, 3),
            "simulated_data": self.simulated_data,
            "data_origin": self.data_origin,
            "factor_scores": {k: round(v, 2) for k, v in sorted(self.factor_scores.items())},
            "deductions": {k: round(v, 2) for k, v in sorted(self.deductions.items())},
            "missing_signals": list(self.missing_signals),
            "reasons": list(self.reasons),
        }


def _ramp_high_bad(value: float, warn: float, critical: float) -> float:
    """Return 0..100 score where values <= warn are 100 and >= critical are 0."""
    if value <= warn:
        return 100.0
    if value >= critical:
        return 0.0
    span = max(1e-6, critical - warn)
    return 100.0 * (1.0 - (value - warn) / span)


def _ramp_low_bad(value: float, warn: float, critical: float) -> float:
    """Return 0..100 score where values >= warn are 100 and <= critical are 0."""
    if value >= warn:
        return 100.0
    if value <= critical:
        return 0.0
    span = max(1e-6, warn - critical)
    return 100.0 * (value - critical) / span


_SENSOR_SCORES = {
    "OK": 100.0,
    "UNKNOWN": 70.0,
    "WARN": 65.0,
    "DEGRADED": 40.0,
    "STALE": 25.0,
    "ERROR": 5.0,
}


def compute_health_score(
    sample: RobotHealthSample,
    *,
    weights: HealthWeights | None = None,
    thresholds: HealthThresholds | None = None,
) -> HealthAssessment:
    """Compute a deterministic 0-100 health score and explanation for ``sample``."""
    w = weights or HealthWeights()
    th = thresholds or HealthThresholds()
    wmap = w.as_map()

    factor_scores: dict[str, float] = {}
    reasons: list[str] = []
    critical_triggers: list[str] = []

    if sample.battery_pct is not None:
        s = _ramp_low_bad(sample.battery_pct, th.battery_pct_warn, th.battery_pct_critical)
        factor_scores["battery_pct"] = s
        if sample.battery_pct <= th.battery_pct_critical:
            critical_triggers.append(f"battery critically low ({sample.battery_pct:.1f}%)")
        elif sample.battery_pct < th.battery_pct_warn:
            reasons.append(f"battery low ({sample.battery_pct:.1f}% < {th.battery_pct_warn:.0f}%)")

    if sample.battery_voltage_v is not None:
        s = _ramp_low_bad(sample.battery_voltage_v, th.battery_voltage_nominal_v, th.battery_voltage_min_v)
        factor_scores["battery_voltage_v"] = s
        if sample.battery_voltage_v <= th.battery_voltage_min_v:
            reasons.append(f"battery voltage at minimum ({sample.battery_voltage_v:.2f}V)")

    if sample.charging_cycles is not None:
        s = _ramp_high_bad(sample.charging_cycles, th.charging_cycles_warn, th.charging_cycles_critical)
        factor_scores["charging_cycles"] = s
        if sample.charging_cycles > th.charging_cycles_warn:
            reasons.append(f"elevated charging cycles ({sample.charging_cycles:.0f})")

    if sample.motor_temp_c is not None:
        s = _ramp_high_bad(sample.motor_temp_c, th.motor_temp_warn_c, th.motor_temp_critical_c)
        factor_scores["motor_temp_c"] = s
        if sample.motor_temp_c >= th.motor_temp_critical_c:
            critical_triggers.append(f"motor temperature critical ({sample.motor_temp_c:.1f}C)")
        elif sample.motor_temp_c > th.motor_temp_warn_c:
            reasons.append(f"motor temperature elevated ({sample.motor_temp_c:.1f}C)")

    if sample.motor_current_a is not None:
        s = _ramp_high_bad(sample.motor_current_a, th.motor_current_warn_a, th.motor_current_critical_a)
        factor_scores["motor_current_a"] = s
        if sample.motor_current_a > th.motor_current_warn_a:
            reasons.append(f"motor current elevated ({sample.motor_current_a:.1f}A)")

    if sample.cpu_utilization_pct is not None:
        s = _ramp_high_bad(sample.cpu_utilization_pct, th.cpu_warn_pct, th.cpu_critical_pct)
        factor_scores["cpu_utilization_pct"] = s
        if sample.cpu_utilization_pct > th.cpu_warn_pct:
            reasons.append(f"high CPU load ({sample.cpu_utilization_pct:.1f}%)")

    if sample.memory_utilization_pct is not None:
        s = _ramp_high_bad(sample.memory_utilization_pct, th.memory_warn_pct, th.memory_critical_pct)
        factor_scores["memory_utilization_pct"] = s
        if sample.memory_utilization_pct > th.memory_warn_pct:
            reasons.append(f"high memory usage ({sample.memory_utilization_pct:.1f}%)")

    if sample.nav_failure_count is not None:
        s = _ramp_high_bad(float(sample.nav_failure_count), float(th.nav_failures_warn), float(th.nav_failures_critical))
        factor_scores["nav_failure_count"] = s
        if sample.nav_failure_count >= th.nav_failures_critical:
            critical_triggers.append(f"repeated navigation failures ({sample.nav_failure_count})")
        elif sample.nav_failure_count > th.nav_failures_warn:
            reasons.append(f"navigation failures rising ({sample.nav_failure_count})")

    if sample.localization_quality is not None:
        s = _ramp_low_bad(sample.localization_quality, th.loc_quality_warn, th.loc_quality_critical)
        factor_scores["localization_quality"] = s
        if sample.localization_quality <= th.loc_quality_critical:
            critical_triggers.append(f"localization quality critical ({sample.localization_quality:.2f})")
        elif sample.localization_quality < th.loc_quality_warn:
            reasons.append(f"localization quality degraded ({sample.localization_quality:.2f})")

    if sample.sensor_status is not None:
        s = _SENSOR_SCORES.get(sample.sensor_status, 70.0)
        factor_scores["sensor_status"] = s
        if sample.sensor_status == "ERROR":
            critical_triggers.append("sensor status ERROR")
        elif sample.sensor_status in ("DEGRADED", "STALE", "WARN"):
            reasons.append(f"sensor status {sample.sensor_status}")

    if sample.comm_latency_ms is not None:
        s = _ramp_high_bad(sample.comm_latency_ms, th.comm_latency_warn_ms, th.comm_latency_critical_ms)
        factor_scores["comm_latency_ms"] = s
        if sample.comm_latency_ms >= th.comm_latency_critical_ms:
            critical_triggers.append(f"communication latency critical ({sample.comm_latency_ms:.0f}ms)")
        elif sample.comm_latency_ms > th.comm_latency_warn_ms:
            reasons.append(f"communication latency elevated ({sample.comm_latency_ms:.0f}ms)")

    total_weight = sum(wmap[k] for k in factor_scores if k in wmap)
    all_weight = sum(wmap.values())
    missing = sample.missing_signals()

    if total_weight <= 0.0:
        score = 100.0
        deductions: dict[str, float] = {}
        confidence = 0.0
        reasons.append("no scored telemetry signals present; confidence is 0.0")
    else:
        weighted_sum = sum(factor_scores[k] * wmap[k] for k in factor_scores)
        score = max(0.0, min(100.0, weighted_sum / total_weight))
        deductions = {
            k: round((100.0 - factor_scores[k]) * (wmap[k] / total_weight), 2)
            for k in factor_scores
            if factor_scores[k] < 99.99
        }
        confidence = max(0.0, min(1.0, total_weight / max(1e-6, all_weight)))

    reasons = list(critical_triggers) + reasons
    if critical_triggers and score >= th.degraded_min:
        # Cap score into DEGRADED/CRITICAL when a critical override triggers.
        score = min(score, max(0.0, th.degraded_min - 5.0))
    if not reasons:
        if missing and len(missing) >= len(TELEMETRY_SIGNALS) // 2:
            reasons.append("available telemetry nominal; several signals missing")
        else:
            reasons.append("all reported telemetry within nominal bounds")

    if score < th.degraded_min or critical_triggers:
        status = HealthStatus.CRITICAL
    elif score < th.warning_min:
        status = HealthStatus.DEGRADED
    elif score < th.healthy_min:
        status = HealthStatus.WARNING
    else:
        status = HealthStatus.HEALTHY

    return HealthAssessment(
        robot_id=sample.robot_id,
        timestamp=sample.timestamp,
        score=round(score, 2),
        status=status,
        confidence=round(confidence, 3),
        simulated_data=sample.is_simulated,
        data_origin=sample.data_origin,
        factor_scores=factor_scores,
        deductions=deductions,
        missing_signals=missing,
        reasons=tuple(reasons),
    )
