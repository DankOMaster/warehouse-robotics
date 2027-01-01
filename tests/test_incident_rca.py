#!/usr/bin/env python3
"""Tests for telemetry validation, 5-state health evaluation, statistical anomaly
detection, incident correlation / RCA, and PredictiveAlertManager integration."""
from __future__ import annotations

import math
import unittest

from valtoryn_facility.incident_rca import (
    IncidentEvent,
    RobotTelemetrySample,
    UnifiedHealthState,
    correlate_incident_root_cause,
    detect_statistical_anomalies,
    evaluate_robot_health,
    validate_telemetry_sample,
)
from valtoryn_facility.reliability_alerts import AlertSeverity, PredictiveAlertManager


class TelemetryAndHealthTests(unittest.TestCase):
    def test_invalid_telemetry_is_rejected(self) -> None:
        bad = RobotTelemetrySample(
            robot_id="",
            timestamp=math.nan,
            battery_pct=150.0,
            nav_failure_rate=-0.2,
            error_count_window=-1,
        )
        errs = validate_telemetry_sample(bad)
        self.assertGreaterEqual(len(errs), 5)
        with self.assertRaises(ValueError):
            evaluate_robot_health(bad)

    def test_all_five_health_states_deterministic(self) -> None:
        self.assertEqual(
            evaluate_robot_health(RobotTelemetrySample("r1", 1.0, connected=False))["state"],
            UnifiedHealthState.OFFLINE.value,
        )
        self.assertEqual(
            evaluate_robot_health(
                RobotTelemetrySample("r1", 1.0, battery_pct=90.0, comms_latency_ms=40.0, nav_failure_rate=0.0, task_success_rate=1.0)
            )["state"],
            UnifiedHealthState.HEALTHY.value,
        )
        self.assertEqual(
            evaluate_robot_health(
                RobotTelemetrySample("r1", 1.0, battery_pct=55.0, comms_latency_ms=250.0, nav_failure_rate=0.20, task_success_rate=0.85, error_count_window=1)
            )["state"],
            UnifiedHealthState.DEGRADED.value,
        )
        self.assertEqual(
            evaluate_robot_health(
                RobotTelemetrySample("r1", 1.0, battery_pct=25.0, comms_latency_ms=600.0, nav_failure_rate=0.35, task_success_rate=0.65, error_count_window=3)
            )["state"],
            UnifiedHealthState.WARNING.value,
        )
        crit = evaluate_robot_health(
            RobotTelemetrySample("r1", 1.0, battery_pct=8.0, comms_latency_ms=900.0, nav_failure_rate=0.70, task_success_rate=0.30, error_count_window=5)
        )
        self.assertEqual(crit["state"], UnifiedHealthState.CRITICAL.value)
        self.assertGreaterEqual(len(crit["reasons"]), 3)

    def test_no_measurements_returns_unknown(self) -> None:
        res = evaluate_robot_health(RobotTelemetrySample("r1", 1.0, connected=True))
        self.assertEqual(res["state"], UnifiedHealthState.UNKNOWN.value)
        self.assertIsNone(res["score"])
        self.assertEqual(res["components"], {})

    def test_critical_battery_sets_critical_state(self) -> None:
        res = evaluate_robot_health(
            RobotTelemetrySample(
                "r1",
                1.0,
                battery_pct=12.0,
                comms_latency_ms=40.0,
                nav_failure_rate=0.0,
                task_success_rate=1.0,
            )
        )
        self.assertEqual(res["state"], UnifiedHealthState.CRITICAL.value)
        self.assertTrue(any("critical battery" in r for r in res["reasons"]))

    def test_zero_task_success_rate_is_critical(self) -> None:
        res = evaluate_robot_health(
            RobotTelemetrySample(
                "r1",
                1.0,
                battery_pct=90.0,
                comms_latency_ms=40.0,
                nav_failure_rate=0.0,
                task_success_rate=0.0,
            )
        )
        self.assertEqual(res["state"], UnifiedHealthState.CRITICAL.value)
        self.assertTrue(any("critical task success rate" in r for r in res["reasons"]))

    def test_cpu_and_memory_saturation_affect_score_and_state(self) -> None:
        res = evaluate_robot_health(
            RobotTelemetrySample(
                "r1",
                1.0,
                battery_pct=95.0,
                comms_latency_ms=40.0,
                nav_failure_rate=0.0,
                task_success_rate=1.0,
                cpu_pct=100.0,
                memory_pct=100.0,
            )
        )
        self.assertEqual(res["state"], UnifiedHealthState.CRITICAL.value)
        self.assertEqual(res["components"]["cpu"], 0.0)
        self.assertEqual(res["components"]["memory"], 0.0)
        self.assertLess(res["score"], 90.0)
        self.assertTrue(any("critical CPU" in r for r in res["reasons"]))
        self.assertTrue(any("critical memory" in r for r in res["reasons"]))

    def test_normal_cpu_and_memory_load_stays_healthy(self) -> None:
        only_cpu = evaluate_robot_health(RobotTelemetrySample("r1", 1.0, cpu_pct=60.0))
        self.assertEqual(only_cpu["state"], UnifiedHealthState.HEALTHY.value)
        self.assertEqual(only_cpu["components"]["cpu"], 100.0)

        normal = evaluate_robot_health(RobotTelemetrySample("r1", 1.0, cpu_pct=50.0, memory_pct=70.0))
        self.assertEqual(normal["state"], UnifiedHealthState.HEALTHY.value)
        self.assertEqual(normal["score"], 100.0)

        busy = evaluate_robot_health(
            RobotTelemetrySample(
                "r1",
                1.0,
                battery_pct=60.0,
                comms_latency_ms=40.0,
                nav_failure_rate=0.0,
                task_success_rate=1.0,
                cpu_pct=80.0,
                memory_pct=80.0,
            )
        )
        self.assertEqual(busy["state"], UnifiedHealthState.HEALTHY.value)
        self.assertEqual(busy["components"]["cpu"], 75.0)
        self.assertEqual(busy["components"]["memory"], 75.0)


class AnomalyAndRcaTests(unittest.TestCase):
    def test_zscore_anomaly_detection_and_small_sample_guard(self) -> None:
        small = detect_statistical_anomalies([1.0, 2.0, 100.0], metric_name="latency_ms", min_samples=5)
        self.assertFalse(small["data_sufficient"])
        self.assertEqual(small["anomalies"], [])

        series = [10.0, 10.2, 9.8, 10.1, 9.9, 10.0, 10.3, 9.7, 10.0, 10.1, 10.2, 45.0]
        res = detect_statistical_anomalies(series, metric_name="mission_duration_s", z_threshold=2.5)
        self.assertTrue(res["data_sufficient"])
        self.assertEqual(len(res["anomalies"]), 1)
        self.assertEqual(res["anomalies"][0]["direction"], "high")

    def test_incident_correlation_never_claims_certain_root_cause(self) -> None:
        events = [
            IncidentEvent(10.0, "battery", "amr_01", "battery dropped below 20%"),
            IncidentEvent(42.0, "comms", "amr_01", "packet loss spike"),
            IncidentEvent(48.0, "comms", "amr_01", "heartbeat timeout"),
            IncidentEvent(55.0, "navigation", "amr_01", "Nav2 abort"),
            IncidentEvent(5.0, "comms", "amr_02", "unrelated robot"),
        ]
        rca = correlate_incident_root_cause(events, incident_time=60.0, robot_id="amr_01", window_s=50.0)
        self.assertEqual(rca["correlated_event_count"], 4)
        self.assertEqual(rca["contributing_factors"][0]["category"], "comms")
        for f in rca["contributing_factors"]:
            self.assertEqual(f["certainty"], "contributing_factor_candidate")

    def test_alert_manager_deduplicates_storms(self) -> None:
        mgr = PredictiveAlertManager(dedup_cooldown_s=60.0)
        a1, created1 = mgr.raise_alert("amr_01", "NAV_DEGRADED", AlertSeverity.HIGH, "nav failure rate high", 10.0)
        a2, created2 = mgr.raise_alert("amr_01", "NAV_DEGRADED", AlertSeverity.HIGH, "nav failure rate high", 15.0)
        self.assertTrue(created1)
        self.assertFalse(created2)
        assert a1 is not None and a2 is not None
        self.assertEqual(a1.alert_id, a2.alert_id)
        self.assertEqual(a2.occurrences, 2)


if __name__ == "__main__":
    unittest.main()
