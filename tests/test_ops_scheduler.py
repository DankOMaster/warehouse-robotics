#!/usr/bin/env python3
"""Unit tests for SLA-aware task prioritization, fairness, and robot scoring."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from valtoryn_facility.ops_scheduler import (
    rank_tasks,
    score_robot_candidates,
    workload_fairness_report,
)
from valtoryn_facility.sla_management import OrderSlaRecord, SlaPriority, SlaState


class OpsSchedulerTests(unittest.TestCase):
    def test_critical_order_protected_from_starved_low_task(self) -> None:
        orders = [
            SimpleNamespace(order_id="low-old", created_at=0.0, request=SimpleNamespace(priority=0)),
            SimpleNamespace(order_id="crit-new", created_at=990.0, request=SimpleNamespace(priority=3)),
            SimpleNamespace(order_id="norm-old", created_at=100.0, request=SimpleNamespace(priority=1)),
            SimpleNamespace(order_id="norm-new", created_at=990.0, request=SimpleNamespace(priority=1)),
        ]
        sla = {
            "crit-new": OrderSlaRecord("crit-new", SlaPriority.CRITICAL, "z1", 990.0, 1005.0, 1080.0, state=SlaState.ON_TRACK),
            "low-old": OrderSlaRecord("low-old", SlaPriority.LOW, "z2", 0.0, 180.0, 1720.0, state=SlaState.ON_TRACK),
        }
        ranked = rank_tasks(orders, sla, now=1000.0, starvation_age_s=120.0)
        self.assertEqual(ranked[0].order_id, "crit-new")
        # Starved normal beats fresh normal (starvation prevention inside tier).
        norm_ids = [r.order_id for r in ranked if r.base_priority == "NORMAL"]
        self.assertEqual(norm_ids, ["norm-old", "norm-new"])

    def test_breached_sla_and_recovery_requeue_boost(self) -> None:
        orders = [
            SimpleNamespace(order_id="norm-ok", created_at=0.0, request=SimpleNamespace(priority=1)),
            SimpleNamespace(order_id="norm-requeued", created_at=0.0, request=SimpleNamespace(priority=1)),
            SimpleNamespace(order_id="high-breached", created_at=0.0, request=SimpleNamespace(priority=2)),
        ]
        sla = {
            "high-breached": OrderSlaRecord("high-breached", SlaPriority.HIGH, "", 0.0, 10.0, 50.0, state=SlaState.BREACHED),
        }
        ranked = rank_tasks(orders, sla, now=100.0, requeued_order_ids={"norm-requeued"})
        self.assertEqual([r.order_id for r in ranked], ["high-breached", "norm-requeued", "norm-ok"])

    def test_candidate_scoring_respects_safety_battery_payload_and_congestion(self) -> None:
        order = SimpleNamespace(
            pickup_node="n1",
            required_capabilities=("navigation.autonomous",),
            payload_kg=50.0,
        )
        robots = {
            "r_blocked": SimpleNamespace(available=True, battery=0.95, capabilities=("navigation.autonomous",), payload_capacity_kg=100.0),
            "r_low_batt": SimpleNamespace(available=True, battery=0.10, capabilities=("navigation.autonomous",), payload_capacity_kg=100.0),
            "r_small": SimpleNamespace(available=True, battery=0.90, capabilities=("navigation.autonomous",), payload_capacity_kg=20.0),
            "r_heavy_busy": SimpleNamespace(available=True, battery=0.80, capabilities=("navigation.autonomous",), payload_capacity_kg=100.0),
            "r_best": SimpleNamespace(available=True, battery=0.95, capabilities=("navigation.autonomous",), payload_capacity_kg=100.0),
        }
        dists = {rid: 10.0 for rid in robots}
        scores = score_robot_candidates(
            order,
            robots,
            distance_fn=lambda rid, _o: dists[rid],
            congestion_by_node={"n1": 0.2},
            workloads={"r_heavy_busy": 5, "r_best": 0},
            blocked_robots={"r_blocked"},
        )
        by_id = {s.robot_id: s for s in scores}
        self.assertFalse(by_id["r_blocked"].eligible)
        self.assertFalse(by_id["r_low_batt"].eligible)
        self.assertFalse(by_id["r_small"].eligible)
        self.assertTrue(by_id["r_best"].eligible)
        self.assertEqual(scores[0].robot_id, "r_best")

    def test_workload_fairness_report(self) -> None:
        even = workload_fairness_report({"r1": 4, "r2": 4, "r3": 4})
        self.assertEqual(even["jain_fairness_index"], 1.0)
        skewed = workload_fairness_report({"r1": 10, "r2": 0})
        self.assertLess(skewed["jain_fairness_index"], 0.6)


if __name__ == "__main__":
    unittest.main()
