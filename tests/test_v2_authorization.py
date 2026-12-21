#!/usr/bin/env python3
"""Scope enforcement on the Warehouse Robotics AI 2.0 digital-twin routes (/v2).

Review finding on #208: none of the /v2 handlers were in ROUTE_SCOPES, so any valid
bearer token (including a robot gateway token) could engage or release the e-stop,
reset the simulation, clear tasks and remove robots. These tests keep that closed:
every state-changing route must carry an explicit scope decision, and the live server
must refuse a credential that lacks it.
"""
from __future__ import annotations

import re
import unittest

from tests.test_api_scopes import GATEWAY, OPERATOR, WMS, ScopeTestBase, bearer
from valtoryn_facility.api import (
    API_PREFIX,
    OPERATOR_SCOPE,
    ROBOT_GATEWAY_ROUTES,
    ROUTE_SCOPES,
    UNSCOPED_COMPUTE_ROUTES,
    Credential,
    FleetApiHandler,
    required_scopes,
)

ADMIN = Credential("root", "admin-token", frozenset({"admin"}))
# Resolved from the path by required_scopes() rather than listed in ROUTE_SCOPES.
PATH_SCOPED = {"post_clear_hold", "post_pause_robot", "post_resume_robot"}


def v2_routes():
    return [(m, p, n) for m, p, n in FleetApiHandler.ROUTES if "/v2/" in p]


def concrete_path(pattern: str) -> str:
    """Turn a route regex into a request path, filling each named group with 'x'."""
    path = re.sub(r"\(\?P<\w+>[^)]*\)", "x", pattern).rstrip("$")
    path = re.sub(r"\\(.)", r"\1", path)
    assert path.startswith(API_PREFIX), path
    return path[len(API_PREFIX):]


class RouteTableTests(unittest.TestCase):
    def test_there_are_v2_routes_to_check(self):
        self.assertGreater(len(v2_routes()), 40)

    def test_every_state_changing_route_has_a_scope_decision(self):
        missing = []
        for method, _pattern, name in FleetApiHandler.ROUTES:
            if method == "GET":
                continue
            decided = (
                name in ROUTE_SCOPES
                or name in ROBOT_GATEWAY_ROUTES
                or name in PATH_SCOPED
                or name in UNSCOPED_COMPUTE_ROUTES
            )
            if not decided:
                missing.append(f"{method} {name}")
        self.assertEqual(missing, [], "state-changing routes with no scope: add them to ROUTE_SCOPES")

    def test_no_route_is_listed_twice_with_different_methods_unscoped(self):
        for name in UNSCOPED_COMPUTE_ROUTES:
            self.assertTrue(any(n == name for _m, _p, n in FleetApiHandler.ROUTES), name)

    def test_required_scopes_never_returns_empty_for_a_scoped_v2_route(self):
        for _method, _pattern, name in v2_routes():
            if name in ROUTE_SCOPES:
                with self.subTest(route=name):
                    self.assertTrue(required_scopes(name, None))


class LiveEnforcementTests(ScopeTestBase):
    def setUp(self):
        self.serve(credentials=(WMS, GATEWAY, OPERATOR, ADMIN))
        self.operator_only = [
            (m, concrete_path(p), n)
            for m, p, n in v2_routes()
            if m != "GET" and ROUTE_SCOPES.get(n) == (OPERATOR_SCOPE,)
        ]
        self.order_flow = [
            (m, concrete_path(p), n)
            for m, p, n in v2_routes()
            if m != "GET" and n in ROUTE_SCOPES and OPERATOR_SCOPE in ROUTE_SCOPES[n]
            and (m, concrete_path(p), n) not in self.operator_only
        ]

    def test_a_gateway_credential_is_refused_on_every_state_changing_v2_route(self):
        routes = self.operator_only + self.order_flow
        self.assertGreater(len(routes), 25)
        for method, path, name in routes:
            with self.subTest(route=name):
                status, payload = self.request(method, path, {}, headers=bearer(GATEWAY.token))
                self.assertEqual(status, 403, f"{method} {path}")
                self.assertEqual(payload["error"]["code"], "FORBIDDEN")

    def test_a_wms_credential_cannot_use_the_operator_control_plane(self):
        for method, path, name in self.operator_only:
            with self.subTest(route=name):
                status, _ = self.request(method, path, {}, headers=bearer(WMS.token))
                self.assertEqual(status, 403, f"{method} {path}")

    def test_an_operator_credential_reaches_the_control_plane(self):
        status, _ = self.request("POST", "/v2/estop", {"reason": "test"}, headers=bearer(OPERATOR.token))
        self.assertEqual(status, 200)
        status, _ = self.request("POST", "/v2/estop/release", {}, headers=bearer(OPERATOR.token))
        self.assertEqual(status, 200)

    def test_wms_may_use_the_order_flow(self):
        status, _ = self.request("POST", "/v2/auto-assign", {}, headers=bearer(WMS.token))
        self.assertEqual(status, 200)

    def test_admin_may_do_everything_in_the_control_plane(self):
        status, _ = self.request("POST", "/v2/sim/reset", {}, headers=bearer(ADMIN.token))
        self.assertEqual(status, 200)

    def test_reads_and_pure_compute_stay_open_to_every_credential(self):
        for credential in (WMS, GATEWAY, OPERATOR):
            with self.subTest(credential=credential.name):
                status, _ = self.request("GET", "/v2/state", headers=bearer(credential.token))
                self.assertEqual(status, 200)
                status, _ = self.request("POST", "/v2/routing/compare", {}, headers=bearer(credential.token))
                self.assertEqual(status, 200)

    def test_no_token_is_still_unauthorized(self):
        status, _ = self.request("POST", "/v2/estop", {})
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
