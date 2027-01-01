#!/usr/bin/env python3
"""``api.py`` is a facade over the modules it was split into (roadmap step 4.1).

The code of the fleet HTTP API used to be one 2,450-line file. Everything that imports
from ``valtoryn_facility.api`` must keep working, so the facade's contract is pinned here.
"""
from __future__ import annotations

import unittest

from valtoryn_facility import (
    api,
    api_auth,
    api_common,
    api_handler_base,
    api_http,
    api_server,
    order_service,
)

PUBLIC = {
    "ADMIN_SCOPE", "API_PREFIX", "API_VERSION", "ApiError", "Credential", "DASHBOARD_ASSETS",
    "FleetApiHandler", "FleetApiServer", "GATEWAY_SCOPE_PREFIX", "MAX_BODY_BYTES", "OPERATOR_SCOPE",
    "ORDER_ID_PATTERN", "ORDER_NOT_FOUND", "OrderService", "PersistenceFailed", "ROBOT_GATEWAY_ROUTES",
    "ROBOT_NOT_FOUND", "ROUTE_SCOPES", "TWIN_DIST_DIR", "UNSCOPED_COMPUTE_ROUTES", "WMS_SCOPE",
    "DASHBOARD_DIR", "WMS_DASHBOARD_FILE", "load_credentials_file", "make_server", "normalize_scopes",
    "required_scopes", "stderr_log", "validate_credentials",
}
HOME = {
    "ApiError": api_common, "API_PREFIX": api_common, "stderr_log": api_common,
    "Credential": api_auth, "required_scopes": api_auth, "ROUTE_SCOPES": api_auth,
    "OrderService": order_service, "FleetApiHandler": api_http, "FleetApiServer": api_server,
    "make_server": api_server, "DASHBOARD_ASSETS": api_handler_base,
}


class FacadeTests(unittest.TestCase):
    def test_every_public_name_is_still_importable_from_api(self):
        self.assertEqual(PUBLIC - set(api.__all__), set(), "a name was dropped from the facade")
        for name in PUBLIC:
            self.assertTrue(hasattr(api, name), name)

    def test_the_facade_exports_the_same_objects_as_the_modules_that_define_them(self):
        for name, module in HOME.items():
            with self.subTest(name=name):
                self.assertIs(getattr(api, name), getattr(module, name))

    def test_order_service_is_the_core_plus_the_read_and_command_sides(self):
        names = [c.__name__ for c in api.OrderService.__mro__]
        self.assertEqual(
            names[:5],
            ["OrderService", "OrderCommandsMixin", "OrderQueriesMixin", "OrderViewsMixin", "OrderServiceBase"],
        )

    def test_the_handler_is_the_routes_on_top_of_the_http_plumbing(self):
        names = [c.__name__ for c in api.FleetApiHandler.__mro__]
        self.assertEqual(
            names[:6],
            [
                "FleetApiHandler",
                "V1RoutesMixin",
                "V2RoutesMixin",
                "V2BenchmarkRoutesMixin",
                "V2PredictiveRoutesMixin",
                "FleetApiHandlerBase",
            ],
        )


class RouteTableTests(unittest.TestCase):
    def test_every_route_names_a_method_the_handler_has(self):
        for method, pattern, name in api.FleetApiHandler.ROUTES:
            with self.subTest(route=f"{method} {pattern}"):
                self.assertTrue(callable(getattr(api.FleetApiHandler, name, None)), name)

    def test_the_route_table_has_the_expected_routes(self):
        # 77 routes from the api.py split + 14 /v2/platform/* + 10 /v2/intelligence/* + 15 /v2/fulfillment/* + 10 /v2/ops/* + 12 /v2/predictive/* + 4 reassignment + 4 recovery + 4 allocation + 7 traffic + 3 health + 6 charging + 5 benchmark routes.
        self.assertEqual(len(api.FleetApiHandler.ROUTES), 171)

    def test_the_v1_and_v2_endpoint_methods_live_in_their_own_modules(self):
        from valtoryn_facility import api_routes_v1, api_routes_v2

        v2 = [n for n in vars(api_routes_v2.V2RoutesMixin) if n.startswith(("get_", "post_", "delete_"))]
        v1 = [n for n in vars(api_routes_v1.V1RoutesMixin) if n.startswith(("get_", "post_", "delete_"))]
        self.assertEqual((len(v1), len(v2)), (56, 96))
        self.assertTrue(all("_v2_" in n for n in v2))
        self.assertFalse(any("_v2_" in n for n in v1))


if __name__ == "__main__":
    unittest.main()
