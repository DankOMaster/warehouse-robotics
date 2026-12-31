#!/usr/bin/env python3
"""Unit tests for notification dispatch, deduplication, sinks, and escalations."""
from __future__ import annotations

import unittest

from valtoryn_facility.ops_notifications import (
    EscalationRule,
    NotificationDispatcher,
    NotificationKind,
    NotificationSeverity,
)


class _BrokenSink:
    def deliver(self, notification) -> None:
        raise RuntimeError("smtp down")


class _RecordingSink:
    def __init__(self) -> None:
        self.received: list[str] = []

    def deliver(self, notification) -> None:
        self.received.append(notification.notification_id)


class OpsNotificationsTests(unittest.TestCase):
    def test_dedup_ack_and_sink_error_isolation(self) -> None:
        disp = NotificationDispatcher(dedup_cooldown_s=30.0)
        rec = _RecordingSink()
        disp.register_sink(_BrokenSink())
        disp.register_sink(rec)

        n1, created1 = disp.emit(
            NotificationKind.SLA_BREACH,
            NotificationSeverity.CRITICAL,
            "Breach",
            "Order o1 breached",
            entity_key="o1",
            now=10.0,
        )
        n2, created2 = disp.emit(
            NotificationKind.SLA_BREACH,
            NotificationSeverity.CRITICAL,
            "Breach",
            "Order o1 breached again",
            entity_key="o1",
            now=20.0,
        )
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(n1.notification_id, n2.notification_id)
        self.assertEqual(n1.occurrences, 2)
        self.assertEqual(rec.received, [n1.notification_id])
        self.assertEqual(disp.summary()["sink_errors"], 1)

        disp.acknowledge(n1.notification_id, operator="alice", now=25.0, note="on it")
        acked = disp.list_notifications(acknowledged=True)
        self.assertEqual(len(acked), 1)
        self.assertEqual(acked[0]["acknowledged_by"], "alice")
        self.assertEqual(disp.list_notifications(acknowledged=False), [])

    def test_bounded_escalation_rules(self) -> None:
        rule = EscalationRule(
            rule_id="r-crit",
            category="*",
            severity=NotificationSeverity.HIGH,
            after_s=10.0,
            target_role="oncall",
            repeat_interval_s=30.0,
            max_escalations=2,
        )
        disp = NotificationDispatcher(rules=[rule], dedup_cooldown_s=0.0)
        incidents = [
            {
                "incident_id": "OPS-00001",
                "category": "DEADLOCK",
                "severity": "CRITICAL",
                "status": "DETECTED",
                "detected_at": 0.0,
            },
            {
                "incident_id": "OPS-00002",
                "category": "SLA_BREACH",
                "severity": "HIGH",
                "status": "RESOLVED",
                "detected_at": 0.0,
            },
        ]
        # Too early
        self.assertEqual(disp.evaluate_escalations(incidents, now=5.0), [])
        # First escalation fires (resolved incident ignored)
        e1 = disp.evaluate_escalations(incidents, now=15.0)
        self.assertEqual(len(e1), 1)
        self.assertEqual(e1[0]["level"], 1)
        # Inside repeat interval
        self.assertEqual(disp.evaluate_escalations(incidents, now=30.0), [])
        # Second escalation fires
        e2 = disp.evaluate_escalations(incidents, now=50.0)
        self.assertEqual(len(e2), 1)
        self.assertEqual(e2[0]["level"], 2)
        # Bounded at max_escalations=2
        self.assertEqual(disp.evaluate_escalations(incidents, now=200.0), [])


if __name__ == "__main__":
    unittest.main()
