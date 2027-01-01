#!/usr/bin/env python3
"""Tests for order batching, Hungarian global assignment, fairness metrics,
strategy benchmarking, and allocation REST API endpoints."""
from __future__ import annotations

import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from valtoryn_facility.api import Credential, OrderService, make_server
from valtoryn_facility.assignment_optimizer import (
    benchmark_assignment_strategies,
    compute_effective_task_priority,
    compute_jain_fairness_index,
    optimize_task_assignments,
    solve_hungarian_assignment,
)
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.order_batching import (
    BatchPolicyConfig,
    BatchTask,
    UnbatchableTask,
    form_order_batches,
    plan_order_batches,
    split_batch,
)
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parents[1] / "facilities" / "warehouse_ai2.yaml"


class OrderBatchingTests(unittest.TestCase):
    def test_compatible_tasks_group_and_urgent_tasks_stay_solo(self) -> None:
        tasks = [
            BatchTask("t1", "p1", "d1", payload_kg=20.0, priority=1, pickup_xy=(0.0, 0.0), dropoff_xy=(10.0, 0.0)),
            BatchTask("t2", "p2", "d2", payload_kg=25.0, priority=1, pickup_xy=(2.0, 1.0), dropoff_xy=(11.0, 1.0)),
            BatchTask("t_urgent", "p3", "d3", payload_kg=10.0, priority=5, pickup_xy=(0.5, 0.5), dropoff_xy=(10.5, 0.5)),
            BatchTask("t_far", "p4", "d4", payload_kg=15.0, priority=1, pickup_xy=(50.0, 50.0), dropoff_xy=(60.0, 60.0)),
            BatchTask("t_cap", "p5", "d5", payload_kg=15.0, priority=1, required_capabilities=("lift.heavy",), pickup_xy=(1.0, 1.0), dropoff_xy=(10.0, 1.0)),
        ]
        policy = BatchPolicyConfig(max_batch_size=3, max_payload_kg=60.0, urgent_priority_threshold=4)
        batches = form_order_batches(tasks, policy)

        by_member = {tid: b for b in batches for tid in b.task_ids}
        self.assertEqual(by_member["t_urgent"].task_ids, ("t_urgent",))
        self.assertIs(by_member["t1"], by_member["t2"])
        self.assertIsNot(by_member["t1"], by_member["t_far"])
        self.assertIsNot(by_member["t1"], by_member["t_cap"])

    def test_split_batch_removes_failed_task_and_chunks(self) -> None:
        tasks = [
            BatchTask("a", "p1", "d1", payload_kg=10.0, priority=1),
            BatchTask("b", "p2", "d2", payload_kg=10.0, priority=2),
            BatchTask("c", "p3", "d3", payload_kg=10.0, priority=1),
        ]
        batch = form_order_batches(tasks, BatchPolicyConfig(max_batch_size=5))[0]
        parts = split_batch(batch, remove_task_ids={"b"}, max_size=1)
        self.assertEqual([p.task_ids for p in parts], [("a",), ("c",)])

    def test_refuses_negative_and_non_finite_weights(self) -> None:
        for bad_weight in (-80.0, -0.1, float("nan"), float("inf"), float("-inf"), True):
            with self.assertRaises(ValueError):
                BatchTask("bad", "p1", "d1", payload_kg=bad_weight)  # type: ignore[arg-type]

    def test_overweight_task_is_not_batched_and_exact_limit_is_accepted(self) -> None:
        policy = BatchPolicyConfig(max_payload_kg=100.0)
        tasks = [
            BatchTask("heavy", "p1", "d1", payload_kg=900.0, priority=1),
            BatchTask("heavy_urgent", "p1", "d1", payload_kg=150.0, priority=5),
            BatchTask("exact", "p1", "d1", payload_kg=100.0, priority=1),
        ]
        plan = plan_order_batches(tasks, policy)
        self.assertEqual(len(plan.batches), 1)
        self.assertEqual(plan.batches[0].task_ids, ("exact",))
        self.assertEqual(plan.batches[0].total_payload_kg, 100.0)
        self.assertEqual([u.task_id for u in plan.unbatchable], ["heavy_urgent", "heavy"])
        for u in plan.unbatchable:
            self.assertEqual(u.status, "not_possible")
            self.assertIn("exceeds max_payload_kg", u.reason)

        infeasible: list[UnbatchableTask] = []
        batches = form_order_batches(tasks, policy, infeasible=infeasible)
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(infeasible), 2)

        slight = plan_order_batches(
            [BatchTask("slight", "p1", "d1", payload_kg=100.0004, priority=1)],
            policy,
        )
        self.assertEqual(len(slight.unbatchable), 1)
        self.assertIn("100.0004", slight.unbatchable[0].reason)
        self.assertIn("100.0", slight.unbatchable[0].reason)


class HungarianAndFairnessTests(unittest.TestCase):
    def test_hungarian_beats_greedy_on_classic_matrix(self) -> None:
        # Greedy picks (0,0)=2 then (1,1)=100 -> 102; Hungarian picks (0,1)=3 and (1,0)=4 -> 7.
        cost = [
            [2.0, 3.0],
            [4.0, 100.0],
        ]
        bench = benchmark_assignment_strategies(["t1", "t2"], ["r1", "r2"], cost)
        self.assertEqual(bench["strategies"]["greedy_fcfs"]["total_cost"], 102.0)
        self.assertEqual(bench["strategies"]["hungarian_optimal"]["total_cost"], 7.0)
        self.assertGreater(bench["hungarian_cost_savings_pct"], 90.0)

    def test_rectangular_and_infeasible_edges(self) -> None:
        cost = [
            [1.0, 1e9, 5.0],
            [1e9, 1e9, 2.0],
        ]
        pairs = solve_hungarian_assignment(cost)
        self.assertEqual(pairs, [(0, 0), (1, 2)])
        assigned = optimize_task_assignments(["t1", "t2"], ["r1", "r2", "r3"], cost)
        self.assertEqual([(a.task_id, a.robot_id) for a in assigned], [("t1", "r1"), ("t2", "r3")])

    def test_aging_and_jain_fairness_index(self) -> None:
        eff_fresh, st_fresh = compute_effective_task_priority(1, 2.0, aging_per_s=0.05, starvation_threshold_s=30.0)
        eff_old, st_old = compute_effective_task_priority(1, 40.0, aging_per_s=0.05, starvation_threshold_s=30.0)
        self.assertFalse(st_fresh)
        self.assertTrue(st_old)
        self.assertGreater(eff_old, eff_fresh)
        self.assertEqual(compute_jain_fairness_index([5, 5, 5, 5]), 1.0)
        self.assertLess(compute_jain_fairness_index([10, 0, 0, 0]), 0.3)


class AllocationApiTests(unittest.TestCase):
    def _req(self, base: str, method: str, path: str, token: str, body: dict | None = None) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = Request(f"{base}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_allocation_api_endpoints_and_rbac(self) -> None:
        facility = load_facility(FACILITY_PATH)
        robots = {
            "amr_01": RobotState("amr_01", next(iter(facility.nodes)), dict(DEFAULT_ROBOT_CAPS), True, 0.9),
            "amr_02": RobotState("amr_02", next(iter(facility.nodes)), dict(DEFAULT_ROBOT_CAPS), True, 0.9),
        }
        coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
        service = OrderService(facility, coord, state_path=None)
        creds = (
            Credential(name="op", token="op-tok", scopes=frozenset({"operator"})),
            Credential(name="wms", token="wms-tok", scopes=frozenset({"wms"})),
        )
        server = make_server(service, host="127.0.0.1", port=0, credentials=creds)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            st, strats = self._req(base, "GET", "/api/v1/allocation/strategies", "op-tok")
            self.assertEqual(st, 200)
            self.assertIn("hungarian_optimal", strats["canonical"])

            st, _ = self._req(
                base, "POST", "/api/v1/allocation/batch", "wms-tok",
                {"tasks": []},
            )
            self.assertEqual(st, 403)

            st, batched = self._req(
                base, "POST", "/api/v1/allocation/batch", "op-tok",
                {
                    "tasks": [
                        {"task_id": "t1", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": 10},
                        {"task_id": "t2", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": 15},
                    ]
                },
            )
            self.assertEqual(st, 200)
            self.assertEqual(batched["batch_count"], 1)
            self.assertEqual(batched["unbatchable_count"], 0)
            self.assertEqual(batched["unbatchable"], [])

            st, mixed = self._req(
                base, "POST", "/api/v1/allocation/batch", "op-tok",
                {
                    "policy": {"max_payload_kg": 100},
                    "tasks": [
                        {"task_id": "exact", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": 100},
                        {"task_id": "too_heavy", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": 900},
                    ],
                },
            )
            self.assertEqual(st, 200)
            self.assertEqual(mixed["batch_count"], 1)
            self.assertEqual(mixed["batches"][0]["task_ids"], ["exact"])
            self.assertEqual(mixed["unbatchable_count"], 1)
            self.assertEqual(mixed["unbatchable"][0]["task_id"], "too_heavy")
            self.assertEqual(mixed["unbatchable"][0]["status"], "not_possible")
            self.assertIn("exceeds max_payload_kg", mixed["unbatchable"][0]["reason"])

            st, bad_weight = self._req(
                base, "POST", "/api/v1/allocation/batch", "op-tok",
                {
                    "tasks": [
                        {"task_id": "neg", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": -80},
                    ],
                },
            )
            self.assertEqual(st, 400)
            self.assertEqual(bad_weight["error"]["code"], "INVALID_REQUEST")

            for malformed in ([None], [[]], ["x"]):
                st, err_body = self._req(
                    base, "POST", "/api/v1/allocation/batch", "op-tok",
                    {"tasks": malformed},
                )
                self.assertEqual(st, 400)
                self.assertEqual(err_body["error"]["code"], "INVALID_REQUEST")

            st, huge_weight = self._req(
                base, "POST", "/api/v1/allocation/batch", "op-tok",
                {
                    "tasks": [
                        {"task_id": "huge", "pickup_node": "pick_1", "dropoff_node": "drop_1", "payload_kg": 10**400},
                    ],
                },
            )
            self.assertEqual(st, 400)
            self.assertEqual(huge_weight["error"]["code"], "INVALID_REQUEST")

            st, opt = self._req(
                base, "POST", "/api/v1/allocation/optimize", "op-tok",
                {"task_ids": ["t1", "t2"], "robot_ids": ["r1", "r2"], "cost_matrix": [[2, 3], [4, 100]]},
            )
            self.assertEqual(st, 200)
            self.assertEqual(opt["total_cost"], 7.0)

            st, bench = self._req(
                base, "POST", "/api/v1/allocation/benchmark", "op-tok",
                {"task_ids": ["t1", "t2"], "robot_ids": ["r1", "r2"], "cost_matrix": [[2, 3], [4, 100]]},
            )
            self.assertEqual(st, 200)
            self.assertGreater(bench["hungarian_cost_savings_pct"], 90.0)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
