#!/usr/bin/env python3
"""Tests for FleetOptimizationEngine, payload constraints, all 5 policies, and benchmarks."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from valtoryn_facility.dispatch import (
    ROBOT_OVERWEIGHT,
    OrderRequest,
    Rejection,
    RobotState,
    select_robot,
)
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fleet_optimizer import (
    CANONICAL_STRATEGIES,
    CandidateContext,
    FleetOptimizationEngine,
)
from valtoryn_facility.intelligence_scenarios import run_intelligence_scenario
from valtoryn_facility.task_allocator import IntelligentTaskAllocator
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parent.parent / "facilities" / "warehouse_ai2.yaml"


class FleetOptimizerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(FACILITY_PATH)

    def test_payload_capacity_filtering_in_dispatch_and_allocator(self) -> None:
        robots = {
            "amr_light": RobotState(
                robot_id="amr_light",
                at_node="pick_1",
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.95,
                payload_capacity_kg=25.0,
            ),
            "amr_heavy": RobotState(
                robot_id="amr_heavy",
                at_node="drop_1",
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.80,
                payload_capacity_kg=100.0,
            ),
        }
        order = OrderRequest(
            order_id="ord-heavy",
            idempotency_key="k-heavy",
            task_type="move_pallet",
            required_capabilities=("navigation.autonomous", "traffic.route_following"),
            pickup_node="pick_1",
            dropoff_node="drop_2",
            payload_kg=60.0,
        )
        res = select_robot(order, robots, self.facility)
        self.assertNotIsInstance(res, Rejection)
        self.assertEqual(res.robot_id, "amr_heavy")

        too_heavy = OrderRequest(
            order_id="ord-too-heavy",
            idempotency_key="k-too-heavy",
            task_type="move_pallet",
            required_capabilities=("navigation.autonomous", "traffic.route_following"),
            pickup_node="pick_1",
            dropoff_node="drop_2",
            payload_kg=150.0,
        )
        rej = select_robot(too_heavy, robots, self.facility)
        self.assertIsInstance(rej, Rejection)
        self.assertIn(ROBOT_OVERWEIGHT, rej.detail)

        alloc = IntelligentTaskAllocator(self.facility)
        ranked = alloc.score_candidates(
            robots,
            pickup_node="pick_1",
            dropoff_node="drop_2",
            payload_kg=60.0,
        )
        self.assertEqual([c["robot_id"] for c in ranked], ["amr_heavy"])

    def test_all_five_canonical_strategies_and_custom_policy(self) -> None:
        engine = FleetOptimizationEngine()
        for strat in CANONICAL_STRATEGIES:
            self.assertIn(strat, engine.supported_strategies())

        contexts = [
            CandidateContext(
                robot_id="amr_near_low_batt",
                eta_to_pickup_s=5.0,
                trip_duration_s=20.0,
                battery=0.30,
                min_battery=0.25,
                payload_capacity_kg=50.0,
                payload_kg=10.0,
                workload=1,
                zone_congestion=75.0,
                priority=3,
                deadline_slack_s=22.0,
            ),
            CandidateContext(
                robot_id="amr_mid_high_batt",
                eta_to_pickup_s=12.0,
                trip_duration_s=27.0,
                battery=0.95,
                min_battery=0.25,
                payload_capacity_kg=50.0,
                payload_kg=10.0,
                workload=0,
                zone_congestion=10.0,
                priority=3,
                deadline_slack_s=22.0,
            ),
        ]
        comparison = engine.evaluate_all(contexts)
        self.assertEqual(set(comparison.keys()), set(CANONICAL_STRATEGIES))
        # shortest_distance picks amr_near_low_batt
        self.assertEqual(comparison["shortest_distance"][0]["robot_id"], "amr_near_low_batt")
        # battery_aware & congestion_aware pick amr_mid_high_batt
        self.assertEqual(comparison["battery_aware"][0]["robot_id"], "amr_mid_high_batt")
        self.assertEqual(comparison["congestion_aware"][0]["robot_id"], "amr_mid_high_batt")

        class AlwaysPreferSecond:
            name = "custom_ml_stub"
            description = "Test pluggable policy"

            def score(self, ctx: CandidateContext) -> float:
                return 0.0 if ctx.robot_id == "amr_mid_high_batt" else 1.0

        engine.register_policy(AlwaysPreferSecond())
        self.assertEqual(engine.evaluate_all(contexts)["custom_ml_stub"][0]["robot_id"], "amr_mid_high_batt")

    def test_scenario_metrics_and_benchmark_exports(self) -> None:
        res = run_intelligence_scenario(
            "multiple_simultaneous_tasks",
            algorithm="congestion_astar",
            strategy="multi_objective",
            enable_dynamic_reroute=True,
            seed=42,
        )
        for key in (
            "completed_tasks",
            "throughput_per_hour",
            "robot_idle_time_s",
            "energy_consumption_wh",
            "traffic_conflicts",
            "deadlocks",
            "deadline_violations",
        ):
            self.assertIn(key, res)

        from tools.benchmark_intelligence import main as bench_main

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            rc = bench_main(
                [
                    "--quick",
                    "--all-strategies",
                    "--seed",
                    "42",
                    "--report",
                    str(tdir / "report.json"),
                    "--csv",
                    str(tdir / "report.csv"),
                    "--markdown",
                    str(tdir / "report.md"),
                    "--chart",
                    str(tdir / "chart.svg"),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((tdir / "report.json").is_file())
            self.assertTrue((tdir / "report.csv").is_file())
            self.assertTrue((tdir / "report.md").is_file())
            self.assertTrue((tdir / "chart.svg").is_file())
            payload = json.loads((tdir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(set(payload["strategies"].keys()), set(CANONICAL_STRATEGIES))

    def test_multi_objective_policy_applies_priority_bonus(self) -> None:
        from valtoryn_facility.fleet_optimizer import CandidateContext, MultiObjectivePolicy

        policy = MultiObjectivePolicy()
        base = CandidateContext(
            robot_id="amr_01",
            eta_to_pickup_s=15.0,
            trip_duration_s=20.0,
            battery=0.80,
            min_battery=0.25,
            workload=1,
            zone_congestion=0.0,
            payload_kg=0.0,
            payload_capacity_kg=50.0,
            priority=3,
            w_priority_bonus=0.0,
        )
        boosted = CandidateContext(
            robot_id="amr_01",
            eta_to_pickup_s=15.0,
            trip_duration_s=20.0,
            battery=0.80,
            min_battery=0.25,
            workload=1,
            zone_congestion=0.0,
            payload_kg=0.0,
            payload_capacity_kg=50.0,
            priority=3,
            w_priority_bonus=0.25,
        )
        self.assertGreater(policy.score(boosted), policy.score(base))

        for w, expected_best in ((0.0, "far"), (0.08, "near")):
            near = CandidateContext(
                robot_id="near",
                eta_to_pickup_s=10.0,
                trip_duration_s=20.0,
                battery=0.80,
                min_battery=0.25,
                workload=3,
                zone_congestion=0.0,
                payload_kg=0.0,
                payload_capacity_kg=50.0,
                priority=3,
                w_priority_bonus=w,
            )
            far = CandidateContext(
                robot_id="far",
                eta_to_pickup_s=15.0,
                trip_duration_s=20.0,
                battery=0.80,
                min_battery=0.25,
                workload=0,
                zone_congestion=0.0,
                payload_kg=0.0,
                payload_capacity_kg=50.0,
                priority=3,
                w_priority_bonus=w,
            )
            chosen = min((near, far), key=policy.score).robot_id
            self.assertEqual(chosen, expected_best)


if __name__ == "__main__":
    unittest.main()
