#!/usr/bin/env python3
"""Regression tests for field validation on POST /api/v1/v2/inventory/items."""
from __future__ import annotations

import unittest

from valtoryn_facility.inventory import default_catalog_for_nodes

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
            ("unit_weight_kg", (-5, 0, False)),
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

    def test_existing_node_and_zero_min_threshold_are_accepted(self) -> None:
        body = {"sku": "SKU-ZERO", "location_node": " pick_2 ", "unit_weight_kg": 0.05, "min_threshold": 0}
        status, payload = self.request("POST", "/v2/inventory/items", body, headers=bearer(OPERATOR.token))
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["item"]["location_node"], "pick_2")
        self.assertEqual(payload["item"]["min_threshold"], 0)
        self.assertEqual(payload["item"]["unit_weight_kg"], 0.05)

    def test_contradictory_limits_and_duplicate_barcode_return_400_and_add_nothing(self) -> None:
        headers = bearer(OPERATOR.token)
        cases = (
            ("quantity", {"sku": "SKU-CONTRADICT-1", "quantity": 500, "max_capacity": 10}),
            ("min_threshold", {"sku": "SKU-CONTRADICT-2", "min_threshold": 500, "max_capacity": 10}),
            ("min_threshold", {"sku": "SKU-CONTRADICT-3", "min_threshold": 10, "max_capacity": 10}),
            ("unit_weight_kg", {"sku": "SKU-CONTRADICT-4", "unit_weight_kg": 0}),
            ("barcode", {"sku": "SKU-CONTRADICT-5", "barcode": "BC-101-LIDAR"}),
            ("barcode", {"sku": "SKU-CONTRADICT-6", "barcode": " bc-101-lidar "}),
            ("barcode", {"sku": "SKU-CONTRADICT-7", "barcode": "   "}),
        )
        for expected_field, body in cases:
            with self.subTest(field=expected_field, body=body):
                status, payload = self.request("POST", "/v2/inventory/items", body, headers=headers)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn(expected_field, payload["error"]["detail"])

        status, inventory = self.request("GET", "/v2/inventory", headers=headers)
        self.assertEqual(status, 200, inventory)
        created_skus = {row["sku"] for row in inventory["items"]}
        movement_skus = {row["sku"] for row in inventory["movements"]}
        for _, body in cases:
            self.assertNotIn(body["sku"], created_skus)
            self.assertNotIn(body["sku"], movement_skus)

    def test_small_max_capacity_adjusts_omitted_defaults_without_error(self) -> None:
        headers = bearer(OPERATOR.token)
        status, payload = self.request(
            "POST",
            "/v2/inventory/items",
            {"sku": "SKU-SMALL-CAP", "max_capacity": 5},
            headers=headers,
        )
        self.assertEqual(status, 201, payload)
        item = payload["item"]
        self.assertEqual(item["max_capacity"], 5)
        self.assertEqual(item["quantity"], 5)
        self.assertEqual(item["min_threshold"], 4)

        status, payload = self.request(
            "POST",
            "/v2/inventory/items",
            {"sku": "SKU-ONE-CAP", "max_capacity": 1},
            headers=headers,
        )
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["item"]["quantity"], 1)
        self.assertEqual(payload["item"]["min_threshold"], 0)

    def test_default_catalog_items_are_accepted(self) -> None:
        headers = bearer(OPERATOR.token)
        inv = self.server.service.twin.inventory
        available_nodes = set(self.server.service.facility.nodes)
        inv.items.clear()
        for entry in default_catalog_for_nodes(available_nodes):
            with self.subTest(sku=entry.sku):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/items",
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "category": entry.category,
                        "location_node": entry.location_node,
                        "shelf_code": entry.shelf_code,
                        "quantity": entry.quantity,
                        "min_threshold": entry.min_threshold,
                        "max_capacity": entry.max_capacity,
                        "unit_weight_kg": entry.unit_weight_kg,
                        "barcode": entry.barcode,
                    },
                    headers=headers,
                )
                self.assertEqual(status, 201, payload)
                self.assertEqual(payload["item"]["quantity"], entry.quantity)
                self.assertEqual(payload["item"]["min_threshold"], entry.min_threshold)
                self.assertEqual(payload["item"]["unit_weight_kg"], entry.unit_weight_kg)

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

    def test_existing_sku_returns_409_without_overwriting_item(self) -> None:
        headers = bearer(OPERATOR.token)
        status, before = self.request("GET", "/v2/inventory", headers=headers)
        self.assertEqual(status, 200, before)
        for sku in ("SKU-101", "sku-101", "  SKU-101  "):
            with self.subTest(sku=sku):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/items",
                    {"sku": sku, "name": "Replacement", "quantity": 1},
                    headers=headers,
                )
                self.assertEqual(status, 409, payload)
                self.assertEqual(payload["error"]["code"], "SKU_ALREADY_EXISTS")
                self.assertIn("SKU-101", payload["error"]["detail"])

                status, payload = self.request("GET", "/v2/inventory", headers=headers)
                self.assertEqual(status, 200, payload)
                self.assertEqual(payload["items"], before["items"])
                self.assertEqual(payload["movements"], before["movements"])
        item = next(item for item in payload["items"] if item["sku"] == "SKU-101")
        self.assertEqual(item["name"], "LiDAR Sensor Module")
        self.assertEqual(item["quantity"], 42)


if __name__ == "__main__":
    unittest.main()
