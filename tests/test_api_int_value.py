#!/usr/bin/env python3
"""Regression tests for strict integer validation in ``_int_value`` and v2 routes (#263)."""
from __future__ import annotations

import math
import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer
from valtoryn_facility.api_common import ApiError, _int_value


class IntValueUnitTests(unittest.TestCase):
    def test_accepts_whole_numbers_and_whole_floats(self) -> None:
        self.assertEqual(_int_value(1, "quantity"), 1)
        self.assertEqual(_int_value(1.0, "quantity"), 1)
        self.assertEqual(_int_value(0, "quantity", low=0, high=10), 0)

    def test_rejects_fractional_floats_booleans_strings_and_missing(self) -> None:
        bad_values = [
            1.9,
            -0.5,
            math.inf,
            -math.inf,
            math.nan,
            True,
            False,
            "3",
            "1.0",
            "",
            None,
            [1],
            {"v": 1},
        ]
        for bad in bad_values:
            with self.subTest(value=bad):
                with self.assertRaises(ApiError) as ctx:
                    _int_value(bad, "quantity")
                self.assertEqual(ctx.exception.status, 400)
                self.assertEqual(ctx.exception.code, "INVALID_REQUEST")

    def test_enforces_low_and_high_bounds(self) -> None:
        with self.assertRaises(ApiError) as low_ctx:
            _int_value(0, "count", low=1, high=10)
        self.assertEqual(low_ctx.exception.status, 400)

        with self.assertRaises(ApiError) as high_ctx:
            _int_value(11, "count", low=1, high=10)
        self.assertEqual(high_ctx.exception.status, 400)


class V2IntegerValidationApiTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))

    def test_task_create_priority_accepts_whole_numbers_and_default(self) -> None:
        base_payload = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}

        # Missing priority defaults cleanly to 1
        status, payload = self.request(
            "POST", "/v2/tasks", base_payload, headers=bearer(OPERATOR.token)
        )
        self.assertEqual(status, 201, payload)

        for good_priority in (1, 1.0):
            with self.subTest(priority=good_priority):
                status, payload = self.request(
                    "POST",
                    "/v2/tasks",
                    {**base_payload, "priority": good_priority},
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 201, payload)

    def test_task_create_priority_rejects_wrong_types_with_400(self) -> None:
        base_payload = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}

        for bad_priority in (1.9, True, "3", None):
            with self.subTest(priority=bad_priority):
                status, payload = self.request(
                    "POST",
                    "/v2/tasks",
                    {**base_payload, "priority": bad_priority},
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("priority", payload["error"]["detail"])

    def test_inventory_replenish_rejects_wrong_types_with_400(self) -> None:
        for bad_qty in (1.9, True, "3", None):
            with self.subTest(quantity=bad_qty):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/replenish",
                    {"sku": "SKU-001", "quantity": bad_qty},
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("quantity", payload["error"]["detail"])

    def test_inventory_movements_validates_limit_query_param(self) -> None:
        status, ok_payload = self.request(
            "GET", "/v2/inventory/movements?limit=10", headers=bearer(OPERATOR.token)
        )
        self.assertEqual(status, 200, ok_payload)

        status, bad_payload = self.request(
            "GET", "/v2/inventory/movements?limit=1.9", headers=bearer(OPERATOR.token)
        )
        self.assertEqual(status, 400, bad_payload)
        self.assertEqual(bad_payload["error"]["code"], "INVALID_REQUEST")
        self.assertIn("limit", bad_payload["error"]["detail"])


if __name__ == "__main__":
    unittest.main()
