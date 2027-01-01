#!/usr/bin/env python3
"""Tests for FaultDetector, AutonomousRecoveryEngine, and deterministic fault injection."""
from __future__ import annotations

import unittest
from pathlib import Path

from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fault_detector import (
    FaultCategory,
    FaultDetector,
    FaultSeverity,
    FaultThresholds,
)
from valtoryn_facility.fault_injection import FAULT_SCENARIOS, run_all_fault_scenarios
from valtoryn_facility.fault_recovery_engine import (
    AutonomousRecoveryEngine,
    InvalidRecoveryTransition,
    RecoveryPolicy,
    RecoveryState,
    transition_recovery_state,
)
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parent.parent / "facilities" / "warehouse_ai2.yaml"


class FaultRecoveryTests(unittest.TestCase):
    def _make_coord(self) -> FleetCoordinator:
        facility = load_facility(FACILITY_PATH)
        spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
        robots = {
            f"amr_{i + 1:02d}": RobotState(
                robot_id=f"amr_{i + 1:02d}",
                at_node=spawns[i].id,
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.90,
            )
            for i in range(3)
        }
        return FleetCoordinator(facility, robots, avoid_occupied_nodes=False)

    def test_debounce_prevents_false_positive_heartbeat_fault(self) -> None:
        coord = self._make_coord()
        coord.last_heartbeat["amr_01"] = 0.0
        detector = FaultDetector(FaultThresholds(heartbeat_timeout_s=5.0, debounce_samples=2))

        # First sample should be suppressed by debounce
        self.assertEqual(detector.scan_coordinator(coord, 6.0), [])
        # Second consecutive sample confirms the fault
        confirmed = detector.scan_coordinator(coord, 7.0)
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0].category, FaultCategory.HEARTBEAT_TIMEOUT)
        self.assertEqual(confirmed[0].robot_id, "amr_01")

    def test_planning_failure_threshold(self) -> None:
        detector = FaultDetector(FaultThresholds(max_planning_failures=3))
        self.assertIsNone(detector.record_planning_failure("amr_01", 1.0))
        self.assertIsNone(detector.record_planning_failure("amr_01", 2.0))
        flt = detector.record_planning_failure("amr_01", 3.0)
        self.assertIsNotNone(flt)
        self.assertEqual(flt.category, FaultCategory.REPEATED_PLANNING_FAILURE)
        detector.reset_planning_failures("amr_01")
        self.assertIsNone(detector.record_planning_failure("amr_01", 4.0))

    def test_invalid_recovery_transitions_rejected(self) -> None:
        with self.assertRaises(InvalidRecoveryTransition):
            transition_recovery_state(RecoveryState.NORMAL, RecoveryState.RECOVERED, "amr_01")
        with self.assertRaises(InvalidRecoveryTransition):
            transition_recovery_state(RecoveryState.FAULT_DETECTED, RecoveryState.HEALTH_VERIFICATION, "amr_01")

    def test_bounded_retries_backoff_and_escalation(self) -> None:
        coord = self._make_coord()
        detector = FaultDetector(FaultThresholds(debounce_samples=1))
        engine = AutonomousRecoveryEngine(
            detector, RecoveryPolicy(max_attempts=2, retry_delay_s=5.0, backoff_multiplier=2.0)
        )
        flt = detector.record_explicit_fault(
            "amr_01", FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 10.0,
            robot_state="AVAILABLE", detail="link lost", injected_at=9.0,
        )
        wf1 = engine.handle_fault(coord, flt, 10.0)
        wf2 = engine.handle_fault(coord, flt, 10.0)
        self.assertIs(wf1, wf2)  # idempotent

        r1 = engine.attempt_recovery(coord, "amr_01", 10.0, comms_ok=False)
        self.assertEqual(r1["status"], "failed_retrying")
        self.assertEqual(r1["attempts"], 1)

        # Before backoff window expires -> backoff
        r_backoff = engine.attempt_recovery(coord, "amr_01", 12.0, comms_ok=True)
        self.assertEqual(r_backoff["status"], "backoff")

        # After backoff expires, second failure escalates
        r2 = engine.attempt_recovery(coord, "amr_01", 16.0, comms_ok=False)
        self.assertEqual(r2["status"], "escalation_required")
        self.assertEqual(engine.get_state("amr_01"), RecoveryState.ESCALATION_REQUIRED)

        # Subsequent call stays escalated (no infinite loop)
        r3 = engine.attempt_recovery(coord, "amr_01", 100.0, comms_ok=True)
        self.assertEqual(r3["status"], "escalated")

        snap = engine.snapshot(total_robots=3, unavailable_robots=1)
        self.assertEqual(snap["escalations"], 1)
        self.assertEqual(snap["failed_recovery_attempts"], 2)
        self.assertAlmostEqual(snap["detector_metrics"]["mttd_s"], 1.0)

    def test_all_seven_fault_injection_scenarios_recover(self) -> None:
        results = run_all_fault_scenarios()
        self.assertEqual([r["scenario"] for r in results], list(FAULT_SCENARIOS))
        for res in results:
            if res["scenario"] == "multi_robot_failure":
                self.assertEqual(res["outcome"]["amr_01"]["status"], "recovered")
                self.assertEqual(res["outcome"]["amr_02"]["status"], "recovered")
            else:
                self.assertEqual(res["outcome"]["status"], "recovered", res["scenario"])

    def test_attempt_recovery_fails_closed_without_confirmations(self) -> None:
        coord = self._make_coord()
        detector = FaultDetector(FaultThresholds(debounce_samples=1))
        engine = AutonomousRecoveryEngine(detector, RecoveryPolicy(max_attempts=3))
        flt = detector.record_explicit_fault(
            "amr_01", FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 10.0,
            robot_state="AVAILABLE", detail="link lost", injected_at=9.0,
        )
        engine.handle_fault(coord, flt, 10.0)
        res = engine.attempt_recovery(coord, "amr_01", 20.0)
        self.assertEqual(res["status"], "failed_retrying")

        cases = [
            {"comms_ok": True, "position_confirmed": True},
            {"health_ok": False, "comms_ok": True, "position_confirmed": True},
            {"health_ok": True, "position_confirmed": True},
            {"health_ok": True, "comms_ok": False, "position_confirmed": True},
            {"health_ok": True, "comms_ok": True},
            {"health_ok": True, "comms_ok": True, "position_confirmed": False},
        ]
        for idx, kwargs in enumerate(cases, start=1):
            c = self._make_coord()
            det = FaultDetector(FaultThresholds(debounce_samples=1))
            eng = AutonomousRecoveryEngine(det, RecoveryPolicy(max_attempts=3))
            f = det.record_explicit_fault(
                "amr_01", FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 10.0 + idx,
                robot_state="AVAILABLE", detail="link lost", injected_at=9.0 + idx,
            )
            eng.handle_fault(c, f, 10.0 + idx)
            out = eng.attempt_recovery(c, "amr_01", 20.0 + idx, **kwargs)
            self.assertEqual(out["status"], "failed_retrying", kwargs)


if __name__ == "__main__":
    unittest.main()
