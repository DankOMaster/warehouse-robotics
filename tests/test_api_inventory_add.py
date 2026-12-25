#!/usr/bin/env python3
"""Regression tests for sku validation on POST /api/v1/v2/inventory/items."""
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
