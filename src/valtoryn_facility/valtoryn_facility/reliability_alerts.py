#!/usr/bin/env python3
"""Stateful predictive maintenance alert manager with deduplication and lifecycle.

Supports configurable severity levels, cooldown-based deduplication, alert
history, operator acknowledgment, and resolution tracking.
"""
from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

logger = logging.getLogger("valtoryn.reliability_alerts")


class AlertSeverity(str, Enum):
    NORMAL = "NORMAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


@dataclass
class PredictiveAlert:
    alert_id: str
    robot_id: str
    alert_type: str
    severity: AlertSeverity
    message: str
    evidence: dict[str, Any]
    created_at: float
    updated_at: float
    status: AlertStatus = AlertStatus.OPEN
    occurrences: int = 1
    acknowledged_by: str = ""
    acknowledged_at: float | None = None
    resolved_at: float | None = None
    resolution_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        data["status"] = self.status.value
        data["created_at"] = round(self.created_at, 3)
        data["updated_at"] = round(self.updated_at, 3)
        if self.acknowledged_at is not None:
            data["acknowledged_at"] = round(self.acknowledged_at, 3)
        if self.resolved_at is not None:
            data["resolved_at"] = round(self.resolved_at, 3)
        return data


_SEVERITY_RANK = {
    AlertSeverity.NORMAL: 0,
    AlertSeverity.LOW: 1,
    AlertSeverity.MEDIUM: 2,
    AlertSeverity.HIGH: 3,
    AlertSeverity.CRITICAL: 4,
}


class PredictiveAlertManager:
    """Thread-safe alert manager preventing excessive duplicate alerts."""

    def __init__(self, *, dedup_cooldown_s: float = 60.0, max_history: int = 300) -> None:
        self.dedup_cooldown_s = max(0.0, float(dedup_cooldown_s))
        self._lock = threading.RLock()
        self._seq = 0
        self._active_by_key: dict[tuple[str, str], PredictiveAlert] = {}
        self._by_id: dict[str, PredictiveAlert] = {}
        self._history: deque[PredictiveAlert] = deque(maxlen=max_history)
        self._last_resolved_at: dict[tuple[str, str], float] = {}
        self._suppressed_count = 0

    def _next_id(self) -> str:
        self._seq += 1
        return f"alt-{self._seq:05d}"

    def raise_alert(
        self,
        robot_id: str,
        alert_type: str,
        severity: AlertSeverity,
        message: str,
        now: float,
        *,
        evidence: dict[str, Any] | None = None,
    ) -> tuple[PredictiveAlert | None, bool]:
        """Raise an alert or deduplicate against an active/cooldown alert.

        Returns ``(alert, is_new)``. When suppressed during cooldown after
        resolution, returns ``(None, False)``.
        """
        key = (robot_id, alert_type)
        with self._lock:
            existing = self._active_by_key.get(key)
            if existing is not None:
                existing.occurrences += 1
                existing.updated_at = float(now)
                existing.evidence = dict(evidence or existing.evidence)
                if _SEVERITY_RANK[severity] > _SEVERITY_RANK[existing.severity]:
                    existing.severity = severity
                self._suppressed_count += 1
                return existing, False

            last_res = self._last_resolved_at.get(key)
            if last_res is not None and (now - last_res) < self.dedup_cooldown_s:
                self._suppressed_count += 1
                return None, False

            alert = PredictiveAlert(
                alert_id=self._next_id(),
                robot_id=robot_id,
                alert_type=alert_type,
                severity=severity,
                message=message,
                evidence=dict(evidence or {}),
                created_at=float(now),
                updated_at=float(now),
            )
            if self._history.maxlen is not None and len(self._history) >= self._history.maxlen:
                evicted = self._history[0]
                if evicted.alert_id not in {a.alert_id for a in self._active_by_key.values()}:
                    self._by_id.pop(evicted.alert_id, None)
            self._active_by_key[key] = alert
            self._by_id[alert.alert_id] = alert
            self._history.append(alert)
            logger.warning(
                "predictive_alert id=%s robot=%s type=%s severity=%s msg=%s",
                alert.alert_id,
                robot_id,
                alert_type,
                severity.value,
                message,
            )
            return alert, True

    def acknowledge(self, alert_id: str, operator: str, now: float) -> PredictiveAlert:
        with self._lock:
            alert = self._by_id.get(alert_id)
            if alert is None:
                raise KeyError(f"unknown alert {alert_id!r}")
            if alert.status is AlertStatus.RESOLVED:
                raise ValueError(f"alert {alert_id!r} is already resolved")
            alert.status = AlertStatus.ACKNOWLEDGED
            alert.acknowledged_by = operator.strip() or "operator"
            alert.acknowledged_at = float(now)
            alert.updated_at = float(now)
            return alert

    def resolve(self, alert_id: str, now: float, *, note: str = "") -> PredictiveAlert:
        with self._lock:
            alert = self._by_id.get(alert_id)
            if alert is None:
                raise KeyError(f"unknown alert {alert_id!r}")
            if alert.status is AlertStatus.RESOLVED:
                return alert
            alert.status = AlertStatus.RESOLVED
            alert.resolved_at = float(now)
            alert.updated_at = float(now)
            alert.resolution_note = note
            key = (alert.robot_id, alert.alert_type)
            self._active_by_key.pop(key, None)
            self._last_resolved_at[key] = float(now)
            return alert

    def open_alerts(self) -> list[dict[str, Any]]:
        with self._lock:
            return [a.to_dict() for a in self._active_by_key.values()]

    def history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return [a.to_dict() for a in list(self._history)[-limit:]]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            open_list = list(self._active_by_key.values())
            by_sev = {s.value: 0 for s in AlertSeverity}
            for a in open_list:
                by_sev[a.severity.value] += 1
            return {
                "open_count": len(open_list),
                "acknowledged_count": sum(1 for a in open_list if a.status is AlertStatus.ACKNOWLEDGED),
                "total_raised": self._seq,
                "suppressed_duplicates": self._suppressed_count,
                "by_severity": by_sev,
            }
