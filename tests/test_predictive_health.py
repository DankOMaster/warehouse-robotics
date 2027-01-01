#!/usr/bin/env python3
"""Unit, integration, API, persistence, and simulation tests for predictive fleet health."""
from __future__ import annotations

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from valtoryn_facility.api import API_PREFIX, Credential, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator, OrderState, RobotLifecycleState
from valtoryn_facility.dispatch import OrderRequest
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.health_anomaly import (
    ANOMALY_BATTERY_DISCHARGE,
    ANOMALY_COMM_INSTABILITY,
    ANOMALY_MOTOR_OVERTEMP,
    ANOMALY_NAV_FAILURES,
    ANOMALY_PERFORMANCE_DROP,
    ANOMALY_SENSOR_DEGRADATION,
    AnomalyAlert,
)
from valtoryn_facility.health_engine import FleetHealthEngine, HealthPolicyConfig
from valtoryn_facility.health_scoring import HealthStatus, HealthThresholds, compute_health_score
from valtoryn_facility.health_telemetry import RobotHealthSample, ingest_ros_diagnostic_reports
from valtoryn_facility.maintenance import MaintenanceManager
from valtoryn_facility.state_io import load_state, save_state
from valtoryn_lifecycle.lifecycle_supervisor import DiagnosticLevel, DiagnosticStatusReport
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES, build_fleet

WMS_CRED = Credential("wms", "wms-tok", frozenset({"wms"}))
OP_CRED = Credential("ops", "ops-tok", frozenset({"operator"}))
GW_CRED = Credential("gw", "gw-tok", frozenset({"gateway:amr_01"}))


def _healthy_sample(robot_id: str, t: float, **overrides) -> RobotHealthSample:
    base = dict(
        robot_id=robot_id,
        timestamp=t,
        battery_voltage_v=25.0,
        battery_pct=88.0,
        charging_cycles=120.0,
        motor_temp_c=38.0,
        motor_current_a=5.2,
        cpu_utilization_pct=32.0,
        memory_utilization_pct=41.0,
        nav_failure_count=0,
        localization_quality=0.95,
        sensor_status="OK",
        comm_latency_ms=35.0,
        uptime_s=1800.0 + t,
        data_origin="simulated",
        is_simulated=True,
    )
    base.update(overrides)
    return RobotHealthSample(**base)


def _make_order(oid: str, pickup: str = "pick_1", dropoff: str = "drop_1", *, priority: int = 0, robot_id: str = "") -> OrderRequest:
    return OrderRequest(
        order_id=oid,
        idempotency_key=f"key-{oid}",
        task_type="move_pallet",
        required_capabilities=MOVE_CAPABILITIES,
        pickup_node=pickup,
        dropoff_node=dropoff,
        priority=priority,
        robot_id=robot_id,
    )


class _StubMLDetector:
    name = "stub_ml"

    def evaluate(self, robot_id, sample, store):
        if sample.motor_current_a is not None and sample.motor_current_a > 18.0:
            return [
                AnomalyAlert(
                    robot_id=robot_id,
                    kind=ANOMALY_PERFORMANCE_DROP,
                    severity="WARNING",
                    evidence=f"stub model flagged current {sample.motor_current_a:.1f}A",
                    timestamp=sample.timestamp,
                    confidence=0.61,
                    simulated=sample.is_simulated,
                    detector=self.name,
                )
            ]
        return []


class PredictiveHealthUnitTests(unittest.TestCase):
    def test_scenario_1_healthy_robot_telemetry(self) -> None:
        engine = FleetHealthEngine()
        res = engine.ingest(_healthy_sample("amr_01", 1.0))
        a = res["assessment"]
        self.assertEqual(a["status"], HealthStatus.HEALTHY.value)
        self.assertEqual(a["score"], 100.0)
        self.assertGreater(a["confidence"], 0.99)
        self.assertTrue(a["simulated_data"])
        self.assertEqual(res["anomalies"], [])
        self.assertEqual(res["recommendations"], [])

    def test_scenario_2_abnormal_battery_discharge(self) -> None:
        engine = FleetHealthEngine()
        for idx, pct in enumerate((90.0, 84.0, 77.0, 69.0, 60.0)):
            res = engine.ingest(_healthy_sample("amr_01", float(idx * 10), battery_pct=pct))
        kinds = {a["kind"] for a in res["anomalies"]}
        self.assertIn(ANOMALY_BATTERY_DISCHARGE, kinds)
        rec = next(r for r in res["recommendations"] if r["kind"] == ANOMALY_BATTERY_DISCHARGE)
        self.assertTrue(rec["simulated"])
        self.assertIn("[Simulated signal]", rec["evidence"])
        self.assertIn("battery", rec["suggested_action"].lower())

    def test_scenario_3_repeated_navigation_failures(self) -> None:
        engine = FleetHealthEngine()
        engine.ingest(_healthy_sample("amr_01", 0.0, nav_failure_count=0))
        engine.ingest(_healthy_sample("amr_01", 5.0, nav_failure_count=2))
        res = engine.ingest(_healthy_sample("amr_01", 10.0, nav_failure_count=5))
        self.assertEqual(res["assessment"]["status"], HealthStatus.CRITICAL.value)
        kinds = {a["kind"] for a in res["anomalies"]}
        self.assertIn(ANOMALY_NAV_FAILURES, kinds)
        self.assertTrue(any("navigation" in r["issue"].lower() for r in res["recommendations"]))

    def test_scenario_4_high_motor_temperature(self) -> None:
        engine = FleetHealthEngine()
        for i, temp in enumerate((58.0, 63.0, 69.0, 76.0)):
            res = engine.ingest(_healthy_sample("amr_01", float(i * 10), motor_temp_c=temp))
        self.assertEqual(res["assessment"]["status"], HealthStatus.CRITICAL.value)
        self.assertIn(ANOMALY_MOTOR_OVERTEMP, {a["kind"] for a in res["anomalies"]})

    def test_scenario_5_missing_telemetry_graceful_and_lower_confidence(self) -> None:
        sample = RobotHealthSample(robot_id="amr_01", timestamp=1.0, battery_pct=85.0)
        a = compute_health_score(sample)
        self.assertEqual(a.status, HealthStatus.HEALTHY)
        self.assertEqual(a.score, 100.0)
        self.assertLess(a.confidence, 0.25)
        self.assertGreaterEqual(len(a.missing_signals), 10)
        empty = RobotHealthSample(robot_id="amr_01", timestamp=2.0)
        ea = compute_health_score(empty)
        self.assertEqual(ea.confidence, 0.0)
        self.assertEqual(ea.status, HealthStatus.HEALTHY)

    def test_scenario_6_communication_loss_and_sensor_degradation(self) -> None:
        engine = FleetHealthEngine()
        for i in range(5):
            engine.ingest(_healthy_sample("amr_01", float(i * 5), comm_latency_ms=30.0 + i))
        res = engine.ingest(
            _healthy_sample("amr_01", 30.0, comm_latency_ms=1500.0, sensor_status="STALE", localization_quality=0.25)
        )
        kinds = {a["kind"] for a in res["anomalies"]}
        self.assertIn(ANOMALY_COMM_INSTABILITY, kinds)
        self.assertIn(ANOMALY_SENSOR_DEGRADATION, kinds)
        self.assertEqual(res["assessment"]["status"], HealthStatus.CRITICAL.value)

    def test_scenario_9_health_score_recovery_after_normalization(self) -> None:
        engine = FleetHealthEngine()
        for i in range(4):
            engine.ingest(
                _healthy_sample("amr_01", float(i * 5), motor_temp_c=77.0, nav_failure_count=5, comm_latency_ms=1300.0)
            )
        self.assertEqual(engine.robot_status("amr_01"), HealthStatus.CRITICAL)
        for j in range(6):
            res = engine.ingest(_healthy_sample("amr_01", float(30 + j * 5)))
        self.assertEqual(res["assessment"]["status"], HealthStatus.HEALTHY.value)
        self.assertEqual(res["assessment"]["score"], 100.0)
        self.assertEqual(res["anomalies"], [])

    def test_custom_ml_detector_plugin_and_ros_diagnostics_adapter(self) -> None:
        engine = FleetHealthEngine()
        engine.register_detector(_StubMLDetector())
        reports = [
            DiagnosticStatusReport(
                name="lifecycle/bt_navigator",
                level=DiagnosticLevel.WARN,
                message="slow loop",
                values={
                    "battery_pct": "72.0",
                    "motor_temp_c": "44.5",
                    "localization_quality": "0.60",
                    "last_heartbeat_age_sec": "0.45",
                    "nav_failure_count": "1",
                },
            ),
            DiagnosticStatusReport(
                name="lifecycle/controller_manager",
                level=DiagnosticLevel.OK,
                message="active",
                values={"cpu_utilization_pct": "65.0", "memory_utilization_pct": "55.0"},
            ),
        ]
        sample = ingest_ros_diagnostic_reports("amr_01", reports, 12.0)
        self.assertEqual(sample.data_origin, "diagnostics")
        self.assertFalse(sample.is_simulated)
        self.assertEqual(sample.sensor_status, "WARN")
        self.assertEqual(sample.comm_latency_ms, 450.0)
        res = engine.ingest(_healthy_sample("amr_01", 15.0, motor_current_a=20.0))
        self.assertIn(ANOMALY_PERFORMANCE_DROP, {a["kind"] for a in res["anomalies"]})

    def test_maintenance_manager_bridge_avoids_duplicate_store(self) -> None:
        mm = MaintenanceManager()
        mm.simulate_fault("amr_01", "motor_overtemp", sim_time=10.0)
        engine = FleetHealthEngine(maintenance_manager=mm)
        engine.ingest_maintenance_manager(mm, timestamp=12.0, battery_by_robot={"amr_01": 0.72})
        job = engine.schedule_maintenance("amr_01", "thermal_check", "inspect cooling", 12.0)
        self.assertEqual(len(mm.scheduled), 1)
        self.assertEqual(mm.scheduled[0]["job_id"], job["job_id"])
        snap = engine.snapshot()
        self.assertEqual(snap["robots"][0]["latest_sample"]["motor_temp_c"], 71.5)
        self.assertTrue(snap["robots"][0]["simulated_data"])

    def test_invalid_threshold_and_sample_validation(self) -> None:
        with self.assertRaises(ValueError):
            HealthThresholds(healthy_min=50.0, warning_min=60.0, degraded_min=40.0)
        with self.assertRaises(ValueError):
            RobotHealthSample(robot_id="amr_01", timestamp=1.0, battery_pct=120.0)
        with self.assertRaises(ValueError):
            RobotHealthSample(robot_id="amr_01", timestamp=1.0, data_origin="invalid")


class PredictiveHealthCoordinatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility()

    def test_scenario_7_critical_robot_excluded_and_active_task_kept_safe(self) -> None:
        coord = FleetCoordinator(self.facility, build_fleet())
        # Assign an active task to amr_01 first, then inject CRITICAL telemetry.
        coord.submit(_make_order("ord-1", "pick_1", "drop_1", robot_id="amr_01"), t=0.0)
        started = coord.assign_pending(t=1.0)
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0].robot_id, "amr_01")

        coord.record_health_telemetry(
            _healthy_sample("amr_01", 2.0, motor_temp_c=79.0, nav_failure_count=6, sensor_status="ERROR")
        )
        # Active task must NOT be abruptly stopped by default policy.
        self.assertIsNotNone(coord.active_order("amr_01"))
        self.assertEqual(coord.order("ord-1").state, OrderState.IN_PROGRESS)

        # A new task targeted at amr_01 must queue (retryable), never dispatch to CRITICAL amr_01.
        coord.submit(_make_order("ord-2", "pick_2", "drop_2", robot_id="amr_01"), t=3.0)
        started2 = coord.assign_pending(t=3.0)
        self.assertEqual(started2, [])
        self.assertEqual(coord.order("ord-2").state, OrderState.PENDING)
        self.assertIn("HEALTH_RESTRICTED", coord.order("ord-2").queue_detail)

    def test_scenario_8_degraded_robot_restrictions_and_health_aware_selection(self) -> None:
        robots = build_fleet()
        # Keep only amr_01 and amr_02 at pick_1 (equal travel distance).
        robots = {k: v for k, v in robots.items() if k in ("amr_01", "amr_02")}
        robots["amr_01"].at_node = "pick_1"
        robots["amr_02"].at_node = "pick_1"

        # Default policy blocks DEGRADED robots from new tasks.
        coord = FleetCoordinator(self.facility, robots)
        coord.record_health_telemetry(
            _healthy_sample(
                "amr_01", 1.0, battery_pct=20.0, battery_voltage_v=20.5, motor_temp_c=68.0,
                nav_failure_count=4, cpu_utilization_pct=88.0, comm_latency_ms=700.0,
                localization_quality=0.45, sensor_status="DEGRADED",
            )
        )
        coord.record_health_telemetry(_healthy_sample("amr_02", 1.0))
        self.assertEqual(coord.robot_health_status("amr_01"), HealthStatus.DEGRADED)
        coord.submit(_make_order("ord-a", "pick_1", "drop_1"), t=2.0)
        self.assertEqual(coord.assign_pending(t=2.0)[0].robot_id, "amr_02")

        # Policy allowing DEGRADED robots only for priority <= 0 blocks priority 5.
        robots2 = {k: v for k, v in build_fleet().items() if k in ("amr_01",)}
        coord2 = FleetCoordinator(
            self.facility,
            robots2,
            health_policy=HealthPolicyConfig(allow_degraded_dispatch=True, degraded_max_priority=0),
        )
        coord2.record_health_telemetry(
            _healthy_sample(
                "amr_01", 1.0, battery_pct=20.0, battery_voltage_v=20.5, motor_temp_c=68.0,
                nav_failure_count=4, cpu_utilization_pct=88.0, comm_latency_ms=700.0,
                localization_quality=0.45, sensor_status="DEGRADED",
            )
        )
        coord2.submit(_make_order("ord-hi", "pick_1", "drop_1", priority=5), t=2.0)
        self.assertEqual(coord2.assign_pending(t=2.0), [])
        self.assertEqual(coord2.order("ord-hi").state, OrderState.PENDING)
        coord2.submit(_make_order("ord-lo", "pick_1", "drop_1", priority=0), t=3.0)
        started_lo = coord2.assign_pending(t=3.0)
        self.assertEqual([o.order_id for o in started_lo], ["ord-lo"])

    def test_scenario_10_reassignment_integration_and_restart_persistence(self) -> None:
        robots = build_fleet()
        robots["amr_01"].at_node = "drop_1"
        robots["amr_02"].at_node = "pick_2"
        policy = HealthPolicyConfig(
            auto_degrade_lifecycle=True,
            critical_triggers_reassignment=True,
        )
        coord = FleetCoordinator(self.facility, robots, health_policy=policy)
        coord.submit(_make_order("ord-r1", "pick_2", "drop_2", robot_id="amr_01"), t=0.0)
        started = coord.assign_pending(t=1.0)
        self.assertEqual(started[0].robot_id, "amr_01")

        # CRITICAL health with opt-in reassignment hands task to a healthy robot.
        coord.record_health_telemetry(_healthy_sample("amr_02", 2.0))
        res = coord.record_health_telemetry(
            _healthy_sample("amr_01", 2.0, motor_temp_c=80.0, nav_failure_count=6, sensor_status="ERROR")
        )
        self.assertIn("reassignment", res)
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.UNAVAILABLE)
        new_owner = coord.order("ord-r1").robot_id
        self.assertNotEqual(new_owner, "amr_01")
        self.assertEqual(coord.order("ord-r1").state, OrderState.IN_PROGRESS)
        self.assertEqual(coord.verify_ownership_consistency(), [])

        # Persistence round-trip preserves health assessments, anomalies, and schedules.
        coord.schedule_robot_maintenance("amr_01", "motor_inspection", "overtemp alert", 3.0)
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            save_state(coord, state_path)
            loaded = load_state(self.facility, state_path)
        self.assertEqual(loaded.robot_health_status("amr_01"), HealthStatus.CRITICAL)
        snap = loaded.health_snapshot()
        self.assertEqual(snap["summary"]["critical_count"], 1)
        self.assertEqual(len(snap["scheduled"]), 1)

    def test_auto_degrade_lifecycle_recovers_on_normalization(self) -> None:
        robots = {k: v for k, v in build_fleet().items() if k in ("amr_01",)}
        coord = FleetCoordinator(
            self.facility,
            robots,
            health_policy=HealthPolicyConfig(auto_degrade_lifecycle=True),
        )
        coord.record_health_telemetry(
            _healthy_sample(
                "amr_01", 1.0, battery_pct=20.0, battery_voltage_v=20.5, motor_temp_c=68.0,
                nav_failure_count=4, cpu_utilization_pct=88.0, comm_latency_ms=700.0,
                localization_quality=0.45, sensor_status="DEGRADED",
            )
        )
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.DEGRADED)
        for i in range(5):
            coord.record_health_telemetry(_healthy_sample("amr_01", float(5 + i * 5)))
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.AVAILABLE)


class HealthRestrictionEvidenceTests(unittest.TestCase):
    """A restriction is lifted only when the signal that caused it is reported as normal."""

    def setUp(self) -> None:
        self.coord = FleetCoordinator(load_facility(), build_fleet())
        self.coord.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=1.0, motor_temp_c=90.0))
        self.assertIs(self.coord.robot_health_status("amr_01"), HealthStatus.CRITICAL)

    def test_a_sample_without_the_failing_signal_keeps_the_restriction(self) -> None:
        result = self.coord.record_health_telemetry(
            RobotHealthSample(robot_id="amr_01", timestamp=2.0, battery_pct=95.0)
        )
        self.assertIs(self.coord.robot_health_status("amr_01"), HealthStatus.CRITICAL)
        self.assertIn("amr_01", self.coord._health_restricted_robots())
        self.assertIn("motor_temp_c", result["assessment"]["missing_signals"])
        self.assertTrue(any("last reported value" in r for r in result["assessment"]["reasons"]))

    def test_a_normal_reading_of_the_failing_signal_lifts_the_restriction(self) -> None:
        self.coord.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=2.0, battery_pct=95.0))
        self.coord.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=3.0, motor_temp_c=35.0))
        self.assertIs(self.coord.robot_health_status("amr_01"), HealthStatus.HEALTHY)

    def test_the_restriction_survives_a_restart_and_a_partial_sample(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            save_state(self.coord, path)
            restored = load_state(self.coord.facility, path)
        restored.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=2.0, battery_pct=95.0))
        self.assertIs(restored.robot_health_status("amr_01"), HealthStatus.CRITICAL)

    def test_a_sample_without_any_signal_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.coord.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=2.0))
        self.assertIs(self.coord.robot_health_status("amr_01"), HealthStatus.CRITICAL)

    def test_metadata_must_be_a_small_mapping(self) -> None:
        for bad in ([1], "text", {"blob": "x" * 5000}, {"x": object()}):
            with self.subTest(bad=str(bad)[:20]), self.assertRaises(ValueError):
                RobotHealthSample.from_dict(
                    {"robot_id": "amr_01", "timestamp": 1.0, "battery_pct": 50.0, "metadata": bad}
                )

    def test_forgetting_a_robot_drops_its_health_and_maintenance_state(self) -> None:
        self.coord.start_robot_maintenance("amr_01", 2.0)
        self.coord.health_engine.forget_robot("amr_01")
        self.assertNotIn("amr_01", self.coord._health_restricted_robots())
        self.assertIsNone(self.coord.health_engine.store.latest("amr_01"))

    def test_scheduled_jobs_are_bounded(self) -> None:
        for i in range(400):
            self.coord.schedule_robot_maintenance("amr_01", "inspection", "", float(i))
        self.assertLessEqual(len(self.coord.health_engine.to_dict()["scheduled"]), 200)


class PredictiveHealthApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility()
        self.coord = FleetCoordinator(self.facility, build_fleet())
        self.service = OrderService(self.facility, self.coord)
        self.server = make_server(
            self.service,
            host="127.0.0.1",
            port=0,
            log=None,
            credentials=(WMS_CRED, OP_CRED, GW_CRED),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.host, self.port = self.server.server_address[:2]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.service.recorder.close()
        self.thread.join(timeout=5)

    def _req(self, method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
        conn = http.client.HTTPConnection(self.host, self.port, timeout=10)
        hdrs = {"Content-Type": "application/json", "Connection": "close"}
        if token:
            hdrs["Authorization"] = f"Bearer {token}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        try:
            conn.request(method, f"{API_PREFIX}{path}", body=payload, headers=hdrs)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw or "{}")
        finally:
            conn.close()

    def test_health_routes_rbac_and_dashboard_state(self) -> None:
        st, _ = self._req("POST", "/robots/amr_01/health", {"battery_pct": 80.0}, token=WMS_CRED.token)
        self.assertEqual(st, 403)
        st, _ = self._req("POST", "/health/maintenance", {"robot_id": "amr_01", "action": "schedule"}, token=GW_CRED.token)
        self.assertEqual(st, 403)

        st, body = self._req(
            "POST",
            "/robots/amr_01/health",
            {"battery_pct": 70.0, "motor_temp_c": 78.0, "nav_failure_count": 5, "data_origin": "simulated"},
            token=OP_CRED.token,
        )
        self.assertEqual(st, 200)
        self.assertEqual(body["result"]["assessment"]["status"], "CRITICAL")

        for bad in ({}, {"metadata": {"blob": "x" * 5000}, "battery_pct": 50.0}):
            st, err = self._req("POST", "/robots/amr_01/health", bad, token=OP_CRED.token)
            self.assertEqual((st, err["error"]["code"]), (400, "INVALID_REQUEST"))

        st, snap = self._req("GET", "/health/fleet", token=WMS_CRED.token)
        self.assertEqual(st, 200)
        self.assertEqual(snap["summary"]["critical_count"], 1)

        st, dash = self._req("GET", "/dashboard/state", token=OP_CRED.token)
        self.assertEqual(st, 200)
        self.assertIn("health", dash)
        r1 = next(r for r in dash["robots"] if r["robot_id"] == "amr_01")
        self.assertEqual(r1["health_status"], "CRITICAL")

        st, _ = self._req(
            "POST", "/health/maintenance", {"robot_id": "amr_01", "action": "start"}, token=OP_CRED.token
        )
        self.assertEqual(st, 200)
        st, _ = self._req(
            "POST", "/health/maintenance", {"robot_id": "amr_01", "action": "start"}, token=OP_CRED.token
        )
        self.assertEqual(st, 409)
        st, _ = self._req(
            "POST", "/health/maintenance", {"robot_id": "amr_01", "action": "complete"}, token=OP_CRED.token
        )
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
