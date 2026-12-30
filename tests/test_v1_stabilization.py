#!/usr/bin/env python3
"""Tests for Config C generation, public interface versioning, and v1.0 release criteria.

All tests run offline with no hardware, live fleet master, or external assessor required.
"""

from __future__ import annotations

import ast
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from valtoryn_facility import exporters
from valtoryn_tooling import (
    check_config,
    check_release_readiness,
    gen_launch,
    gen_urdf,
    simulate_kinematics,
)

ROOT = Path(__file__).resolve().parent.parent
CONFIG_A = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
CONFIG_B = ROOT / "config" / "robots" / "ref-amr-diff-v2.yaml"
CONFIG_C = ROOT / "config" / "robots" / "ref-amr-diff-v3-heavy-deck.yaml"
DECK_MANIFEST = ROOT / "modules" / "com.valtoryn.payload.deck_adapter" / "manifest.yaml"
COMPAT_DOC = ROOT / "docs" / "engineering" / "INTERFACE_COMPATIBILITY_POLICY.md"
GAP_DOC = ROOT / "docs" / "engineering" / "RESIDUAL_GAP_REGISTER.md"


def _manifests(config_path: Path) -> dict:
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return {
        m["instance"]: yaml.safe_load(
            (ROOT / "modules" / m["type"] / "manifest.yaml").read_text(encoding="utf-8")
        )
        for m in cfg["modules"]
    }


class ConfigCModularityTests(unittest.TestCase):
    def test_all_three_configs_pass_c1_c2_and_generate_artifacts(self) -> None:
        cfg_schema = check_config.load_yaml(check_config.CONFIG_SCHEMA)
        man_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)
        for path, lidars, sep, wr in (
            (CONFIG_A, 1, 0.6, 0.075),
            (CONFIG_B, 2, 0.6, 0.075),
            (CONFIG_C, 2, 0.8, 0.1),
        ):
            with self.subTest(config=path.name):
                self.assertEqual(check_config.check_config(path, cfg_schema, man_schema), [])
                cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
                for backend in ("mock", "gazebo", "physical"):
                    urdf = gen_urdf.generate(cfg, backend_override=backend)
                    xml_text = ET.tostring(urdf, encoding="unicode")
                    ET.fromstring(xml_text)
                    if backend == "gazebo":
                        self.assertEqual(xml_text.count('type="gpu_lidar"'), lidars)
                controllers = yaml.safe_load(gen_launch.controller_params(cfg))
                self.assertAlmostEqual(
                    controllers["diff_drive_controller"]["ros__parameters"]["wheel_separation"],
                    sep,
                )
                self.assertAlmostEqual(
                    controllers["diff_drive_controller"]["ros__parameters"]["wheel_radius"],
                    wr,
                )
                nav2 = yaml.safe_load(gen_launch.nav2_params(cfg))
                self.assertIn("controller_server", nav2)
                ast.parse(gen_launch.launch_py(cfg, path.stem))

    def test_config_c_kinematics_simulation_and_factsheet(self) -> None:
        cfg = yaml.safe_load(CONFIG_C.read_text(encoding="utf-8"))
        params = simulate_kinematics.load_params_from_config(CONFIG_C)
        self.assertAlmostEqual(params.wheel_radius, 0.1)
        self.assertAlmostEqual(params.wheel_separation, 0.8)
        _pose, closure_err = simulate_kinematics.run_mission_profile_sim(params)
        self.assertLessEqual(closure_err, 0.01)
        fs = exporters.vehicle_factsheet(cfg, _manifests(CONFIG_C), serial_number="HEAVY-001")
        self.assertEqual(fs["variant"], "diff-v3-heavy-deck")
        self.assertEqual(fs["evidence"], "simulated")
        self.assertTrue(any(m["type"] == "com.valtoryn.payload.deck_adapter" for m in fs["modules"]))

    def test_passive_payload_deck_manifest_stays_unverified_and_no_safety_claim(self) -> None:
        manifest = yaml.safe_load(DECK_MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(manifest["verification"]["capabilities"]["verified"], [])
        self.assertEqual(manifest["safety"]["claim"], "none")
        self.assertEqual(manifest["safety"]["evidence_ids"], [])

    def test_config_c_unvalidated_deck_blocked_on_hardware_profile(self) -> None:
        cfg = yaml.safe_load(CONFIG_C.read_text(encoding="utf-8"))
        cfg["target"]["profile"] = "hardware"
        cfg["target"]["backend"] = "physical"
        cfg_schema = check_config.load_yaml(check_config.CONFIG_SCHEMA)
        man_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_cfg = Path(tmp) / "hw_v3.yaml"
            tmp_cfg.write_text(yaml.safe_dump(cfg), encoding="utf-8")
            errors = check_config.check_config(tmp_cfg, cfg_schema, man_schema)
        self.assertTrue(any("unvalidated" in e for e in errors), errors)


class ReleaseAndCompatibilityTests(unittest.TestCase):
    def test_release_hygiene_passes(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = check_release_readiness.main(["--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("AGPL-3.0-only", buf.getvalue())

    def test_v1_target_release_blocks_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "release_v1.json"
            with redirect_stdout(io.StringIO()):
                code = check_release_readiness.main(["--target-release", "v1.0.0", "--out", str(out)])
            self.assertEqual(code, 2)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "blocked")
            self.assertFalse(report["production_approved"])
            self.assertFalse(report["safety_certified"])
            self.assertEqual(report["measured_f_thresholds"], 0)
            self.assertTrue(any("0.1.0" in b for b in report["blockers"]))
            self.assertTrue(any("VDA 5050" in b for b in report["blockers"]))
            self.assertTrue(any("certified safety function" in b for b in report["blockers"]))

    def test_compatibility_policy_and_gap_register_cover_all_surfaces(self) -> None:
        compat = COMPAT_DOC.read_text(encoding="utf-8")
        for needle in ("/api/v1", "/api/v2", "module-manifest.schema.json", "facility-map.schema.json", "VDA 5050", "Deprecation policy"):
            self.assertIn(needle, compat)
        gaps = GAP_DOC.read_text(encoding="utf-8")
        for needle in ("GAP-01", "GAP-07", "GAP-19", "GAP-21", "#18", "#23", "external_assessment"):
            self.assertIn(needle, gaps)


if __name__ == "__main__":
    unittest.main()
