#!/usr/bin/env python3
"""Tests for PredictiveAlertManager, MaintenanceScheduler, and FleetReliabilityEngine."""
from __future__ import annotations

import unittest

from valtoryn_facility.reliability_alerts import AlertSeverity, AlertStatus, PredictiveAlertManager
from valtoryn_facility.reliability_intelligence import (
    FleetReliabilityEngine,
    MaintenanceRiskLevel,
    MaintenanceScheduler,
    MaintenanceTaskStatus,
    ReliabilityInputs,
    compute_reliability_score,
)


class ReliabilityIntelligenceTests(unittest.TestCase):
    def test_insufficient_data_returns_none_score_and_no_rul(self) -> None:
        inp = ReliabilityInputs(robot_id="amr_01", sample_count=1, fault_count=0)
        res = compute_reliability_score(inp, now=10.0, min_samples=3)
        self.assertFalse(res.data_sufficient)
        self.assertIsNone(res.score)
        self.assertIsNone(res.rul_estimate_hours)
        self.assertEqual(res.rul_status, "insufficient_validated_data")

    def test_reliability_scoring_risk_levels_and_factors(self) -> None:
        healthy = compute_reliability_score(
            ReliabilityInputs(
                robot_id="amr_ok",
                sample_count=10,
                operating_hours=10.0,
                battery_health_pct=96.0,
                uptime_pct=99.0,
                tasks_attempted=20,
                tasks_completed=20,
            ),
            now=20.0,
        )
        self.assertTrue(healthy.data_sufficient)
        self.assertGreaterEqual(healthy.score, 85.0)
        self.assertEqual(healthy.risk_level, MaintenanceRiskLevel.NORMAL)

        degraded = compute_reliability_score(
            ReliabilityInputs(
                robot_id="amr_bad",
                sample_count=10,
                operating_hours=1.0,
                fault_count=4,
                nav_failure_count=4,
                recovery_attempts=4,
                recovery_successes=1,
                battery_health_pct=45.0,
                comm_interruptions=3,
                uptime_pct=50.0,
                tasks_attempted=10,
                tasks_completed=4,
            ),
            now=20.0,
        )
        self.assertIn(degraded.risk_level, (MaintenanceRiskLevel.HIGH, MaintenanceRiskLevel.CRITICAL))
        self.assertTrue(len(degraded.reasons) >= 3)
        self.assertIsNone(degraded.rul_estimate_hours)

    def test_alert_deduplication_ack_and_resolution_cooldown(self) -> None:
        mgr = PredictiveAlertManager(dedup_cooldown_s=30.0)
        a1, is_new1 = mgr.raise_alert("amr_01", "BATTERY_TREND", AlertSeverity.HIGH, "SoH dropping", 10.0)
        self.assertTrue(is_new1)
        a2, is_new2 = mgr.raise_alert("amr_01", "BATTERY_TREND", AlertSeverity.HIGH, "SoH dropping", 15.0)
        self.assertFalse(is_new2)
        self.assertEqual(a1.alert_id, a2.alert_id)
        self.assertEqual(a2.occurrences, 2)

        mgr.acknowledge(a1.alert_id, "ops_alice", 16.0)
        self.assertEqual(a1.status, AlertStatus.ACKNOWLEDGED)
        mgr.resolve(a1.alert_id, 20.0, note="battery inspected")
        self.assertEqual(a1.status, AlertStatus.RESOLVED)

        # Within cooldown window -> suppressed
        suppressed, is_new3 = mgr.raise_alert("amr_01", "BATTERY_TREND", AlertSeverity.HIGH, "repeat", 35.0)
        self.assertIsNone(suppressed)
        self.assertFalse(is_new3)

        # After cooldown window -> allowed
        a4, is_new4 = mgr.raise_alert("amr_01", "BATTERY_TREND", AlertSeverity.HIGH, "new event", 55.0)
        self.assertTrue(is_new4)
        self.assertNotEqual(a4.alert_id, a1.alert_id)

    def test_maintenance_scheduler_approval_capacity_and_availability(self) -> None:
        sched = MaintenanceScheduler(max_concurrent_maintenance=1)
        t1 = sched.create_task("amr_01", "battery", "low SoH", "inspect pack", 10.0, priority=2)
        t2 = sched.create_task("amr_02", "nav", "repeated aborts", "check LiDAR", 10.0, priority=1)

        with self.assertRaises(ValueError):
            sched.approve_and_schedule(t1.task_id, "", 20.0, 10.0)  # missing approval
        with self.assertRaises(ValueError):
            sched.approve_and_schedule(t1.task_id, "ops", 20.0, 10.0, robot_available=False)
        with self.assertRaises(ValueError):
            sched.approve_and_schedule(t1.task_id, "ops", 20.0, 10.0, has_active_task=True)

        sched.approve_and_schedule(t1.task_id, "ops", 20.0, 10.0)
        self.assertEqual(t1.status, MaintenanceTaskStatus.SCHEDULED)

        # Capacity reached (max_concurrent=1)
        with self.assertRaises(ValueError):
            sched.approve_and_schedule(t2.task_id, "ops", 25.0, 12.0)

        sched.set_status(t1.task_id, MaintenanceTaskStatus.COMPLETED, 40.0)
        sched.approve_and_schedule(t2.task_id, "ops", 50.0, 41.0)
        self.assertEqual(t2.status, MaintenanceTaskStatus.SCHEDULED)

    def test_engine_recommendations_and_mtbf_mttr_analytics(self) -> None:
        eng = FleetReliabilityEngine(min_samples=3)
        eng.evaluate_robot(
            ReliabilityInputs(
                robot_id="amr_01",
                sample_count=5,
                operating_hours=1.0,
                fault_count=4,
                nav_failure_count=3,
                recovery_attempts=4,
                recovery_successes=2,
                battery_health_pct=60.0,
                comm_interruptions=2,
                uptime_pct=65.0,
                tasks_attempted=10,
                tasks_completed=6,
            ),
            now=100.0,
        )
        an = eng.analytics(
            total_operating_hours=5.0,
            failure_timestamps_s=[10.0, 30.0, 70.0],
            recovery_durations_s=[4.0, 8.0],
            unavailable_robots=1,
            total_robots=4,
        )
        self.assertEqual(an["fleet_availability_pct"], 75.0)
        self.assertAlmostEqual(an["mtbf_s"], 30.0)
        self.assertAlmostEqual(an["mttr_s"], 6.0)
        self.assertEqual(an["alerts"]["open_count"], 1)
        self.assertEqual(len(an["recommendations"]), 1)
        self.assertFalse(an["recommendations"][0]["auto_executed"])


if __name__ == "__main__":
    unittest.main()
