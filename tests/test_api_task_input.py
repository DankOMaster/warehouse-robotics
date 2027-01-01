#!/usr/bin/env python3
"""Unknown robot/SKU ids and non-text task_type are refused before a v2 task is queued."""
from __future__ import annotations

import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer

ROUTE = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}


class TaskInputTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))
        self.service = self.server.service

    def call(self, body: dict):
        return self.request("POST", "/v2/tasks", body, headers=bearer(OPERATOR.token))

    def assert_refused(self, body: dict, field: str) -> None:
        orders = len(self.service.coordinator.orders)
        status, payload = self.call(body)
        self.assertEqual(status, 400, payload)
        self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
        self.assertIn(field, payload["error"]["detail"])
        self.assertEqual(len(self.service.coordinator.orders), orders)

    def test_unknown_robot_is_refused_without_creating_an_order(self) -> None:
        self.assert_refused({**ROUTE, "robot_id": "ghost", "auto_dispatch": True}, "robot_id")

    def test_unknown_sku_is_refused_without_creating_an_order(self) -> None:
        self.assert_refused({**ROUTE, "sku": "NOPE-1"}, "sku")
        self.assert_refused({**ROUTE, "sku": "nope-1"}, "sku")

    def test_task_type_must_be_text(self) -> None:
        for bad in ({"a": 1}, ["move"], 5, True):
            with self.subTest(task_type=bad):
                self.assert_refused({**ROUTE, "task_type": bad}, "task_type")

    def test_valid_ids_and_missing_optional_fields_are_accepted(self) -> None:
        robot = sorted(self.service.coordinator.robots)[0]
        sku = sorted(self.service.twin.inventory.items)[0]
        for body in (
            dict(ROUTE),
            {**ROUTE, "robot_id": robot, "auto_dispatch": False},
            {**ROUTE, "sku": sku, "task_type": "move_pallet", "auto_dispatch": False},
            {**ROUTE, "sku": sku.lower(), "auto_dispatch": False},
        ):
            with self.subTest(body=body):
                status, payload = self.call(body)
                self.assertEqual(status, 201, payload)
                self.assertIn("order_id", payload["order"])

    def test_sku_with_spaces_is_stored_without_them(self) -> None:
        status, payload = self.call({**ROUTE, "sku": " sku-101 ", "auto_dispatch": False})
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["order"]["sku"], "SKU-101")

    def test_customer_order_with_an_unknown_sku_creates_no_task(self) -> None:
        body = {"items": [{"sku": "SKU-101"}, {"sku": "NOPE-1"}]}
        status, payload = self.request("POST", "/v2/oms/orders", body, headers=bearer(OPERATOR.token))
        self.assertEqual(status, 400, payload)
        self.assertIn("item 2", payload["error"]["detail"])
        self.assertEqual(self.service.coordinator.orders, [])

    def test_scenario_with_an_unknown_sku_leaves_the_simulation_running(self) -> None:
        twin = self.service.twin
        twin.create_v2_task(**ROUTE)
        orders = [order.order_id for order in self.service.coordinator.orders]
        robots = sorted(self.service.coordinator.robots)
        scenario = {"name": "mine", "robots": [{"robot_id": "r_x"}], "tasks": [{**ROUTE, "sku": "NOPE-1"}]}
        with self.assertRaisesRegex(ValueError, r"tasks\[0\]\.sku"):
            twin.run_custom_scenario(scenario)
        self.assertEqual(sorted(self.service.coordinator.robots), robots)
        self.assertEqual([order.order_id for order in self.service.coordinator.orders], orders)

    def test_custom_item_does_not_break_a_snapshot_or_a_scenario(self) -> None:
        twin = self.service.twin
        item = {"sku": "CUSTOM-1", "name": "x", "location_node": "pick_1"}
        add = lambda: self.request("POST", "/v2/inventory/items", item, headers=bearer(OPERATOR.token))[0]
        self.assertEqual(add(), 201)
        twin.create_v2_task(**ROUTE, sku="CUSTOM-1", auto_dispatch=False)
        snapshot = twin.save_snapshot("a")["snapshot_id"]
        robots = sorted(self.service.coordinator.robots)
        scenario = {"name": "mine", "robots": [{"robot_id": "r_x"}], "tasks": [{**ROUTE, "sku": "CUSTOM-1"}]}
        with self.assertRaisesRegex(ValueError, r"tasks\[0\]\.sku"):
            twin.run_custom_scenario(scenario)
        self.assertEqual(sorted(self.service.coordinator.robots), robots)
        twin.restore_snapshot(snapshot)
        self.assertEqual(len(self.service.coordinator.orders), 1)
        # The task must not take the stock of another item at the same pickup place.
        order_id = self.service.coordinator.orders[0].order_id
        self.assertEqual(twin._order_sku[order_id], "CUSTOM-1")

    def test_model_refuses_unknown_ids_and_non_text_task_type(self) -> None:
        twin = self.service.twin
        for kwargs in (
            {"robot_id": "ghost"},
            {"sku": "NOPE-1"},
            {"sku": 123},
            {"robot_id": 123},
            {"task_type": {"a": 1}},
            {"task_type": "   "},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                twin.create_v2_task(**{**ROUTE, **kwargs})


if __name__ == "__main__":
    unittest.main()
