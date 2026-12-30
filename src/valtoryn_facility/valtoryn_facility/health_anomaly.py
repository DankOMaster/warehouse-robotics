"""Modular predictive anomaly detection for warehouse robot health telemetry.

Defines a small ``AnomalyDetector`` protocol so learned or ML-based detectors
can be plugged in alongside the deterministic ``StatisticalAnomalyDetector``
without altering the coordinator or recommendation engine. Every alert records
concrete numerical ``evidence`` and flags whether the underlying signal is
simulated.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from .health_telemetry import HealthTelemetryStore, RobotHealthSample

ANOMALY_BATTERY_DISCHARGE = "ABNORMAL_BATTERY_DISCHARGE"
ANOMALY_NAV_FAILURES = "REPEATED_NAV_FAILURES"
ANOMALY_MOTOR_OVERTEMP = "HIGH_MOTOR_TEMPERATURE"
ANOMALY_SENSOR_DEGRADATION = "SENSOR_DEGRADATION"
ANOMALY_COMM_INSTABILITY = "COMMUNICATION_INSTABILITY"
ANOMALY_PERFORMANCE_DROP = "PERFORMANCE_DETERIORATION"


@dataclass(frozen=True)
class AnomalyAlert:
    """One detected anomaly backed by observable telemetry evidence."""

    robot_id: str
    kind: str
    severity: str  # "WARNING" | "DEGRADED" | "CRITICAL"
    evidence: str
    timestamp: float
    confidence: float
    simulated: bool
    detector: str = "statistical"
    metrics: dict[str, float | str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AnomalyAlert:
        return cls(
            robot_id=str(data["robot_id"]),
            kind=str(data["kind"]),
            severity=str(data["severity"]),
            evidence=str(data["evidence"]),
            timestamp=float(data["timestamp"]),
            confidence=float(data.get("confidence", 0.5)),
            simulated=bool(data.get("simulated", True)),
            detector=str(data.get("detector", "statistical")),
            metrics=dict(data.get("metrics") or {}),
        )


class AnomalyDetector(Protocol):
    """Pluggable interface for rule-based, statistical, or future ML detectors."""

    name: str

    def evaluate(
        self,
        robot_id: str,
        sample: RobotHealthSample,
        store: HealthTelemetryStore,
    ) -> list[AnomalyAlert]:
        """Analyze ``sample`` in context of ``store`` and return active alerts."""
        ...


@dataclass(frozen=True)
class AnomalyConfig:
    """Configurable thresholds for ``StatisticalAnomalyDetector``."""

    battery_discharge_slope_warn: float = -0.35  # pct per second
    battery_discharge_slope_crit: float = -0.80
    nav_failure_warn: int = 2
    nav_failure_crit: int = 4
    motor_temp_warn_c: float = 60.0
    motor_temp_crit_c: float = 75.0
    motor_temp_slope_warn: float = 0.25  # C per second
    loc_quality_warn: float = 0.65
    loc_quality_crit: float = 0.35
    comm_latency_warn_ms: float = 300.0
    comm_latency_crit_ms: float = 1000.0
    comm_zscore_warn: float = 2.5
    cpu_warn_pct: float = 82.0
    mem_warn_pct: float = 85.0
    perf_zscore_warn: float = 2.5
    window_size: int = 8
    min_baseline_samples: int = 4


def _zscore(values: list[float], latest: float) -> float | None:
    if len(values) < 2:
        return None
    mean = sum(values) / float(len(values))
    var = sum((v - mean) ** 2 for v in values) / float(len(values))
    std = math.sqrt(var)
    if std <= 1e-6:
        return None
    return (latest - mean) / std


class StatisticalAnomalyDetector:
    """Deterministic detector using rules, moving averages, z-scores, and slopes."""

    name = "statistical"

    def __init__(self, config: AnomalyConfig | None = None) -> None:
        self.config = config or AnomalyConfig()

    def evaluate(
        self,
        robot_id: str,
        sample: RobotHealthSample,
        store: HealthTelemetryStore,
    ) -> list[AnomalyAlert]:
        cfg = self.config
        alerts: list[AnomalyAlert] = []
        sim = sample.is_simulated
        ts = sample.timestamp

        # 1. Abnormal battery discharge (slope or sharp drop vs moving average).
        batt_pts = store.series(robot_id, "battery_pct", window=cfg.window_size)
        if sample.battery_pct is not None and len(batt_pts) >= 2:
            slope = store.linear_slope(robot_id, "battery_pct", window=cfg.window_size)
            prior_vals = [v for _t, v in batt_pts[:-1]]
            avg_prior = sum(prior_vals) / float(len(prior_vals))
            drop = avg_prior - sample.battery_pct
            if slope is not None and slope <= cfg.battery_discharge_slope_warn:
                sev = "CRITICAL" if slope <= cfg.battery_discharge_slope_crit else "DEGRADED"
                conf = 0.85 if len(batt_pts) >= 4 else 0.65
                alerts.append(
                    AnomalyAlert(
                        robot_id=robot_id,
                        kind=ANOMALY_BATTERY_DISCHARGE,
                        severity=sev,
                        evidence=(
                            f"battery discharge slope {slope:.3f}%/s "
                            f"(drop {drop:.1f}% vs moving avg {avg_prior:.1f}%)"
                        ),
                        timestamp=ts,
                        confidence=conf,
                        simulated=sim,
                        metrics={
                            "slope_pct_per_s": round(slope, 4),
                            "battery_pct": round(sample.battery_pct, 2),
                            "moving_avg_pct": round(avg_prior, 2),
                        },
                    )
                )

        # 2. Repeated navigation failures (count or upward delta).
        if sample.nav_failure_count is not None and sample.nav_failure_count >= cfg.nav_failure_warn:
            nav_pts = store.series(robot_id, "nav_failure_count", window=cfg.window_size)
            delta = (nav_pts[-1][1] - nav_pts[0][1]) if len(nav_pts) >= 2 else float(sample.nav_failure_count)
            sev = "CRITICAL" if sample.nav_failure_count >= cfg.nav_failure_crit else "DEGRADED"
            alerts.append(
                AnomalyAlert(
                    robot_id=robot_id,
                    kind=ANOMALY_NAV_FAILURES,
                    severity=sev,
                    evidence=(
                        f"nav_failure_count={sample.nav_failure_count} "
                        f"(+{delta:.0f} across last {max(1, len(nav_pts))} samples)"
                    ),
                    timestamp=ts,
                    confidence=0.9 if delta > 0 else 0.75,
                    simulated=sim,
                    metrics={
                        "nav_failure_count": sample.nav_failure_count,
                        "window_delta": round(delta, 1),
                    },
                )
            )

        # 3. Persistent high motor temperature or rising thermal trend.
        if sample.motor_temp_c is not None:
            temp_avg = store.moving_average(robot_id, "motor_temp_c", window=min(4, cfg.window_size))
            temp_slope = store.linear_slope(robot_id, "motor_temp_c", window=cfg.window_size)
            persistent_high = sample.motor_temp_c >= cfg.motor_temp_warn_c and (
                temp_avg is not None and temp_avg >= cfg.motor_temp_warn_c - 3.0
            )
            rising_fast = (
                temp_slope is not None
                and temp_slope >= cfg.motor_temp_slope_warn
                and sample.motor_temp_c >= cfg.motor_temp_warn_c - 10.0
            )
            if persistent_high or rising_fast or sample.motor_temp_c >= cfg.motor_temp_crit_c:
                sev = "CRITICAL" if sample.motor_temp_c >= cfg.motor_temp_crit_c else "DEGRADED"
                slope_txt = "n/a" if temp_slope is None else f"{temp_slope:+.3f}C/s"
                alerts.append(
                    AnomalyAlert(
                        robot_id=robot_id,
                        kind=ANOMALY_MOTOR_OVERTEMP,
                        severity=sev,
                        evidence=(
                            f"motor temp {sample.motor_temp_c:.1f}C "
                            f"(moving avg {temp_avg or sample.motor_temp_c:.1f}C, trend {slope_txt})"
                        ),
                        timestamp=ts,
                        confidence=0.88 if persistent_high or sample.motor_temp_c >= cfg.motor_temp_crit_c else 0.70,
                        simulated=sim,
                        metrics={
                            "motor_temp_c": round(sample.motor_temp_c, 2),
                            "moving_avg_c": round(temp_avg or sample.motor_temp_c, 2),
                            "slope_c_per_s": 0.0 if temp_slope is None else round(temp_slope, 4),
                        },
                    )
                )

        # 4. Sensor degradation (sensor status or localization quality deterioration).
        sensor_bad = sample.sensor_status in ("WARN", "DEGRADED", "STALE", "ERROR")
        loc_bad = sample.localization_quality is not None and sample.localization_quality < cfg.loc_quality_warn
        if sensor_bad or loc_bad:
            if sample.sensor_status == "ERROR" or (
                sample.localization_quality is not None and sample.localization_quality <= cfg.loc_quality_crit
            ):
                sev = "CRITICAL"
            elif sample.sensor_status in ("DEGRADED", "STALE") or loc_bad:
                sev = "DEGRADED"
            else:
                sev = "WARNING"
            parts: list[str] = []
            metrics: dict[str, float | str] = {}
            if sensor_bad and sample.sensor_status is not None:
                parts.append(f"sensor_status={sample.sensor_status}")
                metrics["sensor_status"] = sample.sensor_status
            if sample.localization_quality is not None:
                parts.append(f"localization_quality={sample.localization_quality:.2f}")
                metrics["localization_quality"] = round(sample.localization_quality, 3)
            alerts.append(
                AnomalyAlert(
                    robot_id=robot_id,
                    kind=ANOMALY_SENSOR_DEGRADATION,
                    severity=sev,
                    evidence=", ".join(parts),
                    timestamp=ts,
                    confidence=0.85 if sample.sensor_status == "ERROR" or loc_bad else 0.70,
                    simulated=sim,
                    metrics=metrics,
                )
            )

        # 5. Communication instability (threshold or statistical z-score spike).
        if sample.comm_latency_ms is not None:
            comm_pts = [v for _t, v in store.series(robot_id, "comm_latency_ms", window=cfg.window_size)]
            prior_comm = comm_pts[:-1]
            z = _zscore(prior_comm, sample.comm_latency_ms) if len(prior_comm) >= cfg.min_baseline_samples else None
            over_thresh = sample.comm_latency_ms >= cfg.comm_latency_warn_ms
            over_z = z is not None and z >= cfg.comm_zscore_warn and sample.comm_latency_ms >= 150.0
            if over_thresh or over_z:
                sev = "CRITICAL" if sample.comm_latency_ms >= cfg.comm_latency_crit_ms else "DEGRADED"
                z_txt = "n/a" if z is None else f"{z:.2f}"
                alerts.append(
                    AnomalyAlert(
                        robot_id=robot_id,
                        kind=ANOMALY_COMM_INSTABILITY,
                        severity=sev,
                        evidence=f"comm latency {sample.comm_latency_ms:.0f}ms (z={z_txt})",
                        timestamp=ts,
                        confidence=0.85 if over_thresh else 0.72,
                        simulated=sim,
                        metrics={
                            "comm_latency_ms": round(sample.comm_latency_ms, 2),
                            "zscore": 0.0 if z is None else round(z, 3),
                        },
                    )
                )

        # 6. Unexpected compute performance deterioration (CPU/memory threshold or spike).
        perf_notes: list[str] = []
        perf_metrics: dict[str, float | str] = {}
        perf_sev = "WARNING"
        for sig, label, limit in (
            ("cpu_utilization_pct", "CPU", cfg.cpu_warn_pct),
            ("memory_utilization_pct", "MEM", cfg.mem_warn_pct),
        ):
            val = getattr(sample, sig)
            if val is None:
                continue
            pts = [v for _t, v in store.series(robot_id, sig, window=cfg.window_size)]
            prior = pts[:-1]
            z = _zscore(prior, val) if len(prior) >= cfg.min_baseline_samples else None
            if val >= limit or (z is not None and z >= cfg.perf_zscore_warn and val >= 60.0):
                z_txt = "n/a" if z is None else f", z={z:.2f}"
                perf_notes.append(f"{label} {val:.1f}%{z_txt}")
                perf_metrics[sig] = round(val, 2)
                if val >= 95.0:
                    perf_sev = "CRITICAL"
                elif val >= limit and perf_sev != "CRITICAL":
                    perf_sev = "DEGRADED"
        if perf_notes:
            alerts.append(
                AnomalyAlert(
                    robot_id=robot_id,
                    kind=ANOMALY_PERFORMANCE_DROP,
                    severity=perf_sev,
                    evidence="; ".join(perf_notes),
                    timestamp=ts,
                    confidence=0.78 if perf_sev != "WARNING" else 0.65,
                    simulated=sim,
                    metrics=perf_metrics,
                )
            )

        return alerts
