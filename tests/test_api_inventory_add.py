#!/usr/bin/env python3
"""Regression tests for field validation on POST /api/v1/v2/inventory/items."""
from __future__ import annotations

import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer


class V2InventoryAddSkuTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))

    def test_missing_sku_returns_400_with_a_clear_message(self) -> None:
        for body in ({}, {"quantity": 5}):
            with self.subTest(body=body):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/items",
                    body,
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("sku", payload["error"]["detail"])

    def test_empty_or_non_string_sku_returns_400(self) -> None:
        for bad_sku in ("", "   ", None, 123, True, ["A"]):
            with self.subTest(sku=bad_sku):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/items",
                    {"sku": bad_sku, "quantity": 5},
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("sku", payload["error"]["detail"])

    def test_invalid_fields_do_not_create_an_item_or_stock_movement(self) -> None:
        headers = bearer(OPERATOR.token)
        for field, values in (
            ("name", (None, "   ", 123)),
            ("category", ([], {}, None)),
            ("location_node", ([], {}, "missing_node")),
            ("shelf_code", ([], {}, "")),
            ("unit_weight_kg", (-5, False)),
            ("min_threshold", (-1, 1.5)),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    status, payload = self.request(
                        "POST", "/v2/inventory/items", {"sku": "SKU-BAD", field: value}, headers=headers
                    )
                    self.assertEqual(status, 400, payload)
                    self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                    self.assertIn(field, payload["error"]["detail"])
        status, inventory = self.request("GET", "/v2/inventory", headers=headers)
        self.assertEqual(status, 200, inventory)
        for collection in ("items", "movements"):
            self.assertNotIn("SKU-BAD", [row["sku"] for row in inventory[collection]])

    def test_overflowing_weight_returns_400_without_mutating_inventory(self) -> None:
        headers = bearer(OPERATOR.token)
        for weight in (10**399, -(10**399)):
            with self.subTest(weight=weight):
                status, payload = self.request(
                    "POST", "/v2/inventory/items",
                    {"sku": "SKU-OVERFLOW", "unit_weight_kg": weight},
                    headers=headers,
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertEqual(payload["error"]["detail"], "'unit_weight_kg' must be a finite number")
        status, inventory = self.request("GET", "/v2/inventory", headers=headers)
        self.assertEqual(status, 200, inventory)
        for collection in ("items", "movements"):
            self.assertNotIn("SKU-OVERFLOW", [row["sku"] for row in inventory[collection]])

    def test_omitted_fields_keep_their_defaults(self) -> None:
        status, payload = self.request(
            "POST", "/v2/inventory/items", {"sku": "SKU-NEW"}, headers=bearer(OPERATOR.token)
        )
        self.assertEqual(status, 201, payload)
        item = payload["item"]
        self.assertEqual(item["name"], "SKU-NEW")
        self.assertEqual(item["category"], "General")
        self.assertEqual(item["location_node"], "pick_1")
        self.assertEqual(item["shelf_code"], "Shelf A1")
        self.assertEqual(item["unit_weight_kg"], 2.5)
        self.assertEqual(item["min_threshold"], 8)

    def test_existing_node_and_zero_limits_are_accepted(self) -> None:
        body = {"sku": "SKU-ZERO", "location_node": " pick_2 ", "unit_weight_kg": 0, "min_threshold": 0}
        status, payload = self.request("POST", "/v2/inventory/items", body, headers=bearer(OPERATOR.token))
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["item"]["location_node"], "pick_2")
        self.assertEqual(payload["item"]["min_threshold"], 0)

    def test_normal_item_is_still_created(self) -> None:
        status, payload = self.request(
            "POST",
            "/v2/inventory/items",
            {"sku": "SKU-NEW-1", "name": "New item", "quantity": 3},
            headers=bearer(OPERATOR.token),
        )
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["item"]["sku"], "SKU-NEW-1")
        self.assertEqual(payload["item"]["name"], "New item")
        self.assertEqual(payload["item"]["quantity"], 3)


if __name__ == "__main__":
    unittest.main()
