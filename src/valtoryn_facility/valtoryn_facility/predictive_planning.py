"""Predictive fleet capacity planning, bottleneck scoring, and anomaly detection.

All algorithms are deterministic, zero-dependency, and expose exact factor
breakdowns so operators can audit every prediction. Capacity recommendations
never purchase, deploy, or move physical robots automatically.
"""
from __future__ import annotations

import math
import statistics
import uuid
from typing import Any, Mapping, Sequence

from .predictive_pipeline import PreparedSeries, validate_numeric


def _severity_from_score(score: float, cfg: Mapping[str, Any]) -> str:
    if score >= float(cfg.get("critical_risk_score", 75.0)):
        return "CRITICAL"
    if score >= float(cfg.get("high_risk_score", 55.0)):
        return "HIGH"
    if score >= float(cfg.get("medium_risk_score", 30.0)):
        return "MEDIUM"
    return "LOW"


def estimate_fleet_capacity(
    task_forecast: Mapping[str, Any],
    *,
    warehouse_id: str,
    current_robots: int,
    available_robots: int,
    avg_task_duration_s: float | None,
    observed_downtime_ratio: float | None,
    observed_charging_ratio: float | None,
    congestion_score: float,
    sla_at_risk_count: int,
    charger_count: int,
    zone_utilization_pct: float,
    config: Mapping[str, Any],
    operating_hours: float | None = None,
) -> dict[str, Any]:
    """Estimate required fleet and charger capacity from forecasted demand."""
    c_cfg = config.get("capacity", {})
    default_dur = float(c_cfg.get("default_task_duration_s", 60.0))
    task_dur = avg_task_duration_s if (avg_task_duration_s is not None and avg_task_duration_s > 0.0) else default_dur
    dur_source = "observed_completions" if (avg_task_duration_s is not None and avg_task_duration_s > 0.0) else "fallback_default_assumption"

    target_util = max(0.20, min(0.98, float(c_cfg.get("target_utilization_pct", 75.0)) / 100.0))
    chg_overhead = max(0.0, min(0.50, observed_charging_ratio if observed_charging_ratio is not None else float(c_cfg.get("charging_overhead_fraction", 0.15))))
    dt_buffer = max(0.0, min(0.50, observed_downtime_ratio if observed_downtime_ratio is not None else float(c_cfg.get("downtime_buffer_fraction", 0.08))))
    cong_mult = float(c_cfg.get("congestion_overhead_factor", 1.15)) if congestion_score >= 40.0 else 1.0
    sla_mult = float(c_cfg.get("sla_headroom_multiplier", 1.10)) if sla_at_risk_count > 0 else 1.0
    op_hours = max(0.5, float(operating_hours if operating_hours is not None else c_cfg.get("default_operating_hours", 8.0)))
    tasks_per_charger_hr = max(1.0, float(c_cfg.get("tasks_per_charger_per_hour", 12.0)))
    overload_zone_pct = float(c_cfg.get("overload_zone_threshold_pct", 80.0))

    effective_duty = max(0.20, (1.0 - chg_overhead - dt_buffer) * target_util)
    bucket_s = max(1.0, float(task_forecast.get("bucket_seconds", 3600.0)))
    points = task_forecast.get("points", ())

    bucket_projections: list[dict[str, Any]] = []
    peak_required = 0
    peak_upper_required = 0
    peak_tasks_hr = 0.0
    for pt in points:
        expected = max(0.0, float(pt.get("predicted", 0.0)))
        upper = max(expected, float(pt.get("upper", expected)))
        work_s = expected * task_dur * cong_mult * sla_mult
        upper_work_s = upper * task_dur * cong_mult * sla_mult
        req_exact = work_s / (bucket_s * effective_duty)
        req_upper = upper_work_s / (bucket_s * effective_duty)
        req_int = int(math.ceil(req_exact)) if expected > 0.0 else 0
        req_upper_int = int(math.ceil(req_upper)) if upper > 0.0 else 0
        peak_required = max(peak_required, req_int)
        peak_upper_required = max(peak_upper_required, req_upper_int)
        tph = expected * (3600.0 / bucket_s)
        peak_tasks_hr = max(peak_tasks_hr, tph)
        proj_util = (work_s / max(1.0, available_robots * bucket_s * max(0.2, 1.0 - chg_overhead - dt_buffer))) * 100.0
        bucket_projections.append(
            {
                "step": pt.get("step"),
                "bucket_ts": pt.get("bucket_ts"),
                "forecast_tasks": round(expected, 3),
                "forecast_tasks_upper": round(upper, 3),
                "required_robots": req_int,
                "required_robots_upper": req_upper_int,
                "projected_utilization_pct": round(min(200.0, proj_util), 1),
            }
        )

    total_expected = float((task_forecast.get("summary") or {}).get("total_expected", 0.0))
    daily_capacity_tasks = int(available_robots * (op_hours * 3600.0) * effective_duty / max(1.0, task_dur * cong_mult))
    required_chargers = int(math.ceil(peak_tasks_hr / tasks_per_charger_hr)) if peak_tasks_hr > 0.0 else 0
    deficit = max(0, peak_required - available_robots)
    upper_deficit = max(0, peak_upper_required - available_robots)

    findings: list[dict[str, Any]] = []
    if deficit > 0:
        findings.append(
            {
                "code": "additional_capacity_needed",
                "severity": "HIGH" if deficit >= 2 else "MEDIUM",
                "message": f"Forecast peak requires ~{peak_required} robot(s) ({peak_upper_required} upper CI), above {available_robots} available (deficit {deficit}).",
            }
        )
    elif upper_deficit > 0:
        findings.append(
            {
                "code": "redistribute_workload",
                "severity": "MEDIUM",
                "message": f"Expected peak ({peak_required}) fits available fleet ({available_robots}), but upper CI ({peak_upper_required}) exceeds capacity; consider smoothing peaks or redistributing workload.",
            }
        )
    else:
        findings.append(
            {
                "code": "capacity_sufficient",
                "severity": "LOW",
                "message": f"Current available fleet ({available_robots} of {current_robots}) covers projected peak demand ({peak_required}, upper CI {peak_upper_required}).",
            }
        )
    if charger_count > 0 and required_chargers > charger_count:
        findings.append(
            {
                "code": "adjust_charging_schedule",
                "severity": "MEDIUM",
                "message": f"Projected peak rate ({peak_tasks_hr:.1f} tasks/hr) implies ~{required_chargers} charging bay(s) vs {charger_count} available; stagger charging schedules.",
            }
        )
    if zone_utilization_pct >= overload_zone_pct:
        findings.append(
            {
                "code": "zone_overload_risk",
                "severity": "HIGH" if zone_utilization_pct >= 90.0 else "MEDIUM",
                "message": f"Fleet/zone utilization ({zone_utilization_pct:.1f}%) exceeds overload threshold ({overload_zone_pct:.1f}%).",
            }
        )

    return {
        "warehouse_id": warehouse_id,
        "horizon": task_forecast.get("horizon", "daily"),
        "operating_hours": op_hours,
        "current_robots": current_robots,
        "available_robots": available_robots,
        "required_robots_peak": peak_required,
        "required_robots_upper_ci": peak_upper_required,
        "capacity_deficit": deficit,
        "upper_ci_deficit": upper_deficit,
        "charger_count": charger_count,
        "required_chargers_est": required_chargers,
        "forecast_total_tasks": round(total_expected, 3),
        "estimated_shift_capacity_tasks": daily_capacity_tasks,
        "capacity_sufficient": deficit == 0,
        "buckets": bucket_projections,
        "findings": findings,
        "advisory_only": True,
        "explainability": {
            "why": "Converted forecasted task counts into robot-seconds adjusted for task duration, charging overhead, downtime buffer, congestion multiplier, target utilization, and SLA headroom.",
            "factors": {
                "avg_task_duration_s": round(task_dur, 2),
                "duration_source": dur_source,
                "target_utilization_pct": round(target_util * 100.0, 1),
                "charging_overhead_fraction": round(chg_overhead, 3),
                "downtime_buffer_fraction": round(dt_buffer, 3),
                "congestion_multiplier": cong_mult,
                "sla_headroom_multiplier": sla_mult,
                "effective_duty_cycle": round(effective_duty, 4),
            },
            "limitations": [
                "Deterministic queuing approximation; does not physically deploy or purchase robots.",
                "Real shift throughput depends on floor layout, aisle blocking, and mixed payload kinematics.",
            ],
        },
    }


def predict_bottlenecks(
    *,
    warehouse_id: str,
    analytics: Mapping[str, Any],
    predictor_snapshot: Mapping[str, Any] | None,
    deadlocks: Sequence[Mapping[str, Any]],
    charging_snapshot: Mapping[str, Any],
    low_stock_ratio: float,
    pending_orders: int,
    available_robots: int,
    total_robots: int,
    nav_failure_count: int,
    baseline_fulfillment_s: float | None,
    current_fulfillment_s: float | None,
    capacity_deficit: int,
    config: Mapping[str, Any],
    now: float,
) -> list[dict[str, Any]]:
    """Detect and score predictive bottlenecks across 8 operational categories."""
    b_cfg = config.get("bottlenecks", {})
    out: list[dict[str, Any]] = []

    def add(
        btype: str,
        score: float,
        target: str,
        summary: str,
        impact: str,
        mitigation: str,
        factors: Mapping[str, Any],
        trend: str = "stable",
    ) -> None:
        clamped = round(max(0.0, min(100.0, score)), 2)
        if clamped < float(b_cfg.get("medium_risk_score", 30.0)):
            return
        out.append(
            {
                "bottleneck_id": f"bn-{btype}-{target or 'site'}",
                "warehouse_id": warehouse_id,
                "type": btype,
                "target": target,
                "risk_score": clamped,
                "severity": _severity_from_score(clamped, b_cfg),
                "detected_at": now,
                "summary": summary,
                "estimated_impact": impact,
                "trend": trend,
                "recommended_mitigation": mitigation,
                "factors": dict(factors),
            }
        )

    fleet = analytics.get("fleet") or {}
    contention = int(fleet.get("contention_events", 0))
    deadlock_cnt = len(deadlocks)
    # 1. High traffic density
    if contention > 0 or deadlock_cnt > 0:
        score = min(100.0, contention * 5.0 + deadlock_cnt * 25.0)
        add(
            "high_traffic_density",
            score,
            str(fleet.get("top_conflict_node") or "corridors"),
            f"{contention} contention event(s) and {deadlock_cnt} active deadlock(s).",
            "Reduced effective travel speed and higher reservation waits.",
            "Enable congestion-aware routing and stagger dispatches through shared lanes.",
            {"contention_events": contention, "deadlock_count": deadlock_cnt},
            trend="rising" if deadlock_cnt > 0 else "stable",
        )

    # 2. Congested warehouse zones
    zones = (predictor_snapshot or {}).get("zones") or {}
    if isinstance(zones, Mapping):
        for zid, zinfo in sorted(zones.items()):
            if not isinstance(zinfo, Mapping):
                continue
            ps = float(zinfo.get("predicted_score", 0.0))
            cs = float(zinfo.get("current_score", 0.0))
            if ps >= float(b_cfg.get("medium_risk_score", 30.0)):
                trend = "rising" if ps > cs + 3.0 else ("falling" if ps < cs - 3.0 else "stable")
                add(
                    "congested_zone",
                    ps,
                    str(zid),
                    f"Zone '{zid}' predicted congestion score {ps:.1f} (current {cs:.1f}).",
                    "Increased cycle time and reroute frequency inside zone.",
                    "Reroute incoming robots around zone and cap concurrent zone entries.",
                    {"current_score": cs, "predicted_score": ps, "incoming_robots": zinfo.get("incoming_robots", 0)},
                    trend=trend,
                )

    # 3. Task queue buildup
    q_thresh = max(1, int(b_cfg.get("queue_buildup_threshold", 4)))
    if pending_orders >= q_thresh:
        q_score = min(100.0, 35.0 + (pending_orders - q_thresh) * 12.0 + (15.0 if available_robots == 0 else 0.0))
        add(
            "task_queue_buildup",
            q_score,
            "dispatch_queue",
            f"{pending_orders} pending task(s) queued with {available_robots} available robot(s).",
            "Elevated queue wait and SLA breach risk.",
            "Prioritize deadline-sensitive orders and rebalance idle fleet capacity.",
            {"pending_orders": pending_orders, "available_robots": available_robots, "threshold": q_thresh},
            trend="rising",
        )

    # 4. Slow order fulfillment
    ratio_thresh = float(b_cfg.get("fulfillment_slowdown_ratio", 1.35))
    if baseline_fulfillment_s and baseline_fulfillment_s > 0.0 and current_fulfillment_s and current_fulfillment_s > 0.0:
        ratio = current_fulfillment_s / baseline_fulfillment_s
        if ratio >= ratio_thresh:
            score = min(100.0, 35.0 + (ratio - ratio_thresh) * 60.0)
            add(
                "slow_order_fulfillment",
                score,
                "fulfillment",
                f"Average fulfillment time {current_fulfillment_s:.1f}s is {ratio:.2f}x baseline ({baseline_fulfillment_s:.1f}s).",
                "Order SLA targets at risk across downstream packing/shipping.",
                "Inspect congested pick zones, adjust priority weights, and check robot availability.",
                {"current_s": round(current_fulfillment_s, 2), "baseline_s": round(baseline_fulfillment_s, 2), "ratio": round(ratio, 3)},
                trend="rising",
            )

    # 5. Charging station overload
    chg_q = len(charging_snapshot.get("wait_queue") or ())
    chg_thresh = max(1, int(b_cfg.get("charging_queue_threshold", 2)))
    if chg_q >= chg_thresh:
        score = min(100.0, 40.0 + (chg_q - chg_thresh) * 18.0)
        add(
            "charging_station_overload",
            score,
            "charging_bays",
            f"{chg_q} robot(s) waiting for charging station access.",
            "Delayed battery recovery reducing effective fleet capacity.",
            "Stagger charging windows and raise low-SoC opportunistic charging thresholds.",
            {"wait_queue_size": chg_q, "threshold": chg_thresh},
            trend="rising",
        )

    # 6. Inventory processing delays
    stock_thresh = float(b_cfg.get("low_stock_ratio_threshold", 0.25))
    if low_stock_ratio >= stock_thresh:
        score = min(100.0, 30.0 + (low_stock_ratio - stock_thresh) * 110.0)
        add(
            "inventory_processing_delay",
            score,
            "inventory",
            f"{low_stock_ratio * 100.0:.1f}% of tracked SKUs are below minimum stock threshold.",
            "Order fulfillment stalls and retry loops awaiting replenishment.",
            "Schedule replenishment orders for depleted SKUs and review safety stock.",
            {"low_stock_ratio": round(low_stock_ratio, 3), "threshold": stock_thresh},
            trend="rising",
        )

    # 7. Robot resource shortage
    if capacity_deficit > 0 or (total_robots > 0 and available_robots == 0):
        avail_ratio = available_robots / max(1, total_robots)
        score = min(100.0, 45.0 + capacity_deficit * 18.0 + (1.0 - avail_ratio) * 30.0)
        add(
            "robot_resource_shortage",
            score,
            "fleet",
            f"Projected deficit of {capacity_deficit} robot(s); {available_robots}/{total_robots} currently available.",
            "Unmet peak demand and backlog accumulation.",
            "Defer non-urgent tasks, accelerate maintenance return, or review fleet sizing plan.",
            {"capacity_deficit": capacity_deficit, "available_robots": available_robots, "total_robots": total_robots},
            trend="rising",
        )

    # 8. Repeated navigation failures
    nav_thresh = max(1, int(b_cfg.get("nav_failure_threshold", 3)))
    if nav_failure_count >= nav_thresh:
        score = min(100.0, 35.0 + (nav_failure_count - nav_thresh) * 15.0)
        add(
            "repeated_navigation_failure",
            score,
            "navigation",
            f"{nav_failure_count} navigation/stuck failure(s) recorded.",
            "Task retries, corridor blocking, and reduced robot uptime.",
            "Review affected robots and blocked edges; schedule sensor/localization inspection.",
            {"nav_failure_count": nav_failure_count, "threshold": nav_thresh},
            trend="rising",
        )

    out.sort(key=lambda r: (-r["risk_score"], r["bottleneck_id"]))
    return out


def detect_operational_anomalies(
    series_map: Mapping[str, PreparedSeries],
    *,
    warehouse_id: str,
    config: Mapping[str, Any],
    now: float,
    last_alert_ts: Mapping[str, float] | None = None,
    robot_id: str = "",
    task_id: str = "",
) -> list[dict[str, Any]]:
    """Detect anomalies using median/MAD modified z-score with IQR & cooldown guards."""
    a_cfg = config.get("anomalies", {})
    min_n = max(4, int(a_cfg.get("min_baseline_samples", 5)))
    window = max(min_n, int(a_cfg.get("window_size", 24)))
    mz_med = float(a_cfg.get("modified_z_medium", 3.0))
    mz_hi = float(a_cfg.get("modified_z_high", 4.5))
    mz_crit = float(a_cfg.get("modified_z_critical", 6.0))
    cooldown = float(a_cfg.get("cooldown_seconds", 120.0))
    per_metric = a_cfg.get("thresholds", {})
    prior_alerts = last_alert_ts or {}

    anomalies: list[dict[str, Any]] = []
    for metric, series in sorted(series_map.items()):
        if metric not in per_metric:
            continue
        pts = [p for p in series.points if not p.imputed]
        if len(pts) < min_n + 1:
            continue
        prev_ts = prior_alerts.get(metric)
        latest = pts[-1]
        if prev_ts is not None and (now - prev_ts) < cooldown:
            continue

        baseline_vals = [p.value for p in pts[-(window + 1) : -1]]
        obs = validate_numeric(latest.value)
        if obs is None:
            continue
        med = statistics.median(baseline_vals)
        abs_devs = [abs(v - med) for v in baseline_vals]
        mad = statistics.median(abs_devs)
        mean = sum(baseline_vals) / len(baseline_vals)
        std = statistics.pstdev(baseline_vals)

        if mad > 0.0:
            mod_z = 0.6745 * (obs - med) / mad
            scale_basis = "median_mad"
        elif std > 0.0:
            mod_z = (obs - mean) / std
            scale_basis = "mean_std_fallback"
        else:
            # Constant baseline: avoid noisy divisions; require meaningful min_delta.
            mod_z = 0.0 if obs == med else math.copysign(mz_hi, obs - med)
            scale_basis = "constant_baseline_delta"

        rule = per_metric[metric]
        direction = str(rule.get("direction", "both"))
        min_delta = float(rule.get("min_delta", 0.0))
        delta = obs - med
        if direction == "high" and delta <= min_delta:
            continue
        if direction == "low" and (-delta) <= min_delta:
            continue
        if direction == "both" and abs(delta) <= min_delta:
            continue

        mag = abs(mod_z)
        if mag < mz_med:
            continue
        if mag >= mz_crit:
            sev = "CRITICAL"
        elif mag >= mz_hi:
            sev = "HIGH"
        else:
            sev = "MEDIUM"

        anomalies.append(
            {
                "anomaly_id": f"anom-{uuid.uuid4().hex[:10]}",
                "warehouse_id": warehouse_id,
                "metric": metric,
                "severity": sev,
                "detected_at": now,
                "observation_ts": latest.bucket_ts,
                "observed_value": round(obs, 4),
                "baseline_median": round(med, 4),
                "baseline_mean": round(mean, 4),
                "baseline_std": round(std, 4),
                "baseline_mad": round(mad, 4),
                "baseline_samples": len(baseline_vals),
                "modified_z": round(mod_z, 3),
                "direction": direction,
                "delta_from_baseline": round(delta, 4),
                "scale_basis": scale_basis,
                "robot_id": robot_id,
                "task_id": task_id,
                "explanation": (
                    f"{metric} observed {obs:.3f} vs baseline median {med:.3f} "
                    f"(delta {delta:+.3f}, modified z={mod_z:.2f}, method={scale_basis}, n={len(baseline_vals)})."
                ),
            }
        )
    anomalies.sort(key=lambda a: ({"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}.get(a["severity"], 3), a["metric"]))
    return anomalies
