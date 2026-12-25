#!/usr/bin/env python3
"""A malformed id in a v2 request is refused before it can change the fleet or the queue."""
from __future__ import annotations

import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer

NOT_TEXT = (-1, 0, 1.5, True, False, [1], {"a": 1})
ROUTE = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}


class RobotIdInputTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))
        self.service = self.server.service

    def call(self, method: str, path: str, body: dict | None = None):
        return self.request(method, path, body, headers=bearer(OPERATOR.token))

    def assert_refused(self, path: str, body: dict, field: str) -> None:
        robots = list(self.service.coordinator.robots)
        orders = len(self.service.coordinator.orders)
        status, payload = self.call("POST", path, body)
        self.assertEqual(status, 400, payload)
        self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
        self.assertIn(field, payload["error"]["detail"])
        self.assertEqual(list(self.service.coordinator.robots), robots)
        self.assertEqual(len(self.service.coordinator.orders), orders)

    def assert_api_still_works(self) -> None:
        for path in ("/v2/state", "/robots"):
            status, payload = self.call("GET", path)
            self.assertEqual(status, 200, payload)
        status, payload = self.call("POST", "/v2/tasks", dict(ROUTE))
        self.assertEqual(status, 201, payload)

    def test_adding_a_robot_refuses_an_id_that_is_not_text(self) -> None:
        for bad in NOT_TEXT:
            with self.subTest(robot_id=bad):
                self.assert_refused("/v2/robots/add", {"robot_id": bad}, "robot_id")
        self.assert_api_still_works()

    def test_adding_a_robot_refuses_text_that_is_not_an_id(self) -> None:
        for bad in (" ", "a b", "a/b", "../x", "\u0000", "a" * 65, "amr_09\n"):
            with self.subTest(robot_id=bad):
                self.assert_refused("/v2/robots/add", {"robot_id": bad}, "robot_id")

    def test_adding_a_robot_refuses_a_start_node_that_is_not_text(self) -> None:
        self.assert_refused("/v2/robots/add", {"at_node": [1]}, "at_node")

    def test_adding_a_robot_accepts_a_valid_or_missing_id(self) -> None:
        for body, expected in (({"robot_id": "amr-east.7"}, "amr-east.7"), ({}, None), ({"robot_id": None}, None)):
            with self.subTest(body=body):
                status, payload = self.call("POST", "/v2/robots/add", body)
                self.assertEqual(status, 200, payload)
                self.assertIn(payload["robot_id"], self.service.coordinator.robots)
                if expected:
                    self.assertEqual(payload["robot_id"], expected)

    def test_the_fleet_model_refuses_an_id_that_is_not_text(self) -> None:
        for bad in NOT_TEXT:
            with self.subTest(robot_id=bad), self.assertRaises(ValueError):
                self.service.twin.add_v2_robot(robot_id=bad)  # type: ignore[arg-type]

    def test_removing_a_robot_refuses_an_id_that_is_not_text(self) -> None:
        for bad in NOT_TEXT:
            with self.subTest(robot_id=bad):
                self.assert_refused("/v2/robots/remove", {"robot_id": bad}, "robot_id")

    def test_maintenance_refuses_invalid_ids_without_creating_records(self) -> None:
        maintenance = self.service.twin.maintenance
        profiles = set(maintenance.profiles)
        for action in ("fault", "schedule"):
            path = f"/v2/maintenance/{action}"
            with self.subTest(action=action):
                status, payload = self.call("POST", path, {"robot_id": "nope"})
                self.assertEqual(status, 404, payload)
                self.assertEqual(payload["error"]["code"], "ROBOT_NOT_FOUND")
                self.assert_refused(path, {}, "robot_id")
                for bad in (*NOT_TEXT, None, " "):
                    with self.subTest(robot_id=bad):
                        self.assert_refused(path, {"robot_id": bad}, "robot_id")
        self.assertEqual(set(maintenance.profiles), profiles)
        self.assertFalse(maintenance.history)
        self.assertFalse(maintenance.scheduled)

    def test_maintenance_accepts_a_fleet_robot(self) -> None:
        rid = next(iter(self.service.coordinator.robots))
        status, payload = self.call("POST", "/v2/maintenance/fault", {"robot_id": rid})
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["profile"]["robot_id"], rid)
        status, payload = self.call("POST", "/v2/maintenance/schedule", {"robot_id": rid})
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["job"]["robot_id"], rid)

    def test_a_task_with_a_malformed_robot_or_sku_is_not_queued(self) -> None:
        for field in ("robot_id", "sku"):
            for bad in NOT_TEXT:
                with self.subTest(field=field, value=bad):
                    self.assert_refused("/v2/tasks", {**ROUTE, field: bad}, field)
        self.assert_api_still_works()


if __name__ == "__main__":
    unittest.main()
