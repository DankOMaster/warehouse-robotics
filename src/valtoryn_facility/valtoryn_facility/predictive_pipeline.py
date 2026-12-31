"""Data pipeline, feature engineering, and SQLite persistence for predictive operations.

Unifies live and historical observations from existing facility, telemetry,
OMS, SLA, and operations components while enforcing warehouse isolation and
strict chronological ``as_of`` cutoffs (no future data leakage).

All defaults are deterministic software utilities; they do not fabricate
missing historical records. Missing buckets are explicitly counted and flagged.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml

from .predictive_store import PredictiveStore  # noqa: F401

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PREDICTIVE_CONFIG = ROOT / "config" / "predictive" / "predictive-intelligence.yaml"
FORECAST_METRICS: tuple[str, ...] = (
    "incoming_orders",
    "task_volume",
    "inventory_demand",
    "robot_workload",
    "zone_activity",
    "peak_periods",
    "expected_fulfillment_volume",
)
ANOMALY_METRICS: tuple[str, ...] = (
    "task_completion_time_s",
    "fleet_throughput_per_hr",
    "robot_downtime_s",
    "battery_consumption_rate",
    "charging_duration_s",
    "task_queue_size",
    "order_fulfillment_time_s",
    "zone_utilization_pct",
    "incident_frequency",
)


def load_predictive_config(path: Path | None = None) -> dict[str, Any]:
    """Load predictive configuration YAML with minimal structural validation."""
    cfg_path = path or DEFAULT_PREDICTIVE_CONFIG
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"predictive config must be a mapping: {cfg_path}")
    if "horizons" not in raw or "forecasting" not in raw:
        raise ValueError(f"predictive config missing required sections: {cfg_path}")
    return raw


@dataclass(frozen=True)
class ObservationPoint:
    """Single validated time-bucketed operational observation."""

    bucket_ts: float
    value: float
    imputed: bool = False
    outlier_clipped: bool = False
    raw_value: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PreparedSeries:
    """Cleaned, leak-free chronological series ready for forecasting or detection."""

    warehouse_id: str
    metric: str
    bucket_seconds: float
    as_of: float
    points: tuple[ObservationPoint, ...]
    missing_count: int
    imputed_count: int
    outlier_count: int
    invalid_dropped: int
    data_origin: str
    scope: str = ""

    @property
    def values(self) -> list[float]:
        return [p.value for p in self.points]

    @property
    def completeness_ratio(self) -> float:
        total = len(self.points)
        if total == 0:
            return 0.0
        observed = sum(1 for p in self.points if not p.imputed)
        return round(observed / total, 4)

    def to_dict(self) -> dict[str, Any]:
        return {
            "warehouse_id": self.warehouse_id,
            "metric": self.metric,
            "scope": self.scope,
            "bucket_seconds": self.bucket_seconds,
            "as_of": self.as_of,
            "sample_count": len(self.points),
            "missing_count": self.missing_count,
            "imputed_count": self.imputed_count,
            "outlier_count": self.outlier_count,
            "invalid_dropped": self.invalid_dropped,
            "completeness_ratio": self.completeness_ratio,
            "data_origin": self.data_origin,
        }


def validate_numeric(value: Any) -> float | None:
    """Return finite float or None (rejects bools, strings, NaN, Inf)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    fval = float(value)
    return fval if math.isfinite(fval) else None


def prepare_time_series(
    raw_points: Sequence[tuple[float, Any]],
    *,
    warehouse_id: str,
    metric: str,
    bucket_seconds: float,
    as_of: float,
    scope: str = "",
    fill_missing: str = "none",
    clip_outliers_iqr: float | None = None,
    data_origin: str = "simulated",
    non_negative: bool = True,
) -> PreparedSeries:
    """Validate, bucket, enforce ``as_of`` cutoff, and flag gaps/outliers.

    Points with ``timestamp > as_of`` are excluded so future information never
    leaks into training or evaluation windows.
    """
    if not math.isfinite(bucket_seconds) or bucket_seconds <= 0.0:
        raise ValueError("bucket_seconds must be positive and finite")
    if not math.isfinite(as_of):
        raise ValueError("as_of must be finite")
    if fill_missing not in ("none", "zero", "carry_forward"):
        raise ValueError(f"unsupported fill_missing mode: {fill_missing!r}")

    buckets: dict[int, float] = {}
    invalid_dropped = 0
    for ts_raw, val_raw in raw_points:
        ts = validate_numeric(ts_raw)
        val = validate_numeric(val_raw)
        if ts is None or val is None or (non_negative and val < 0.0):
            invalid_dropped += 1
            continue
        if ts > as_of:
            # Strict anti-leakage cutoff: never consume observations after as_of.
            continue
        idx = int(math.floor(ts / bucket_seconds))
        buckets[idx] = buckets.get(idx, 0.0) + val

    if not buckets:
        return PreparedSeries(
            warehouse_id=warehouse_id,
            metric=metric,
            scope=scope,
            bucket_seconds=bucket_seconds,
            as_of=as_of,
            points=(),
            missing_count=0,
            imputed_count=0,
            outlier_count=0,
            invalid_dropped=invalid_dropped,
            data_origin=data_origin,
        )

    start_idx = min(buckets)
    end_idx = max(buckets)
    missing_count = 0
    imputed_count = 0
    ordered: list[ObservationPoint] = []
    last_val: float | None = None
    for idx in range(start_idx, end_idx + 1):
        b_ts = idx * bucket_seconds
        if idx in buckets:
            v = buckets[idx]
            ordered.append(ObservationPoint(bucket_ts=b_ts, value=v, raw_value=v))
            last_val = v
        else:
            missing_count += 1
            if fill_missing == "zero":
                imputed_count += 1
                ordered.append(ObservationPoint(bucket_ts=b_ts, value=0.0, imputed=True, raw_value=None))
                last_val = 0.0
            elif fill_missing == "carry_forward" and last_val is not None:
                imputed_count += 1
                ordered.append(ObservationPoint(bucket_ts=b_ts, value=last_val, imputed=True, raw_value=None))

    outlier_count = 0
    if clip_outliers_iqr is not None and clip_outliers_iqr > 0.0 and len(ordered) >= 8:
        vals = sorted(p.value for p in ordered)
        q1 = vals[len(vals) // 4]
        q3 = vals[(3 * len(vals)) // 4]
        iqr = q3 - q1
        if iqr > 0.0:
            lo = q1 - clip_outliers_iqr * iqr
            hi = q3 + clip_outliers_iqr * iqr
            clipped: list[ObservationPoint] = []
            for p in ordered:
                if p.value < lo or p.value > hi:
                    outlier_count += 1
                    new_val = max(lo, min(hi, p.value))
                    if non_negative:
                        new_val = max(0.0, new_val)
                    clipped.append(
                        ObservationPoint(
                            bucket_ts=p.bucket_ts,
                            value=round(new_val, 6),
                            imputed=p.imputed,
                            outlier_clipped=True,
                            raw_value=p.raw_value,
                            metadata=p.metadata,
                        )
                    )
                else:
                    clipped.append(p)
            ordered = clipped

    return PreparedSeries(
        warehouse_id=warehouse_id,
        metric=metric,
        scope=scope,
        bucket_seconds=bucket_seconds,
        as_of=as_of,
        points=tuple(ordered),
        missing_count=missing_count,
        imputed_count=imputed_count,
        outlier_count=outlier_count,
        invalid_dropped=invalid_dropped,
        data_origin=data_origin,
    )


def engineer_features(series: PreparedSeries, *, max_lags: int = 3) -> list[dict[str, Any]]:
    """Build strictly causal lag, rolling, delta, and cyclical features per point."""
    pts = series.points
    rows: list[dict[str, Any]] = []
    for i, pt in enumerate(pts):
        prior = [p.value for p in pts[max(0, i - 6) : i]]
        lags = {f"lag_{k}": (pts[i - k].value if i >= k else None) for k in range(1, max_lags + 1)}
        roll_mean = round(sum(prior) / len(prior), 4) if prior else None
        roll_std = round(statistics.pstdev(prior), 4) if len(prior) >= 2 else None
        delta = round(pt.value - pts[i - 1].value, 4) if i >= 1 else None
        hour_phase = (pt.bucket_ts % 86400.0) / 86400.0 * 2.0 * math.pi
        week_phase = (pt.bucket_ts % 604800.0) / 604800.0 * 2.0 * math.pi
        rows.append(
            {
                "bucket_ts": pt.bucket_ts,
                "value": pt.value,
                "imputed": pt.imputed,
                "outlier_clipped": pt.outlier_clipped,
                "rolling_mean_prior": roll_mean,
                "rolling_std_prior": roll_std,
                "delta_prev": delta,
                "hour_sin": round(math.sin(hour_phase), 4),
                "hour_cos": round(math.cos(hour_phase), 4),
                "week_sin": round(math.sin(week_phase), 4),
                "week_cos": round(math.cos(week_phase), 4),
                **lags,
            }
        )
    return rows


def collect_warehouse_raw_series(service: Any, *, now: float) -> dict[str, list[tuple[float, float]]]:
    """Extract real timestamped operational events from an ``OrderService``.

    Does not fabricate records when history is sparse. Returns raw
    ``(timestamp, value)`` lists keyed by metric name.
    """
    incoming_orders: list[tuple[float, float]] = []
    task_volume: list[tuple[float, float]] = []
    inventory_demand: list[tuple[float, float]] = []
    fulfillment_volume: list[tuple[float, float]] = []
    task_durations: list[tuple[float, float]] = []
    order_fulfillment_times: list[tuple[float, float]] = []

    coord = service.coordinator
    for rec in coord.orders:
        created = validate_numeric(getattr(rec, "created_at", None))
        if created is not None and created <= now:
            incoming_orders.append((created, 1.0))
            task_volume.append((created, 1.0))
        completed = validate_numeric(getattr(rec, "completed_at", None))
        if completed is not None and completed <= now:
            fulfillment_volume.append((completed, 1.0))
            started = validate_numeric(getattr(rec, "started_at", None))
            if started is not None and completed >= started:
                task_durations.append((completed, completed - started))
            if created is not None and completed >= created:
                order_fulfillment_times.append((completed, completed - created))

    twin = getattr(service, "_twin", None)
    if twin is not None and hasattr(twin, "oms"):
        for corder in twin.oms.orders.values():
            cts = validate_numeric(getattr(corder, "created_at", None))
            items = getattr(corder, "items", ())
            if cts is not None and cts <= now:
                qty = sum(float(getattr(it, "quantity", 0.0)) for it in items)
                if qty > 0.0:
                    inventory_demand.append((cts, qty))
            done_ts = validate_numeric(getattr(corder, "completed_at", None))
            ft = validate_numeric(getattr(corder, "fulfillment_time_s", None))
            if done_ts is not None and done_ts <= now and ft is not None and ft >= 0.0:
                order_fulfillment_times.append((done_ts, ft))

    zone_activity: list[tuple[float, float]] = []
    robot_workload: list[tuple[float, float]] = []
    throughput_series: list[tuple[float, float]] = []
    queue_series: list[tuple[float, float]] = []
    zone_util_series: list[tuple[float, float]] = []
    incident_series: list[tuple[float, float]] = []
    downtime_series: list[tuple[float, float]] = []
    battery_rate_series: list[tuple[float, float]] = []
    charging_dur_series: list[tuple[float, float]] = []

    recorder = getattr(service, "recorder", None)
    if recorder is not None and hasattr(recorder, "get_history"):
        try:
            hist = recorder.get_history(limit=200)
            frames = hist.get("frames", []) if isinstance(hist, Mapping) else list(hist)
        except Exception:  # noqa: BLE001 - optional telemetry source
            frames = []
        prev_soc: dict[str, tuple[float, float]] = {}
        for fr in frames:
            if not isinstance(fr, Mapping):
                continue
            ft = validate_numeric(fr.get("t"))
            if ft is None or ft > now:
                continue
            robots = fr.get("robots") or {}
            busy = 0
            for rid, rinfo in robots.items():
                if not isinstance(rinfo, Mapping):
                    continue
                if not rinfo.get("available", True) or rinfo.get("active_order"):
                    busy += 1
                soc = validate_numeric(rinfo.get("battery"))
                if soc is not None:
                    prev = prev_soc.get(rid)
                    if prev is not None and ft > prev[0] and prev[1] > soc:
                        rate = (prev[1] - soc) / (ft - prev[0])
                        if rate >= 0.0:
                            battery_rate_series.append((ft, rate))
                    prev_soc[rid] = (ft, soc)
            total_r = max(1, len(robots))
            robot_workload.append((ft, float(busy)))
            zone_util_series.append((ft, round(100.0 * busy / total_r, 3)))
            orders_meta = fr.get("orders") or {}
            if isinstance(orders_meta, Mapping):
                pending = validate_numeric(orders_meta.get("pending", orders_meta.get("queued")))
                if pending is not None:
                    queue_series.append((ft, pending))
            an = fr.get("analytics") or {}
            if isinstance(an, Mapping):
                ord_an = an.get("orders") or {}
                if isinstance(ord_an, Mapping):
                    tph = validate_numeric(ord_an.get("completed_per_hour"))
                    if tph is not None:
                        throughput_series.append((ft, tph))
            zone_activity.append((ft, float(busy)))

    ops = getattr(service, "_ops_manager", None)
    if ops is not None and hasattr(ops, "list_incidents"):
        for inc in ops.list_incidents():
            det = validate_numeric(inc.get("detected_at"))
            if det is not None and det <= now:
                incident_series.append((det, 1.0))

    analytics = coord.analytics(now)
    fleet = analytics.get("fleet") or {}
    if not throughput_series:
        tph_now = validate_numeric((analytics.get("orders") or {}).get("completed_per_hour"))
        if tph_now is not None:
            throughput_series.append((now, tph_now))
    if not queue_series:
        pending_now = sum(1 for o in coord.orders if getattr(o, "state", None) and o.state.value == "PENDING")
        queue_series.append((now, float(pending_now)))
    if not robot_workload:
        busy_now = sum(1 for r in coord.robots.values() if getattr(r, "active_order", None) is not None or not r.available)
        robot_workload.append((now, float(busy_now)))
        zone_activity.append((now, float(busy_now)))
        util_now = validate_numeric(fleet.get("utilization_pct"))
        if util_now is not None:
            zone_util_series.append((now, util_now))

    # Charging durations from scheduler history if present.
    charging = coord.charging_scheduler.snapshot()
    for sess in charging.get("completed_sessions", ()):
        if isinstance(sess, Mapping):
            end_t = validate_numeric(sess.get("ended_at"))
            dur = validate_numeric(sess.get("duration_s"))
            if end_t is not None and end_t <= now and dur is not None and dur >= 0.0:
                charging_dur_series.append((end_t, dur))

    # Downtime per robot from ops manager if tracked.
    if ops is not None and hasattr(ops, "_downtime_s"):
        total_dt = sum(float(v) for v in ops._downtime_s.values())
        if total_dt > 0.0:
            downtime_series.append((now, total_dt))

    return {
        "incoming_orders": incoming_orders,
        "task_volume": task_volume,
        "inventory_demand": inventory_demand,
        "robot_workload": robot_workload,
        "zone_activity": zone_activity,
        "peak_periods": task_volume,
        "expected_fulfillment_volume": fulfillment_volume,
        "task_completion_time_s": task_durations,
        "fleet_throughput_per_hr": throughput_series,
        "robot_downtime_s": downtime_series,
        "battery_consumption_rate": battery_rate_series,
        "charging_duration_s": charging_dur_series,
        "task_queue_size": queue_series,
        "order_fulfillment_time_s": order_fulfillment_times,
        "zone_utilization_pct": zone_util_series,
        "incident_frequency": incident_series,
    }


