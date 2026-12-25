#!/usr/bin/env python3
"""A check that has no evidence must fail.

Regression tests for audit findings PY-02 (the shift log stopped recording), PY-03 (scenario
runs without metrics passed), PY-04 (modules without a declared identity passed) and ROS-12
(some version ranges were ignored).
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_warehouse_ai2 import _build_stack
from valtoryn_tooling import check_config, check_identity, run_scenarios

ROOT = Path(__file__).resolve().parent.parent
CONFIG_V1 = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"


class ShiftLogTests(unittest.TestCase):
    def _recorded(self, service) -> list[str]:
        return [e["summary"] for e in service.recorder.get_history()["events"]
                if e["category"] == "order_completion"]

    def test_events_are_recorded_after_the_event_buffer_is_full(self) -> None:
        _, service, _, _ = _build_stack(1)
        coord = service.coordinator
        for i in range(coord.MAX_EVENTS):
            coord.record_event(1.0, f"filler {i}")
        service.record_shift_frame(force=True)
        coord.record_event(2.0, "order-x completed")
        service.record_shift_frame(force=True)
        self.assertEqual(self._recorded(service), ["t=2.00 order-x completed"])

    def test_each_event_is_recorded_once(self) -> None:
        _, service, _, _ = _build_stack(1)
        service.coordinator.record_event(2.0, "order-x completed")
        service.record_shift_frame(force=True)
        service.record_shift_frame(force=True)
        self.assertEqual(self._recorded(service), ["t=2.00 order-x completed"])


class ScenarioRunnerTests(unittest.TestCase):
    IDS = ("scenario_1_straight_aisle", "scenario_2_turn_90deg", "scenario_3_static_obstacle",
           "scenario_4_dynamic_obstacle", "scenario_5_multi_waypoint")

    def _run(self, metrics: str | None):
        """Run the real function with ROS replaced: the test process passes and writes ``metrics``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "install").mkdir()
            (root / "install" / "setup.bash").write_text("", encoding="utf-8")

            def fake_run(cmd, **_kwargs):
                if metrics is not None:
                    (root / "generated" / "scenario_metrics.json").write_text(metrics, encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, "", "Ran 5 tests in 1.0s\n\nOK\n")

            idle = subprocess.CompletedProcess([], 0, "", "")
            with mock.patch.object(run_scenarios, "ROOT", root), \
                    mock.patch.object(run_scenarios, "_run_bounded", return_value=idle), \
                    mock.patch.object(run_scenarios, "start_simulation", return_value=(None, True)), \
                    mock.patch.object(run_scenarios.subprocess, "run", side_effect=fake_run), \
                    contextlib.redirect_stdout(io.StringIO()):
                code, passed = run_scenarios.run_scenarios(runs=1)
            report = json.loads((root / "generated" / "scenario_report.json").read_text(encoding="utf-8"))
        return code, passed, report["scenarios_passed"]

    def _metrics(self, **override: str) -> str:
        return json.dumps({i: {"status": override.get(i, "PASSED"), "duration_seconds": 1.0} for i in self.IDS})

    def test_all_scenarios_passed(self) -> None:
        self.assertEqual(self._run(self._metrics()), (run_scenarios.EXIT_SUCCESS, True, True))

    def test_missing_unreadable_or_failed_metrics_fail_the_run(self) -> None:
        failed = (run_scenarios.EXIT_SCENARIO_FAILED, False, False)
        cases = {
            "missing": None,
            "unreadable": "{",
            "one scenario absent": json.dumps({self.IDS[0]: {"status": "PASSED"}}),
            "one scenario failed": self._metrics(**{self.IDS[2]: "FAILED"}),
        }
        for name, metrics in cases.items():
            with self.subTest(name):
                self.assertEqual(self._run(metrics), failed)


class IdentityWithoutDeclarationTests(unittest.TestCase):
    def _verify(self, change):
        manifests = check_identity.load_manifests(CONFIG_V1)
        observed = check_identity.emit_mock(CONFIG_V1)
        change(manifests)
        with mock.patch.object(check_identity, "load_manifests", return_value=manifests):
            results, code = check_identity.verify_identity(CONFIG_V1, observed)
        return {r["instance"]: r for r in results}, code

    def test_motion_path_module_without_a_manifest_fails(self) -> None:
        results, code = self._verify(lambda m: m["base"].update(manifest={}))
        self.assertEqual((results["base"]["verdict"], code), ("FAIL", 1))

    def test_motion_path_module_with_an_incomplete_identity_fails(self) -> None:
        for field in ("vendor", "product", "firmware_range"):
            with self.subTest(field):
                results, code = self._verify(
                    lambda m, f=field: m["base"]["manifest"]["hardware_identity"].pop(f))
                self.assertEqual((results["base"]["verdict"], code), ("FAIL", 1))
                self.assertIn(field, " ".join(results["base"]["reasons"]))

    def test_informational_module_without_an_identity_is_degraded(self) -> None:
        results, code = self._verify(lambda m: m["nav_lidar"].update(manifest={}))
        self.assertEqual((results["nav_lidar"]["verdict"], code), ("DEGRADED", 0))


class VersionRangeTests(unittest.TestCase):
    def test_every_comparison_operator(self) -> None:
        cases = [
            (">1.0.0", "1.0.0", False), (">1.0.0", "1.0.1", True),
            ("<=2.0.0", "2.0.0", True), ("<=2.0.0", "2.0.1", False),
            (">1.0.0 <=2.0.0", "1.0.0", False), (">1.0.0 <=2.0.0", "2.0.0", True),
            (">= 1.0.0 < 2.0.0", "1.5.0", True), (">= 1.0.0 < 2.0.0", "2.0.0", False),
            (">=1.0.0 >=1.5.0", "1.2.0", False),
            # Two-part limits, as in the compute module's manifest.
            (">=7.0 <8.0", "7.0.0", True), (">=7.0 <8.0", "7.9.3", True), (">=7.0 <8.0", "8.0.0", False),
            (">7.0", "7.0.5", False), (">7.0", "7.1.0", True), ("<=7.0", "7.0.5", True), ("<=7.0", "7.1.0", False),
        ]
        for spec, version, expected in cases:
            with self.subTest(spec=spec, version=version):
                self.assertIs(check_config.range_satisfied(spec, version), expected)

    def test_a_range_that_cannot_be_read_is_not_satisfied(self) -> None:
        for spec in ("", "latest", "~1.2.0", ">=1.0.0 ~2.0.0", ">=x.y.z", "1.2"):
            with self.subTest(spec=spec):
                self.assertFalse(check_config.range_satisfied(spec, "1.5.0"))


if __name__ == "__main__":
    unittest.main()
