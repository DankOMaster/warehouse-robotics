#!/usr/bin/env python3
"""Regression tests for priority validation on POST /api/v1/v2/oms/orders."""
from __future__ import annotations

import unittest

from valtoryn_facility.orders_oms import PRIORITY_MAP, OrderLineItem, OrderManagementSystem

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer


class V2OmsPriorityTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))
        self.headers = bearer(OPERATOR.token)

    def _orders_and_tasks(self) -> tuple[list[dict], list[dict]]:
        oms_status, oms_payload = self.request("GET", "/v2/oms/orders", headers=self.headers)
        self.assertEqual(oms_status, 200, oms_payload)
        state_status, state_payload = self.request("GET", "/v2/state", headers=self.headers)
        self.assertEqual(state_status, 200, state_payload)
        return oms_payload["orders"], state_payload["orders"]

    def test_unknown_priority_returns_400_lists_allowed_and_creates_nothing(self) -> None:
        orders_before, tasks_before = self._orders_and_tasks()
        for bad_priority in ("SUPERFAST", "critical", "", "   "):
            with self.subTest(priority=bad_priority):
                status, payload = self.request(
                    "POST",
                    "/v2/oms/orders",
                    {"priority": bad_priority, "items": [{"sku": "SKU-101"}]},
                    headers=self.headers,
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                detail = payload["error"]["detail"]
                self.assertIn("priority", detail.lower())
                for allowed in PRIORITY_MAP:
                    self.assertIn(allowed, detail)
        orders_after, tasks_after = self._orders_and_tasks()
        self.assertEqual(len(orders_after), len(orders_before))
        self.assertEqual(len(tasks_after), len(tasks_before))

    def test_non_text_priority_returns_400_lists_allowed_and_creates_nothing(self) -> None:
        orders_before, tasks_before = self._orders_and_tasks()
        for bad_priority in (None, 123, 2.5, True, ["HIGH"], {"level": "HIGH"}):
            with self.subTest(priority=bad_priority):
                status, payload = self.request(
                    "POST",
                    "/v2/oms/orders",
                    {"priority": bad_priority, "items": [{"sku": "SKU-101"}]},
                    headers=self.headers,
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                detail = payload["error"]["detail"]
                self.assertIn("priority", detail.lower())
                for allowed in PRIORITY_MAP:
                    self.assertIn(allowed, detail)
        orders_after, tasks_after = self._orders_and_tasks()
        self.assertEqual(len(orders_after), len(orders_before))
        self.assertEqual(len(tasks_after), len(tasks_before))

    def test_lowercase_priority_is_accepted_and_normalized(self) -> None:
        for raw, expected in (("low", "LOW"), ("normal", "NORMAL"), (" high ", "HIGH"), ("urgent", "URGENT")):
            with self.subTest(priority=raw):
                status, payload = self.request(
                    "POST",
                    "/v2/oms/orders",
                    {"priority": raw, "items": [{"sku": "SKU-101"}]},
                    headers=self.headers,
                )
                self.assertEqual(status, 201, payload)
                order = payload["order"]
                self.assertEqual(order["priority"], expected)
                task_id = order["items"][0]["task_id"]
                _, tasks = self._orders_and_tasks()
                task = next(t for t in tasks if t["order_id"] == task_id)
                self.assertEqual(task["priority"], PRIORITY_MAP[expected])

    def test_missing_priority_defaults_to_normal(self) -> None:
        status, payload = self.request(
            "POST",
            "/v2/oms/orders",
            {"items": [{"sku": "SKU-101"}]},
            headers=self.headers,
        )
        self.assertEqual(status, 201, payload)
        order = payload["order"]
        self.assertEqual(order["priority"], "NORMAL")
        task_id = order["items"][0]["task_id"]
        _, tasks = self._orders_and_tasks()
        task = next(t for t in tasks if t["order_id"] == task_id)
        self.assertEqual(task["priority"], PRIORITY_MAP["NORMAL"])


class OmsCreateOrderPriorityUnitTests(unittest.TestCase):
    def test_create_order_refuses_unknown_or_non_text_priority(self) -> None:
        oms = OrderManagementSystem()
        item = OrderLineItem(sku="SKU-101", name="Sensor", quantity=1, pickup_node="pick_1", dropoff_node="drop_1")
        for bad in ("SUPERFAST", "", 2, None):
            with self.subTest(priority=bad):
                with self.assertRaises(ValueError) as ctx:
                    oms.create_order(
                        customer_name="Acme",
                        priority=bad,  # type: ignore[arg-type]
                        dropoff_node="drop_1",
                        items=[item],
                        sim_time=0.0,
                    )
                for allowed in PRIORITY_MAP:
                    self.assertIn(allowed, str(ctx.exception))
        self.assertEqual(oms.orders, {})


if __name__ == "__main__":
    unittest.main()
