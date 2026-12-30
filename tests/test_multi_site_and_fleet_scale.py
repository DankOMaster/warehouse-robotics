#!/usr/bin/env python3
"""Tests for multi-site config/isolation, fleet-scale checks, interop matrix, and #278.

All tests run offline with no hardware or live VDA 5050 fleet master required.
"""

from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import OrderRequest, Rejection, select_robot
from valtoryn_facility.facility_model import load_facility
from valtoryn_tooling import gen_multi_site, run_fleet_scale_check
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES, build_fleet

ROOT = Path(__file__).resolve().parent.parent
MULTI_SITE_DEMO = ROOT / "config" / "sites" / "multi-site-demo.yaml"
INTEROP_MATRIX = ROOT / "config" / "interop" / "interoperability-matrix.yaml"
INTEROP_SCHEMA = ROOT / "schemas" / "interoperability-matrix.schema.json"
VDA_LIVE_DOC = ROOT / "docs" / "engineering" / "VDA5050_LIVE_INTEROP.md"
REF_FACILITY = ROOT / "facilities" / "warehouse_ref.yaml"


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-JSON constant in report: {value}")


class MultiSiteModelTests(unittest.TestCase):
    def test_demo_config_validates_two_sites(self) -> None:
        cfg = gen_multi_site.load_multi_site(MULTI_SITE_DEMO)
        self.assertEqual(gen_multi_site.validate_multi_site(cfg, base_dir=MULTI_SITE_DEMO.parent), [])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = gen_multi_site.main([str(MULTI_SITE_DEMO), "--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("2 site(s), 6 robot(s)", buf.getvalue())

    def test_generate_bundles_two_isolated_sites(self) -> None:
        cfg = gen_multi_site.load_multi_site(MULTI_SITE_DEMO)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "sites"
            written = gen_multi_site.generate_bundles(cfg, out_dir, base_dir=MULTI_SITE_DEMO.parent)
            self.assertEqual(len(written), 6)

            manifests = []
            for sid in ("site_alpha", "site_beta"):
                site_dir = out_dir / sid
                manifest = json.loads((site_dir / "site_manifest.json").read_text(encoding="utf-8"))
                coord_cfg = json.loads((site_dir / "coordinator_config.json").read_text(encoding="utf-8"))
                gw_cfg = json.loads((site_dir / "gateway_config.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["site_id"], sid)
                self.assertEqual(manifest["evidence"], "E0")
                self.assertFalse(manifest["production_approved"])
                self.assertFalse(manifest["safety_certified"])
                self.assertFalse(manifest["isolation"]["shared_credentials_allowed"])
                self.assertFalse(gw_cfg["live_master_validated"])
                self.assertEqual(coord_cfg["coordinator_id"], manifest["partitioning"]["coordinator_id"])
                self.assertEqual(gw_cfg["gateway_id"], manifest["partitioning"]["gateway_id"])
                self.assertGreater(manifest["facility_summary"]["node_count"], 0)
                self.assertGreater(manifest["facility_summary"]["edge_count"], 0)
                manifests.append(manifest)

            self.assertNotEqual(
                manifests[0]["isolation"]["mqtt_namespace"],
                manifests[1]["isolation"]["mqtt_namespace"],
            )
            self.assertNotEqual(
                manifests[0]["isolation"]["api_bind"],
                manifests[1]["isolation"]["api_bind"],
            )
            self.assertNotEqual(
                manifests[0]["isolation"]["coordinator_port"],
                manifests[1]["isolation"]["coordinator_port"],
            )
            self.assertNotEqual(
                manifests[0]["isolation"]["token_env_var"],
                manifests[1]["isolation"]["token_env_var"],
            )
            self.assertNotEqual(
                manifests[0]["partitioning"]["state_file"],
                manifests[1]["partitioning"]["state_file"],
            )

    def test_generate_bundles_three_sites_proves_n_site_model(self) -> None:
        cfg = copy.deepcopy(gen_multi_site.load_multi_site(MULTI_SITE_DEMO))
        cfg["sites"].append(
            {
                "site_id": "site_gamma",
                "data_owner": "site-gamma-ops",
                "facility_ref": "facilities/warehouse_ref.yaml",
                "facility_map_version": 1,
                "charging_bays": ["charge_west"],
                "network": {
                    "mqtt_broker": "mqtts://broker-gamma.invalid:8883",
                    "mqtt_namespace": "vda5050/v3/valtoryn/site_gamma",
                    "api_bind": "127.0.0.1:8103",
                    "tls_enabled": True,
                },
                "wms_endpoint": "https://wms-gamma.invalid/api/v1",
                "coordinator": {
                    "port": 9103,
                    "min_battery": 0.25,
                    "charge_threshold": 0.30,
                    "charge_resume": 0.80,
                },
                "robots": [
                    {
                        "robot_id": "gamma-amr-01",
                        "config_ref": "config/robots/ref-amr-diff-v1.yaml",
                        "start_node": "pick_1",
                        "capabilities": ["navigation.autonomous", "traffic.route_following"],
                    }
                ],
            }
        )
        self.assertEqual(gen_multi_site.validate_multi_site(cfg), [])
        with tempfile.TemporaryDirectory() as tmp:
            written = gen_multi_site.generate_bundles(cfg, Path(tmp) / "sites")
            self.assertEqual(len(written), 9)

    def test_rejects_isolation_and_schema_violations(self) -> None:
        base = gen_multi_site.load_multi_site(MULTI_SITE_DEMO)

        cases: list[tuple[str, object, str]] = [
            ("dup_site_id", lambda c: c["sites"][1].__setitem__("site_id", "site_alpha"), "duplicate site_id"),
            (
                "dup_namespace",
                lambda c: c["sites"][1]["network"].__setitem__(
                    "mqtt_namespace", c["sites"][0]["network"]["mqtt_namespace"]
                ),
                "mqtt_namespace",
            ),
            (
                "dup_api_bind",
                lambda c: c["sites"][1]["network"].__setitem__(
                    "api_bind", c["sites"][0]["network"]["api_bind"]
                ),
                "api_bind",
            ),
            (
                "dup_coord_port",
                lambda c: c["sites"][1]["coordinator"].__setitem__(
                    "port", c["sites"][0]["coordinator"]["port"]
                ),
                "coordinator.port",
            ),
            (
                "api_coord_port_collision",
                lambda c: c["sites"][1]["network"].__setitem__("api_bind", "127.0.0.1:9101"),
                "collides with",
            ),
            (
                "dup_wms_endpoint",
                lambda c: c["sites"][1].__setitem__("wms_endpoint", c["sites"][0]["wms_endpoint"]),
                "wms_endpoint",
            ),
            (
                "plaintext_mqtt_with_tls",
                lambda c: c["sites"][0]["network"].__setitem__("mqtt_broker", "mqtt://broker.invalid:1883"),
                "mqtts://",
            ),
            (
                "plaintext_wms_with_tls",
                lambda c: c["sites"][0].__setitem__("wms_endpoint", "http://wms.invalid/api"),
                "https://",
            ),
            (
                "dup_robot_id_across_sites",
                lambda c: c["sites"][1]["robots"][0].__setitem__("robot_id", "alpha-amr-01"),
                "robot_id",
            ),
            (
                "dup_start_node_within_site",
                lambda c: c["sites"][0]["robots"][1].__setitem__("start_node", "pick_1"),
                "start_node",
            ),
            (
                "non_charging_bay",
                lambda c: c["sites"][0].__setitem__("charging_bays", ["pick_1"]),
                "expected 'charging'",
            ),
            (
                "missing_charging_bay",
                lambda c: c["sites"][0].__setitem__("charging_bays", ["no_such_bay"]),
                "missing from facility graph",
            ),
            (
                "wrong_map_version",
                lambda c: c["sites"][0].__setitem__("facility_map_version", 99),
                "facility_map_version",
            ),
            (
                "bad_battery_thresholds",
                lambda c: c["sites"][0]["coordinator"].__setitem__("charge_threshold", 0.90),
                "battery thresholds",
            ),
            (
                "missing_facility",
                lambda c: c["sites"][0].__setitem__("facility_ref", "facilities/missing.yaml"),
                "facility_ref not found",
            ),
            (
                "missing_robot_config",
                lambda c: c["sites"][0]["robots"][0].__setitem__("config_ref", "config/robots/missing.yaml"),
                "config_ref not found",
            ),
        ]

        for name, mutate, needle in cases:
            with self.subTest(case=name):
                cfg = copy.deepcopy(base)
                mutate(cfg)  # type: ignore[operator]
                errors = gen_multi_site.validate_multi_site(cfg)
                self.assertTrue(errors, f"{name} should fail validation")
                self.assertTrue(any(needle in e for e in errors), f"{name}: expected {needle!r} in {errors}")


class PausedDispatchTests(unittest.TestCase):
    """Regression coverage for issue #278: paused robots must not get new orders."""

    def test_select_robot_skips_paused_and_queues_when_all_paused(self) -> None:
        facility = load_facility(REF_FACILITY)
        order = OrderRequest("p-1", "pk-1", "move", MOVE_CAPABILITIES, "pick_1", "drop_1")
        result = select_robot(order, build_fleet(), facility, paused={"amr_01"})
        self.assertNotIsInstance(result, Rejection)
        self.assertEqual(result.robot_id, "amr_02")

        denied = select_robot(order, build_fleet(), facility, paused={"amr_01", "amr_02"})
        self.assertIsInstance(denied, Rejection)
        self.assertTrue(denied.retryable)
        self.assertIn("PAUSED", denied.detail)

    def test_coordinator_queues_order_while_only_robot_is_paused(self) -> None:
        facility = load_facility(REF_FACILITY)
        coord = FleetCoordinator(facility, build_fleet())
        coord.pause_robot("amr_01", t=0.0)
        coord.pause_robot("amr_02", t=0.0)
        order = coord.submit(
            OrderRequest("p-2", "pk-2", "move", MOVE_CAPABILITIES, "pick_1", "drop_1"),
            t=0.0,
        )
        coord.assign_pending(t=1.0)
        self.assertEqual(order.state, OrderState.PENDING)
        self.assertIsNone(order.robot_id)
        coord.resume_robot("amr_02", t=2.0)
        coord.assign_pending(t=2.0)
        self.assertEqual(order.state, OrderState.IN_PROGRESS)
        self.assertEqual(order.robot_id, "amr_02")


class FleetScaleCheckTests(unittest.TestCase):
    def test_fleet_scale_6_robots_passes(self) -> None:
        res = run_fleet_scale_check.run_fleet_scale(6, orders_per_robot=2)
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["orders_completed"], res["orders_submitted"])
        self.assertEqual(res["violations"], [])

    def test_reservation_contention_passes(self) -> None:
        res = run_fleet_scale_check.run_reservation_contention()
        self.assertTrue(res["passed"], res)
        self.assertTrue(res["queued_history_seen"])
        self.assertEqual(res["violations"], [])

    def test_charging_at_scale_passes(self) -> None:
        res = run_fleet_scale_check.run_charging_at_scale()
        self.assertTrue(res["passed"], res)
        self.assertGreaterEqual(res["total_charge_cycles"], 4)
        self.assertEqual(res["bay_conflicts"], 0)
        self.assertEqual(res["low_battery_dispatches"], 0)
        self.assertEqual(res["violations"], [])

    def test_degraded_coordinator_passes(self) -> None:
        res = run_fleet_scale_check.run_degraded_coordinator()
        self.assertTrue(res["passed"], res)
        self.assertTrue(all(res["checks"].values()))

    def test_cli_writes_strict_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "fleet_scale.json"
            with redirect_stdout(io.StringIO()):
                code = run_fleet_scale_check.main(["--fleet-sizes", "6", "--out", str(out)])
            self.assertEqual(code, 0)
            payload = json.loads(out.read_text(encoding="utf-8"), parse_constant=_reject_constant)
            self.assertEqual(payload["evidence"], "E1")
            self.assertTrue(payload["all_passed"])


class InteroperabilityMatrixTests(unittest.TestCase):
    def test_matrix_conforms_to_schema(self) -> None:
        matrix = yaml.safe_load(INTEROP_MATRIX.read_text(encoding="utf-8"))
        schema = json.loads(INTEROP_SCHEMA.read_text(encoding="utf-8"))
        errors = list(Draft202012Validator(schema).iter_errors(matrix))
        self.assertEqual(errors, [], [e.message for e in errors])

    def test_all_configs_and_modules_present(self) -> None:
        matrix = yaml.safe_load(INTEROP_MATRIX.read_text(encoding="utf-8"))
        subjects = {entry["subject"] for entry in matrix["matrix"]}
        for mod_dir in sorted((ROOT / "modules").iterdir()):
            if (mod_dir / "manifest.yaml").is_file():
                self.assertIn(f"module:{mod_dir.name}", subjects)
        self.assertIn("config_a:ref-amr-diff-v1", subjects)
        self.assertIn("config_b:ref-amr-diff-v2-dual-lidar", subjects)
        self.assertIn("gateway:vda5050_mqtt", subjects)
        self.assertIn("plugin:valtoryn_diff_drive/DiffDriveHardware", subjects)

    def test_every_artifact_exists_and_no_unbacked_claims(self) -> None:
        matrix = yaml.safe_load(INTEROP_MATRIX.read_text(encoding="utf-8"))
        forbidden_evidence = {"E2", "E3", "E4", "L1", "L2", "L3", "L4"}
        for entry in matrix["matrix"]:
            for cell_name, cell in entry["cells"].items():
                with self.subTest(subject=entry["subject"], cell=cell_name):
                    self.assertTrue(
                        (ROOT / cell["artifact"]).is_file(),
                        f"missing artifact {cell['artifact']}",
                    )
                    self.assertNotIn(cell["evidence"], forbidden_evidence)
                    if cell["status"] == "untested":
                        self.assertEqual(cell["evidence"], "NONE")
                    else:
                        self.assertNotEqual(cell["evidence"], "NONE")

    def test_vda_live_interop_doc_preserves_untested_boundary_and_real_flags(self) -> None:
        text = VDA_LIVE_DOC.read_text(encoding="utf-8")
        self.assertIn("BLOCKED-HW/LIVE", text)
        self.assertIn("--broker-host", text)
        self.assertIn("--broker-port", text)
        self.assertNotIn("--serial-number", text)
        self.assertIn("do not claim live VDA 5050 interoperability", text)


if __name__ == "__main__":
    unittest.main()
