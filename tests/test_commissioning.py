#!/usr/bin/env python3
"""Unit tests for the commissioning tools.

Covers:
  - allan_variance: uniform-sampling check, Allan deviation of white noise
    (~tau^-1/2), bias-instability extraction, CSV/JSON loading
  - umbmark: Gauss-Newton recovery of injected systematic odometry errors
    (Kx, A on diff-drive; Ky only when lateral increments exist), and no
    number for a factor that the runs do not determine
  - check_params: seed registry validates; malformed entries rejected

Run: python -m unittest tests.test_commissioning -v
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_tooling import allan_variance as av  # noqa: E402
from valtoryn_tooling import check_params  # noqa: E402
from valtoryn_tooling import umbmark  # noqa: E402


class AllanVarianceTests(unittest.TestCase):
    def _write_csv(self, rows: list[dict], path: Path) -> None:
        import csv

        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    def test_white_noise_random_walk_coefficient(self):
        # White noise sigma=0.01 rad/s at dt=0.01 s:
        # ADEV(tau) ~ sigma*sqrt(dt)/sqrt(tau)  =>  k = sigma*sqrt(dt) = 0.001
        random.seed(42)
        n, dt, sigma = 8192, 0.01, 0.01
        rows = [
            {"t": i * dt, "gx": random.gauss(0, sigma)} for i in range(n)
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "imu.csv"
            self._write_csv(rows, p)
            report = av.analyse(p)
        ch = report["channels"]["gx"]
        expected_k = sigma * math.sqrt(dt)
        self.assertAlmostEqual(ch["random_walk"], expected_k, delta=expected_k * 0.35)
        # bias instability should be well below the raw sigma
        self.assertLess(ch["bias_instability"], sigma)
        self.assertGreater(len(ch["curve"]), 3)

    def test_nonuniform_sampling_rejected(self):
        rows = [{"t": i * 0.01 + (0.05 if i == 100 else 0.0), "gx": 0.0}
                for i in range(200)]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            self._write_csv(rows, p)
            with self.assertRaises(ValueError):
                av.analyse(p)

    def test_json_input_and_missing_channels(self):
        rows = [{"timestamp": i * 0.01, "ax": 0.0, "ay": 0.0} for i in range(500)]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "imu.json"
            p.write_text(json.dumps(rows), encoding="utf-8")
            report = av.analyse(p)
        self.assertEqual(set(report["channels"]), {"ax", "ay"})

    def test_non_object_json_row_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text(json.dumps([5]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "row 1"):
                av.analyse(p)

    def test_non_finite_values_rejected_in_loader_and_helpers(self):
        # NaN compares False against every bound, so without explicit checks
        # non-finite timestamps or channels slip through check_uniform and
        # poison the Allan curve.
        with tempfile.TemporaryDirectory() as td:
            p_nan_t = Path(td) / "nan_t.csv"
            rows = [{"t": i * 0.01, "gx": 0.0} for i in range(20)]
            rows[5]["t"] = "nan"
            self._write_csv(rows, p_nan_t)
            with self.assertRaisesRegex(ValueError, "row 6"):
                av.analyse(p_nan_t)

            p_inf_ch = Path(td) / "inf_ch.json"
            jrows = [{"t": i * 0.01, "gx": 0.0} for i in range(20)]
            jrows[3]["gx"] = float("inf")
            p_inf_ch.write_text(json.dumps(jrows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "row 4"):
                av.analyse(p_inf_ch)

        with self.assertRaises(ValueError):
            av.check_uniform([0.0, float("nan"), 0.02])
        with self.assertRaises(ValueError):
            av.allan_deviation([0.0] * 15 + [float("nan")], 0.01)
        with self.assertRaises(ValueError):
            av.allan_deviation([0.0] * 16, 0.0)

    def test_boolean_and_ragged_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p_bool = Path(td) / "bool.json"
            rows = [{"t": i * 0.01, "gx": 0.0} for i in range(20)]
            rows[2]["gx"] = True
            p_bool.write_text(json.dumps(rows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "row 3"):
                av.analyse(p_bool)

            p_missing_ch = Path(td) / "missing_ch.json"
            rows2 = [{"t": i * 0.01, "gx": 0.0} for i in range(20)]
            del rows2[4]["gx"]
            p_missing_ch.write_text(json.dumps(rows2), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "row 5"):
                av.analyse(p_missing_ch)

            p_ragged = Path(td) / "ragged.csv"
            lines = ["t,gx"] + [f"{i * 0.01},0.0" for i in range(20)]
            lines[6] = "0.05,0.0,99.0"
            p_ragged.write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "row 6"):
                av.analyse(p_ragged)

            p_dup = Path(td) / "dup.csv"
            p_dup.write_text("t,T,gx\n0.0,0.0,0.1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate column"):
                av.analyse(p_dup)

    def test_zero_and_decreasing_timestamps_rejected(self):
        with self.assertRaises(ValueError):
            av.check_uniform([1.0, 1.0, 1.0])
        with self.assertRaises(ValueError):
            av.check_uniform([0.0, 0.02, 0.01, 0.03])

    def test_cli_out_creates_parent_and_rejects_bad_input(self):
        def _reject_constant(value: str):
            raise ValueError(f"non-JSON constant in report: {value}")

        rows = [{"t": i * 0.01, "gx": 0.01 * ((i % 3) - 1)} for i in range(32)]
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "imu.csv"
            self._write_csv(rows, inp)
            out = Path(td) / "nested" / "allan.json"
            rc = av.main([str(inp), "--out", str(out)])
            self.assertEqual(rc, 0)
            report = json.loads(
                out.read_text(encoding="utf-8"), parse_constant=_reject_constant
            )
            self.assertEqual(report["samples"], 32)
            self.assertIn("gx", report["channels"])

            bad = Path(td) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                av.main([str(bad)])


class UmbmarkTests(unittest.TestCase):
    def _square_run(self, name: str, direction: int = 1.0) -> dict:
        """Encoder steps for a 1 m square path with 90-degree turns."""
        steps = []
        leg = 1.0
        n = 40
        for side in range(4):
            for _ in range(n):
                steps.append({"fwd": leg / n, "lat": 0.0, "dtheta": 0.0})
            steps.append({"fwd": 0.0, "lat": 0.0, "dtheta": direction * (math.pi / 2) / n * n})
        init = {"x": 0.0, "y": 0.0, "theta": 0.0}
        return {"name": name, "initial_pose": init, "steps": steps}

    def _make_runs(self, kx, ky, a) -> list[dict]:
        """Generate runs whose actual_final embeds known error params."""
        base_paths = [
            [(0.5, 0.0, 0.0)] * 20
            + [(0.0, 0.0, math.pi / 2)]
            + [(0.5, 0.0, 0.0)] * 20
            + [(0.0, 0.0, math.pi / 2)],
            [(0.3, 0.0, 0.1)] * 30 + [(0.0, 0.0, -0.4)] + [(0.4, 0.0, 0.0)] * 10,
        ]
        runs = []
        for i, path in enumerate(base_paths):
            steps = [
                {"fwd": f, "lat": l, "dtheta": d} for f, l, d in path
            ]
            init = {"x": 0.0, "y": 0.0, "theta": 0.0}
            # actual motion = error model applied to encoder increments
            actual = umbmark.integrate(steps, init, kx, ky, a)
            runs.append({
                "name": f"run{i}",
                "initial_pose": init,
                "steps": steps,
                "actual_final": actual,
            })
        return runs

    def test_recovers_injected_params_diff_drive(self):
        # Pure diff drive: lat == 0 everywhere -> Ky unobservable (fixed 1.0)
        runs = self._make_runs(kx=1.02, ky=1.0, a=1.01)
        result = umbmark.solve(runs, estimate_ky=False)
        self.assertAlmostEqual(result["kx"], 1.02, delta=0.01)
        self.assertAlmostEqual(result["a"], 1.01, delta=0.01)
        self.assertIsNone(result["ky"])
        self.assertLess(result["rms_residual_m"], 0.02)

    def test_recovers_injected_params_with_lateral(self):
        # Add lateral increments so Ky becomes observable
        runs = self._make_runs(kx=0.98, ky=1.03, a=0.99)
        for r in runs:
            for s in r["steps"]:
                s["lat"] = 0.001 * math.sin(len(r["steps"]))
        # regenerate actuals with lateral present
        for r in runs:
            r["actual_final"] = umbmark.integrate(
                r["steps"], r["initial_pose"], 0.98, 1.03, 0.99
            )
        result = umbmark.solve(runs, estimate_ky=True)
        self.assertAlmostEqual(result["kx"], 0.98, delta=0.02)
        self.assertAlmostEqual(result["a"], 0.99, delta=0.02)
        self.assertAlmostEqual(result["ky"], 1.03, delta=0.05)

    def test_calibrate_file_roundtrip(self):
        runs = self._make_runs(kx=1.01, ky=1.0, a=1.005)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "runs.json"
            p.write_text(json.dumps({"runs": runs}))
            result = umbmark.calibrate(p)
        self.assertAlmostEqual(result["kx"], 1.01, delta=0.01)
        self.assertAlmostEqual(result["a"], 1.005, delta=0.01)

    def _calibrate_doc(self, doc: object) -> dict:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "runs.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            return umbmark.calibrate(p)

    def test_plain_list_of_runs_matches_runs_object(self):
        runs = self._make_runs(kx=1.02, ky=1.0, a=1.01)
        self.assertEqual(self._calibrate_doc(runs), self._calibrate_doc({"runs": runs}))

    def test_run_without_steps_rejected(self):
        runs = self._make_runs(kx=1.0, ky=1.0, a=1.0)
        runs[1]["steps"] = []
        with self.assertRaisesRegex(ValueError, r"run 1 \('run1'\): .*non-empty"):
            self._calibrate_doc({"runs": runs})

    def test_run_without_movement_rejected(self):
        runs = self._make_runs(kx=1.0, ky=1.0, a=1.0)
        runs[1]["steps"] = [{"fwd": 0.0, "lat": 0.0, "dtheta": 0.0}] * 5
        with self.assertRaisesRegex(ValueError, r"run 1 \('run1'\): .*no movement"):
            self._calibrate_doc({"runs": runs})

    def test_single_direction_movement_accepted(self):
        for key in ("fwd", "lat", "dtheta"):
            with self.subTest(key=key):
                run = self._make_runs(kx=1.0, ky=1.0, a=1.0)[0]
                run["steps"] = [{"fwd": 0.0, "lat": 0.0, "dtheta": 0.0, key: 0.1}]
                self.assertEqual(self._calibrate_doc([run])["runs_used"], 1)

    def test_values_that_are_not_finite_numbers_rejected(self):
        bad_values = (math.nan, math.inf, -math.inf, None, True, "0.5", 10**400)
        for section, key in (
            ("steps", "fwd"), ("steps", "lat"), ("steps", "dtheta"),
            ("initial_pose", "x"), ("actual_final", "theta"),
        ):
            for bad in bad_values:
                with self.subTest(section=section, key=key, bad=str(bad)[:8]):
                    run = self._make_runs(kx=1.0, ky=1.0, a=1.0)[0]
                    target = run["steps"][3] if section == "steps" else run[section]
                    target[key] = bad
                    with self.assertRaisesRegex(
                        ValueError, rf"run 0 \('run0'\).*'{key}' must be a finite number"
                    ):
                        self._calibrate_doc([run])

    def test_malformed_structure_rejected(self):
        good = self._make_runs(kx=1.0, ky=1.0, a=1.0)[0]
        cases = {
            "scalar document": 5,
            "empty list": [],
            "runs not a list": {"runs": {"a": good}},
            "run not an object": [3],
            "steps not a list": [{**good, "steps": {"fwd": 1.0}}],
            "step not an object": [{**good, "steps": [1.0]}],
            "step without dtheta": [{**good, "steps": [{"fwd": 1.0}]}],
            "pose not an object": [{**good, "actual_final": [0, 0, 0]}],
            "pose without theta": [{**good, "initial_pose": {"x": 0.0, "y": 0.0}}],
        }
        for name, doc in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self._calibrate_doc(doc)

    def _drive(self, *moves: tuple[float, float]) -> list[dict]:
        """Encoder steps for (metres, radians) moves, 20 equal steps per move."""
        return [
            {"fwd": fwd / 20, "lat": 0.0, "dtheta": turn / 20}
            for fwd, turn in moves
            for _ in range(20)
        ]

    def _square(self, side: float, direction: int) -> list[dict]:
        return self._drive(*[(side, 0.0), (0.0, direction * math.pi / 2)] * 4)

    def _measured(
        self, paths: list[list[dict]], kx: float, a: float, offset: float = 0.0
    ) -> list[dict]:
        """Runs of a robot with these factors, measured `offset` metres off in x and y."""
        init = {"x": 0.0, "y": 0.0, "theta": 0.0}
        runs = []
        for steps in paths:
            final = umbmark.integrate(steps, init, kx, 1.0, a)
            final["x"] += offset
            final["y"] += offset
            runs.append({"initial_pose": init, "steps": steps, "actual_final": final})
        return runs

    def _assert_factor(self, result: dict, name: str, expected: float | None) -> None:
        """A determined factor has its value; an undetermined one is null."""
        self.assertIs(result[f"{name}_observable"], expected is not None)
        if expected is None:
            self.assertIsNone(result[name])
        else:
            self.assertAlmostEqual(result[name], expected, delta=0.001)
            self.assertLessEqual(result[f"{name}_error"], result["error_limit"])

    def test_straight_run_determines_only_kx(self):
        result = self._calibrate_doc(self._measured([self._drive((2.0, 0.0))], 1.02, 1.01))
        self._assert_factor(result, "kx", 1.02)
        self._assert_factor(result, "a", None)
        self.assertAlmostEqual(result["kx_error"], 0.0025, places=5)  # 5 mm in 2 m

    def test_turning_on_the_spot_determines_only_a(self):
        result = self._calibrate_doc(self._measured([self._drive((0.0, 3.0))], 1.02, 1.01))
        self._assert_factor(result, "kx", None)
        self._assert_factor(result, "a", 1.01)

    def test_closed_square_determines_only_a(self):
        paths = [self._square(1.0, 1), self._square(1.0, -1)]
        for a, offset in ((1.0, 0.0), (1.0, 0.005), (1.01, 0.0)):
            with self.subTest(a=a, offset=offset):
                result = self._calibrate_doc(self._measured(paths, 1.02, a, offset))
                self._assert_factor(result, "kx", None)
                self._assert_factor(result, "a", a)

    def test_path_that_closes_only_at_the_true_factors_does_not_determine_kx(self):
        # The encoders record an open arc, but the robot turned 10 % more and drove
        # a full circle. Its end is then the start for every kx.
        paths = [self._drive((10.0, 2 * math.pi / 1.1)), self._drive((0.0, 30.0))]
        result = self._calibrate_doc(self._measured(paths, 1.02, 1.1))
        self._assert_factor(result, "kx", None)
        self._assert_factor(result, "a", 1.1)
        # The same recorded steps determine kx if the robot really drove the open arc.
        result = self._calibrate_doc(self._measured(paths, 1.02, 1.0))
        self._assert_factor(result, "kx", 1.02)

    def test_straight_run_with_turning_run_determines_both(self):
        paths = [self._drive((2.0, 0.0)), self._drive((0.0, 3.0))]
        result = self._calibrate_doc(self._measured(paths, 1.02, 1.01))
        self._assert_factor(result, "kx", 1.02)
        self._assert_factor(result, "a", 1.01)

    def test_path_too_short_for_the_limit_reports_the_estimated_error(self):
        # 5 mm in 0.3 m is 1.67 %
        result = self._calibrate_doc(self._measured([self._drive((0.3, 0.0))], 1.02, 1.0))
        self._assert_factor(result, "kx", None)
        self._assert_factor(result, "a", None)
        self.assertAlmostEqual(result["kx_error"], 0.005 / 0.3, places=5)
        self.assertIsNone(result["a_error"])  # nothing turned: no error to estimate

    def test_factor_just_over_the_limit_after_the_fit_is_kept(self):
        # Three sides of a square: kx has 0.99 % at the ideal factors, 1.05 % at these.
        quarter = (0.0, math.pi / 2)
        path = self._drive((1.0, 0.0), quarter, (1.0, 0.0), quarter, (1.0, 0.0))
        result = self._calibrate_doc(self._measured([path], 1.02, 1.01))
        self.assertAlmostEqual(result["kx"], 1.02, delta=0.001)
        self.assertAlmostEqual(result["a"], 1.01, delta=0.001)
        self.assertAlmostEqual(result["kx_error"], 0.0105, places=4)

    def test_factor_exactly_at_the_limit_is_kept_for_any_number_of_steps(self):
        for count in (1, 40):  # 5 mm in 0.5 m is 1 %
            with self.subTest(count=count):
                path = [{"fwd": 0.5 / count, "lat": 0.0, "dtheta": 0.0}] * count
                result = self._calibrate_doc(self._measured([path], 1.02, 1.0))
                self.assertTrue(result["kx_observable"])
                self.assertAlmostEqual(result["kx"], 1.02, delta=0.001)

    def test_only_the_worse_of_two_coupled_factors_is_removed(self):
        # The two legs of this zigzag end on the x axis, and both factors move the
        # end along that axis only. Together neither is determined; alone, one is.
        for angle, kx, a in ((math.pi / 4, 1.02, None), (math.radians(80), None, 1.01)):
            with self.subTest(angle=angle):
                path = self._zigzag(angle)
                result = self._calibrate_doc(self._measured([path], kx or 1.0, a or 1.0))
                self._assert_factor(result, "kx", kx)
                self._assert_factor(result, "a", a)

    def _zigzag(self, angle: float) -> list[dict]:
        return self._drive(
            (0.0, angle), (1.0, 0.0), (0.0, -2 * angle), (1.0, 0.0), (0.0, angle)
        )

    def test_note_when_the_reported_factor_depends_on_the_dropped_one(self):
        # (angle, reported factor, dropped factor, run that separates them)
        cases = (
            (math.pi / 4, "kx", "a", (0.0, 3.0)),
            (math.pi / 3, "a", "kx", (2.0, 0.0)),
        )
        for angle, kept, dropped, extra in cases:
            with self.subTest(kept=kept):
                path = self._zigzag(angle)
                true = {"kx": 1.01, "a": 1.01}
                result = self._calibrate_doc(self._measured([path], **true))
                self.assertIsNone(result[dropped])
                # The coupling predicts how wrong the reported factor is.
                shift = result[kept] - true[kept]
                self.assertGreater(abs(shift), 0.005)
                self.assertAlmostEqual(result["coupling"] * 0.01, shift, delta=0.0005)
                notes = umbmark.notes(result)
                self.assertEqual([n.split()[0] for n in notes], [dropped, kept])
                self.assertIn(f"only correct if {dropped} is 1.0", notes[1])
                # With the advised run both factors are found and nothing is noted.
                result = self._calibrate_doc(
                    self._measured([path, self._drive(extra)], **true)
                )
                self._assert_factor(result, "kx", 1.01)
                self._assert_factor(result, "a", 1.01)
                self.assertIsNone(result["coupling"])
                self.assertEqual(umbmark.notes(result), [])

    def test_cli_prints_the_dependence_note(self):
        runs = self._measured([self._zigzag(math.pi / 4)], 1.01, 1.01)
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "runs.json"
            src.write_text(json.dumps(runs))
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(umbmark.main([str(src)]), 0)
        self.assertRegex(stderr.getvalue(), r"(?m)^kx is only correct if a is 1\.0 .*about 0\.79 %")

    def test_no_dependence_note_for_straight_turning_and_square_runs(self):
        paths = {
            "straight": [self._drive((2.0, 0.0))],
            "turning": [self._drive((0.0, 3.0))],
            "square": [self._square(4.0, 1), self._square(4.0, -1)],
        }
        for name, path in paths.items():
            for a in (0.95, 1.0, 1.03):
                with self.subTest(name, a=a):
                    result = self._calibrate_doc(self._measured(path, 1.02, a))
                    self.assertLess(abs(result["coupling"]), 0.1)
                    self.assertEqual(len(umbmark.notes(result)), 1)

    def test_no_coupling_when_both_factors_are_dropped(self):
        result = self._calibrate_doc(self._measured([self._drive((0.3, 0.0))], 1.02, 1.0))
        self.assertIsNone(result["coupling"])

    def test_coupling_counts_only_what_ky_cannot_absorb(self):
        # Predicted and actual shift must also agree when ky is fitted.
        init = {"x": 0.0, "y": 0.0, "theta": 0.0}
        path = self._zigzag(math.pi / 4)
        for step in path[20:40]:
            step["lat"] = 0.02
        run = {"initial_pose": init, "steps": path,
               "actual_final": umbmark.integrate(path, init, 1.0, 1.0, 1.002)}
        result = self._calibrate_doc([run])
        self.assertTrue(result["ky_observable"])
        self.assertIsNone(result["a"])
        self.assertAlmostEqual(result["coupling"] * 0.002, result["kx"] - 1.0, delta=0.0001)

    def test_ky_keeps_its_rule_and_reports_its_estimated_error(self):
        path = self._drive((2.0, 0.0), (0.0, 3.0))
        for step in path[:20]:
            step["lat"] = 0.001
        result = self._calibrate_doc(self._measured([path], 1.0, 1.0))
        self.assertTrue(result["ky_observable"])
        self.assertIsNotNone(result["ky"])
        # 5 mm in the 20 mm driven sideways: far above the limit, and still reported
        self.assertAlmostEqual(result["ky_error"], 0.25, places=3)

    def test_cli_says_which_factor_is_not_determined_and_why(self):
        cases = (
            ("no information", (2.0, 0.0), "a", "do not depend on it.*limit 1 %", ["a"]),
            ("too short", (0.3, 0.0), "kx", r"estimated error 1\.67 %, limit 1 %", ["kx", "a"]),
        )
        for name, move, factor, reason, undetermined in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                src = Path(td) / "runs.json"
                src.write_text(json.dumps(self._measured([self._drive(move)], 1.02, 1.0)))
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    self.assertEqual(umbmark.main([str(src)]), 0)
                result = json.loads(stdout.getvalue())
                self.assertEqual([f for f in ("kx", "a") if result[f] is None], undetermined)
                noted = [line.split()[0] for line in stderr.getvalue().splitlines()]
                self.assertEqual(noted, undetermined)
                self.assertRegex(stderr.getvalue(), rf"(?m)^{factor} is not determined.*{reason}")

    def test_cli_reports_bad_input_on_one_line_with_exit_code_1(self):
        good = self._make_runs(kx=1.0, ky=1.0, a=1.0)[0]
        overflow = {**good, "steps": [{"fwd": 1e308, "dtheta": 0.0}] * 3}
        inputs = {
            "no steps": json.dumps([{**good, "steps": []}]),
            "NaN": json.dumps([{**good, "steps": [{"fwd": math.nan, "dtheta": 0.0}]}]),
            "overflow": json.dumps([overflow]),
            "invalid JSON": "{",
            "missing file": None,
        }
        for name, text in inputs.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                src, out = Path(td) / "runs.json", Path(td) / "out.json"
                if text is not None:
                    src.write_text(text, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, umbmark.__file__, str(src), "--out", str(out)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(proc.stdout, "")
                self.assertRegex(proc.stderr, r"\Aerror: [^\n]+\n\Z")
                self.assertFalse(out.exists())


class CheckParamsTests(unittest.TestCase):
    def test_seed_registry_validates(self):
        errors = check_params.check(
            ROOT / "config" / "parameters" / "ref-amr-diff-v1.yaml"
        )
        self.assertEqual(errors, [])

    def test_malformed_entry_rejected(self):
        bad = """
parameters:
  - name: "Bad Name!"
    value: 1.0
    unit: m
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.yaml"
            p.write_text(bad)
            errors = check_params.check(p)
        self.assertTrue(errors)

    def test_non_list_parameters_rejected_on_both_paths(self):
        with tempfile.TemporaryDirectory() as td:
            for content in ("parameters: 5\n", 'parameters: "x"\n', "parameters: null\n", "42\n"):
                p = Path(td) / "non-list.yaml"
                p.write_text(content, encoding="utf-8")
                with self.subTest(path="jsonschema", content=content.strip()):
                    errors = check_params.check(p)
                    self.assertTrue(errors)
                    self.assertIn("parameters", errors[0])
                with self.subTest(path="fallback", content=content.strip()):
                    with patch.dict(sys.modules, {"jsonschema": None}):
                        errors = check_params.check(p)
                    self.assertTrue(errors)
                    self.assertIn("parameters", errors[0])

    def test_non_mapping_entry_rejected_on_both_paths(self):
        content = """
parameters:
  - text
  - 123
  - name: "Bad Name!"
    value: 1.0
    unit: m
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "non-mapping.yaml"
            p.write_text(content, encoding="utf-8")
            for mode in ("jsonschema", "fallback"):
                with self.subTest(path=mode):
                    if mode == "fallback":
                        with patch.dict(sys.modules, {"jsonschema": None}):
                            errors = check_params.check(p)
                    else:
                        errors = check_params.check(p)
                    self.assertTrue(any("parameters[0]" in e for e in errors), errors)
                    self.assertTrue(any("parameters[1]" in e for e in errors), errors)
                    self.assertTrue(any("parameters[2]" in e for e in errors), errors)

    def test_main_non_list_parameters_writes_error_to_stderr(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "non-list.yaml"
            p.write_text("parameters: 5\n", encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([str(p)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR:", err.getvalue())

    def test_main_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "does-not-exist.yaml"
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([str(missing)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR: file not found", err.getvalue())
        self.assertIn(str(missing), err.getvalue())

    def test_main_directory_fails(self):
        with tempfile.TemporaryDirectory() as td:
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([td])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR: not a file", err.getvalue())
        self.assertIn(td, err.getvalue())

    def test_invalid_yaml_returns_error(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "broken.yaml"
            p.write_text("parameters: [\n  - unclosed", encoding="utf-8")
            errors = check_params.check(p)
        self.assertTrue(errors)
        self.assertIn("invalid YAML", errors[0])

    def test_unreadable_utf8_returns_error(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad-utf8.yaml"
            p.write_bytes(b"\x80\x81\xff")
            errors = check_params.check(p)
        self.assertTrue(errors)
        self.assertIn("cannot read", errors[0])

    def test_main_unreadable_utf8_writes_error_to_stderr(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad-utf8.yaml"
            p.write_bytes(b"\x80\x81\xff")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([str(p)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR: cannot read", err.getvalue())

    def test_check_missing_file_returns_error(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "does-not-exist.yaml"
            errors = check_params.check(missing)
        self.assertTrue(errors)
        self.assertIn("cannot read", errors[0])

    def test_main_invalid_yaml_writes_error_to_stderr(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "broken.yaml"
            p.write_text("parameters: [\n  - unclosed", encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([str(p)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR: invalid YAML", err.getvalue())

    def test_main_invalid_schema_fails(self):
        bad = """
parameters:
  - name: "Bad Name!"
    value: 1.0
    unit: m
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.yaml"
            p.write_text(bad, encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_params.main([str(p)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("ERROR:", err.getvalue())

    def test_main_default_path_succeeds(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = check_params.main([])
        self.assertEqual(rc, 0)
        self.assertIn("OK:", out.getvalue())
        self.assertIn("ref-amr-diff-v1.yaml", out.getvalue())

    def test_main_explicit_valid_path_succeeds(self):
        valid = (ROOT / "config" / "parameters" / "ref-amr-diff-v1.yaml").read_text(
            encoding="utf-8"
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "custom-params.yaml"
            p.write_text(valid, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = check_params.main([str(p)])
        self.assertEqual(rc, 0)
        self.assertIn("OK:", out.getvalue())
        self.assertIn(str(p), out.getvalue())

    def test_main_rejects_extra_args(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                check_params.main(["a.yaml", "b.yaml"])
        self.assertNotEqual(ctx.exception.code, 0)

    def test_main_help_exits_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                check_params.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("usage:", out.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
