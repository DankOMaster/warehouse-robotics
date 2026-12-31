"""Deterministic SLA-aware dynamic task prioritization and robot scoring.

Integrates priority tiers, SLA slack/risk, bounded starvation prevention,
critical-order protection, workload fairness (reusing Jain fairness index),
battery headroom, travel distance, congestion, payload compatibility, and
recovery continuity without overriding safety locks.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Callable, Mapping, Sequence

from .assignment_optimizer import compute_jain_fairness_index
from .sla_management import PRIORITY_RANK, OrderSlaRecord, SlaState, priority_from_value


@dataclass(frozen=True)
class TaskPriorityScore:
    order_id: str
    base_priority: str
    effective_score: float
    remaining_deadline_s: float | None
    age_s: float
    starvation_boost: float
    sla_risk_boost: float
    recovery_boost: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["effective_score"] = round(self.effective_score, 4)
        data["remaining_deadline_s"] = (
            None if self.remaining_deadline_s is None else round(self.remaining_deadline_s, 3)
        )
        data["age_s"] = round(self.age_s, 3)
        data["starvation_boost"] = round(self.starvation_boost, 4)
        data["sla_risk_boost"] = round(self.sla_risk_boost, 4)
        data["recovery_boost"] = round(self.recovery_boost, 4)
        data["reasons"] = list(self.reasons)
        return data


@dataclass(frozen=True)
class RobotCandidateScore:
    robot_id: str
    eligible: bool
    cost: float
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "eligible": self.eligible,
            "cost": round(self.cost, 4) if math.isfinite(self.cost) else None,
            "reasons": list(self.reasons),
        }


def rank_tasks(
    orders: Sequence[Any],
    sla_records: Mapping[str, OrderSlaRecord],
    *,
    now: float,
    starvation_age_s: float = 120.0,
    requeued_order_ids: set[str] | frozenset[str] = frozenset(),
) -> list[TaskPriorityScore]:
    """Deterministically rank pending/active tasks with critical-order protection.

    Unlike unbounded aging boosts, starvation aging is capped strictly below a
    single priority tier step so an aged LOW task cannot preempt a CRITICAL or
    SLA-breaching order while still preventing starvation within equal/adjacent tiers.
    """
    ts = float(now)
    scored: list[TaskPriorityScore] = []
    for order in orders:
        oid = str(getattr(order, "order_id", ""))
        req = getattr(order, "request", None)
        raw_prio = getattr(req, "priority", getattr(order, "priority", 1))
        prio = priority_from_value(raw_prio)
        created_at = float(getattr(order, "created_at", ts))
        age_s = max(0.0, ts - created_at)
        rec = sla_records.get(oid)

        # Tier base keeps CRITICAL orders protected above aged LOW tasks.
        base = float(PRIORITY_RANK[prio]) * 10.0
        reasons: list[str] = [f"priority={prio.value}"]

        remaining: float | None = None
        sla_boost = 0.0
        if rec is not None:
            remaining = rec.completion_deadline_s - ts
            if rec.state is SlaState.BREACHED or remaining <= 0.0:
                sla_boost = 20.0
                reasons.append("sla_breached")
            elif rec.state is SlaState.AT_RISK:
                sla_boost = 8.0 + 6.0 * max(0.0, min(1.0, rec.risk_score))
                reasons.append(f"sla_at_risk({rec.risk_score:.2f})")
            else:
                sla_boost = 3.0 * max(0.0, min(1.0, rec.risk_score))

        # Bounded starvation boost (max 6.0 < 10.0 priority tier gap).
        starvation_boost = 0.0
        if starvation_age_s > 0.0 and age_s > 0.0:
            starvation_boost = min(6.0, (age_s / starvation_age_s) * 3.0)
            if age_s >= starvation_age_s:
                reasons.append(f"starvation_prevention({age_s:.0f}s)")

        recovery_boost = 4.0 if oid in requeued_order_ids else 0.0
        if recovery_boost > 0.0:
            reasons.append("recovery_requeued")

        scored.append(
            TaskPriorityScore(
                order_id=oid,
                base_priority=prio.value,
                effective_score=base + sla_boost + starvation_boost + recovery_boost,
                remaining_deadline_s=remaining,
                age_s=age_s,
                starvation_boost=starvation_boost,
                sla_risk_boost=sla_boost,
                recovery_boost=recovery_boost,
                reasons=tuple(reasons),
            )
        )

    scored.sort(
        key=lambda s: (
            -s.effective_score,
            s.remaining_deadline_s if s.remaining_deadline_s is not None else float("inf"),
            s.order_id,
        )
    )
    return scored


def score_robot_candidates(
    order: Any,
    robots: Mapping[str, Any],
    *,
    distance_fn: Callable[[str, Any], float | None],
    congestion_by_node: Mapping[str, float] | None = None,
    workloads: Mapping[str, int] | None = None,
    battery_min: float = 0.25,
    expected_duration_s: float = 30.0,
    recovery_penalties: Mapping[str, float] | None = None,
    blocked_robots: set[str] | frozenset[str] = frozenset(),
) -> list[RobotCandidateScore]:
    """Score candidate robots deterministically (lower cost is preferred)."""
    req = getattr(order, "request", order)
    required_caps = set(getattr(req, "required_capabilities", ()) or ())
    payload_kg = float(getattr(req, "payload_kg", 0.0) or 0.0)
    pickup = getattr(req, "pickup_node", "")
    cong = congestion_by_node or {}
    loads = workloads or {}
    penalties = recovery_penalties or {}
    max_load = max([1, *loads.values()])

    results: list[RobotCandidateScore] = []
    for rid, robot in sorted(robots.items()):
        reasons: list[str] = []
        if rid in blocked_robots:
            results.append(RobotCandidateScore(rid, False, float("inf"), ("safety_or_lifecycle_blocked",)))
            continue
        if not bool(getattr(robot, "available", True)):
            results.append(RobotCandidateScore(rid, False, float("inf"), ("robot_unavailable",)))
            continue
        battery = float(getattr(robot, "battery", 1.0))
        if not math.isfinite(battery) or battery < battery_min:
            results.append(RobotCandidateScore(rid, False, float("inf"), (f"low_battery({battery:.2f})",)))
            continue
        caps = set(getattr(robot, "capabilities", ()) or ())
        if not required_caps.issubset(caps):
            results.append(RobotCandidateScore(rid, False, float("inf"), ("missing_capabilities",)))
            continue
        capacity = float(getattr(robot, "payload_capacity_kg", 0.0) or 0.0)
        if payload_kg > 0.0 and capacity > 0.0 and payload_kg > capacity:
            results.append(RobotCandidateScore(rid, False, float("inf"), ("payload_exceeded",)))
            continue

        dist = distance_fn(rid, order)
        if dist is None or not math.isfinite(dist) or dist < 0.0:
            results.append(RobotCandidateScore(rid, False, float("inf"), ("unreachable",)))
            continue

        dist_cost = min(1.0, dist / 60.0)
        batt_cost = max(0.0, min(1.0, 1.0 - battery))
        cong_cost = max(0.0, min(1.0, float(cong.get(pickup, 0.0))))
        load_cost = float(loads.get(rid, 0)) / float(max_load)
        dur_cost = min(1.0, max(0.0, expected_duration_s) / 180.0)
        rec_pen = max(0.0, float(penalties.get(rid, 0.0)))

        total = 0.35 * dist_cost + 0.20 * batt_cost + 0.15 * cong_cost + 0.15 * load_cost + 0.15 * dur_cost + rec_pen
        reasons.append(f"dist={dist_cost:.2f}")
        reasons.append(f"batt={battery:.2f}")
        reasons.append(f"load={loads.get(rid, 0)}")
        if cong_cost > 0.0:
            reasons.append(f"cong={cong_cost:.2f}")
        if rec_pen > 0.0:
            reasons.append(f"penalty={rec_pen:.2f}")
        results.append(RobotCandidateScore(rid, True, total, tuple(reasons)))

    results.sort(key=lambda c: (not c.eligible, c.cost, c.robot_id))
    return results


def workload_fairness_report(workloads: Mapping[str, float]) -> dict[str, Any]:
    """Summarize fleet workload balance using the existing Jain fairness index."""
    vals = [max(0.0, float(v)) for v in workloads.values()]
    return {
        "jain_fairness_index": round(compute_jain_fairness_index(vals), 4) if vals else None,
        "workloads": {k: round(float(v), 3) for k, v in sorted(workloads.items())},
        "spread": round(max(vals) - min(vals), 3) if vals else 0.0,
    }
