#!/usr/bin/env python3
"""Regression tests for sku validation on POST /api/v1/v2/inventory/replenish (#262)."""
from __future__ import annotations

import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer


class V2InventoryReplenishSkuTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))

    def test_missing_sku_returns_400(self) -> None:
        for body in ({}, {"quantity": 5}):
            with self.subTest(body=body):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/replenish",
                    body,
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("sku", payload["error"]["detail"])

    def test_empty_or_non_string_sku_returns_400(self) -> None:
        for bad_sku in ("", "   ", None, 123, True, ["SKU-101"]):
            with self.subTest(sku=bad_sku):
                status, payload = self.request(
                    "POST",
                    "/v2/inventory/replenish",
                    {"sku": bad_sku, "quantity": 5},
                    headers=bearer(OPERATOR.token),
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("sku", payload["error"]["detail"])

    def test_unknown_sku_returns_404(self) -> None:
        status, payload = self.request(
            "POST",
            "/v2/inventory/replenish",
            {"sku": "SKU-DOES-NOT-EXIST", "quantity": 5},
            headers=bearer(OPERATOR.token),
        )
        self.assertEqual(status, 404, payload)
        self.assertEqual(payload["error"]["code"], "NOT_FOUND")
        self.assertIn("SKU-DOES-NOT-EXIST", payload["error"]["detail"])

    def test_existing_sku_replenishes_successfully(self) -> None:
        status, payload = self.request(
            "POST",
            "/v2/inventory/replenish",
            {"sku": "SKU-101", "quantity": 5},
            headers=bearer(OPERATOR.token),
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["item"]["sku"], "SKU-101")
        self.assertEqual(payload["added"], 5)


if __name__ == "__main__":
    unittest.main()
