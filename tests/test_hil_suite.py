#!/usr/bin/env python3
"""Tests for tiered HIL suite, hardware profile validation, and launch mode selection."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from valtoryn_safety.safety_gate import Verdict, verdict_from_gate_message
from valtoryn_tooling import check_hardware_profile, gen_launch, run_hal_hil_check, run_hil_suite
from valtoryn_tooling._common import load_yaml

ROOT = Path(__file__).resolve().parent.parent


class HilSuiteAndProfileTests(unittest.TestCase):
    def test_hil_suite_all_tiers_distinguishes_skipped_and_hardware(self) -> None:
        report = run_hil_suite.run_hil_suite(["all"])
        self.assertTrue(report["all_executed_passed"], report["checks"])
        self.assertFalse(report["physical_hardware_validated"])
        self.assertGreaterEqual(report["counts"]["passed"], 10)
        self.assertEqual(report["counts"]["failed"], 0)
        self.assertGreaterEqual(report["counts"]["requires_physical_hardware"], 1)
        self.assertGreaterEqual(report["counts"]["skipped"], 1)

    def test_hal_hil_check_supports_custom_out_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "report.json"
            rc = run_hal_hil_check.main(["--out", str(out)])
            self.assertEqual(rc, 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(payload["all_passed"])
            self.assertFalse(payload["physical_hardware_validated"])

    def test_hardware_profile_check_passes_repo_configs(self) -> None:
        paths = sorted((ROOT / "config" / "robots").glob("*.yaml"))
        report = check_hardware_profile.run_checks(paths)
        self.assertTrue(report["valid"], report["errors"])
        self.assertGreaterEqual(len(report["deployment_templates"]), 5)

    def test_hardware_profile_rejects_bad_battery_and_hardware_mock(self) -> None:
        schema = load_yaml(check_hardware_profile.ROBOT_SCHEMA_PATH)
        base = load_yaml(ROOT / "config" / "robots" / "ref-amr-diff-v1-hil.yaml")

        bad_bat = copy.deepcopy(base)
        bad_bat["battery"]["critical_soc"] = 0.50
        bad_bat["battery"]["min_soc"] = 0.25
        errs, _ = check_hardware_profile.validate_robot_profile(bad_bat, schema, "bad_bat")
        self.assertTrue(any("critical_soc" in e for e in errs), errs)

        bad_target = copy.deepcopy(base)
        bad_target["target"]["profile"] = "hardware"
        bad_target["target"]["backend"] = "mock"
        errs, _ = check_hardware_profile.validate_robot_profile(bad_target, schema, "bad_target")
        self.assertTrue(errs)

        bad_kin = copy.deepcopy(base)
        bad_kin["kinematics"]["wheel_radius_m"] = 0.123
        errs, _ = check_hardware_profile.validate_robot_profile(bad_kin, schema, "bad_kin")
        self.assertTrue(any("wheel_radius_m" in e for e in errs), errs)

    def test_gen_launch_disables_sim_time_for_physical_backend(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc = gen_launch.main([
                str(ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"),
                "--backend", "physical",
                "--out-dir", td,
            ])
            self.assertEqual(rc, 0)
            nav2 = (Path(td) / "ref-amr-diff-v1_nav2.yaml").read_text(encoding="utf-8")
            self.assertIn("use_sim_time: false", nav2)
            self.assertNotIn("use_sim_time: true", nav2)

    def test_safety_gate_message_cross_check_fails_closed(self) -> None:
        self.assertEqual(verdict_from_gate_message(0, True), Verdict.ALLOW)
        self.assertEqual(verdict_from_gate_message(1, True), Verdict.ALLOW_DEGRADED)
        self.assertEqual(verdict_from_gate_message(2, False), Verdict.DENY)
        self.assertEqual(verdict_from_gate_message(0, False), Verdict.DENY)
        self.assertEqual(verdict_from_gate_message(2, True), Verdict.DENY)
        self.assertEqual(verdict_from_gate_message(99, True), Verdict.DENY)


if __name__ == "__main__":
    unittest.main()
