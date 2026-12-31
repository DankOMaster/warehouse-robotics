#!/usr/bin/env python3
"""Unit and integration tests for order orchestration & fulfillment."""
from __future__ import annotations

import unittest
from unittest import mock

from valtoryn_facility.fulfillment_pipeline import FulfillmentPipeline
from valtoryn_facility.fulfillment_scenarios import build_fulfillment_stack
from valtoryn_facility.order_orchestrator import (
    DecomposedTask,
    OrderOrchestrator,
    OrderPriorityEngine,
    PriorityConfig,
    SchedulingPolicy,
    TaskKind,
    decompose_order,
    validate_task_dag,
)
from valtoryn_tooling import benchmark_orchestration as benchmark


class OrderOrchestrationTests(unittest.TestCase):
    def test_priority_engine_policies_and_anti_starvation(self) -> None:
        orders = [
            {"order_id": "ord_low_old", "priority": "LOW", "created_at": 0.0, "deadline_at": 400.0, "item_count": 1},
            {"order_id": "ord_urgent_new", "priority": "URGENT", "created_at": 100.0, "deadline_at": 150.0, "item_count": 2},
        ]
        # At t=110s, urgent order beats low order under priority, deadline_aware, and weighted.
        for pol in (SchedulingPolicy.PRIORITY, SchedulingPolicy.DEADLINE_AWARE, SchedulingPolicy.WEIGHTED):
            eng = OrderPriorityEngine(PriorityConfig(policy=pol.value, starvation_age_s=120.0))
            ranked = eng.rank_orders(orders, now=110.0)
            self.assertEqual(ranked[0].order_id, "ord_urgent_new", f"{pol.value} failed urgency ranking")

        # FIFO always puts oldest first.
        fifo = OrderPriorityEngine(PriorityConfig(policy="fifo"))
        self.assertEqual(fifo.rank_orders(orders, now=110.0)[0].order_id, "ord_low_old")

        # At t=130s, ord_low_old age=130 >= 120 (starved), ord_urgent_new age=30 < 120 -> starvation boost wins!
        for pol in (SchedulingPolicy.PRIORITY, SchedulingPolicy.DEADLINE_AWARE, SchedulingPolicy.WEIGHTED):
            eng = OrderPriorityEngine(PriorityConfig(policy=pol.value, starvation_age_s=120.0))
            ranked = eng.rank_orders(orders, now=130.0)
            self.assertEqual(ranked[0].order_id, "ord_low_old", f"{pol.value} starved old order")
            self.assertTrue(ranked[0].starved)

        with self.assertRaises(ValueError):
            PriorityConfig(policy="unknown")

    def test_order_decomposition_and_dag_validation(self) -> None:
        lines = [
            {"sku": "SKU-101", "quantity": 1, "pickup_node": "pick_1", "dropoff_node": "drop_1"},
            {"sku": "SKU-102", "quantity": 2, "pickup_node": "pick_2", "dropoff_node": "drop_1"},
        ]
        tasks = decompose_order("CO-1", lines, workstation_node="drop_1", consolidate=True)
        # 2 lines * 3 stages + 1 CONSOLIDATE = 7 tasks.
        self.assertEqual(len(tasks), 7)
        validate_task_dag(tasks)
        self.assertEqual(tasks[-1].kind, TaskKind.CONSOLIDATE)
        self.assertEqual(len(tasks[-1].depends_on), 2)

        # Missing dependency rejected.
        bad = [DecomposedTask("t1", "CO-1", TaskKind.PICK, depends_on=("missing",))]
        with self.assertRaises(ValueError):
            validate_task_dag(bad)

        # Cycle rejected.
        cyc = [
            DecomposedTask("a", "CO-1", TaskKind.PICK, depends_on=("b",)),
            DecomposedTask("b", "CO-1", TaskKind.TRANSPORT, depends_on=("a",)),
        ]
        with self.assertRaises(ValueError):
            validate_task_dag(cyc)

    def test_orchestrator_lifecycle_dependencies_and_duplicate_guard(self) -> None:
        orch = OrderOrchestrator()
        lines = [{"sku": "SKU-101", "quantity": 1, "pickup_node": "pick_1", "dropoff_node": "drop_1"}]
        rec = orch.register_order("CO-10", lines, priority="HIGH", workstation_node="drop_1", created_at=0.0, deadline_at=50.0)
        # Idempotent re-registration returns same record.
        self.assertIs(orch.register_order("CO-10", lines, workstation_node="drop_1"), rec)

        # Cannot assign TRANSPORT before PICK finishes.
        with self.assertRaises(ValueError):
            orch.assign_task("CO-10", "CO-10:L1:TRANSPORT", "amr_01", 1.0)

        # Assign PICK to amr_01; duplicate assignment to amr_02 fails.
        orch.assign_task("CO-10", "CO-10:L1:PICK", "amr_01", 1.0)
        with self.assertRaises(ValueError):
            orch.assign_task("CO-10", "CO-10:L1:PICK", "amr_02", 2.0)

        # Walk DAG to completion.
        orch.complete_task("CO-10", "CO-10:L1:PICK", 10.0)
        orch.assign_task("CO-10", "CO-10:L1:TRANSPORT", "amr_01", 11.0)
        orch.complete_task("CO-10", "CO-10:L1:TRANSPORT", 20.0)
        orch.assign_task("CO-10", "CO-10:L1:DELIVER", "amr_01", 21.0)
        orch.complete_task("CO-10", "CO-10:L1:DELIVER", 25.0)
        orch.assign_task("CO-10", "CO-10:CONSOLIDATE", "ws_01", 26.0)
        orch.complete_task("CO-10", "CO-10:CONSOLIDATE", 30.0)

        self.assertEqual(rec.status, "FULFILLED")
        self.assertEqual(rec.progress_pct(), 100.0)
        self.assertFalse(rec.is_delayed(30.0))
        # Invalid transition from terminal state rejected.
        with self.assertRaises(ValueError):
            orch.transition_order("CO-10", "PICKING", 35.0)

    def test_partial_fulfillment_cancellation_and_delay_detection(self) -> None:
        orch = OrderOrchestrator()
        lines = [{"sku": "SKU-101", "quantity": 1, "pickup_node": "pick_1", "dropoff_node": "drop_1"}]
        rec = orch.register_order(
            "CO-P", lines, workstation_node="drop_1", created_at=0.0, deadline_at=10.0,
            allow_partial=True, partial_shortages=[{"sku": "SKU-999", "missing": 1}],
        )
        for tid in list(rec.tasks):
            orch.assign_task("CO-P", tid, "amr_01", 10.0)
            orch.complete_task("CO-P", tid, 15.0)
        self.assertEqual(rec.status, "PARTIAL")
        self.assertTrue(rec.is_delayed(15.0))

        rec2 = orch.register_order("CO-C", lines, workstation_node="drop_1", created_at=0.0)
        orch.cancel_order("CO-C", 5.0, "customer request")
        self.assertEqual(rec2.status, "CANCELLED")
        self.assertTrue(all(t.status == "CANCELLED" for t in rec2.tasks.values()))
        first_tid = next(iter(rec2.tasks))
        with self.assertRaises(ValueError):
            orch.assign_task("CO-C", first_tid, "amr_01", 6.0)
        with self.assertRaises(ValueError):
            orch.complete_task("CO-C", first_tid, 6.0)

        rec3 = orch.register_order("CO-D", lines, workstation_node="drop_1", created_at=0.0)
        tids = list(rec3.tasks)
        with self.assertRaises(ValueError):
            orch.complete_task("CO-D", tids[-1], 1.0)
        orch.assign_task("CO-D", tids[0], "amr_01", 1.0)
        orch.complete_task("CO-D", tids[0], 2.0)
        with self.assertRaises(ValueError):
            orch.assign_task("CO-D", tids[0], "amr_01", 3.0)

    def test_fulfillment_pipeline_exposes_orchestrator_snapshot(self) -> None:
        _service, _sim, twin = build_fulfillment_stack(robot_count=3)
        fp = twin.fulfillment
        snap = fp.orchestrator_snapshot()
        self.assertIn("policy", snap)
        self.assertIn("summary", snap)
        co = fp.create_order(
            {"customer_name": "P7", "priority": "HIGH", "dropoff_node": "drop_1", "items": [{"sku": "SKU-101", "quantity": 1}]}
        )
        fp.orchestrator.register_order(
            co["customer_order_id"], co["items"], priority="HIGH", workstation_node="drop_1", created_at=twin.now()
        )
        self.assertEqual(fp.orchestrator_snapshot()["summary"]["total_orders"], 1)

    def test_partial_sets_completed_at_and_fulfilled_order_cannot_be_cancelled(self) -> None:
        orch = OrderOrchestrator()
        lines = [{"sku": "SKU-101", "quantity": 1}]
        rec = orch.register_order("CO-PARTIAL", lines, workstation_node="drop_1", created_at=0.0)
        rec.deadline_s = 10.0
        rec.partial_shortages.append({"sku": "SKU-101", "shortage": 1})
        for tid in list(rec.tasks):
            orch.assign_task("CO-PARTIAL", tid, "amr_01", 1.0)
            orch.complete_task("CO-PARTIAL", tid, 2.0)
        self.assertEqual(rec.status, "PARTIAL")
        self.assertEqual(rec.completed_at, 2.0)
        self.assertFalse(rec.to_dict(now=50.0)["delayed"])

        rec_full = orch.register_order("CO-FULL", lines, workstation_node="drop_1", created_at=0.0)
        for tid in list(rec_full.tasks):
            orch.assign_task("CO-FULL", tid, "amr_01", 1.0)
            orch.complete_task("CO-FULL", tid, 2.0)
        self.assertEqual(rec_full.status, "FULFILLED")
        with self.assertRaises(ValueError):
            orch.cancel_order("CO-FULL", 3.0)


class OrchestrationBenchmarkTests(unittest.TestCase):
    def _run_observed(self, policy: str, **kwargs):
        """Run one policy on the real stack and record what the benchmark did with it."""
        stacks = []
        trips = {}  # every mission the simulator drove; each one counts from zero

        def build(*args, **build_kwargs):
            service, sim, twin = build_fulfillment_stack(*args, **build_kwargs)
            step_once = sim.step_once

            def step_and_record() -> None:
                step_once()
                for mover in sim.simulator.movers.values():
                    trips[id(mover)] = mover

            sim.step_once = step_and_record
            stacks.append((service, sim, twin))
            return service, sim, twin

        with (
            mock.patch.object(benchmark, "build_fulfillment_stack", side_effect=build),
            mock.patch.object(
                FulfillmentPipeline, "create_order", autospec=True,
                side_effect=FulfillmentPipeline.create_order,
            ) as create_order,
        ):
            result = benchmark.run_policy(policy, **kwargs)
        self.assertEqual(len(stacks), 1)
        return result, stacks[0], create_order.call_args_list, list(trips.values())

    def test_only_the_scheduling_policy_differs_between_runs(self) -> None:
        settings = {}
        submitted = {}
        ranked_with = {}
        ranked_names = {}
        submitted_names = {}
        reordered = False
        rankings = []
        rank_orders = OrderPriorityEngine.rank_orders

        def rank_and_record(engine, orders, **kwargs):
            decisions = rank_orders(engine, orders, **kwargs)
            rankings.append((engine.config.policy, orders, decisions))
            return decisions

        for policy in SchedulingPolicy:
            rankings.clear()
            with mock.patch.object(OrderPriorityEngine, "rank_orders", autospec=True, side_effect=rank_and_record):
                _result, (service, _sim, twin), calls, _trips = self._run_observed(policy.value, max_ticks=1)
            ranked_with[policy.value] = [used for used, _orders, _decisions in rankings]
            ((_used, workload, decisions),) = rankings
            names = {o["order_id"]: o["customer_name"] for o in workload}
            ranked_names[policy.value] = [names[d.order_id] for d in decisions]
            submitted_names[policy.value] = [call.args[1]["customer_name"] for call in calls]
            reordered |= ranked_names[policy.value] != list(names.values())
            settings[policy.value] = (
                twin.algorithm,
                {call.kwargs.get("use_optimizer", True) for call in calls},
                len(service.coordinator.robots),
            )
            # The policy may reorder the submissions but must not change them.
            submitted[policy.value] = sorted((call.args[1] for call in calls), key=lambda o: o["customer_name"])

        self.assertEqual(ranked_with, {p.value: [p.value] for p in SchedulingPolicy})
        self.assertEqual(settings, {p.value: ("congestion_astar", {True}, 6) for p in SchedulingPolicy})
        # If no ranking moved an order, submitting the raw workload would look the same.
        self.assertTrue(reordered)
        self.assertEqual(submitted_names, ranked_names)
        for policy in SchedulingPolicy:
            self.assertEqual(submitted[policy.value], submitted[SchedulingPolicy.FIFO.value], policy.value)

    def test_travel_distance_covers_every_trip_not_only_the_current_one(self) -> None:
        result, _stack, _calls, trips = self._run_observed(SchedulingPolicy.WEIGHTED.value)
        driven = sum(mover.distance for mover in trips)
        current_trips = sum({mover.robot_id: mover.distance for mover in trips}.values())

        # Without a robot on a second trip the two totals match and prove nothing.
        self.assertGreater(driven, current_trips + 1.0)
        self.assertAlmostEqual(result["travel_distance_m"], driven, delta=0.01)


if __name__ == "__main__":
    unittest.main()
