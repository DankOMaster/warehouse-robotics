#!/usr/bin/env python3
"""Unit tests for ecosystem certification conformance, anti-self-cert, and closure gate.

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

from valtoryn_tooling import check_ecosystem_cert, check_safety_track

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_SUBMISSION = ROOT / "config" / "ecosystem" / "example-module-submission.yaml"
DIGEST = "c" * 64


def _approved_base() -> dict:
    sub = copy.deepcopy(yaml.safe_load(EXAMPLE_SUBMISSION.read_text(encoding="utf-8")))
    sub["independent_reviewer"] = "independent-reviewer-alice"
    sub["review_status"] = "approved"
    sub["granted_level"] = "simulation_validated"
    sub["evidence_level"] = "E1"
    sub["evidence_artifacts"] = [{"path": "logs/sim_run.json", "sha256": DIGEST, "kind": "simulation"}]
    return sub


class EcosystemCertificationTests(unittest.TestCase):
    def test_template_and_example_candidate_validate(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = check_ecosystem_cert.main(["--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("granted_level=none", buf.getvalue())
        self.assertIn("stubs fail-closed", buf.getvalue())

    def test_independent_review_with_matching_evidence_passes(self) -> None:
        sub = _approved_base()
        self.assertEqual(check_ecosystem_cert.validate_submission(sub), [])

    def test_self_certification_is_rejected(self) -> None:
        sub = _approved_base()
        sub["independent_reviewer"] = sub["author"]
        errors = check_ecosystem_cert.validate_submission(sub)
        self.assertTrue(any("self-certification forbidden" in e for e in errors), errors)

        sub2 = _approved_base()
        sub2["independent_reviewer"] = ""
        errors2 = check_ecosystem_cert.validate_submission(sub2)
        self.assertTrue(any("independent_reviewer" in e for e in errors2), errors2)

    def test_weakening_safety_or_fail_closed_is_rejected(self) -> None:
        for field in ("weakens_fail_closed", "weakens_safety_gates", "weakens_fault_reactions"):
            with self.subTest(field=field):
                sub = _approved_base()
                sub["safety_attestation"][field] = True
                errors = check_ecosystem_cert.validate_submission(sub)
                self.assertTrue(errors, f"{field} must fail validation")

    def test_safety_certified_without_assessor_report_is_rejected(self) -> None:
        sub = _approved_base()
        sub["safety_attestation"]["safety_claim"] = "safety_certified"
        sub["safety_attestation"]["assessor_report_ref"] = ""
        errors = check_ecosystem_cert.validate_submission(sub)
        self.assertTrue(any("assessor_report_ref" in e for e in errors), errors)

    def test_insufficient_evidence_and_zero_digest_rejected(self) -> None:
        sub = _approved_base()
        sub["granted_level"] = "field_validated"
        sub["evidence_level"] = "E1"
        errors = check_ecosystem_cert.validate_submission(sub)
        self.assertTrue(any("requires evidence >= E3" in e for e in errors), errors)

        sub2 = _approved_base()
        sub2["granted_level"] = "bench_validated"
        sub2["evidence_level"] = "E1"
        errors2 = check_ecosystem_cert.validate_submission(sub2)
        self.assertTrue(any("requires evidence >= E2" in e for e in errors2), errors2)

        sub3 = _approved_base()
        sub3["evidence_artifacts"][0]["sha256"] = "0" * 64
        errors3 = check_ecosystem_cert.validate_submission(sub3)
        self.assertTrue(any("zero placeholder" in e for e in errors3), errors3)

    def test_revoked_submission_must_clear_granted_level_and_give_reason(self) -> None:
        sub = _approved_base()
        sub["review_status"] = "revoked"
        sub["revocation_reason"] = ""
        errors = check_ecosystem_cert.validate_submission(sub)
        self.assertTrue(any("granted_level to 'none'" in e for e in errors), errors)
        self.assertTrue(any("revocation_reason" in e for e in errors), errors)

        sub["granted_level"] = "none"
        sub["revocation_reason"] = "regression found in field audit"
        self.assertEqual(check_ecosystem_cert.validate_submission(sub), [])

    def test_interface_compatibility_rejects_breaking_or_wrong_distro(self) -> None:
        sub = _approved_base()
        sub["interface_compatibility"]["manifest_schema_version"] = "2.0.0"
        sub["interface_compatibility"]["ros_distro"] = "humble"
        sub["interface_compatibility"]["breaking_changes"] = True
        errors = check_ecosystem_cert.validate_submission(sub)
        self.assertTrue(any("manifest_schema_version" in e for e in errors), errors)
        self.assertTrue(any("ros_distro" in e for e in errors), errors)
        self.assertTrue(any("breaking interface changes" in e for e in errors), errors)


class AutonomyClosureGateTests(unittest.TestCase):
    def test_docking_and_payload_stay_fail_closed_and_blocked(self) -> None:
        self.assertEqual(check_safety_track.check_fail_closed_stubs(), [])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "closure.json"
            with redirect_stdout(io.StringIO()):
                code = check_ecosystem_cert.main(["--check-closure-gate", "--out", str(out)])
            self.assertEqual(code, 2)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["docking_status"], "fail_closed_blocked")
            self.assertEqual(report["payload_pick_drop_status"], "fail_closed_blocked")
            self.assertTrue(report["stubs_intact"])

    def test_closure_gate_reports_validated_only_when_e3_flags_passed_and_stubs_intact(self) -> None:
        report, code = check_ecosystem_cert.evaluate_autonomy_closure_gate(
            docking_e3_passed=True,
            payload_e3_passed=True,
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["docking_status"], "validated")
        self.assertEqual(report["payload_pick_drop_status"], "validated")


if __name__ == "__main__":
    unittest.main()
