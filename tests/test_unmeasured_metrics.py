#!/usr/bin/env python3
"""Metrics with no data behind them are reported as missing, never as a default 100%.

A fresh simulation used to show "Efficiency 100%" with nothing completed, and "Energy
consumed" rising while every robot sat idle. Missing values are now None, and standby
energy is reported apart from traction energy.
"""
from __future__ import annotations

import unittest

from tests.test_warehouse_ai2 import _build_stack


def run_until_completed(sim, twin, limit: int = 1500) -> int:
    for _ in range(limit):
        sim.step_once()
        done = twin.v2_analytics()["tasks_completed"]
        if done:
            return done
    return 0


class NothingCompletedTests(unittest.TestCase):
    def setUp(self):
        _, self.service, self.sim, self.twin = _build_stack(3)
        for _ in range(8):
            self.sim.step_once()
        self.an = self.twin.v2_analytics()

    def test_efficiency_figures_are_missing_not_100(self):
        self.assertEqual(self.an["tasks_completed"], 0)
        for key in ("route_efficiency_pct", "warehouse_efficiency_pct",
                    "delivery_success_rate_pct", "order_fulfillment_efficiency_pct"):
            with self.subTest(metric=key):
                self.assertIsNone(self.an[key])

    def test_the_overview_and_the_optimization_report_agree(self):
        self.assertIsNone(self.twin.v2_state()["overview"]["warehouse_efficiency_pct"])
        self.assertIsNone(self.twin.optimization_report()["efficiency_score"])

    def test_standby_energy_is_not_counted_as_traction_energy(self):
        self.assertEqual(self.an["traction_energy_wh"], 0.0)
        self.assertGreater(self.an["idle_energy_wh"], 0.0)
        self.assertAlmostEqual(self.an["total_energy_wh"], self.an["idle_energy_wh"], places=1)

    def test_the_oms_summary_has_no_rates_without_orders(self):
        summary = self.twin.oms.summary()
        self.assertEqual(summary["total"], 0)
        self.assertIsNone(summary["fulfillment_rate_pct"])
        self.assertIsNone(summary["delivery_success_rate_pct"])

    def test_the_csv_export_has_empty_cells_not_the_word_none(self):
        text = self.twin.export_analytics_csv().decode("utf-8")
        self.assertNotIn("None", text)
        self.assertIn("kpi,route_efficiency_pct,,", text)
        self.assertIn("kpi,traction_energy_wh,0.0", text)

    def test_the_replay_recorder_keeps_the_missing_value(self):
        self.twin.record_shift_frame(force=True) if hasattr(self.twin, "record_shift_frame") else None
        frames = self.twin.snapshots.get_frames(limit=5)
        self.assertTrue(frames)
        for frame in frames:
            self.assertIsNone(frame["analytics"]["warehouse_efficiency_pct"])


class AfterACompletionTests(unittest.TestCase):
    def test_efficiency_figures_appear_once_a_task_has_completed(self):
        _, service, sim, twin = _build_stack(3)
        twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)
        self.assertGreater(run_until_completed(sim, twin), 0, "no task completed within the step budget")
        an = twin.v2_analytics()
        self.assertIsNotNone(an["route_efficiency_pct"])
        self.assertGreater(an["route_efficiency_pct"], 0.0)
        self.assertLessEqual(an["route_efficiency_pct"], 100.0)
        self.assertIsNotNone(an["warehouse_efficiency_pct"])
        self.assertIsNotNone(an["delivery_success_rate_pct"])
        self.assertGreater(an["traction_energy_wh"], 0.0)
        self.assertGreater(twin.optimization_report()["efficiency_score"], 0.0)


if __name__ == "__main__":
    unittest.main()
