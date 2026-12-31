#!/usr/bin/env python3
"""Query parameters are refused the same way on every route (issue #405).

A wrong query value used to be ignored on some routes and answered with a 500 on
others, where ``str.isdigit()`` passed and ``int()`` then raised. Every row of the
issue now answers 400 INVALID_REQUEST naming the parameter, and the missing-parameter
defaults stay as they were. Issue #592 extends the same rule to the layout export
format and the fulfillment order status, priority and event type filters.
"""
from __future__ import annotations

import unittest
import urllib.error
import urllib.request
from urllib.parse import quote

from tests.test_api_scopes import ScopeTestBase


class QueryApiTestBase(ScopeTestBase):
    """Serves an open API over loopback and holds the helpers both test groups use."""

    def setUp(self) -> None:
        # Reads need no credential, so the served API is left open here.
        self.serve()

    def raw_get(self, path: str) -> tuple[int, str, str]:
        """GET without JSON decoding, for the CSV and layout exports."""
        try:
            with urllib.request.urlopen(self.base + path, timeout=10) as response:
                return response.status, response.headers.get("Content-Type", ""), response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode("utf-8")

    def assert_refused(self, path: str, name: str) -> None:
        status, payload = self.request("GET", path)
        self.assertEqual(status, 400, (path, payload))
        self.assertEqual(payload["error"]["code"], "INVALID_REQUEST", (path, payload))
        self.assertIn(f"'{name}'", payload["error"]["detail"], (path, payload))


class QueryParamTests(QueryApiTestBase):
    # ---- the rows of the issue ------------------------------------------- #
    def test_replay_frames_refuses_a_non_numeric_limit(self) -> None:
        self.assert_refused("/v2/replay/frames?limit=abc", "limit")

    def test_inventory_movements_refuses_a_negative_limit(self) -> None:
        self.assert_refused("/v2/inventory/movements?limit=-1", "limit")

    def test_inventory_refuses_an_unknown_low_stock_value(self) -> None:
        self.assert_refused("/v2/inventory?low_stock=maybe", "low_stock")

    def test_oms_orders_refuses_an_unknown_status(self) -> None:
        self.assert_refused("/v2/oms/orders?status=zzz", "status")

    def test_analytics_export_refuses_an_unknown_format(self) -> None:
        self.assert_refused("/v2/analytics/export?format=zz", "format")

    def test_telemetry_history_refuses_a_non_finite_from_t(self) -> None:
        self.assert_refused("/telemetry/history?from_t=nan", "from_t")

    # ---- a value that passes isdigit() but not int(), or is too long ----- #
    # '²' is a digit for str.isdigit() and int() refuses it; 5000 digits exceed the
    # interpreter's int-from-string limit. Both reached the handler as a 500.
    def test_digit_lookalikes_and_long_numbers_are_refused_not_500(self) -> None:
        long_digits = "9" * 5000
        cases = [
            ("/telemetry/history", "limit"),
            ("/audit", "limit"),
            ("/audit", "status"),
            ("/orders", "limit"),
            ("/recovery/history", "limit"),
            ("/v2/replay/frames", "limit"),
            ("/v2/fulfillment/events", "limit"),
            ("/v2/platform/sessions/nope/frames", "limit"),
            ("/v2/platform/sessions/nope/frames", "offset"),
        ]
        for path, name in cases:
            for value in ("²", long_digits):
                with self.subTest(path=path, name=name, value=value[:4]):
                    self.assert_refused(f"{path}?{name}={quote(value)}", name)

    def test_out_of_range_limits_are_refused(self) -> None:
        self.assert_refused("/telemetry/history?limit=0", "limit")
        self.assert_refused("/telemetry/history?limit=2001", "limit")
        self.assert_refused("/orders?limit=0", "limit")
        self.assert_refused("/orders?limit=1001", "limit")
        self.assert_refused("/orders?offset=-1", "offset")
        self.assert_refused("/v2/replay/frames?limit=361", "limit")
        self.assert_refused("/v2/inventory/movements?limit=201", "limit")
        self.assert_refused("/v2/fulfillment/events?limit=501", "limit")
        self.assert_refused("/v2/platform/sessions/nope/frames?limit=0", "limit")

    # ---- missing parameters keep their defaults -------------------------- #
    def test_defaults_are_still_served(self) -> None:
        for path in (
            "/telemetry/history",
            "/orders",
            "/audit",
            "/recovery/history",
            "/v2/replay/frames",
            "/v2/inventory",
            "/v2/inventory/movements",
            "/v2/oms/orders",
            "/v2/fulfillment/events",
        ):
            with self.subTest(path=path):
                status, payload = self.request("GET", path)
                self.assertEqual(status, 200, (path, payload))
        status, body = self.request("GET", "/v2/inventory?low_stock=true")
        self.assertEqual(status, 200, body)

    def test_analytics_export_defaults_to_csv(self) -> None:
        status, content_type, _ = self.raw_get("/v2/analytics/export")
        self.assertEqual(status, 200)
        self.assertTrue(content_type.startswith("text/csv"), content_type)

    def test_platform_session_frames_without_parameters_reaches_the_session_lookup(self) -> None:
        # 404 means the defaults were accepted; only the unknown session was not.
        status, payload = self.request("GET", "/v2/platform/sessions/nope/frames")
        self.assertEqual(status, 404, payload)

    # ---- valid values are still accepted --------------------------------- #
    def test_valid_values_are_accepted(self) -> None:
        for path in (
            "/v2/oms/orders?status=created",
            "/v2/oms/orders?status=FULFILLED",
            "/v2/inventory?low_stock=true",
            "/v2/inventory?low_stock=false",
            "/v2/inventory?low_stock=1",
            "/v2/inventory?low_stock=0",
            "/audit?status=4xx",
            "/audit?status=204",
            "/v2/inventory/movements?limit=10",
            "/v2/replay/frames?limit=180",
            "/telemetry/history?limit=10&from_t=0&to_t=10",
        ):
            with self.subTest(path=path):
                status, payload = self.request("GET", path)
                self.assertEqual(status, 200, (path, payload))


class RemainingFilterTests(QueryApiTestBase):
    """Issue #592: the filters outside the table of #405 hold the same rule."""

    def assert_refused_with_choices(self, path: str, name: str, choices: tuple[str, ...]) -> None:
        status, payload = self.request("GET", path)
        self.assertEqual(status, 400, (path, payload))
        self.assertEqual(payload["error"]["code"], "INVALID_REQUEST", (path, payload))
        detail = payload["error"]["detail"]
        self.assertIn(f"'{name}'", detail, (path, payload))
        for choice in choices:
            self.assertIn(choice, detail, (path, payload))

    def test_layout_export_refuses_an_unknown_format(self) -> None:
        self.assert_refused_with_choices("/v2/platform/layout/export?format=zz", "format", ("json", "yaml"))

    def test_fulfillment_orders_refuse_an_unknown_status(self) -> None:
        self.assert_refused_with_choices(
            "/v2/fulfillment/orders?status=zzz", "status", ("QUEUED", "PICKING", "FULFILLED")
        )

    def test_fulfillment_orders_refuse_an_unknown_priority(self) -> None:
        self.assert_refused_with_choices(
            "/v2/fulfillment/orders?priority=zzz", "priority", ("LOW", "NORMAL", "HIGH", "URGENT")
        )

    def test_fulfillment_events_refuse_an_unknown_type(self) -> None:
        self.assert_refused_with_choices(
            "/v2/fulfillment/events?type=zzz", "type", ("OrderCreated", "OrderFulfilled")
        )

    def test_allowed_values_are_still_served(self) -> None:
        status, payload = self.request("GET", "/v2/fulfillment/orders?status=queued&priority=high")
        self.assertEqual(status, 200, payload)
        status, payload = self.request("GET", "/v2/fulfillment/orders?status=FULFILLED&priority=URGENT")
        self.assertEqual(status, 200, payload)
        status, payload = self.request("GET", "/v2/fulfillment/events?type=OrderCreated")
        self.assertEqual(status, 200, payload)
        for fmt in ("json", "yaml"):
            status, content_type, _ = self.raw_get(f"/v2/platform/layout/export?format={fmt}")
            self.assertEqual(status, 200, fmt)
            self.assertTrue(content_type, fmt)

    def test_sku_and_zone_stay_free_text(self) -> None:
        # These are names, so an unknown one is an empty result, not a refused request.
        for path in (
            "/v2/fulfillment/orders?sku=NO-SUCH-SKU&zone=nowhere",
            "/v2/fulfillment/orders",
            "/v2/fulfillment/events",
            "/v2/platform/layout/export",
        ):
            with self.subTest(path=path):
                status, _content_type, _body = self.raw_get(path)
                self.assertEqual(status, 200, path)


if __name__ == "__main__":
    unittest.main()
