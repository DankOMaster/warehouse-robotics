"""Extensible in-process notification dispatcher and bounded escalation engine.

Works entirely without external credentials via an in-memory ring buffer and
cooldown deduplication. Optional external notification sinks (email, Slack,
webhooks) can be registered through the ``NotificationSink`` protocol only when
credentials and integrations are supplied by the operator.
"""
from __future__ import annotations

import enum
import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Protocol, Sequence

logger = logging.getLogger("valtoryn.ops_notifications")


class NotificationSeverity(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


_SEV_RANK: dict[NotificationSeverity, int] = {
    NotificationSeverity.INFO: 0,
    NotificationSeverity.WARNING: 1,
    NotificationSeverity.HIGH: 2,
    NotificationSeverity.CRITICAL: 3,
}


class NotificationKind(str, enum.Enum):
    SLA_WARNING = "SLA_WARNING"
    SLA_BREACH = "SLA_BREACH"
    INCIDENT_DETECTED = "INCIDENT_DETECTED"
    INCIDENT_ESCALATED = "INCIDENT_ESCALATED"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    ROBOT_DOWNTIME = "ROBOT_DOWNTIME"
    ORDER_DELAY = "ORDER_DELAY"
    INVENTORY_MISMATCH = "INVENTORY_MISMATCH"


@dataclass(frozen=True)
class EscalationRule:
    """Configurable bounded escalation rule for unresolved incidents."""

    rule_id: str
    category: str  # exact category or "*"
    severity: NotificationSeverity
    after_s: float
    target_role: str
    channel: str = "in_app"
    repeat_interval_s: float = 120.0
    max_escalations: int = 3

    def __post_init__(self) -> None:
        if not self.rule_id:
            raise ValueError("rule_id is required")
        if self.after_s < 0.0:
            raise ValueError("after_s must be non-negative")
        if self.repeat_interval_s <= 0.0:
            raise ValueError("repeat_interval_s must be positive")
        if isinstance(self.max_escalations, bool) or self.max_escalations < 1:
            raise ValueError("max_escalations must be >= 1")

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["severity"] = self.severity.value
        return out


def default_escalation_rules() -> list[EscalationRule]:
    return [
        EscalationRule("esc-critical", "*", NotificationSeverity.CRITICAL, 30.0, "shift_supervisor", "in_app", 60.0, 3),
        EscalationRule("esc-sla-breach", "SLA_BREACH", NotificationSeverity.HIGH, 20.0, "operations_lead", "in_app", 120.0, 3),
        EscalationRule("esc-robot-downtime", "ROBOT_UNAVAILABLE", NotificationSeverity.HIGH, 60.0, "maintenance_oncall", "in_app", 180.0, 2),
    ]


def parse_escalation_rules(raw_rules: Sequence[Mapping[str, Any]]) -> list[EscalationRule]:
    rules: list[EscalationRule] = []
    for item in raw_rules:
        sev = str(item.get("severity", "HIGH")).upper()
        if sev == "MEDIUM":
            sev = "WARNING"
        rules.append(
            EscalationRule(
                rule_id=str(item["rule_id"]),
                category=str(item.get("category", "*")).upper(),
                severity=NotificationSeverity(sev),
                after_s=float(item.get("after_s", 30.0)),
                target_role=str(item.get("target_role", "operator")),
                channel=str(item.get("channel", "in_app")),
                repeat_interval_s=float(item.get("repeat_interval_s", 120.0)),
                max_escalations=int(item.get("max_escalations", 3)),
            )
        )
    return rules


@dataclass
class OpsNotification:
    notification_id: str
    kind: NotificationKind
    severity: NotificationSeverity
    title: str
    message: str
    entity_key: str
    created_at: float
    target_role: str = "operator"
    channel: str = "in_app"
    metadata: dict[str, Any] | None = None
    acknowledged: bool = False
    acknowledged_by: str = ""
    acknowledged_at: float | None = None
    ack_note: str = ""
    occurrences: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "notification_id": self.notification_id,
            "kind": self.kind.value,
            "severity": self.severity.value,
            "title": self.title,
            "message": self.message,
            "entity_key": self.entity_key,
            "created_at": round(self.created_at, 3),
            "target_role": self.target_role,
            "channel": self.channel,
            "metadata": dict(self.metadata or {}),
            "acknowledged": self.acknowledged,
            "acknowledged_by": self.acknowledged_by,
            "acknowledged_at": (
                None if self.acknowledged_at is None else round(self.acknowledged_at, 3)
            ),
            "ack_note": self.ack_note,
            "occurrences": self.occurrences,
        }


class NotificationSink(Protocol):
    """Optional external delivery adapter (only attached when configured)."""

    def deliver(self, notification: OpsNotification) -> None: ...


class NotificationDispatcher:
    """Thread-safe notification hub with deduplication and bounded escalation."""

    def __init__(
        self,
        rules: Sequence[EscalationRule] | None = None,
        *,
        dedup_cooldown_s: float = 30.0,
        max_history: int = 500,
    ) -> None:
        self._lock = threading.RLock()
        self.dedup_cooldown_s = max(0.0, float(dedup_cooldown_s))
        self.rules: list[EscalationRule] = (
            list(rules) if rules is not None else default_escalation_rules()
        )
        self._seq = 0
        self._history: deque[OpsNotification] = deque(maxlen=max(20, int(max_history)))
        self._by_id: dict[str, OpsNotification] = {}
        self._last_sent: dict[tuple[str, str], tuple[float, OpsNotification]] = {}
        self._sinks: list[NotificationSink] = []
        self._sink_errors = 0
        self._suppressed = 0
        self._escalation_state: dict[tuple[str, str], tuple[int, float]] = {}

    def register_sink(self, sink: NotificationSink) -> None:
        with self._lock:
            self._sinks.append(sink)

    def emit(
        self,
        kind: NotificationKind,
        severity: NotificationSeverity,
        title: str,
        message: str,
        *,
        entity_key: str,
        now: float,
        target_role: str = "operator",
        channel: str = "in_app",
        metadata: Mapping[str, Any] | None = None,
    ) -> tuple[OpsNotification, bool]:
        ts = float(now)
        dedup = (kind.value, entity_key)
        sinks: list[NotificationSink]
        with self._lock:
            prev = self._last_sent.get(dedup)
            if prev is not None and (ts - prev[0]) < self.dedup_cooldown_s:
                prev[1].occurrences += 1
                self._suppressed += 1
                return prev[1], False
            self._seq += 1
            nid = f"NTF-{self._seq:05d}"
            note = OpsNotification(
                notification_id=nid,
                kind=kind,
                severity=severity,
                title=title,
                message=message,
                entity_key=entity_key,
                created_at=ts,
                target_role=target_role,
                channel=channel,
                metadata=dict(metadata or {}),
            )
            if self._history.maxlen is not None and len(self._history) >= self._history.maxlen:
                evicted = self._history[0]
                self._by_id.pop(evicted.notification_id, None)
            self._history.append(note)
            self._by_id[nid] = note
            self._last_sent[dedup] = (ts, note)
            sinks = list(self._sinks)

        for sink in sinks:
            try:
                sink.deliver(note)
            except Exception as exc:  # noqa: BLE001 - isolate external sink failure
                with self._lock:
                    self._sink_errors += 1
                logger.warning("notification sink delivery failed: %s", exc)
        return note, True

    def acknowledge(
        self, notification_id: str, *, operator: str = "operator", now: float, note: str = ""
    ) -> OpsNotification:
        with self._lock:
            entry = self._by_id.get(notification_id)
            if entry is None:
                raise KeyError(f"unknown notification {notification_id!r}")
            entry.acknowledged = True
            entry.acknowledged_by = operator.strip() or "operator"
            entry.acknowledged_at = float(now)
            entry.ack_note = note
            return entry

    def evaluate_escalations(
        self,
        incidents: Sequence[Mapping[str, Any]],
        *,
        now: float,
    ) -> list[dict[str, Any]]:
        """Emit bounded escalations for unresolved incidents matching policy rules."""
        ts = float(now)
        triggered: list[dict[str, Any]] = []
        for inc in incidents:
            if str(inc.get("status")) == "RESOLVED":
                continue
            iid = str(inc.get("incident_id", ""))
            category = str(inc.get("category", "")).upper()
            raw_sev = str(inc.get("severity", "LOW")).upper()
            sev = NotificationSeverity.WARNING if raw_sev == "MEDIUM" else NotificationSeverity(raw_sev)
            age = ts - float(inc.get("detected_at", ts))
            for rule in self.rules:
                if rule.category not in ("*", category):
                    continue
                if _SEV_RANK[sev] < _SEV_RANK[rule.severity]:
                    continue
                if age < rule.after_s:
                    continue
                state_key = (iid, rule.rule_id)
                with self._lock:
                    count, last_at = self._escalation_state.get(state_key, (0, -1e18))
                    if count >= rule.max_escalations:
                        continue
                    if count > 0 and (ts - last_at) < rule.repeat_interval_s:
                        continue
                    self._escalation_state[state_key] = (count + 1, ts)
                note, _ = self.emit(
                    NotificationKind.INCIDENT_ESCALATED,
                    sev,
                    f"Escalation: {category} ({iid})",
                    f"Unresolved for {age:.1f}s; escalating to {rule.target_role} "
                    f"(level {count + 1}/{rule.max_escalations})",
                    entity_key=f"{iid}:{rule.rule_id}:{count + 1}",
                    now=ts,
                    target_role=rule.target_role,
                    channel=rule.channel,
                    metadata={"incident_id": iid, "rule_id": rule.rule_id, "level": count + 1},
                )
                triggered.append(
                    {
                        "incident_id": iid,
                        "rule_id": rule.rule_id,
                        "level": count + 1,
                        "target_role": rule.target_role,
                        "notification_id": note.notification_id,
                    }
                )
        return triggered

    def list_notifications(
        self,
        *,
        severity: str = "",
        kind: str = "",
        acknowledged: bool | None = None,
        from_t: float | None = None,
        to_t: float | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        sev_f = severity.strip().upper()
        kind_f = kind.strip().upper()
        with self._lock:
            out: list[OpsNotification] = []
            for entry in reversed(self._history):
                if sev_f and entry.severity.value != sev_f:
                    continue
                if kind_f and entry.kind.value != kind_f:
                    continue
                if acknowledged is not None and entry.acknowledged != acknowledged:
                    continue
                if from_t is not None and entry.created_at < from_t:
                    continue
                if to_t is not None and entry.created_at > to_t:
                    continue
                out.append(entry)
                if len(out) >= max(1, limit):
                    break
            return [e.to_dict() for e in out]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            by_sev = {s.value: 0 for s in NotificationSeverity}
            unacked = 0
            for entry in self._history:
                by_sev[entry.severity.value] += 1
                if not entry.acknowledged:
                    unacked += 1
            return {
                "total_emitted": self._seq,
                "retained": len(self._history),
                "unacknowledged": unacked,
                "suppressed_duplicates": self._suppressed,
                "sink_errors": self._sink_errors,
                "by_severity": by_sev,
                "rules": [r.to_dict() for r in self.rules],
            }
