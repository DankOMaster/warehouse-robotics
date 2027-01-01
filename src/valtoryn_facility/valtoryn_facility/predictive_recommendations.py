"""Explainable operational recommendations with a strict persisted lifecycle.

Lifecycle:
  GENERATED -> REVIEWED -> ACCEPTED | REJECTED
  ACCEPTED  -> APPLIED -> COMPLETED
  (REVIEWED/ACCEPTED/APPLIED may also carry operator notes and timestamps.)

Recommendations are strictly advisory records derived from live operational
data, forecasts, bottlenecks, and anomalies. Accepting or applying a record
never bypasses emergency-stop/safety protections or physically deploys robots.
"""
from __future__ import annotations

import uuid
from typing import Any, Mapping, Sequence

from .predictive_pipeline import PredictiveStore

RECOMMENDATION_CATEGORIES: tuple[str, ...] = (
    "adjust_task_priority",
    "rebalance_workload",
    "improve_charging_schedule",
    "reduce_zone_congestion",
    "reassign_tasks",
    "increase_replenishment",
    "adjust_capacity_plan",
    "review_repeated_failures",
    "prepare_demand_spike",
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "GENERATED": frozenset({"REVIEWED", "ACCEPTED", "REJECTED"}),
    "REVIEWED": frozenset({"ACCEPTED", "REJECTED"}),
    "ACCEPTED": frozenset({"APPLIED", "COMPLETED", "REJECTED"}),
    "APPLIED": frozenset({"COMPLETED"}),
    "REJECTED": frozenset(),
    "COMPLETED": frozenset(),
}


def generate_recommendations(
    *,
    warehouse_id: str,
    store: PredictiveStore,
    forecasts: Mapping[str, Mapping[str, Any]],
    capacity: Mapping[str, Any],
    bottlenecks: Sequence[Mapping[str, Any]],
    anomalies: Sequence[Mapping[str, Any]],
    sla_at_risk_count: int,
    unavailable_robots: Sequence[str],
    now: float,
) -> list[dict[str, Any]]:
    """Generate explainable, deduplicated recommendations from actual signals."""
    created: list[dict[str, Any]] = []

    def emit(
        *,
        dedup_key: str,
        category: str,
        priority: str,
        title: str,
        explanation: str,
        supporting_data: Mapping[str, Any],
        expected_impact: str,
        confidence_score: float,
        suggested_action: str,
        fleet_scope: str = "warehouse",
    ) -> None:
        if category not in RECOMMENDATION_CATEGORIES:
            raise ValueError(f"unsupported recommendation category: {category!r}")
        if store.find_open_recommendation_by_key(warehouse_id, dedup_key) is not None:
            return
        rec_id = f"rec-{uuid.uuid4().hex[:10]}"
        rec: dict[str, Any] = {
            "recommendation_id": rec_id,
            "warehouse_id": warehouse_id,
            "fleet_scope": fleet_scope,
            "category": category,
            "priority": priority,
            "title": title,
            "explanation": explanation,
            "supporting_data": dict(supporting_data),
            "expected_impact": expected_impact,
            "confidence_score": round(max(0.0, min(1.0, confidence_score)), 3),
            "suggested_action": suggested_action,
            "dedup_key": dedup_key,
            "created_at": now,
            "updated_at": now,
            "status": "GENERATED",
            "history": [{"status": "GENERATED", "actor": "predictive_engine", "at": now, "note": "generated from current operational data"}],
            "advisory_only": True,
        }
        store.save_recommendation(rec)
        created.append(rec)

    # 1. Adjust task priority (SLA risk)
    if sla_at_risk_count > 0:
        emit(
            dedup_key="sla_priority",
            category="adjust_task_priority",
            priority="HIGH" if sla_at_risk_count >= 2 else "MEDIUM",
            title="Prioritize SLA at-risk orders",
            explanation=f"{sla_at_risk_count} active order(s) are flagged at risk of breaching SLA deadlines.",
            supporting_data={"sla_at_risk_count": sla_at_risk_count},
            expected_impact="Lower SLA breach probability by advancing urgent tasks ahead of low-priority queue.",
            confidence_score=0.80,
            suggested_action="Review /v2/ops/priorities and elevate critical/at-risk orders within policy limits.",
        )

    # 2. Rebalance workload (capacity findings or upper CI deficit)
    if int(capacity.get("upper_ci_deficit", 0)) > 0 and int(capacity.get("capacity_deficit", 0)) == 0:
        emit(
            dedup_key="workload_rebalance",
            category="rebalance_workload",
            priority="MEDIUM",
            title="Smooth peak task arrivals across shift",
            explanation=(
                f"Upper CI peak demand requires {capacity['required_robots_upper_ci']} robot(s) "
                f"vs {capacity['available_robots']} available."
            ),
            supporting_data={"required_upper_ci": capacity["required_robots_upper_ci"], "available_robots": capacity["available_robots"]},
            expected_impact="Avoid peak queue spikes without adding hardware capacity.",
            confidence_score=0.65,
            suggested_action="Stagger non-urgent batch releases away from the forecasted peak bucket.",
        )

    # 3. Improve charging schedule
    chg_bn = next((b for b in bottlenecks if b["type"] == "charging_station_overload"), None)
    if chg_bn is not None or int(capacity.get("required_chargers_est", 0)) > int(capacity.get("charger_count", 0) or 0) > 0:
        emit(
            dedup_key="charging_schedule",
            category="improve_charging_schedule",
            priority="MEDIUM",
            title="Stagger robot charging windows",
            explanation=(
                chg_bn["summary"]
                if chg_bn is not None
                else f"Estimated chargers needed ({capacity['required_chargers_est']}) exceeds available ({capacity['charger_count']})."
            ),
            supporting_data={
                "required_chargers_est": capacity.get("required_chargers_est", 0),
                "charger_count": capacity.get("charger_count", 0),
                "bottleneck": chg_bn["factors"] if chg_bn is not None else {},
            },
            expected_impact="Shorten charging wait queues and sustain higher fleet availability.",
            confidence_score=0.72,
            suggested_action="Use opportunistic charging during off-peak forecast buckets.",
        )

    # 4. Reduce zone congestion
    for bn in bottlenecks:
        if bn["type"] in ("congested_zone", "high_traffic_density"):
            emit(
                dedup_key=f"congestion:{bn['target']}",
                category="reduce_zone_congestion",
                priority="HIGH" if bn["severity"] in ("HIGH", "CRITICAL") else "MEDIUM",
                title=f"Mitigate congestion at {bn['target']}",
                explanation=bn["summary"],
                supporting_data={"risk_score": bn["risk_score"], **bn["factors"]},
                expected_impact="Reduce aisle waiting time and deadlock risk.",
                confidence_score=0.75,
                suggested_action=bn["recommended_mitigation"],
            )

    # 5. Reassign tasks from unavailable robots
    if unavailable_robots:
        emit(
            dedup_key="reassign_unavailable",
            category="reassign_tasks",
            priority="HIGH",
            title="Reassign tasks from unavailable robots",
            explanation=f"{len(unavailable_robots)} robot(s) unavailable/faulted: {', '.join(unavailable_robots[:5])}.",
            supporting_data={"unavailable_robots": list(unavailable_robots)},
            expected_impact="Prevent stranded pending tasks from stalling fulfillment.",
            confidence_score=0.85,
            suggested_action="Trigger coordinator reassignment for eligible tasks while respecting holds and E-stop.",
            fleet_scope=",".join(unavailable_robots[:5]),
        )

    # 6. Increase replenishment
    inv_bn = next((b for b in bottlenecks if b["type"] == "inventory_processing_delay"), None)
    if inv_bn is not None:
        emit(
            dedup_key="replenishment_low_stock",
            category="increase_replenishment",
            priority="HIGH" if inv_bn["severity"] in ("HIGH", "CRITICAL") else "MEDIUM",
            title="Replenish low-stock SKUs",
            explanation=inv_bn["summary"],
            supporting_data=inv_bn["factors"],
            expected_impact="Lower stockout delays and fulfillment retries.",
            confidence_score=0.82,
            suggested_action="Review low-stock SKUs and create replenishment requests.",
        )

    # 7. Adjust warehouse capacity plan
    if int(capacity.get("capacity_deficit", 0)) > 0:
        emit(
            dedup_key="capacity_plan_deficit",
            category="adjust_capacity_plan",
            priority="HIGH" if int(capacity["capacity_deficit"]) >= 2 else "MEDIUM",
            title="Review fleet capacity shortfall",
            explanation=(
                f"Expected peak forecast requires {capacity['required_robots_peak']} robot(s), "
                f"exceeding {capacity['available_robots']} available (deficit {capacity['capacity_deficit']})."
            ),
            supporting_data={
                "required_robots_peak": capacity["required_robots_peak"],
                "available_robots": capacity["available_robots"],
                "capacity_deficit": capacity["capacity_deficit"],
            },
            expected_impact="Maintain throughput and SLA compliance during peak forecast horizons.",
            confidence_score=float(forecasts.get("task_volume", {}).get("confidence_score", 0.5)),
            suggested_action="Evaluate shift rescheduling, task deferral, or temporary fleet reallocation.",
        )

    # 8. Review repeated robot failures
    nav_bn = next((b for b in bottlenecks if b["type"] == "repeated_navigation_failure"), None)
    if nav_bn is not None or any(a["metric"] == "incident_frequency" for a in anomalies):
        emit(
            dedup_key="repeated_failures",
            category="review_repeated_failures",
            priority="HIGH",
            title="Audit repeated navigation or incident failures",
            explanation=(
                nav_bn["summary"]
                if nav_bn is not None
                else "Operational incident frequency exceeded baseline statistical threshold."
            ),
            supporting_data={"nav_bottleneck": nav_bn["factors"] if nav_bn is not None else {}, "anomaly_count": sum(1 for a in anomalies if a["metric"] == "incident_frequency")},
            expected_impact="Improve uptime and lower unscheduled intervention rate.",
            confidence_score=0.78,
            suggested_action="Inspect localization health, blocked lanes, and recent fault history.",
        )

    # 9. Prepare for predicted demand spike
    task_fc = forecasts.get("task_volume") or forecasts.get("incoming_orders")
    if task_fc is not None:
        delta_pct = (task_fc.get("summary") or {}).get("delta_vs_history_pct")
        if delta_pct is not None and float(delta_pct) >= 20.0:
            emit(
                dedup_key=f"demand_spike:{task_fc.get('horizon', 'daily')}",
                category="prepare_demand_spike",
                priority="HIGH" if float(delta_pct) >= 40.0 else "MEDIUM",
                title="Prepare for predicted demand spike",
                explanation=f"Forecast '{task_fc.get('metric')}' is {float(delta_pct):.1f}% above historical mean.",
                supporting_data={
                    "metric": task_fc.get("metric"),
                    "horizon": task_fc.get("horizon"),
                    "delta_vs_history_pct": delta_pct,
                    "peak_period": (task_fc.get("summary") or {}).get("peak_period"),
                    "insufficient_data": task_fc.get("insufficient_data", False),
                },
                expected_impact="Pre-position charged robots and replenishment stock before demand surge.",
                confidence_score=float(task_fc.get("confidence_score", 0.4)),
                suggested_action="Pre-charge idle robots and review staffing/replenishment ahead of peak bucket.",
            )

    return created


def transition_recommendation(
    store: PredictiveStore,
    warehouse_id: str,
    recommendation_id: str,
    target_status: str,
    *,
    actor: str = "operator",
    note: str = "",
    now: float = 0.0,
) -> dict[str, Any]:
    """Advance a recommendation through its explicit lifecycle with audit trail."""
    target = target_status.strip().upper()
    rec = store.get_recommendation(warehouse_id, recommendation_id)
    if rec is None:
        raise KeyError(f"recommendation {recommendation_id!r} not found in warehouse {warehouse_id!r}")
    current = str(rec["status"]).upper()
    if target not in ALLOWED_TRANSITIONS.get(current, frozenset()):
        raise ValueError(f"invalid recommendation transition {current} -> {target}")
    rec["status"] = target
    rec["updated_at"] = now
    history = list(rec.get("history") or [])
    history.append({"status": target, "actor": actor or "operator", "at": now, "note": note.strip()})
    rec["history"] = history
    store.save_recommendation(rec)
    return rec
