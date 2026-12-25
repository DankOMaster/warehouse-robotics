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
