#!/usr/bin/env python3
"""Unit tests for configurable SLA policies, risk prediction, and compliance metrics."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from valtoryn_facility.sla_management import (
    SlaManager,
    SlaPolicy,
    SlaPriority,
    SlaState,
    load_sla_config,
    priority_from_value,
)

ROOT = Path(__file__).resolve().parent.parent


class SlaManagementTests(unittest.TestCase):
    def test_load_repo_sla_policy_yaml(self) -> None:
        policies, detection, escalations = load_sla_config(ROOT / "config" / "ops" / "sla-policies.yaml")
        self.assertEqual(set(policies.keys()), set(SlaPriority))
        self.assertLess(policies[SlaPriority.CRITICAL].completion_target_s, policies[SlaPriority.LOW].completion_target_s)
        self.assertIn("task_timeout_s", detection)
        self.assertGreaterEqual(len(escalations), 1)

    def test_policy_validation_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            SlaPolicy(SlaPriority.HIGH, response_target_s=0.0, completion_target_s=60.0)
        with self.assertRaises(ValueError):
            SlaPolicy(SlaPriority.HIGH, response_target_s=100.0, completion_target_s=60.0)
        with self.assertRaises(ValueError):
            SlaPolicy(SlaPriority.HIGH, response_target_s=10.0, completion_target_s=60.0, warning_ratio=1.0)
        with self.assertRaises(ValueError):
            SlaPolicy(SlaPriority.HIGH, response_target_s=10.0, completion_target_s=60.0, max_retries_before_escalate=0)

    def test_priority_normalization(self) -> None:
        self.assertEqual(priority_from_value("urgent"), SlaPriority.CRITICAL)
        self.assertEqual(priority_from_value(3), SlaPriority.CRITICAL)
        self.assertEqual(priority_from_value(2), SlaPriority.HIGH)
        self.assertEqual(priority_from_value(1), SlaPriority.NORMAL)
        self.assertEqual(priority_from_value(0), SlaPriority.LOW)
        with self.assertRaises(ValueError):
            priority_from_value("banana")

    def test_risk_prediction_breach_escalation_and_compliance_metrics(self) -> None:
        mgr = SlaManager()
        # Empty compliance returns None rather than fabricating 100%.
        self.assertIsNone(mgr.compliance_metrics()["compliance_pct"])

        mgr.register_order("o-crit", SlaPriority.CRITICAL, 0.0, zone="zone_a")
        mgr.register_order("o-low", SlaPriority.LOW, 0.0, zone="zone_b")
        mgr.record_start("o-crit", 5.0)

        # Projected ETA pushes o-crit past its 90s deadline -> AT_RISK.
        ev1 = mgr.evaluate(20.0, eta_by_order={"o-crit": 85.0})
        self.assertTrue(any(e["event"] == "SLA_AT_RISK" and e["order_id"] == "o-crit" for e in ev1))
        self.assertEqual(mgr.get_record("o-crit").state, SlaState.AT_RISK)  # type: ignore[union-attr]

        # Past deadline -> BREACHED; after escalation grace (10s) -> SLA_ESCALATED.
        ev2 = mgr.evaluate(95.0)
        self.assertTrue(any(e["event"] == "SLA_BREACHED" and e["order_id"] == "o-crit" for e in ev2))
        ev3 = mgr.evaluate(110.0)
        self.assertTrue(any(e["event"] == "SLA_ESCALATED" and e["order_id"] == "o-crit" for e in ev3))

        mgr.record_completion("o-crit", 110.0)
        mgr.record_completion("o-low", 100.0)
        metrics = mgr.compliance_metrics()
        self.assertEqual(metrics["evaluated_orders"], 2)
        self.assertEqual(metrics["compliance_pct"], 50.0)
        self.assertEqual(metrics["counts"]["MET"], 1)
        self.assertEqual(metrics["counts"]["BREACHED"], 1)

        # Zone filtering returns exact per-zone compliance.
        self.assertEqual(mgr.compliance_metrics(zone="zone_a")["compliance_pct"], 0.0)
        self.assertEqual(mgr.compliance_metrics(zone="zone_b")["compliance_pct"], 100.0)

    def test_custom_yaml_override_and_policy_update_history(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "sla.yaml"
            cfg.write_text(
                "policies:\n  HIGH:\n    response_target_s: 12\n    completion_target_s: 45\n",
                encoding="utf-8",
            )
            policies, _, _ = load_sla_config(cfg)
            self.assertEqual(policies[SlaPriority.HIGH].completion_target_s, 45.0)

        mgr = SlaManager()
        updated = mgr.update_policy("HIGH", {"completion_target_s": 120.0}, updated_by="lead", now=10.0)
        self.assertEqual(updated.completion_target_s, 120.0)
        self.assertEqual(len(mgr.snapshot()["policy_history"]), 1)


if __name__ == "__main__":
    unittest.main()
