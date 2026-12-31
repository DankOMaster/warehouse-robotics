#!/usr/bin/env python3
"""HTTP API tests for ``/api/v1/v2/predictive/*`` routes, RBAC, and warehouse isolation."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from valtoryn_facility.api import Credential, OPERATOR_SCOPE, WMS_SCOPE, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.predictive_service import ensure_predictive_manager
from valtoryn_tooling.run_fleet_sim import build_fleet

ROOT = Path(__file__).resolve().parent.parent
FACILITY_PATH = ROOT / "facilities" / "warehouse_ref.yaml"
OP_CRED = Credential("operator", "op-tok", frozenset({OPERATOR_SCOPE}))
WMS_CRED = Credential("wms", "wms-tok", frozenset({WMS_SCOPE}))


class PredictiveApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        fac = load_facility(FACILITY_PATH)
        coord = FleetCoordinator(fac, build_fleet())
        cls.service = OrderService(fac, coord, clock=lambda: 50000.0)
        mgr = ensure_predictive_manager(cls.service, warehouse_id="site_primary")
        for i in range(10):
            mgr.record_observation("task_volume", 1000.0 + i * 3600.0, float(12 + i))
            mgr.record_observation("task_queue_size", 1000.0 + i * 600.0, 2.0 + (i % 2))
        mgr.record_observation("task_queue_size", 1000.0 + 10 * 600.0, 20.0)

        cls.service.twin.platform.registry.register_warehouse(
            warehouse_id="site_west",
            name="West Warehouse",
            facility_path=FACILITY_PATH,
            robot_count=3,
        )

        cls.server = make_server(cls.service, host="127.0.0.1", port=0, credentials=(OP_CRED, WMS_CRED))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, method: str, path: str, body: dict | None = None, token: str | None = OP_CRED.token) -> tuple[int, dict]:
        headers = {"Connection": "close"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/v1{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            payload = err.read().decode("utf-8")
            err.close()
            return err.code, json.loads(payload) if payload else {}

    def test_auth_and_rbac_enforced(self) -> None:
        st, _ = self._req("GET", "/v2/predictive/overview", token=None)
        self.assertEqual(st, 401)
        st, _ = self._req("POST", "/v2/predictive/forecasts/run", {"horizon": "daily"}, token=WMS_CRED.token)
        self.assertEqual(st, 403)
        st, _ = self._req("POST", "/v2/predictive/anomalies/detect", {}, token=WMS_CRED.token)
        self.assertEqual(st, 403)

    def test_validation_and_unknown_warehouse_404(self) -> None:
        st, _ = self._req("GET", "/v2/predictive/overview?horizon=century")
        self.assertEqual(st, 400)
        st, _ = self._req("GET", "/v2/predictive/overview?warehouse_id=no_such_site")
        self.assertEqual(st, 404)
        st, _ = self._req("GET", "/v2/predictive/capacity?operating_hours=0")
        self.assertEqual(st, 400)

    def test_end_to_end_forecast_anomaly_recommendation_lifecycle_and_compare(self) -> None:
        st, run_fc = self._req("POST", "/v2/predictive/forecasts/run", {"horizon": "daily", "metrics": ["task_volume"]})
        self.assertEqual(st, 200)
        self.assertIn("task_volume", run_fc["forecasts"])

        st, fcs = self._req("GET", "/v2/predictive/forecasts?metric=task_volume&limit=5&offset=0")
        self.assertEqual(st, 200)
        self.assertGreaterEqual(fcs["count"], 1)

        st, evals = self._req("GET", "/v2/predictive/evaluations?metric=task_volume&limit=5")
        self.assertEqual(st, 200)
        self.assertGreaterEqual(evals["count"], 1)

        st, an = self._req("POST", "/v2/predictive/anomalies/detect", {})
        self.assertEqual(st, 200)
        self.assertGreaterEqual(an["count"], 1)

        st, rec_gen = self._req("POST", "/v2/predictive/recommendations/generate", {"horizon": "daily"})
        self.assertEqual(st, 200)
        st, rec_list = self._req("GET", "/v2/predictive/recommendations?limit=20")
        self.assertEqual(st, 200)
        if rec_list["recommendations"]:
            rid = rec_list["recommendations"][0]["recommendation_id"]
            st, r1 = self._req("POST", f"/v2/predictive/recommendations/{rid}/transition", {"status": "REVIEWED", "note": "checked"})
            self.assertEqual(st, 200)
            self.assertEqual(r1["recommendation"]["status"], "REVIEWED")
            st, _ = self._req("POST", f"/v2/predictive/recommendations/{rid}/transition", {"status": "COMPLETED"})
            self.assertEqual(st, 409)

        # Secondary warehouse remains isolated.
        st, west_fc = self._req("GET", "/v2/predictive/forecasts?warehouse_id=site_west")
        self.assertEqual(st, 200)
        self.assertEqual(west_fc["count"], 0)

        st, cmp = self._req("GET", "/v2/predictive/warehouses/compare?horizon=daily")
        self.assertEqual(st, 200)
        self.assertEqual(cmp["warehouse_count"], 2)


if __name__ == "__main__":
    unittest.main()
