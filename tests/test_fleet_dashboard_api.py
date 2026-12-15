#!/usr/bin/env python3
"""Tests for the fleet dashboard API endpoints, scopes, audit view and live sim runner."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from valtoryn_facility.api import (
    API_PREFIX,
    Credential,
    OrderService,
    make_server,
)
from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import LiveSimController
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES, build_fleet

WMS_CRED = Credential("wms-ui", "wms-secret", frozenset({"wms"}))
OP_CRED = Credential("ops-lead", "op-secret", frozenset({"operator"}))
ADMIN_CRED = Credential("sys-admin", "admin-secret", frozenset({"admin"}))


class DashboardApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.audit_path = Path(self.tmp.name) / "audit.jsonl"
        self.facility = load_facility()
        self.coordinator = FleetCoordinator(self.facility, build_fleet())
        self.sim = LiveSimController(self.coordinator, dt=0.5, speed=1.0)
        self.service = OrderService(
            self.facility,
            self.coordinator,
            clock=self.sim.clock,
            sim_controller=self.sim,
        )
        self.sim.attach_service(self.service)
        self.server = make_server(
            self.service,
            host="127.0.0.1",
            port=0,
            log=None,
            credentials=(WMS_CRED, OP_CRED, ADMIN_CRED),
            audit_log_path=self.audit_path,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address[:2]
        self.origin = f"http://{host}:{port}"
        self.base = f"{self.origin}{API_PREFIX}"

    def tearDown(self) -> None:
        self.sim.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        token: str | None = None,
        headers: dict[str, str] | None = None,
        full_url: bool = False,
    ) -> tuple[int, dict | str]:
        url = path if full_url else (self.base + path)
        hdrs = {"Content-Type": "application/json", **(headers or {})}
        if token:
            hdrs["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw or "{}")
                return resp.status, raw
        except urllib.error.HTTPError as exc:
            try:
                raw = exc.read().decode("utf-8")
                return exc.code, json.loads(raw) if raw.strip() else {}
            finally:
                exc.close()

    def test_dashboard_static_assets_load_when_auth_enabled(self) -> None:
        for path, marker in (
            ("/", "Valtoryn Fleet Control Room"),
            ("/dashboard", "Valtoryn Fleet Control Room"),
            ("/dashboard/styles.css", "--bg:"),
            ("/dashboard/app.js", "API_BASE"),
        ):
            with self.subTest(path=path):
                status, body = self.request("GET", self.origin + path, full_url=True)
                self.assertEqual(status, 200)
                self.assertIn(marker, body)

        # Protected API routes still require bearer auth.
        status, _ = self.request("GET", "/dashboard/state")
        self.assertEqual(status, 401)

    def test_whoami_and_facility_map(self) -> None:
        status, who = self.request("GET", "/auth/whoami", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertEqual(who["credential"], "wms-ui")
        self.assertEqual(who["scopes"], ["wms"])

        status, fmap = self.request("GET", "/facility/map", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertEqual(fmap["name"], self.facility.name)
        self.assertEqual(len(fmap["nodes"]), len(self.facility.nodes))
        self.assertEqual(len(fmap["edges"]), len(self.facility.edges))
        self.assertTrue(any(n["id"] == "pick_1" and "pose" in n for n in fmap["nodes"]))

    def test_audit_endpoint_enforces_operator_scope_and_filters(self) -> None:
        # WMS cannot view audit logs
        status, payload = self.request("GET", "/audit", token=WMS_CRED.token)
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"]["code"], "FORBIDDEN")

        # Operator can view audit logs and filter them
        status, audit = self.request("GET", "/audit?status=403", token=OP_CRED.token)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(audit["count"], 1)
        self.assertEqual(audit["entries"][0]["credential"], "wms-ui")
        self.assertNotIn(WMS_CRED.token, json.dumps(audit))
        self.assertNotIn(OP_CRED.token, json.dumps(audit))

    def test_dashboard_state_reflects_live_sim_and_hold_override(self) -> None:
        # Seed demo orders as operator
        status, sim_status = self.request(
            "POST", "/sim/control", {"action": "seed_demo"}, token=OP_CRED.token
        )
        self.assertEqual(status, 200)
        self.assertTrue(sim_status["enabled"])

        # Step once -> robots start advancing mid-edge
        status, _ = self.request(
            "POST", "/sim/control", {"action": "step", "steps": 2}, token=OP_CRED.token
        )
        self.assertEqual(status, 200)

        status, dash = self.request("GET", "/dashboard/state", token=OP_CRED.token)
        self.assertEqual(status, 200)
        self.assertTrue(dash["reservations"]["nodes"])
        self.assertTrue(dash["reservations"]["edges"])
        by_id = {r["robot_id"]: r for r in dash["robots"]}
        self.assertIn("pose", by_id["amr_01"])
        self.assertTrue(by_id["amr_01"]["route_nodes"])

        # Simulate mid-route failed outcome on amr_01's active order -> robot held
        active_order = by_id["amr_01"]["active_order_id"]
        self.assertIsNotNone(active_order)
        status, outcome = self.request(
            "POST",
            f"/orders/{active_order}/outcome",
            {"confirmed": False},
            token=OP_CRED.token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(outcome["state"], OrderState.FAILED.value)

        # Stepping sim while a robot is held must not crash and must keep hold locked
        status, _ = self.request(
            "POST", "/sim/control", {"action": "step", "steps": 3}, token=OP_CRED.token
        )
        self.assertEqual(status, 200)
        status, dash2 = self.request("GET", "/dashboard/state", token=OP_CRED.token)
        self.assertIn("amr_01", dash2["holds"])
        self.assertTrue(dash2["holds"]["amr_01"]["held_edges"])

        # Operator clears the hold at the confirmed node
        held_node = dash2["holds"]["amr_01"]["held_nodes"][0]
        status, cleared = self.request(
            "POST",
            "/robots/amr_01/hold/clear",
            {"node": held_node},
            token=OP_CRED.token,
        )
        self.assertEqual(status, 200)
        self.assertTrue(cleared["available"])

    def test_sim_completes_orders_to_terminal_state(self) -> None:
        status, _ = self.request(
            "POST",
            "/orders",
            {
                "order_id": "dash-move-1",
                "task_type": "move_pallet",
                "required_capabilities": list(MOVE_CAPABILITIES),
                "pickup_node": "pick_1",
                "dropoff_node": "drop_1",
            },
            token=WMS_CRED.token,
            headers={"Idempotency-Key": "dash:1"},
        )
        self.assertEqual(status, 201)
        self.request("POST", "/dispatch", {}, token=WMS_CRED.token)

        # Step simulator until completion
        self.sim.step_many(120)
        status, order = self.request("GET", "/orders/dash-move-1", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertEqual(order["state"], OrderState.COMPLETED.value)

        # Live analytics endpoint & dashboard state include cycle time, utilization, bottlenecks
        status, analytics = self.request("GET", "/analytics", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertEqual(analytics["orders"]["completed"], 1)
        self.assertGreater(analytics["orders"]["avg_cycle_time_s"], 0.0)
        self.assertGreater(analytics["orders"]["completed_per_hour"], 0.0)
        self.assertGreater(analytics["fleet"]["utilization_pct"], 0.0)
        self.assertEqual(analytics["fleet"]["idle_robots"], 2)
        self.assertEqual(analytics["fleet"]["active_robots"], 0)
        self.assertIn("charging_robots", analytics["fleet"])
        self.assertIn("active_pct", analytics["fleet"])
        self.assertTrue(analytics["bottlenecks"]["edges"])
        self.assertTrue(analytics["bottlenecks"]["nodes"])

        status, dash = self.request("GET", "/dashboard/state", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertEqual(dash["analytics"]["orders"]["completed"], 1)

    def test_dashboard_html_contains_builder_and_analytics_tabs(self) -> None:
        status, html = self.request("GET", self.origin + "/", full_url=True)
        self.assertEqual(status, 200)
        self.assertIn('id="map-pick-mode-btn"', html)
        self.assertIn('id="stop-builder-box"', html)
        self.assertIn('id="queue-manager-bar"', html)
        self.assertIn('id="tab-analytics"', html)
        self.assertIn('id="chart-bottlenecks"', html)
        self.assertIn('id="show-heatmap-toggle"', html)

        status_wms, wms_html = self.request("GET", self.origin + "/wms", full_url=True)
        self.assertEqual(status_wms, 200)
        self.assertIn("crypto.randomUUID", wms_html)
        self.assertIn('id="bearer-token-input"', wms_html)
        self.assertIn("startPause", wms_html)
        self.assertIn("stopPause", wms_html)
        self.assertIn("cancelOrder", wms_html)

    def test_multi_stop_wms_dispatch_and_contention_analytics(self) -> None:
        # Submit 2 chained stops with different priorities using the wms bearer token
        legs = [
            ("chain-leg1", "chain:1", "pick_1", "aisle_c_mid", 2),
            ("chain-leg2", "chain:2", "aisle_c_mid", "drop_1", 8),
        ]
        for oid, key, pickup, dropoff, prio in legs:
            status, body = self.request(
                "POST",
                "/orders",
                {
                    "order_id": oid,
                    "task_type": "move_pallet",
                    "required_capabilities": list(MOVE_CAPABILITIES),
                    "pickup_node": pickup,
                    "dropoff_node": dropoff,
                    "priority": prio,
                },
                token=WMS_CRED.token,
                headers={"Idempotency-Key": key},
            )
            self.assertEqual(status, 201, body)

        status, disp = self.request("POST", "/dispatch", {}, token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(disp["started"]), 1)

        # Complete simulation & inspect bottleneck contention/reservation metrics
        self.sim.step_many(160)
        status, analytics = self.request("GET", "/analytics", token=WMS_CRED.token)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(analytics["orders"]["completed"], 2)
        self.assertTrue(
            any(e["reserved_count"] > 0 for e in analytics["bottlenecks"]["edges"])
        )

    def test_three_robot_congestion_fleet_dispatches_via_live_sim(self) -> None:
        from valtoryn_facility.dispatch import RobotState

        root = Path(__file__).resolve().parent.parent
        fac = load_facility(root / "facilities" / "warehouse_3robot_congestion.yaml")
        fleet = build_fleet()
        fleet["amr_03"] = RobotState(
            robot_id="amr_03",
            at_node="charge_east",
            capabilities=dict(fleet["amr_02"].capabilities),
            battery=0.92,
        )
        coord = FleetCoordinator(fac, fleet, avoid_occupied_nodes=True)
        live_sim = LiveSimController(coord, dt=0.5, speed=1.0, resolve_deadlocks=True)
        svc = OrderService(fac, coord, clock=live_sim.clock, sim_controller=live_sim)
        live_sim.attach_service(svc)
        for idx, (p, d) in enumerate(
            [("pick_1", "drop_1"), ("pick_2", "drop_2"), ("charge_east", "pick_1")]
        ):
            svc.submit_order(
                {
                    "order_id": f"c3-{idx}",
                    "task_type": "move_pallet",
                    "required_capabilities": list(MOVE_CAPABILITIES),
                    "pickup_node": p,
                    "dropoff_node": d,
                },
                f"c3:k{idx}",
            )
        disp = svc.dispatch({})
        self.assertGreaterEqual(len(disp["started"]), 2)
        live_sim.step_many(200)
        self.assertEqual(coord.analytics()["orders"]["completed"], 3)


if __name__ == "__main__":
    unittest.main()
