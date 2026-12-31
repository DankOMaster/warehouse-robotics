"""Configurable SLA policy management, risk prediction, and breach tracking.

Supports priority-based SLA tiers (CRITICAL, HIGH, NORMAL, LOW), YAML-loaded
policies, task response/completion deadline tracking, projected ETA risk
prediction, breach detection, escalation grace timers, historical records, and
filtered real-data compliance metrics.

No metrics are fabricated: compliance percentages return ``None`` when no
completed or breached orders fall inside the requested filter window.
"""
from __future__ import annotations

import enum
import math
import threading
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml


class SlaPriority(str, enum.Enum):
    """Canonical SLA priority tiers."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


PRIORITY_RANK: dict[SlaPriority, int] = {
    SlaPriority.LOW: 0,
    SlaPriority.NORMAL: 1,
    SlaPriority.HIGH: 2,
    SlaPriority.CRITICAL: 3,
}


def priority_from_value(value: int | str | SlaPriority) -> SlaPriority:
    """Normalize numeric (0..3+) or text priorities to ``SlaPriority``."""
    if isinstance(value, SlaPriority):
        return value
    if isinstance(value, str):
        key = value.strip().upper()
        if key in ("CRITICAL", "URGENT", "P0"):
            return SlaPriority.CRITICAL
        if key in ("HIGH", "P1"):
            return SlaPriority.HIGH
        if key in ("NORMAL", "MEDIUM", "STANDARD", "P2"):
            return SlaPriority.NORMAL
        if key in ("LOW", "P3"):
            return SlaPriority.LOW
        raise ValueError(f"unknown SLA priority {value!r}")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"invalid SLA priority {value!r}")
    if value >= 3:
        return SlaPriority.CRITICAL
    if value == 2:
        return SlaPriority.HIGH
    if value == 1:
        return SlaPriority.NORMAL
    return SlaPriority.LOW


class SlaState(str, enum.Enum):
    ON_TRACK = "ON_TRACK"
    AT_RISK = "AT_RISK"
    BREACHED = "BREACHED"
    MET = "MET"
    CANCELLED = "CANCELLED"


def _pos_finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    out = float(value)
    if not math.isfinite(out) or out <= 0.0:
        raise ValueError(f"{name} must be positive and finite")
    return out


def _nonneg_finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    out = float(value)
    if not math.isfinite(out) or out < 0.0:
        raise ValueError(f"{name} must be non-negative and finite")
    return out


@dataclass(frozen=True)
class SlaPolicy:
    """Configurable SLA thresholds for one priority tier."""

    priority: SlaPriority
    response_target_s: float
    completion_target_s: float
    warning_ratio: float = 0.75
    risk_margin_s: float = 30.0
    escalation_grace_s: float = 30.0
    max_retries_before_escalate: int = 3

    def __post_init__(self) -> None:
        resp = _pos_finite(self.response_target_s, "response_target_s")
        comp = _pos_finite(self.completion_target_s, "completion_target_s")
        if comp < resp:
            raise ValueError("completion_target_s must be >= response_target_s")
        warn = _pos_finite(self.warning_ratio, "warning_ratio")
        if warn >= 1.0:
            raise ValueError("warning_ratio must be strictly between 0 and 1")
        _nonneg_finite(self.risk_margin_s, "risk_margin_s")
        _nonneg_finite(self.escalation_grace_s, "escalation_grace_s")
        if isinstance(self.max_retries_before_escalate, bool) or self.max_retries_before_escalate < 1:
            raise ValueError("max_retries_before_escalate must be >= 1")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["priority"] = self.priority.value
        return data


def default_sla_policies() -> dict[SlaPriority, SlaPolicy]:
    return {
        SlaPriority.CRITICAL: SlaPolicy(SlaPriority.CRITICAL, 15.0, 90.0, 0.70, 20.0, 10.0, 2),
        SlaPriority.HIGH: SlaPolicy(SlaPriority.HIGH, 30.0, 180.0, 0.75, 30.0, 20.0, 3),
        SlaPriority.NORMAL: SlaPolicy(SlaPriority.NORMAL, 60.0, 360.0, 0.80, 45.0, 60.0, 3),
        SlaPriority.LOW: SlaPolicy(SlaPriority.LOW, 180.0, 720.0, 0.85, 60.0, 120.0, 3),
    }


def load_sla_config(path: Path | str | None = None) -> tuple[dict[SlaPriority, SlaPolicy], dict[str, Any], list[dict[str, Any]]]:
    """Load SLA policies, detection thresholds, and escalation rules from YAML."""
    if path is None:
        return default_sla_policies(), {}, []
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError("SLA configuration file must contain a YAML mapping")
    policies = default_sla_policies()
    raw_policies = raw.get("policies")
    if raw_policies is not None:
        if not isinstance(raw_policies, Mapping):
            raise ValueError("'policies' must be a mapping of priority -> policy")
        for key, body in raw_policies.items():
            prio = priority_from_value(str(key))
            if not isinstance(body, Mapping):
                raise ValueError(f"policy for {prio.value} must be a mapping")
            base = policies[prio]
            policies[prio] = SlaPolicy(
                priority=prio,
                response_target_s=float(body.get("response_target_s", base.response_target_s)),
                completion_target_s=float(body.get("completion_target_s", base.completion_target_s)),
                warning_ratio=float(body.get("warning_ratio", base.warning_ratio)),
                risk_margin_s=float(body.get("risk_margin_s", base.risk_margin_s)),
                escalation_grace_s=float(body.get("escalation_grace_s", base.escalation_grace_s)),
                max_retries_before_escalate=int(
                    body.get("max_retries_before_escalate", base.max_retries_before_escalate)
                ),
            )
    detection = dict(raw.get("detection") or {}) if isinstance(raw.get("detection"), Mapping) else {}
    raw_esc = raw.get("escalations")
    escalations = [dict(item) for item in raw_esc if isinstance(item, Mapping)] if isinstance(raw_esc, list) else []
    return policies, detection, escalations


@dataclass
class OrderSlaRecord:
    """Live and historical SLA tracking state for one order/task."""

    order_id: str
    priority: SlaPriority
    zone: str
    created_at: float
    response_deadline_s: float
    completion_deadline_s: float
    started_at: float | None = None
    completed_at: float | None = None
    response_time_s: float | None = None
    completion_time_s: float | None = None
    estimated_remaining_s: float | None = None
    risk_score: float = 0.0
    state: SlaState = SlaState.ON_TRACK
    breach_detected_at: float | None = None
    response_breached: bool = False
    escalated: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "priority": self.priority.value,
            "zone": self.zone,
            "created_at": round(self.created_at, 3),
            "response_deadline_s": round(self.response_deadline_s, 3),
            "completion_deadline_s": round(self.completion_deadline_s, 3),
            "started_at": None if self.started_at is None else round(self.started_at, 3),
            "completed_at": None if self.completed_at is None else round(self.completed_at, 3),
            "response_time_s": None if self.response_time_s is None else round(self.response_time_s, 3),
            "completion_time_s": None if self.completion_time_s is None else round(self.completion_time_s, 3),
            "estimated_remaining_s": (
                None if self.estimated_remaining_s is None else round(self.estimated_remaining_s, 3)
            ),
            "risk_score": round(self.risk_score, 4),
            "state": self.state.value,
            "breach_detected_at": (
                None if self.breach_detected_at is None else round(self.breach_detected_at, 3)
            ),
            "response_breached": self.response_breached,
            "escalated": self.escalated,
            "notes": self.notes,
        }


def _percentile(values: Sequence[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((pct / 100.0) * len(ordered))) - 1))
    return round(ordered[idx], 3)


class SlaManager:
    """Thread-safe SLA policy registry, deadline evaluator, and metrics engine."""

    def __init__(
        self,
        policies: Mapping[SlaPriority, SlaPolicy] | None = None,
        *,
        max_history: int = 2000,
    ) -> None:
        self._lock = threading.RLock()
        self._policies: dict[SlaPriority, SlaPolicy] = (
            dict(policies) if policies is not None else default_sla_policies()
        )
        self._records: dict[str, OrderSlaRecord] = {}
        self._order_ids: deque[str] = deque()
        self._max_history = max(50, int(max_history))
        self._policy_history: deque[dict[str, Any]] = deque(maxlen=100)

    def get_policy(self, priority: int | str | SlaPriority) -> SlaPolicy:
        prio = priority_from_value(priority)
        with self._lock:
            return self._policies[prio]

    def policies_snapshot(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {p.value: pol.to_dict() for p, pol in self._policies.items()}

    def update_policy(
        self,
        priority: int | str | SlaPriority,
        updates: Mapping[str, Any],
        *,
        updated_by: str = "operator",
        now: float = 0.0,
    ) -> SlaPolicy:
        prio = priority_from_value(priority)
        with self._lock:
            current = self._policies[prio]
            new_policy = SlaPolicy(
                priority=prio,
                response_target_s=float(updates.get("response_target_s", current.response_target_s)),
                completion_target_s=float(updates.get("completion_target_s", current.completion_target_s)),
                warning_ratio=float(updates.get("warning_ratio", current.warning_ratio)),
                risk_margin_s=float(updates.get("risk_margin_s", current.risk_margin_s)),
                escalation_grace_s=float(updates.get("escalation_grace_s", current.escalation_grace_s)),
                max_retries_before_escalate=int(
                    updates.get("max_retries_before_escalate", current.max_retries_before_escalate)
                ),
            )
            self._policies[prio] = new_policy
            self._policy_history.append(
                {
                    "timestamp": round(float(now), 3),
                    "updated_by": updated_by.strip() or "operator",
                    "priority": prio.value,
                    "policy": new_policy.to_dict(),
                }
            )
            return new_policy

    def register_order(
        self,
        order_id: str,
        priority: int | str | SlaPriority,
        created_at: float,
        *,
        deadline_s: float | None = None,
        zone: str = "",
    ) -> OrderSlaRecord:
        prio = priority_from_value(priority)
        created = float(created_at)
        if not math.isfinite(created):
            raise ValueError("created_at must be finite")
        with self._lock:
            existing = self._records.get(order_id)
            if existing is not None:
                return existing
            policy = self._policies[prio]
            comp_dl = (
                float(deadline_s)
                if deadline_s is not None and math.isfinite(float(deadline_s)) and float(deadline_s) > created
                else created + policy.completion_target_s
            )
            resp_dl = min(comp_dl, created + policy.response_target_s)
            rec = OrderSlaRecord(
                order_id=order_id,
                priority=prio,
                zone=str(zone),
                created_at=created,
                response_deadline_s=resp_dl,
                completion_deadline_s=comp_dl,
            )
            self._records[order_id] = rec
            self._order_ids.append(order_id)
            while len(self._order_ids) > self._max_history:
                old_id = self._order_ids.popleft()
                old = self._records.get(old_id)
                if old is not None and old.state in (SlaState.MET, SlaState.BREACHED, SlaState.CANCELLED):
                    if old.completed_at is not None:
                        self._records.pop(old_id, None)
            return rec

    def record_start(self, order_id: str, started_at: float) -> OrderSlaRecord | None:
        with self._lock:
            rec = self._records.get(order_id)
            if rec is None or rec.started_at is not None:
                return rec
            ts = float(started_at)
            rec.started_at = ts
            rec.response_time_s = max(0.0, ts - rec.created_at)
            if ts > rec.response_deadline_s:
                rec.response_breached = True
            return rec

    def record_completion(
        self, order_id: str, completed_at: float, *, cancelled: bool = False
    ) -> OrderSlaRecord | None:
        with self._lock:
            rec = self._records.get(order_id)
            if rec is None:
                return None
            if rec.completed_at is not None:
                return rec
            ts = float(completed_at)
            rec.completed_at = ts
            rec.completion_time_s = max(0.0, ts - rec.created_at)
            if cancelled:
                rec.state = SlaState.CANCELLED
                rec.risk_score = 0.0
            elif ts > rec.completion_deadline_s:
                rec.state = SlaState.BREACHED
                rec.risk_score = 1.0
                if rec.breach_detected_at is None:
                    rec.breach_detected_at = ts
            else:
                rec.state = SlaState.MET
                rec.risk_score = 0.0
            return rec

    def evaluate(
        self,
        now: float,
        *,
        eta_by_order: Mapping[str, float | None] | None = None,
    ) -> list[dict[str, Any]]:
        """Evaluate active SLA records and return state-transition events."""
        ts = float(now)
        etas = eta_by_order or {}
        transitions: list[dict[str, Any]] = []
        with self._lock:
            for rec in self._records.values():
                if rec.completed_at is not None or rec.state is SlaState.CANCELLED:
                    continue
                policy = self._policies[rec.priority]
                window = max(1e-6, rec.completion_deadline_s - rec.created_at)
                elapsed = max(0.0, ts - rec.created_at)
                ratio = elapsed / window
                eta = etas.get(rec.order_id)
                rec.estimated_remaining_s = None if eta is None or not math.isfinite(eta) else max(0.0, float(eta))
                remaining = rec.completion_deadline_s - ts

                if rec.started_at is None and ts > rec.response_deadline_s:
                    rec.response_breached = True

                prev = rec.state
                projected_breach = (
                    rec.estimated_remaining_s is not None
                    and (ts + rec.estimated_remaining_s) > rec.completion_deadline_s
                )
                margin_risk = remaining <= policy.risk_margin_s
                ratio_risk = ratio >= policy.warning_ratio

                if ts > rec.completion_deadline_s:
                    rec.state = SlaState.BREACHED
                    rec.risk_score = 1.0
                    if rec.breach_detected_at is None:
                        rec.breach_detected_at = ts
                    if not rec.escalated and (ts - rec.breach_detected_at) >= policy.escalation_grace_s:
                        rec.escalated = True
                        transitions.append(
                            {
                                "event": "SLA_ESCALATED",
                                "order_id": rec.order_id,
                                "priority": rec.priority.value,
                                "zone": rec.zone,
                                "timestamp": ts,
                            }
                        )
                elif projected_breach or margin_risk or ratio_risk or rec.response_breached:
                    rec.state = SlaState.AT_RISK
                    eta_risk = 0.0
                    if rec.estimated_remaining_s is not None:
                        slack = remaining - rec.estimated_remaining_s
                        if slack <= 0.0:
                            eta_risk = 0.95
                        elif slack < policy.risk_margin_s:
                            eta_risk = 0.70 + 0.25 * (1.0 - slack / max(1.0, policy.risk_margin_s))
                    rec.risk_score = min(0.99, max(ratio, eta_risk, 0.75 if rec.response_breached else 0.0))
                else:
                    rec.state = SlaState.ON_TRACK
                    rec.risk_score = min(0.69, max(0.0, ratio))

                if rec.state != prev:
                    transitions.append(
                        {
                            "event": f"SLA_{rec.state.value}",
                            "order_id": rec.order_id,
                            "priority": rec.priority.value,
                            "zone": rec.zone,
                            "risk_score": round(rec.risk_score, 4),
                            "timestamp": ts,
                        }
                    )
        return transitions

    def get_record(self, order_id: str) -> OrderSlaRecord | None:
        with self._lock:
            return self._records.get(order_id)

    def _filtered(
        self,
        *,
        priority: str = "",
        state: str = "",
        zone: str = "",
        order_id: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> list[OrderSlaRecord]:
        prio_f = priority.strip().upper()
        state_f = state.strip().upper()
        zone_f = zone.strip().lower()
        oid_f = order_id.strip().lower()
        out: list[OrderSlaRecord] = []
        for rec in self._records.values():
            if prio_f and rec.priority.value != prio_f:
                continue
            if state_f and rec.state.value != state_f:
                continue
            if zone_f and zone_f not in rec.zone.lower():
                continue
            if oid_f and oid_f not in rec.order_id.lower():
                continue
            if from_t is not None and rec.created_at < from_t:
                continue
            if to_t is not None and rec.created_at > to_t:
                continue
            out.append(rec)
        out.sort(key=lambda r: (-r.risk_score, r.completion_deadline_s, r.order_id))
        return out

    def compliance_metrics(
        self,
        *,
        priority: str = "",
        zone: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            recs = self._filtered(priority=priority, zone=zone, from_t=from_t, to_t=to_t)
            counts = {s.value: 0 for s in SlaState}
            resp_times: list[float] = []
            comp_times: list[float] = []
            by_prio: dict[str, dict[str, int]] = {p.value: {"met": 0, "breached": 0, "at_risk": 0, "on_track": 0} for p in SlaPriority}
            for rec in recs:
                counts[rec.state.value] += 1
                if rec.response_time_s is not None:
                    resp_times.append(rec.response_time_s)
                if rec.completion_time_s is not None and rec.state is not SlaState.CANCELLED:
                    comp_times.append(rec.completion_time_s)
                bucket = by_prio[rec.priority.value]
                if rec.state is SlaState.MET:
                    bucket["met"] += 1
                elif rec.state is SlaState.BREACHED:
                    bucket["breached"] += 1
                elif rec.state is SlaState.AT_RISK:
                    bucket["at_risk"] += 1
                elif rec.state is SlaState.ON_TRACK:
                    bucket["on_track"] += 1

            evaluated_total = counts[SlaState.MET.value] + counts[SlaState.BREACHED.value]
            compliance_pct = (
                round((counts[SlaState.MET.value] / evaluated_total) * 100.0, 2)
                if evaluated_total > 0
                else None
            )
            return {
                "total_orders": len(recs),
                "evaluated_orders": evaluated_total,
                "compliance_pct": compliance_pct,
                "counts": counts,
                "response_breaches": sum(1 for r in recs if r.response_breached),
                "avg_response_time_s": round(sum(resp_times) / len(resp_times), 3) if resp_times else None,
                "avg_completion_time_s": round(sum(comp_times) / len(comp_times), 3) if comp_times else None,
                "p95_completion_time_s": _percentile(comp_times, 95.0),
                "by_priority": by_prio,
            }

    def snapshot(
        self,
        *,
        priority: str = "",
        state: str = "",
        zone: str = "",
        order_id: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        with self._lock:
            records = self._filtered(
                priority=priority,
                state=state,
                zone=zone,
                order_id=order_id,
                from_t=from_t,
                to_t=to_t,
            )
            return {
                "policies": self.policies_snapshot(),
                "metrics": self.compliance_metrics(
                    priority=priority, zone=zone, from_t=from_t, to_t=to_t
                ),
                "records": [r.to_dict() for r in records[: max(1, limit)]],
                "policy_history": list(self._policy_history)[-20:],
            }
