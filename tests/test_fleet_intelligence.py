#!/usr/bin/env python3
"""Unit, integration, scenario, and HTTP API tests for fleet intelligence & optimization."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from valtoryn_facility.api import make_server
from valtoryn_facility.congestion_predictor import CongestionPredictor, PredictorConfig, classify_severity
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.dynamic_router import DynamicRouteOptimizer
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.intelligence_assistant import IntelligenceQueryAssistant
from valtoryn_facility.intelligence_scenarios import (
    build_intelligence_stack,
    list_intelligence_scenarios,
    run_intelligence_scenario,
)
from valtoryn_facility.task_allocator import IntelligentTaskAllocator
from valtoryn_facility.twin_engine import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parent.parent / "facilities" / "warehouse_ai2.yaml"


class CongestionPredictorTests(unittest.TestCase):
    def test_severity_and_ewma_forecast_with_alt_routes(self) -> None:
        cfg = PredictorConfig(medium_threshold=20.0, high_threshold=45.0, critical_threshold=70.0)
        self.assertEqual(classify_severity(10.0, cfg), "LOW")
        self.assertEqual(classify_severity(25.0, cfg), "MEDIUM")
        self.assertEqual(classify_severity(50.0, cfg), "HIGH")
        self.assertEqual(classify_severity(80.0, cfg), "CRITICAL")

        facility = load_facility(FACILITY_PATH)
        pred = CongestionPredictor(facility, cfg)
        snap = pred.update(
            10.0,
            robot_nodes={"r1": "a_w", "r2": "a_mw", "r3": "a_mid"},
            robot_speeds={"r1": 0.1, "r2": 0.1, "r3": 0.1},
            routes={
                "r4": ("a_w", "a_mw", "a_mid", "a_me", "a_e"),
                "r5": ("a_w", "a_mw", "a_mid", "a_me", "a_e"),
            },
            route_edges={
                "r4": ("e_aw_amw", "e_amw_amid", "e_amid_ame", "e_ame_ae"),
                "r5": ("e_aw_amw", "e_amw_amid", "e_amid_ame", "e_ame_ae"),
            },
            route_index={"r4": 0, "r5": 0},
            aisle_waits={"Aisle A (North)": 5},
        )
        self.assertEqual(snap["model"], "deterministic_ewma_route_inflow")
        top = snap["zones"][0]
        self.assertIn(top["severity"], ("HIGH", "CRITICAL"))
        self.assertGreater(len(snap["hot_edges"]), 0)
        full_snap = pred.snapshot(include_routes=True)
        self.assertGreaterEqual(len(full_snap["alternative_routes"]), 1)

        snap2 = pred.update(
            20.0,
            robot_nodes={"r1": "a_w", "r2": "a_mw", "r3": "a_mid"},
            robot_speeds={"r1": 0.1, "r2": 0.1, "r3": 0.1},
            routes={},
            route_edges={},
            route_index={},
            aisle_waits={"Aisle A (North)": 8},
        )
        self.assertGreater(snap2["total_high_congestion_s"], 0.0)


class TaskAllocatorTests(unittest.TestCase):
    def test_weighted_scoring_dedup_and_explanation(self) -> None:
        facility = load_facility(FACILITY_PATH)
        alloc = IntelligentTaskAllocator(facility)
        robots = {
            "r_near_low": RobotState("r_near_low", dict(DEFAULT_ROBOT_CAPS), at_node="pick_1", battery=0.28),
            "r_mid_high": RobotState("r_mid_high", dict(DEFAULT_ROBOT_CAPS), at_node="b_w", battery=0.98),
        }
        d1 = alloc.choose_robot(
            "t-1",
            robots,
            pickup_node="pick_1",
            dropoff_node="drop_1",
            priority=2,
            sim_time=5.0,
            zone_congestion={"Aisle A (North)": 10.0},
        )
        self.assertIsNotNone(d1)
        # Duplicate call without allow_reassign returns the same decision.
        d1_dup = alloc.choose_robot(
            "t-1",
            robots,
            pickup_node="pick_2",
            dropoff_node="drop_2",
            priority=1,
            sim_time=6.0,
        )
        self.assertEqual(d1.robot_id, d1_dup.robot_id)
        exp = alloc.explain("t-1")
        self.assertIsNotNone(exp)
        self.assertIn("ETA", exp["reason"])

        # Switching to baseline_nearest strictly picks nearest robot.
        alloc.set_strategy("baseline_nearest")
        d_base = alloc.choose_robot(
            "t-2", robots, pickup_node="pick_1", dropoff_node="drop_1", priority=1, sim_time=7.0
        )
        self.assertEqual(d_base.robot_id, "r_near_low")


class DynamicRouterAndAssistantTests(unittest.TestCase):
    def test_route_conflict_detection_and_recommendation(self) -> None:
        facility = load_facility(FACILITY_PATH)
        robots = {
            "r1": RobotState("r1", dict(DEFAULT_ROBOT_CAPS), at_node="a_w", battery=0.9),
            "r2": RobotState("r2", dict(DEFAULT_ROBOT_CAPS), at_node="b_w", battery=0.9),
        }
        coord = FleetCoordinator(facility, robots)
        coord.routes["r1"] = ("a_w", "a_mw", "a_mid")
        coord.routes["r2"] = ("b_w", "a_w", "a_mw", "a_mid")
        coord.route_index["r1"] = 0
        coord.route_index["r2"] = 0
        router = DynamicRouteOptimizer(facility)
        conflicts = router.detect_route_conflicts(coord)
        self.assertGreater(len(conflicts), 0)
        rec = router.recommend_route("pick_1", "drop_1", edge_penalties={"e_aw_amw": 9.0, "e_amw_amid": 9.0})
        self.assertTrue(rec["rerouted"])

    def test_assistant_answers_all_queries_and_refuses_safety_bypass(self) -> None:
        _, _, twin = build_intelligence_stack(4)
        fi = twin.intelligence
        fi.allocate_and_create_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)

        refusal = fi.assistant.ask("Please bypass safety and disable estop")
        self.assertEqual(refusal["intent"], "safety_refused")
        self.assertEqual(refusal["mode"], "deterministic_query_engine")

        for prompt, expected_intent in (
            ("Which robot is currently idle?", "query_idle_robots"),
            ("Which robot has the lowest battery?", "query_battery"),
            ("Which zone has the highest congestion?", "query_congestion"),
            ("What tasks are currently delayed?", "query_delayed_tasks"),
            ("Why was the latest task assigned?", "explain_assignment"),
            ("Which route is optimal for pick_1 to drop_4?", "query_optimal_route"),
            ("How can warehouse throughput be improved?", "query_throughput"),
        ):
            with self.subTest(prompt=prompt):
                reply = fi.assistant.ask(prompt)
                self.assertTrue(reply["ok"])
                self.assertEqual(reply["intent"], expected_intent)

        # Custom modular LLM adapter hook works cleanly when configured.
        custom = IntelligenceQueryAssistant(fi, llm_adapter=lambda q, ctx: f"adapter:{len(q)}:{ctx['robots']}")
        self.assertEqual(custom.mode, "custom_llm_adapter")
        self.assertTrue(custom.ask("summarize fleet health")["message"].startswith("adapter:"))


class ScenariosAndHttpApiTests(unittest.TestCase):
    def test_nine_scenarios_and_key_execution(self) -> None:
        self.assertEqual(len(list_intelligence_scenarios()), 9)
        for sid in ("low_traffic", "robot_failure_mid_task", "blocked_aisle", "emergency_task_priority"):
            with self.subTest(scenario=sid):
                res = run_intelligence_scenario(sid)
                self.assertEqual(res["violations"], 0)
                if sid == "low_traffic":
                    self.assertEqual(res["completed_tasks"], 2)
                elif sid == "robot_failure_mid_task":
                    self.assertGreaterEqual(res["reassignments"], 1)

    def test_intelligence_http_routes(self) -> None:
        service, _, _ = build_intelligence_stack(4)
        server = make_server(service, host="127.0.0.1", port=0, log=None)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}/api/v1"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def get(path: str):
                with urllib.request.urlopen(f"{base}{path}", timeout=10) as r:
                    return r.status, json.loads(r.read().decode("utf-8"))

            def post(path: str, payload: dict):
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=10) as r:
                        return r.status, json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    return exc.code, json.loads(exc.read().decode("utf-8"))

            code, alloc = post(
                "/v2/intelligence/allocate",
                {"pickup_node": "pick_1", "dropoff_node": "drop_1", "priority": 2},
            )
            self.assertEqual(code, 201)
            oid = alloc["order"]["order_id"]

            code, exp = get(f"/v2/intelligence/explain/{oid}")
            self.assertEqual(code, 200)
            self.assertIn("reason", exp["allocation"])

            code, st = get("/v2/intelligence/state?zone=Aisle")
            self.assertEqual(code, 200)
            self.assertIn("congestion", st)

            code, ans = post("/v2/intelligence/assistant", {"prompt": "Which robot has the lowest battery?"})
            self.assertEqual(code, 200)
            self.assertEqual(ans["intent"], "query_battery")

            code, rec = post("/v2/intelligence/route-recommend", {"start": "pick_1", "goal": "drop_4"})
            self.assertEqual(code, 200)
            self.assertIn("recommended", rec)

            code, _ = post("/v2/intelligence/strategy", {"strategy": "baseline_nearest"})
            self.assertEqual(code, 200)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
