#!/usr/bin/env python3
"""Unit tests for field-ops envelope gate, incident taxonomy, calibration gate, and provenance.

All tests run offline with no hardware, live fleet master, or external assessor required.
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

from valtoryn_tooling import check_field_ops, check_safety_track, gen_multi_site

ROOT = Path(__file__).resolve().parent.parent
MULTI_SITE_DEMO = ROOT / "config" / "sites" / "multi-site-demo.yaml"
INCIDENT_TEMPLATE = ROOT / "config" / "field_ops" / "incident-template.yaml"
CALIBRATION_TEMPLATE = ROOT / "config" / "field_ops" / "calibration-template.yaml"
REGRESSION_CATALOG = ROOT / "config" / "field_ops" / "regression-catalog.yaml"
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def _measured_calibration(evidence: str = "E2", kx: float = 1.01, passed: bool = True) -> dict:
    return {
        "schema_version": "1.0.0",
        "artifact_id": "CAL-TEST-001",
        "calibration_version": "1.0.0",
        "tool": "umbmark",
        "evidence_level": evidence,
        "source_log_ref": "logs/umbmark_real.json",
        "source_log_sha256": DIGEST_A,
        "robot_variant": "diff-v1",
        "commit_sha": "bea5e95",
        "created_at_utc": "2026-12-26T18:00:00Z",
        "parameters": {"Kx": kx, "A": 1.0},
        "regression_checks": [{"name": "simulate_kinematics", "passed": passed}],
        "promotion_status": "proposed",
    }


class FieldOpsValidationTests(unittest.TestCase):
    def test_repo_templates_and_regression_catalog_validate(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = check_field_ops.main(["--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("active_ci", buf.getvalue())
        self.assertIn("blocked_hw/live", buf.getvalue())

    def test_pre_deployment_envelope_blocks_demo_and_physical_sites(self) -> None:
        cfg = gen_multi_site.load_multi_site(MULTI_SITE_DEMO)
        report, code = check_field_ops.check_pre_deployment_envelope(cfg)
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "blocked")
        self.assertFalse(report["deployment_approved"])
        self.assertEqual(report["limits"]["max_software_sim_fleet"], 12)
        self.assertEqual(report["limits"]["max_physical_fleet"], 0)

        trial = copy.deepcopy(cfg)
        trial["environment"] = "site_trial"
        report2, code2 = check_field_ops.check_pre_deployment_envelope(trial)
        self.assertEqual(code2, 2)
        self.assertTrue(any("physical validated limit is 0" in b for b in report2["blockers"]))
        self.assertTrue(any("E3" in b for b in report2["blockers"]))
        self.assertTrue(any("VDA 5050" in b for b in report2["blockers"]))

    def test_pre_deployment_blocks_oversized_sim_fleet_and_unknown_config(self) -> None:
        cfg = copy.deepcopy(gen_multi_site.load_multi_site(MULTI_SITE_DEMO))
        cfg["sites"][0]["robots"] = [
            {
                "robot_id": f"r-{i:02d}",
                "config_ref": "config/robots/unknown.yaml" if i == 0 else "config/robots/ref-amr-diff-v1.yaml",
                "start_node": "pick_1",
                "capabilities": ["navigation.autonomous"],
            }
            for i in range(13)
        ]
        report, code = check_field_ops.check_pre_deployment_envelope(cfg)
        self.assertEqual(code, 2)
        self.assertTrue(any("exceeds software-simulated limit (12)" in b for b in report["blockers"]))
        self.assertTrue(any("outside Config A/B baseline" in b for b in report["blockers"]))

    def test_incident_taxonomy_and_sev1_pir_requirements(self) -> None:
        base = yaml.safe_load(INCIDENT_TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual(check_field_ops.validate_incident_record(base), [])

        bad_cat = copy.deepcopy(base)
        bad_cat["category"] = "unknown"
        self.assertTrue(check_field_ops.validate_incident_record(bad_cat))

        bad_row = copy.deepcopy(base)
        bad_row["fault_matrix_rows"] = [999]
        self.assertTrue(any("#999" in e for e in check_field_ops.validate_incident_record(bad_row)))

        sev1 = copy.deepcopy(base)
        sev1["status"] = "closed"
        sev1["severity"] = "SEV-1"
        sev1["category"] = "safety"
        sev1["pir_completed"] = True
        errors = check_field_ops.validate_incident_record(sev1)
        self.assertTrue(any("evidence_artifacts" in e for e in errors))
        self.assertTrue(any("claims_narrowed" in e for e in errors))

        sev1["evidence_artifacts"] = [{"path": "logs/bag.mcap", "sha256": DIGEST_A, "kind": "rosbag2"}]
        sev1["claims_narrowed"] = ["max speed narrowed to 0.5 m/s pending re-test"]
        self.assertEqual(check_field_ops.validate_incident_record(sev1), [])

    def test_calibration_gate_blocks_sim_evidence_and_regressions(self) -> None:
        base = _measured_calibration(evidence="E2", kx=1.00, passed=True)
        good = _measured_calibration(evidence="E2", kx=1.02, passed=True)
        report, code = check_field_ops.evaluate_calibration_gate(good, base, max_drift_pct=10.0)
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "promoted_eligible")
        self.assertAlmostEqual(report["diffs"]["Kx"]["delta"], 0.02, places=6)

        sim_only = _measured_calibration(evidence="E1", kx=1.01, passed=True)
        report_sim, code_sim = check_field_ops.evaluate_calibration_gate(sim_only, base)
        self.assertEqual(code_sim, 2)
        self.assertEqual(report_sim["status"], "blocked_evidence")

        drifted = _measured_calibration(evidence="E2", kx=1.25, passed=True)
        report_drift, code_drift = check_field_ops.evaluate_calibration_gate(drifted, base, max_drift_pct=10.0)
        self.assertEqual(code_drift, 1)
        self.assertEqual(report_drift["status"], "blocked_regression")

        failed_reg = _measured_calibration(evidence="E2", kx=1.01, passed=False)
        report_fail, code_fail = check_field_ops.evaluate_calibration_gate(failed_reg, base)
        self.assertEqual(code_fail, 1)
        self.assertEqual(report_fail["status"], "blocked_regression")

    def test_calibration_cli_blocks_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "cal_gate.json"
            with redirect_stdout(io.StringIO()):
                code = check_field_ops.main(["--check-calibration", str(CALIBRATION_TEMPLATE), "--out", str(out)])
            self.assertEqual(code, 2)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "blocked_evidence")

    def test_regression_catalog_refuses_hardware_marked_active_ci(self) -> None:
        catalog = copy.deepcopy(yaml.safe_load(REGRESSION_CATALOG.read_text(encoding="utf-8")))
        for entry in catalog["regressions"]:
            if entry["mode"] == "hardware_required":
                entry["status"] = "active_ci"
                break
        errors = check_field_ops.validate_regression_catalog(catalog)
        self.assertTrue(any("blocked_hardware" in e for e in errors), errors)

    def test_provenance_chain_rejects_sim_as_measured_field(self) -> None:
        valid_chain = {
            "field_log": {"ref": "logs/run1.jsonl", "sha256": DIGEST_A, "label": "measured_field", "evidence_level": "E2"},
            "calibration_artifact": {"ref": "cal/v1.yaml", "sha256": DIGEST_B},
            "validation_report": {"ref": "reports/e3.json", "sha256": DIGEST_A},
            "status_doc": {"ref": "docs/engineering/IMPLEMENTATION_STATUS.md", "sha256": DIGEST_B},
        }
        self.assertEqual(check_field_ops.verify_provenance_chain(valid_chain), [])

        bad_chain = copy.deepcopy(valid_chain)
        bad_chain["field_log"]["evidence_level"] = "E1"
        errors = check_field_ops.verify_provenance_chain(bad_chain)
        self.assertTrue(any("measured_field" in e for e in errors), errors)

    def test_software_only_regression_stub_check_is_deterministic(self) -> None:
        self.assertEqual(check_safety_track.check_fail_closed_stubs(), [])
        self.assertEqual(check_safety_track.check_fail_closed_stubs(), [])


if __name__ == "__main__":
    unittest.main()
