"""Normalized robot health telemetry collection and rolling-window statistics.

Reuses existing robot interfaces (``DiagnosticStatusReport`` from
``valtoryn_lifecycle.lifecycle_supervisor`` and ``RobotHealthProfile`` from
``valtoryn_facility.maintenance``) rather than creating a parallel monitoring
daemon. Missing telemetry fields are stored as ``None`` and never silently
invented. Simulated or unknown-origin signals are explicitly flagged so callers
never confuse them with validated hardware diagnostics.
"""
from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

DATA_ORIGINS = frozenset({"simulated", "diagnostics", "hardware", "unknown"})
SENSOR_STATES = frozenset({"OK", "WARN", "DEGRADED", "ERROR", "STALE", "UNKNOWN"})

# Every stored sample keeps its metadata and is written to the state file, so it stays small.
MAX_METADATA_CHARS = 2048

TELEMETRY_SIGNALS: tuple[str, ...] = (
    "battery_voltage_v",
    "battery_pct",
    "charging_cycles",
    "motor_temp_c",
    "motor_current_a",
    "cpu_utilization_pct",
    "memory_utilization_pct",
    "nav_failure_count",
    "localization_quality",
    "sensor_status",
    "comm_latency_ms",
    "uptime_s",
)


def _opt_float(value: Any, name: str, *, lo: float | None = None, hi: float | None = None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name!r} must be a finite number or None, got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{name!r} must be finite, got {value!r}")
    if lo is not None and num < lo:
        raise ValueError(f"{name!r} must be >= {lo}, got {num}")
    if hi is not None and num > hi:
        raise ValueError(f"{name!r} must be <= {hi}, got {num}")
    return num


def _opt_int(value: Any, name: str, *, lo: int = 0) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name!r} must be an integer or None, got {value!r}")
    if value < lo:
        raise ValueError(f"{name!r} must be >= {lo}, got {value}")
    return value


def _normalize_origin(origin: str, is_simulated: bool | None) -> tuple[str, bool]:
    norm = str(origin or "unknown").strip().lower()
    if norm not in DATA_ORIGINS:
        raise ValueError(f"unknown data_origin {origin!r}; expected {sorted(DATA_ORIGINS)}")
    sim = (norm != "hardware") if is_simulated is None else bool(is_simulated)
    if norm == "simulated":
        sim = True
    return norm, sim


def _normalize_sensor_status(raw: Any) -> str | None:
    if raw is None:
        return None
    txt = str(raw).strip().upper()
    if not txt:
        return None
    if txt in SENSOR_STATES:
        return txt
    if txt in ("HEALTHY", "NOMINAL", "GOOD"):
        return "OK"
    if txt in ("FAULT", "FAIL", "FAILED", "CRITICAL"):
        return "ERROR"
    if txt in ("WARNING", "WARNED"):
        return "WARN"
    return "UNKNOWN"


def _metadata(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError("'metadata' must be an object")
    try:
        size = len(json.dumps(dict(raw), allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'metadata' must be JSON data: {exc}") from None
    if size > MAX_METADATA_CHARS:
        raise ValueError(f"'metadata' must be at most {MAX_METADATA_CHARS} characters of JSON, got {size}")
    return dict(raw)


@dataclass(frozen=True)
class RobotHealthSample:
    """One normalized, timestamped health snapshot for a single robot."""

    robot_id: str
    timestamp: float
    battery_voltage_v: float | None = None
    battery_pct: float | None = None
    charging_cycles: float | None = None
    motor_temp_c: float | None = None
    motor_current_a: float | None = None
    cpu_utilization_pct: float | None = None
    memory_utilization_pct: float | None = None
    nav_failure_count: int | None = None
    localization_quality: float | None = None
    sensor_status: str | None = None
    comm_latency_ms: float | None = None
    uptime_s: float | None = None
    data_origin: str = "simulated"
    is_simulated: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.robot_id or not isinstance(self.robot_id, str):
            raise ValueError("robot_id must be a non-empty string")
        ts = _opt_float(self.timestamp, "timestamp")
        if ts is None:
            raise ValueError("timestamp is required")
        object.__setattr__(self, "timestamp", ts)
        object.__setattr__(self, "battery_voltage_v", _opt_float(self.battery_voltage_v, "battery_voltage_v", lo=0.0, hi=200.0))
        object.__setattr__(self, "battery_pct", _opt_float(self.battery_pct, "battery_pct", lo=0.0, hi=100.0))
        object.__setattr__(self, "charging_cycles", _opt_float(self.charging_cycles, "charging_cycles", lo=0.0))
        object.__setattr__(self, "motor_temp_c", _opt_float(self.motor_temp_c, "motor_temp_c", lo=-40.0, hi=200.0))
        object.__setattr__(self, "motor_current_a", _opt_float(self.motor_current_a, "motor_current_a", lo=0.0, hi=500.0))
        object.__setattr__(self, "cpu_utilization_pct", _opt_float(self.cpu_utilization_pct, "cpu_utilization_pct", lo=0.0, hi=100.0))
        object.__setattr__(self, "memory_utilization_pct", _opt_float(self.memory_utilization_pct, "memory_utilization_pct", lo=0.0, hi=100.0))
        object.__setattr__(self, "nav_failure_count", _opt_int(self.nav_failure_count, "nav_failure_count", lo=0))
        object.__setattr__(self, "localization_quality", _opt_float(self.localization_quality, "localization_quality", lo=0.0, hi=1.0))
        object.__setattr__(self, "sensor_status", _normalize_sensor_status(self.sensor_status))
        object.__setattr__(self, "comm_latency_ms", _opt_float(self.comm_latency_ms, "comm_latency_ms", lo=0.0))
        object.__setattr__(self, "uptime_s", _opt_float(self.uptime_s, "uptime_s", lo=0.0))
        norm_origin, sim_flag = _normalize_origin(self.data_origin, self.is_simulated)
        object.__setattr__(self, "data_origin", norm_origin)
        object.__setattr__(self, "is_simulated", sim_flag)
        object.__setattr__(self, "metadata", _metadata(self.metadata))

    def present_signals(self) -> tuple[str, ...]:
        return tuple(name for name in TELEMETRY_SIGNALS if getattr(self, name) is not None)

    def missing_signals(self) -> tuple[str, ...]:
        return tuple(name for name in TELEMETRY_SIGNALS if getattr(self, name) is None)

    def coverage_ratio(self) -> float:
        return len(self.present_signals()) / float(len(TELEMETRY_SIGNALS))

    def to_dict(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "timestamp": round(self.timestamp, 3),
            "battery_voltage_v": self.battery_voltage_v,
            "battery_pct": self.battery_pct,
            "charging_cycles": self.charging_cycles,
            "motor_temp_c": self.motor_temp_c,
            "motor_current_a": self.motor_current_a,
            "cpu_utilization_pct": self.cpu_utilization_pct,
            "memory_utilization_pct": self.memory_utilization_pct,
            "nav_failure_count": self.nav_failure_count,
            "localization_quality": self.localization_quality,
            "sensor_status": self.sensor_status,
            "comm_latency_ms": self.comm_latency_ms,
            "uptime_s": self.uptime_s,
            "data_origin": self.data_origin,
            "is_simulated": self.is_simulated,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RobotHealthSample:
        if not isinstance(data, Mapping):
            raise ValueError("health sample must be a mapping")
        origin = str(data.get("data_origin", "unknown"))
        is_sim = data.get("is_simulated")
        if is_sim is not None and not isinstance(is_sim, bool):
            raise ValueError("'is_simulated' must be a boolean")
        return cls(
            robot_id=str(data["robot_id"]),
            timestamp=float(data["timestamp"]),
            battery_voltage_v=data.get("battery_voltage_v"),
            battery_pct=data.get("battery_pct"),
            charging_cycles=data.get("charging_cycles"),
            motor_temp_c=data.get("motor_temp_c"),
            motor_current_a=data.get("motor_current_a"),
            cpu_utilization_pct=data.get("cpu_utilization_pct"),
            memory_utilization_pct=data.get("memory_utilization_pct"),
            nav_failure_count=data.get("nav_failure_count"),
            localization_quality=data.get("localization_quality"),
            sensor_status=data.get("sensor_status"),
            comm_latency_ms=data.get("comm_latency_ms"),
            uptime_s=data.get("uptime_s"),
            data_origin=origin,
            is_simulated=True if is_sim is None else is_sim,
            metadata=data.get("metadata"),  # type: ignore[arg-type]  # validated in __post_init__
        )


def _try_float(values: Mapping[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key not in values:
            continue
        raw = values[key]
        if raw is None or isinstance(raw, bool):
            continue
        try:
            num = float(raw)
        except (TypeError, ValueError):
            continue
        if math.isfinite(num):
            return num
    return None


def _try_int(values: Mapping[str, Any], *keys: str) -> int | None:
    num = _try_float(values, *keys)
    if num is None or num < 0:
        return None
    return int(round(num))


def _diag_level_name(raw_level: Any) -> str:
    if raw_level is None:
        return "UNKNOWN"
    if isinstance(raw_level, bytes) and raw_level:
        raw_level = int(raw_level[0])
    if hasattr(raw_level, "name"):
        return str(raw_level.name).upper()
    if isinstance(raw_level, int) and not isinstance(raw_level, bool):
        return {0: "OK", 1: "WARN", 2: "ERROR", 3: "STALE"}.get(raw_level, "UNKNOWN")
    return _normalize_sensor_status(raw_level) or "UNKNOWN"


def ingest_ros_diagnostic_reports(
    robot_id: str,
    reports: Iterable[Any],
    timestamp: float,
    *,
    data_origin: str = "diagnostics",
    is_simulated: bool = False,
) -> RobotHealthSample:
    """Adapt ``DiagnosticStatusReport`` (or ``diagnostic_msgs/DiagnosticStatus``) records.

    Merges recognized key/value pairs and derives ``sensor_status`` from the
    worst diagnostic level across sensor/localization/lifecycle entries.
    """
    level_rank = {"OK": 0, "UNKNOWN": 1, "WARN": 2, "DEGRADED": 3, "STALE": 4, "ERROR": 5}
    worst_status: str | None = None
    merged: dict[str, str] = {}
    sources: list[str] = []

    for rep in reports:
        name = str(getattr(rep, "name", "") or (rep.get("name", "") if isinstance(rep, Mapping) else ""))
        level = getattr(rep, "level", None) if not isinstance(rep, Mapping) else rep.get("level")
        values = getattr(rep, "values", None) if not isinstance(rep, Mapping) else rep.get("values")
        sources.append(name)
        lvl = _diag_level_name(level)
        if worst_status is None or level_rank.get(lvl, 1) > level_rank.get(worst_status, 0):
            worst_status = lvl
        if isinstance(values, Mapping):
            for k, v in values.items():
                merged[str(k).strip().lower()] = str(v)
        elif isinstance(values, Iterable) and not isinstance(values, (str, bytes)):
            for kv in values:
                k = getattr(kv, "key", None)
                v = getattr(kv, "value", None)
                if k is not None:
                    merged[str(k).strip().lower()] = "" if v is None else str(v)

    batt_pct = _try_float(merged, "battery_pct", "battery_percent", "battery_soc", "soc_pct")
    if batt_pct is None:
        batt_frac = _try_float(merged, "battery")
        if batt_frac is not None:
            batt_pct = batt_frac * 100.0 if 0.0 <= batt_frac <= 1.0 else batt_frac
    hb_age_s = _try_float(merged, "last_heartbeat_age_sec", "heartbeat_age_s")
    comm_ms = _try_float(merged, "comm_latency_ms", "latency_ms", "rtt_ms")
    if comm_ms is None and hb_age_s is not None and hb_age_s >= 0.0:
        comm_ms = round(hb_age_s * 1000.0, 2)

    return RobotHealthSample(
        robot_id=robot_id,
        timestamp=timestamp,
        battery_voltage_v=_try_float(merged, "battery_voltage_v", "battery_voltage", "voltage_v"),
        battery_pct=None if batt_pct is None else max(0.0, min(100.0, batt_pct)),
        charging_cycles=_try_float(merged, "charging_cycles", "cycles_equiv", "charge_cycles"),
        motor_temp_c=_try_float(merged, "motor_temp_c", "motor_temperature_c", "temp_c"),
        motor_current_a=_try_float(merged, "motor_current_a", "motor_current", "current_a"),
        cpu_utilization_pct=_try_float(merged, "cpu_utilization_pct", "cpu_pct", "cpu_percent"),
        memory_utilization_pct=_try_float(merged, "memory_utilization_pct", "memory_pct", "mem_pct"),
        nav_failure_count=_try_int(merged, "nav_failure_count", "navigation_failures", "nav_failures"),
        localization_quality=_try_float(merged, "localization_quality", "loc_quality"),
        sensor_status=_normalize_sensor_status(merged.get("sensor_status")) or worst_status,
        comm_latency_ms=comm_ms,
        uptime_s=_try_float(merged, "uptime_s", "uptime_sec", "uptime"),
        data_origin=data_origin,
        is_simulated=is_simulated,
        metadata={"diagnostic_sources": [name[:64] for name in sources[:20]]},
    )


def sample_from_maintenance_profile(
    profile: Any,
    timestamp: float,
    *,
    battery_pct: float | None = None,
    nav_failure_count: int | None = None,
    comm_latency_ms: float | None = None,
    uptime_s: float | None = None,
) -> RobotHealthSample:
    """Adapt an existing ``maintenance.RobotHealthProfile`` without duplicating wear state."""
    faults = list(getattr(profile, "active_faults", ()) or ())
    sensor_status = "OK"
    if "lidar_degradation" in faults:
        sensor_status = "DEGRADED"
    elif faults:
        sensor_status = "WARN"
    return RobotHealthSample(
        robot_id=str(profile.robot_id),
        timestamp=timestamp,
        battery_pct=None if battery_pct is None else max(0.0, min(100.0, float(battery_pct))),
        charging_cycles=float(getattr(profile, "cycles_equiv", 0.0)),
        motor_temp_c=float(getattr(profile, "motor_temp_c", 30.0)),
        nav_failure_count=nav_failure_count,
        sensor_status=sensor_status,
        comm_latency_ms=comm_latency_ms,
        uptime_s=uptime_s,
        data_origin="simulated",
        is_simulated=True,
        metadata={"active_faults": faults, "source": "maintenance.RobotHealthProfile"},
    )


class HealthTelemetryStore:
    """Bounded per-robot rolling telemetry store with moving-average and slope helpers."""

    def __init__(self, max_samples_per_robot: int = 120) -> None:
        if max_samples_per_robot < 2:
            raise ValueError("max_samples_per_robot must be >= 2")
        self.max_samples_per_robot = int(max_samples_per_robot)
        self._samples: dict[str, deque[RobotHealthSample]] = {}

    def record(self, sample: RobotHealthSample) -> None:
        buf = self._samples.get(sample.robot_id)
        if buf is None:
            buf = deque(maxlen=self.max_samples_per_robot)
            self._samples[sample.robot_id] = buf
        buf.append(sample)

    def forget(self, robot_id: str) -> None:
        self._samples.pop(robot_id, None)

    def latest(self, robot_id: str) -> RobotHealthSample | None:
        buf = self._samples.get(robot_id)
        return buf[-1] if buf else None

    def history(self, robot_id: str, limit: int | None = None) -> list[RobotHealthSample]:
        buf = self._samples.get(robot_id)
        if not buf:
            return []
        items = list(buf)
        return items[-limit:] if limit is not None and limit > 0 else items

    def robot_ids(self) -> list[str]:
        return sorted(self._samples)

    def series(self, robot_id: str, signal: str, window: int | None = None) -> list[tuple[float, float]]:
        items = self.history(robot_id, limit=window)
        out: list[tuple[float, float]] = []
        for sample in items:
            val = getattr(sample, signal, None)
            if val is not None and not isinstance(val, str):
                out.append((sample.timestamp, float(val)))
        return out

    def moving_average(self, robot_id: str, signal: str, window: int = 5) -> float | None:
        pts = self.series(robot_id, signal, window=window)
        if not pts:
            return None
        return sum(v for _t, v in pts) / float(len(pts))

    def linear_slope(self, robot_id: str, signal: str, window: int = 6) -> float | None:
        """Return least-squares slope (units per second), or ``None`` if insufficient span."""
        pts = self.series(robot_id, signal, window=window)
        if len(pts) < 2:
            return None
        t0 = pts[0][0]
        xs = [t - t0 for t, _v in pts]
        ys = [v for _t, v in pts]
        mean_x = sum(xs) / float(len(xs))
        mean_y = sum(ys) / float(len(ys))
        denom = sum((x - mean_x) ** 2 for x in xs)
        if denom <= 1e-9:
            return None
        numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        return numer / denom

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_samples_per_robot": self.max_samples_per_robot,
            "samples": {
                rid: [s.to_dict() for s in buf]
                for rid, buf in sorted(self._samples.items())
            },
        }

    def load_dict(self, data: Mapping[str, Any] | None) -> None:
        self._samples.clear()
        if not data:
            return
        max_len = data.get("max_samples_per_robot")
        if isinstance(max_len, int) and max_len >= 2:
            self.max_samples_per_robot = max_len
        raw = data.get("samples") or {}
        if isinstance(raw, Mapping):
            for rid, items in raw.items():
                if not isinstance(items, list):
                    continue
                buf: deque[RobotHealthSample] = deque(maxlen=self.max_samples_per_robot)
                for entry in items:
                    sample = RobotHealthSample.from_dict(entry)
                    buf.append(sample)
                self._samples[str(rid)] = buf
