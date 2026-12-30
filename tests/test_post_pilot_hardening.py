"""Unit tests for post-pilot hardening, Config B generation, L0-L4 mapping, and fault gate.

All checks run offline with no hardware required.
"""

from __future__ import annotations

import ast
import copy
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from valtoryn_tooling import check_config, check_slo, gen_launch, gen_urdf

ROOT = Path(__file__).resolve().parent.parent
SLO_FILE = ROOT / "config" / "slos" / "fleet-slos.yaml"
L0_L4_FILE = ROOT / "config" / "safety" / "l0-l4-mapping.yaml"
CONFIG_A = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
CONFIG_B = ROOT / "config" / "robots" / "ref-amr-diff-v2.yaml"
FAULT_MATRIX = ROOT / "docs" / "engineering" / "FAULT_REACTION_MATRIX.md"


def _healthy_metrics() -> dict[str, float]:
    return {
        "coordinator_tick_p99_ms": 8.0,
        "deadlock_recovery_rate": 1.0,
        "reservation_conflict_count": 0.0,
        "order_api_availability": 0.999,
        "order_api_p99_ms": 12.0,
        "order_api_5xx_rate": 0.0,
        "idempotency_violation_count": 0.0,
        "dispatch_assign_p99_ms": 15.0,
        "ineligible_dispatch_count": 0.0,
        "low_battery_dispatch_violations": 0.0,
        "charge_handshake_success_rate": 0.99,
    }


def _resolved_matrix(tmp: Path) -> Path:
    path = tmp / "FAULT_REACTION_MATRIX.md"
    path.write_text(
        "# Fault-reaction matrix\n\n"
        "## 1. Software\n\n"
        "## 2. Hardware\n\n"
        "| # | Fault | Owner | Status |\n"
        "|---|---|---|---|\n"
        "| 12 | Emergency stop | Safety controller | DEFINED (HW-01) |\n\n"
        "## 3. Production\n",
        encoding="utf-8",
    )
    return path


class SloCheckerTests(unittest.TestCase):
    def test_repo_slo_definitions_validate(self):
        definition = check_slo.load_slos(SLO_FILE)
        self.assertEqual(check_slo.validate_slos(definition), [])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = check_slo.main([str(SLO_FILE), "--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())

    def test_duplicate_slo_id_rejected(self):
        definition = copy.deepcopy(check_slo.load_slos(SLO_FILE))
        definition["slos"][1]["id"] = definition["slos"][0]["id"]
        errors = check_slo.validate_slos(definition)
        self.assertTrue(any("duplicate SLO id" in e for e in errors), errors)

    def test_healthy_metrics_pass_with_resolved_matrix(self):
        definition = check_slo.load_slos(SLO_FILE)
        with tempfile.TemporaryDirectory() as tmp:
            report, code = check_slo.evaluate_slos(
                definition,
                _healthy_metrics(),
                check_production_gate=True,
                fault_matrix_path=_resolved_matrix(Path(tmp)),
            )
            self.assertEqual(code, 0, report)
            self.assertEqual(report["status"], "pass")
            self.assertFalse(report["production_approved"])
            self.assertEqual(report["counts"]["breaches"], 0)
            self.assertEqual(report["counts"]["missing_or_invalid"], 0)

    def test_breached_metric_returns_exit_one(self):
        definition = check_slo.load_slos(SLO_FILE)
        metrics = _healthy_metrics()
        metrics["coordinator_tick_p99_ms"] = 45.0
        metrics["reservation_conflict_count"] = 2.0
        report, code = check_slo.evaluate_slos(definition, metrics, check_production_gate=False)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "breach")
        self.assertEqual(report["counts"]["breaches"], 2)

    def test_missing_or_non_finite_metrics_fail_closed(self):
        definition = check_slo.load_slos(SLO_FILE)
        metrics = _healthy_metrics()
        del metrics["order_api_availability"]
        metrics["order_api_p99_ms"] = float("nan")
        report, code = check_slo.evaluate_slos(definition, metrics, check_production_gate=False)
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["counts"]["missing_or_invalid"], 2)

    def test_repo_fault_matrix_blocks_production_gate(self):
        definition = check_slo.load_slos(SLO_FILE)
        report, code = check_slo.evaluate_slos(
            definition,
            _healthy_metrics(),
            check_production_gate=True,
            fault_matrix_path=FAULT_MATRIX,
        )
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(report["production_blockers"])
        self.assertIn("unresolved", report["production_blockers"][0].lower())

    def test_cli_writes_json_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            metrics_path = Path(tmp) / "metrics.json"
            out_path = Path(tmp) / "slo_report.json"
            metrics_path.write_text(json.dumps(_healthy_metrics()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                code = check_slo.main([str(SLO_FILE), "--metrics", str(metrics_path), "--out", str(out_path)])
            self.assertEqual(code, 0)
            payload = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "pass")


class PlatformGeneralizationTests(unittest.TestCase):
    def test_config_a_and_config_b_pass_schema_and_generate_artifacts(self):
        config_schema = check_config.load_yaml(check_config.CONFIG_SCHEMA)
        manifest_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)
        for cfg_path, expected_lidars in ((CONFIG_A, 1), (CONFIG_B, 2)):
            with self.subTest(config=cfg_path.name):
                self.assertEqual(check_config.check_config(cfg_path, config_schema, manifest_schema), [])
                cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
                for backend in ("mock", "gazebo", "physical"):
                    urdf = gen_urdf.generate(cfg, backend_override=backend)
                    xml_text = ET.tostring(urdf, encoding="unicode")
                    ET.fromstring(xml_text)  # well-formed XML
                    if backend == "gazebo":
                        self.assertEqual(xml_text.count('type="gpu_lidar"'), expected_lidars)
                controllers = yaml.safe_load(gen_launch.controller_params(cfg))
                nav2 = yaml.safe_load(gen_launch.nav2_params(cfg))
                launch_src = gen_launch.launch_py(cfg, cfg_path.stem)
                self.assertIn("diff_drive_controller", controllers)
                self.assertIn("controller_server", nav2)
                ast.parse(launch_src)  # valid Python syntax

    def test_config_b_has_distinct_sensor_frames_and_topics(self):
        cfg = yaml.safe_load(CONFIG_B.read_text(encoding="utf-8"))
        urdf = gen_urdf.generate(cfg, backend_override="gazebo")
        xml_text = ET.tostring(urdf, encoding="unicode")
        self.assertIn("laser_link", xml_text)
        self.assertIn("rear_laser_link", xml_text)
        self.assertIn("scan_rear", xml_text)


class SafetyCertificationMappingTests(unittest.TestCase):
    def test_l0_l4_mapping_makes_no_false_certification_claims(self):
        data = yaml.safe_load(L0_L4_FILE.read_text(encoding="utf-8"))
        self.assertFalse(data["certified_safety_function_exists"])
        self.assertFalse(data["production_safety_approved"])
        items = {item["id"]: item for item in data["items"]}
        for item in items.values():
            self.assertIn(item["current_level"], ("NONE", "L0"))
        self.assertEqual(items["SAF-BT-01"]["stub_state"], "fail_closed")
        self.assertEqual(items["SAF-BT-02"]["stub_state"], "fail_closed")

    def test_fault_matrix_has_both_software_and_hardware_sections(self):
        text = FAULT_MATRIX.read_text(encoding="utf-8")
        self.assertIn("## 1. Reactions implemented in software", text)
        self.assertIn("## 2. Reactions that are **not** implemented or not defined", text)
        self.assertIn("check_slo.py --check-production-gate", text)


if __name__ == "__main__":
    unittest.main()
