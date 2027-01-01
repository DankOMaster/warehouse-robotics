#!/usr/bin/env python3
"""Tests for the comparison of the current robot choice and rerouting limits with the old ones.

The simulated runs are very short: they check the tool, not which variant is better.

Run: python -m unittest tests.test_benchmark_allocation -v
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fleet_optimizer import CandidateContext, MultiObjectivePolicy
from valtoryn_tooling.benchmark_allocation import (
    FACILITY,
    MIN_SEEDS_FOR_VERDICT,
    VARIANTS,
    OldMultiObjectivePolicy,
    limits_config,
    main,
    make_workload,
    run_variant,
    summarize,
)


def candidate(
    robot_id: str, eta_s: float, battery: float, **values: float
) -> CandidateContext:
    context = {
        "trip_duration_s": eta_s + 20.0,
        "min_battery": 0.25,
        "payload_capacity_kg": 50.0,
        "payload_kg": 0.0,
        "workload": 0,
        "zone_congestion": 0.0,
        "priority": 0,
        **values,
    }
    return CandidateContext(
        robot_id=robot_id, eta_to_pickup_s=eta_s, battery=battery, **context
    )  # type: ignore[arg-type]


class AllocationComparisonTests(unittest.TestCase):
    def test_old_formula_is_linear_in_the_battery(self) -> None:
        # 0.38 * 15/30 + 0.22 * (1 - 0.5) + 0.18 * 2/4 + 0.14 * 50/100
        score = OldMultiObjectivePolicy().score(
            candidate("a", 15.0, 0.625, workload=2, zone_congestion=50.0)
        )
        self.assertAlmostEqual(score, 0.19 + 0.11 + 0.09 + 0.07)

    def test_old_formula_ignores_priority_and_payload(self) -> None:
        old = OldMultiObjectivePolicy()
        plain = old.score(candidate("a", 15.0, 0.625))
        self.assertEqual(
            plain, old.score(candidate("a", 15.0, 0.625, priority=3, payload_kg=40.0))
        )

    def test_the_two_formulas_can_choose_different_robots(self) -> None:
        near, full = candidate("near", 6.0, 0.70), candidate("full", 12.0, 1.0)
        old, current = OldMultiObjectivePolicy(), MultiObjectivePolicy()
        self.assertLess(old.score(full), old.score(near))
        self.assertLess(current.score(near), current.score(full))

    def test_only_the_two_limits_differ(self) -> None:
        old, current = limits_config("old"), limits_config("current")
        self.assertEqual(
            (old.min_penalty_threshold, old.reroute_cooldown_s), (3.0, 4.0)
        )
        # Not an exact match: the current limits may go back to the old ones, as the document proposes.
        changed = {k for k, v in vars(old).items() if getattr(current, k) != v}
        self.assertLessEqual(changed, {"min_penalty_threshold", "reroute_cooldown_s"})

    def test_seeds_give_different_work(self) -> None:
        facility = load_facility(FACILITY)
        self.assertEqual(
            make_workload(facility, 1, 4, 6), make_workload(facility, 1, 4, 6)
        )
        # The station rotation of the older benchmarks repeats after four seeds.
        works = [make_workload(facility, seed, 4, 6) for seed in range(1, 21)]
        self.assertEqual(
            len(
                {
                    tuple((o.pickup_node, o.dropoff_node) for o in w.orders)
                    for w in works
                }
            ),
            20,
        )

    def test_a_run_can_be_repeated(self) -> None:
        first, second = (
            run_variant(1, "old", "old", robots=3, tasks=3, sim_time_s=20.0)
            for _ in range(2)
        )
        self.assertEqual(first, second)
        self.assertGreater(first["distance_m"], 0.0)
        self.assertEqual(first["violations"], 0)

    def test_each_variant_uses_its_own_formula(self) -> None:
        for formula, used, unused in (
            ("old", OldMultiObjectivePolicy, MultiObjectivePolicy),
            ("current", MultiObjectivePolicy, OldMultiObjectivePolicy),
        ):
            with (
                self.subTest(formula=formula),
                mock.patch.object(
                    used, "score", autospec=True, side_effect=used.score
                ) as called,
                mock.patch.object(
                    unused, "score", autospec=True, side_effect=unused.score
                ) as not_called,
            ):
                run_variant(1, formula, "old", robots=3, tasks=3, sim_time_s=1.0)
                called.assert_called()
                not_called.assert_not_called()

    @staticmethod
    def runs_with_one_more_order(seeds: int) -> list[dict[str, object]]:
        # The seeds differ a lot, the current formula always adds one order, and the limits add nothing.
        return [
            {
                "seed": seed,
                "formula": formula,
                "limits": limits,
                "completed_orders": 10 * seed + (formula == "current"),
                "distance_m": 100.0,
                "reroutes": 0,
            }
            for seed in range(1, seeds + 1)
            for formula, limits in VARIANTS
        ]

    def test_summary_compares_the_same_seeds(self) -> None:
        summary = summarize(self.runs_with_one_more_order(MIN_SEEDS_FOR_VERDICT))
        self.assertEqual(
            summary["effects"]["formula"]["completed_orders"],
            {"mean": 1.0, "low": 1.0, "high": 1.0},
        )
        self.assertEqual(
            summary["measured_advantage"], {"formula": True, "limits": False}
        )

    def test_few_seeds_give_no_verdict(self) -> None:
        summary = summarize(self.runs_with_one_more_order(MIN_SEEDS_FOR_VERDICT - 1))
        self.assertEqual(
            summary["measured_advantage"], {"formula": None, "limits": None}
        )

    def test_command_writes_a_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            args = [
                "--seeds",
                "2",
                "--robots",
                "3",
                "--tasks",
                "3",
                "--sim-time",
                "5",
                "--jobs",
                "1",
            ]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([*args, "--report", str(path)]), 0)
            report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(report["runs"]), 2 * len(VARIANTS))
        self.assertEqual(
            report["limits"]["old"],
            {"min_penalty_threshold": 3.0, "reroute_cooldown_s": 4.0},
        )
        self.assertIn("| formula |", out.getvalue())

    def test_unusable_values_are_refused(self) -> None:
        nodes = len(load_facility(FACILITY).nodes)
        for option, value in (
            ("--seeds", "1"),
            ("--robots", str(nodes + 1)),
            ("--sim-time", "0"),
            ("--sim-time", "-1"),
            ("--sim-time", "nan"),
            ("--sim-time", "inf"),
        ):
            with (
                self.subTest(option=option, value=value),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                main([option, value])


if __name__ == "__main__":
    unittest.main()
