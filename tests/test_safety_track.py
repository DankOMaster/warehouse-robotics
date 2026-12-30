#!/usr/bin/env python3
"""Fail-closed tests for L0-L4 safety mapping, hazard log, stubs, and fault matrix.

All checks run offline with no hardware or external assessor required.
"""

from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from valtoryn_lifecycle.lifecycle_supervisor import (
    DiagnosticLevel,
    LifecycleState,
    LifecycleSupervisor,
    MockLifecycleClient,
)
from valtoryn_safety.motion_gate import MotionGateCore, REASON_INVALID, REASON_REQUEST_STALE, REASON_STALE
from valtoryn_safety.safety_gate import (
    SafetySnapshot,
    Verdict,
    evaluate,
    verdict_from_code,
)
from valtoryn_safety.safety_monitor_node import SafetyMonitorCore, message_age_seconds
from valtoryn_tooling import check_safety_track, check_slo, site_pilot_readiness

ROOT = Path(__file__).resolve().parent.parent
MAPPING_FILE = ROOT / "config" / "safety" / "l0-l4-mapping.yaml"
HAZARD_FILE = ROOT / "config" / "safety" / "hazard-log.yaml"
FAULT_MATRIX = ROOT / "docs" / "engineering" / "FAULT_REACTION_MATRIX.md"
DISCLAIMER = ROOT / "SAFETY_DISCLAIMER.md"
SLO_FILE = ROOT / "config" / "slos" / "fleet-slos.yaml"


class SafetyTrackValidatorTests(unittest.TestCase):
    def test_repo_mapping_hazard_log_and_stubs_validate(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = check_safety_track.main(["--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("certified=false", buf.getvalue())

    def test_certification_gate_blocks_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "safety_gate.json"
            with redirect_stdout(io.StringIO()):
                code = check_safety_track.main(["--check-certification-gate", "--out", str(out)])
            self.assertEqual(code, 2)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "blocked")
            self.assertFalse(report["certified_safety_function_exists"])
            self.assertFalse(report["production_safety_approved"])
            self.assertGreaterEqual(report["counts"]["unresolved_hw_fault_rows"], 10)
            self.assertGreaterEqual(report["counts"]["hazards_unassessed"], 10)

    def test_rejects_false_certification_claim(self) -> None:
        mapping = copy.deepcopy(yaml.safe_load(MAPPING_FILE.read_text(encoding="utf-8")))
        mapping["certified_safety_function_exists"] = True
        errors = check_safety_track.validate_mapping(mapping)
        self.assertTrue(any("cannot claim certified" in e for e in errors), errors)

    def test_rejects_l2_without_hardware_test_ref(self) -> None:
        mapping = copy.deepcopy(yaml.safe_load(MAPPING_FILE.read_text(encoding="utf-8")))
        for item in mapping["items"]:
            if item["id"] == "SAF-HW-01":
                item["current_level"] = "L2"
        errors = check_safety_track.validate_mapping(mapping)
        self.assertTrue(any("hardware_test_ref" in e for e in errors), errors)

    def test_rejects_l4_without_assessor_report_ref(self) -> None:
        mapping = copy.deepcopy(yaml.safe_load(MAPPING_FILE.read_text(encoding="utf-8")))
        for item in mapping["items"]:
            if item["id"] == "SAF-HW-01":
                item["current_level"] = "L4"
                item["hardware_test_ref"] = "hw:bench-1"
        errors = check_safety_track.validate_mapping(mapping)
        self.assertTrue(any("assessor_report_ref" in e for e in errors), errors)

    def test_rejects_missing_evidence_artifact(self) -> None:
        mapping = copy.deepcopy(yaml.safe_load(MAPPING_FILE.read_text(encoding="utf-8")))
        mapping["items"][0]["evidence_artifact"] = "tests/does_not_exist.py"
        errors = check_safety_track.validate_mapping(mapping)
        self.assertTrue(any("evidence_artifact not found" in e for e in errors), errors)

    def test_rejects_complete_hazard_log_with_unassessed_entries(self) -> None:
        hz = copy.deepcopy(yaml.safe_load(HAZARD_FILE.read_text(encoding="utf-8")))
        hz["risk_assessment_complete"] = True
        errors = check_safety_track.validate_hazard_log(hz)
        self.assertTrue(any("unassessed hazards" in e for e in errors), errors)

    def test_rejects_unknown_fault_matrix_row_in_hazard_log(self) -> None:
        hz = copy.deepcopy(yaml.safe_load(HAZARD_FILE.read_text(encoding="utf-8")))
        hz["hazards"][0]["fault_matrix_rows"] = [999]
        errors = check_safety_track.validate_hazard_log(hz)
        self.assertTrue(any("#999" in e for e in errors), errors)

    def test_stub_checker_rejects_relaxed_success_return(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "dock_robot_stub.hpp"
            bad.write_text(
                "BT::NodeStatus tick() override { return BT::NodeStatus::SUCCESS; }\n",
                encoding="utf-8",
            )
            errors = check_safety_track.check_fail_closed_stubs((bad,))
            self.assertTrue(any("SUCCESS" in e for e in errors), errors)


class FailClosedSoftwareSafetyTests(unittest.TestCase):
    def test_dock_and_payload_stubs_fail_closed(self) -> None:
        self.assertEqual(check_safety_track.check_fail_closed_stubs(), [])

    def test_safety_gate_denies_missing_nan_future_and_dead_states(self) -> None:
        self.assertEqual(evaluate(None, now=10.0).verdict, Verdict.DENY)
        nan_snap = SafetySnapshot(
            stamp=float("nan"),
            safety_domain_alive=True,
            emergency_stop_active=False,
            protective_field_clear=True,
        )
        self.assertEqual(evaluate(nan_snap, now=10.0).verdict, Verdict.DENY)
        future_snap = SafetySnapshot(
            stamp=12.0,
            safety_domain_alive=True,
            emergency_stop_active=False,
            protective_field_clear=True,
        )
        self.assertEqual(evaluate(future_snap, now=10.0).verdict, Verdict.DENY)
        with self.assertRaises(ValueError):
            verdict_from_code(99)

    def test_safety_monitor_treats_unset_header_stamp_as_deny(self) -> None:
        class Msg:
            safety_domain_alive = True
            emergency_stop_active = False
            protective_field_clear = True
            degraded_mode = False
            safety_state_id = "TEST"
            battery_soc = 1.0

        age = message_age_seconds(0, 0, 5_000_000_000)
        core = SafetyMonitorCore(heartbeat_timeout=0.5)
        core.on_status(Msg(), receipt=10.0, message_age=age)
        self.assertEqual(core.gate(10.0).verdict, Verdict.DENY)
        self.assertFalse(core.allows_motion(10.0))

    def test_motion_gate_fails_closed_on_stale_and_non_finite(self) -> None:
        gate = MotionGateCore(gate_timeout=0.5, request_timeout=0.5, degraded_speed_scale=0.5)
        gate.on_gate(Verdict.ALLOW, receipt=10.0)
        gate.on_request(1.0, 0.2, receipt=10.0)
        self.assertEqual(gate.output(10.6).reason, REASON_STALE)
        self.assertEqual(gate.output(10.6).linear_x, 0.0)

        gate.on_gate(Verdict.ALLOW, receipt=11.0)
        self.assertEqual(gate.output(11.0).reason, REASON_REQUEST_STALE)

        gate.on_request(float("nan"), 0.0, receipt=11.0)
        cmd = gate.output(11.0)
        self.assertFalse(cmd.allowed)
        self.assertEqual(cmd.reason, REASON_INVALID)
        self.assertEqual(cmd.linear_x, 0.0)

    def test_lifecycle_supervisor_audit_gap_documented(self) -> None:
        transport = MockLifecycleClient()
        sup = LifecycleSupervisor(transport=transport)
        sup.register_node("bt_navigator", tier=3, is_critical=True)
        self.assertTrue(sup.configure_all())
        self.assertTrue(sup.activate_all())
        # Simulate external stop: transport reflects FINALIZED, cached state stays ACTIVE (#281).
        transport.set_node_state("bt_navigator", LifecycleState.FINALIZED)
        self.assertEqual(sup.query_actual_states()["bt_navigator"], LifecycleState.FINALIZED)
        self.assertEqual(sup.nodes["bt_navigator"].state, LifecycleState.ACTIVE)
        # Stale heartbeat still flags ERROR on supervisor summary.
        sup.nodes["bt_navigator"].last_heartbeat -= 10.0
        diags = sup.get_diagnostics(heartbeat_timeout=5.0)
        self.assertEqual(diags[0].level, DiagnosticLevel.ERROR)


class FaultMatrixAndDisclaimerTests(unittest.TestCase):
    def test_fault_matrix_carries_l_levels_and_blocks_gates(self) -> None:
        text = FAULT_MATRIX.read_text(encoding="utf-8")
        section = 0
        s1_rows = 0
        s2_rows = 0
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("## 1."):
                section = 1
                continue
            if s.startswith("## 2."):
                section = 2
                continue
            if s.startswith("## 3."):
                break
            if s.startswith("|"):
                cells = [c.strip() for c in s.strip("|").split("|")]
                if len(cells) >= 4 and cells[0].isdigit():
                    if section == 1:
                        s1_rows += 1
                        self.assertGreaterEqual(len(cells), 8)
                        self.assertIn("L0", cells[5])
                    elif section == 2:
                        s2_rows += 1
                        self.assertGreaterEqual(len(cells), 7)
                        self.assertIn("UNRESOLVED", cells[3].upper())
                        self.assertIn("NONE", cells[4])
                        self.assertTrue(cells[5], "non-protective software action column must be populated")
        self.assertGreaterEqual(s1_rows, 11)
        self.assertGreaterEqual(s2_rows, 10)

        frm_ok, unresolved = site_pilot_readiness.check_fault_reaction_matrix(FAULT_MATRIX)
        self.assertFalse(frm_ok)
        self.assertEqual(len(unresolved), s2_rows)

        slo_def = check_slo.load_slos(SLO_FILE)
        _, code = check_slo.evaluate_slos(slo_def, None, check_production_gate=True, fault_matrix_path=FAULT_MATRIX)
        self.assertEqual(code, 2)

    def test_safety_disclaimer_states_no_certification_and_no_self_cert(self) -> None:
        text = DISCLAIMER.read_text(encoding="utf-8")
        self.assertIn("not certified", text.lower())
        self.assertIn("L0", text)
        self.assertIn("never self-certification", text.lower())
        self.assertIn("hazard-log.yaml", text)


if __name__ == "__main__":
    unittest.main()
