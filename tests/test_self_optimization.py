#!/usr/bin/env python3
"""Unit and integration tests for autonomous self-optimization and closed-loop learning."""
from __future__ import annotations

import unittest

from valtoryn_facility.self_optimization import (
    CandidateStrategy,
    DeploymentMode,
    ExperimentStatus,
    OperationalMetrics,
    OptimizationSafetyGate,
    SafetyConstraints,
    SelfOptimizationEngine,
    StrategyMemory,
    compute_improvement_score,
    generate_annealed_candidates,
)


class SelfOptimizationTests(unittest.TestCase):
    def test_safety_gate_rejects_unsafe_and_regressive_strategies(self) -> None:
        gate = OptimizationSafetyGate(SafetyConstraints(min_battery_reserve_soc=0.10, max_throughput_drop_pct=5.0))
        base = OperationalMetrics(
            throughput_per_hr=100.0,
            energy_per_task_wh=200.0,
            avg_cycle_time_s=40.0,
            congestion_events=2.0,
            min_battery_soc=0.25,
            inventory_consistent=True,
            estop_respected=True,
        )
        ok = OperationalMetrics(
            throughput_per_hr=105.0,
            energy_per_task_wh=190.0,
            avg_cycle_time_s=38.0,
            congestion_events=1.0,
            min_battery_soc=0.20,
            inventory_consistent=True,
            estop_respected=True,
        )
        self.assertTrue(gate.check(ok, base).allowed)

        unsafe = OperationalMetrics(throughput_per_hr=120.0, safety_violations=1, inventory_consistent=False, estop_respected=False, min_battery_soc=0.04)
        res = gate.check(unsafe, base)
        self.assertFalse(res.allowed)
        self.assertGreaterEqual(len(res.violations), 4)

    def test_multi_objective_score_handles_missing_data(self) -> None:
        base = OperationalMetrics(throughput_per_hr=100.0, energy_per_task_wh=200.0, data_complete=False)
        better = OperationalMetrics(throughput_per_hr=120.0, energy_per_task_wh=180.0)
        score, deltas = compute_improvement_score(better, base)
        self.assertGreater(score, 0.0)
        self.assertIn("throughput", deltas)
        self.assertIn("energy", deltas)

    def test_strategy_memory_and_annealed_candidates_reproducible(self) -> None:
        mem = StrategyMemory()
        mem.record("s1", 0.4, succeeded=True)
        mem.record("s2", -0.3, succeeded=False)
        self.assertGreater(mem.ucb_score("s1", 2), mem.ucb_score("s2", 2))
        self.assertEqual(mem.ucb_score("unseen", 2), 1.0)

        base = CandidateStrategy("base", 1, "heuristic")
        c1 = generate_annealed_candidates(base, count=3, seed=7)
        c2 = generate_annealed_candidates(base, count=3, seed=7)
        self.assertEqual([c.to_dict() for c in c1], [c.to_dict() for c in c2])

    def test_approval_workflow_failed_eval_and_auto_rollback(self) -> None:
        base = CandidateStrategy("baseline", 1, "heuristic")
        eng = SelfOptimizationEngine(base, mode=DeploymentMode.APPROVAL_REQUIRED)
        base_m = OperationalMetrics(
            throughput_per_hr=100.0,
            avg_cycle_time_s=50.0,
            energy_per_task_wh=200.0,
            congestion_events=2.0,
            order_completion_rate_pct=80.0,
            min_battery_soc=0.40,
            inventory_consistent=True,
            estop_respected=True,
        )
        good_c = CandidateStrategy("good", 2, "multi_objective", risk_level="LOW")
        bad_c = CandidateStrategy("bad", 3, "heuristic", risk_level="HIGH")

        def _eval(s: CandidateStrategy) -> OperationalMetrics:
            if s.strategy_id == "bad":
                raise RuntimeError("sim crash")
            return OperationalMetrics(
                throughput_per_hr=115.0,
                avg_cycle_time_s=45.0,
                energy_per_task_wh=185.0,
                congestion_events=1.0,
                order_completion_rate_pct=92.0,
                min_battery_soc=0.45,
                inventory_consistent=True,
                estop_respected=True,
            )

        cycle = eng.run_cycle(
            objective="improve throughput",
            scenario="unit_test",
            baseline_metrics=base_m,
            candidates=[good_c, bad_c],
            evaluator=_eval,
        )
        self.assertEqual(cycle["evaluated_count"], 2)
        best_id = cycle["best_experiment_id"]
        self.assertIsNotNone(best_id)
        self.assertIsNone(cycle["deployed_experiment_id"])
        self.assertEqual(eng.experiments[best_id].status, ExperimentStatus.PENDING_APPROVAL)

        eng.approve_experiment(best_id, approver="ops")
        eng.deploy_experiment(best_id, actor="ops")
        self.assertEqual(eng.active_strategy.strategy_id, "good")

        # Live regression triggers automatic rollback.
        rb = eng.monitor_and_rollback_if_regressed(OperationalMetrics(throughput_per_hr=50.0, safety_violations=1))
        self.assertTrue(rb["rolled_back"])
        self.assertEqual(eng.active_strategy.strategy_id, "baseline")
        self.assertEqual(eng.experiments[best_id].status, ExperimentStatus.ROLLED_BACK)

    def test_controlled_autonomous_deploys_low_risk_only(self) -> None:
        eng = SelfOptimizationEngine(mode=DeploymentMode.CONTROLLED_AUTONOMOUS)
        base_m = OperationalMetrics(
            throughput_per_hr=100.0,
            energy_per_task_wh=200.0,
            avg_cycle_time_s=40.0,
            congestion_events=2.0,
            min_battery_soc=0.35,
            inventory_consistent=True,
            estop_respected=True,
        )
        low_c = CandidateStrategy("low_risk", 2, "multi_objective", risk_level="LOW")
        cycle = eng.run_cycle(
            objective="auto tune",
            scenario="sim",
            baseline_metrics=base_m,
            candidates=[low_c],
            evaluator=lambda _: OperationalMetrics(
                throughput_per_hr=112.0,
                energy_per_task_wh=190.0,
                avg_cycle_time_s=36.0,
                congestion_events=1.0,
                min_battery_soc=0.40,
                inventory_consistent=True,
                estop_respected=True,
            ),
        )
        self.assertEqual(cycle["deployed_experiment_id"], cycle["best_experiment_id"])
        self.assertEqual(eng.active_strategy.strategy_id, "low_risk")
        self.assertIn("memory", eng.snapshot())

    def test_safety_gate_rejects_empty_nan_and_incomplete_metrics(self) -> None:
        gate = OptimizationSafetyGate()
        complete = dict(
            throughput_per_hr=100.0,
            energy_per_task_wh=200.0,
            avg_cycle_time_s=40.0,
            congestion_events=1.0,
            min_battery_soc=0.4,
            inventory_consistent=True,
            estop_respected=True,
        )
        base = OperationalMetrics(**complete)
        self.assertTrue(gate.check(OperationalMetrics(**complete), base).allowed)
        self.assertFalse(gate.check(OperationalMetrics(), base).allowed)
        self.assertFalse(gate.check(OperationalMetrics(throughput_per_hr=110.0), OperationalMetrics()).allowed)
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "min_battery_soc": None}),
                base,
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "inventory_consistent": None}),
                base,
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "estop_respected": None}),
                base,
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "throughput_per_hr": 50.0}),
                OperationalMetrics(**{**complete, "throughput_per_hr": float("nan")}),
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "safety_violations": float("nan")}),  # type: ignore[arg-type]
                base,
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "order_completion_rate_pct": float("nan")}),
                base,
            ).allowed
        )
        self.assertFalse(
            gate.check(
                OperationalMetrics(**{**complete, "data_complete": False}),
                base,
            ).allowed
        )


if __name__ == "__main__":
    unittest.main()
