#!/usr/bin/env python3
"""HTTP validation for saving and running custom fleet scenarios."""
from __future__ import annotations

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer


class ScenarioBuilderInputTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))
        self.headers = bearer(OPERATOR.token)

    def test_invalid_fields_are_named_and_nothing_is_saved(self) -> None:
        cases = (
            ("robot_count", None), ("robot_count", 1.5), ("robot_count", True),
            ("width_m", [1]), ("depth_m", {}), ("sim_speed", "2"),
            ("robots", {}), ("robots", [None]), ("robots", [{"battery": False}]),
            ("shelves", "rack"), ("shelves", [1]), ("shelves", [{"x": []}]),
            ("obstacles", 5), ("obstacles", ["wall"]),
            ("obstacles", [{"edge_ids": "lane"}]), ("obstacles", [{"node_ids": [1]}]),
            ("tasks", False), ("tasks", [{}, None]), ("tasks", [{"priority": 1.5}]),
            ("pickup_zones", None), ("pickup_zones", [1]),
            ("delivery_zones", "drop_1"), ("delivery_zones", [{}]),
        )
        for path in ("/v2/builder/scenarios", "/v2/builder/run"):
            for field, value in cases:
                with self.subTest(path=path, field=field, value=value):
                    status, payload = self.request(
                        "POST", path, {"name": "Invalid", field: value}, headers=self.headers
                    )
                    self.assertEqual(status, 400, payload)
                    self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                    self.assertIn(field, payload["error"]["detail"])
        status, payload = self.request("GET", "/v2/builder/scenarios", headers=self.headers)
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["scenarios"], [])

    def test_valid_numbers_keep_their_limits(self) -> None:
        body = {"name": "Limits", "width_m": 100, "depth_m": 0, "sim_speed": 0, "robot_count": 25}
        status, payload = self.request("POST", "/v2/builder/scenarios", body, headers=self.headers)
        self.assertEqual(status, 201, payload)
        scenario = payload["scenario"]
        self.assertEqual(scenario["width_m"], 80.0)
        self.assertEqual(scenario["depth_m"], 12.0)
        self.assertEqual(scenario["sim_speed"], 0.25)
        self.assertEqual(len(scenario["robots"]), 24)

        body = {"name": "Explicit fleet", "robots": [{"battery": -1}], "tasks": [{"priority": 4.0}]}
        status, payload = self.request("POST", "/v2/builder/scenarios", body, headers=self.headers)
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["scenario"]["robots"][0]["battery"], 0.05)
        self.assertEqual(payload["scenario"]["tasks"][0]["priority"], 3)

    def test_invalid_robot_ids_and_duplicates_are_refused(self) -> None:
        cases = (
            ("slash in id", [{"robot_id": "a/b"}]),
            ("non-string id", [{"robot_id": [1]}]),
            ("leading punctuation", [{"robot_id": "-amr"}]),
            ("duplicate explicit id", [{"robot_id": "amr_01"}, {"robot_id": "amr_01"}]),
            ("duplicate with default id", [{"robot_id": "amr_02"}, {}]),
        )
        for path in ("/v2/builder/scenarios", "/v2/builder/run"):
            for label, robots in cases:
                with self.subTest(path=path, case=label):
                    status, payload = self.request(
                        "POST", path, {"name": "Bad Robots", "robots": robots}, headers=self.headers
                    )
                    self.assertEqual(status, 400, payload)
                    self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                    self.assertIn("robot_id", payload["error"]["detail"])

    def test_refused_run_leaves_existing_robots_and_tasks_untouched(self) -> None:
        # Establish baseline state with a distinct robot and active task.
        status, state_before = self.request("GET", "/v2/state", headers=self.headers)
        self.assertEqual(status, 200, state_before)
        nodes = [n["id"] for n in state_before["facility"]["nodes"]]
        self.assertGreaterEqual(len(nodes), 2)

        status, added = self.request(
            "POST", "/v2/robots/add", {"robot_id": "keep_bot", "at_node": nodes[0]}, headers=self.headers
        )
        self.assertEqual(status, 200, added)
        status, task_res = self.request(
            "POST",
            "/v2/tasks",
            {"pickup_node": nodes[0], "dropoff_node": nodes[1], "auto_dispatch": False},
            headers=self.headers,
        )
        self.assertEqual(status, 201, task_res)
        kept_order_id = task_res["order"]["order_id"]

        status, baseline = self.request("GET", "/v2/state", headers=self.headers)
        self.assertEqual(status, 200, baseline)
        robots_before = sorted(r["robot_id"] for r in baseline["robots"])
        orders_before = sorted(o["order_id"] for o in baseline["orders"])
        self.assertIn("keep_bot", robots_before)
        self.assertIn(kept_order_id, orders_before)

        bad_runs = (
            ("robots[0].robot_id", {"name": "Bad", "robots": [{"robot_id": "a/b"}]}),
            ("robots[0].at_node", {"name": "Bad", "robots": [{"robot_id": "r1", "at_node": "no_such_node"}]}),
            ("robots[0].at_node", {"name": "Bad", "robots": [{"robot_id": "r1", "at_node": [1]}]}),
            ("obstacles[0].node_ids", {"name": "Bad", "obstacles": [{"node_ids": ["no_such_node"]}]}),
            ("obstacles[0].edge_ids", {"name": "Bad", "obstacles": [{"edge_ids": ["no_such_edge"]}]}),
            ("tasks[0].pickup_node", {"name": "Bad", "tasks": [{"pickup_node": "no_such_pick", "dropoff_node": nodes[1]}]}),
            ("tasks[0].dropoff_node", {"name": "Bad", "tasks": [{"pickup_node": nodes[0], "dropoff_node": "no_such_drop"}]}),
        )
        for expected_field, body in bad_runs:
            with self.subTest(field=expected_field, body=body):
                status, payload = self.request("POST", "/v2/builder/run", body, headers=self.headers)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn(expected_field, payload["error"]["detail"])

                status, after = self.request("GET", "/v2/state", headers=self.headers)
                self.assertEqual(status, 200, after)
                self.assertEqual(sorted(r["robot_id"] for r in after["robots"]), robots_before)
                self.assertEqual(sorted(o["order_id"] for o in after["orders"]), orders_before)

    def test_empty_at_node_still_auto_assigns_a_valid_node(self) -> None:
        status, state = self.request("GET", "/v2/state", headers=self.headers)
        self.assertEqual(status, 200, state)
        valid_nodes = {n["id"] for n in state["facility"]["nodes"]}

        status, payload = self.request(
            "POST",
            "/v2/builder/run",
            {"name": "Auto spawn", "robots": [{"robot_id": "auto_01", "at_node": "", "battery": 0.9}]},
            headers=self.headers,
        )
        self.assertEqual(status, 200, payload)
        robots = payload["state"]["robots"]
        self.assertEqual([r["robot_id"] for r in robots], ["auto_01"])
        self.assertIn(robots[0]["at_node"], valid_nodes)

    def test_omitted_task_endpoints_default_to_valid_facility_nodes(self) -> None:
        from valtoryn_facility.scenario_builder import ScenarioBuilderStore

        spec = ScenarioBuilderStore.validate(
            {"name": "Custom map", "tasks": [{"priority": 2}]},
            valid_nodes={"zone_a", "zone_b"},
            valid_edges=set(),
        )
        self.assertEqual(spec["tasks"][0]["pickup_node"], "zone_a")
        self.assertEqual(spec["tasks"][0]["dropoff_node"], "zone_b")
