#!/usr/bin/env python3
"""Tools that no test or CI step ran before (roadmap step 3.3).

``export_factsheet``, ``gen_map`` and ``run_hil_check`` are offline and quick. The
last one matters most: its interface-parity check compares the joints the generated
URDF declares with the joints the drive daemon serves, so a change to the robot's
drive layout that updates only one of them fails here.
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from valtoryn_tooling import export_factsheet, gen_map, run_hil_check

ROOT = Path(__file__).resolve().parent.parent
ROBOT = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"


class ExportFactsheetTests(unittest.TestCase):
    def export(self, *extra: str) -> dict:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = export_factsheet.main([str(ROBOT), *extra])
        self.assertEqual(code, 0)
        return json.loads(out.getvalue())

    def test_prints_a_vda_5050_aligned_factsheet_for_the_robot(self):
        doc = self.export("--serial", "SN-9")
        self.assertEqual(doc["documentType"], "valtoryn.vehicleFactsheet")
        self.assertEqual(doc["vda5050Version"], "3.0.0")
        self.assertEqual(doc["manufacturer"], "valtoryn")
        self.assertEqual(doc["serialNumber"], "SN-9")
        config = yaml.safe_load(ROBOT.read_text(encoding="utf-8"))
        self.assertEqual(doc["robotId"], config["robot"]["id"])
        self.assertTrue(doc["modules"])

    def test_the_manufacturer_can_be_changed(self):
        self.assertEqual(self.export("--manufacturer", "acme")["manufacturer"], "acme")

    def test_writes_a_file_when_asked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "factsheet.json"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                export_factsheet.main([str(ROBOT), "--out", str(path)])
            self.assertIn(str(path), out.getvalue())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["vda5050Version"], "3.0.0")


class GenMapTests(unittest.TestCase):
    COMMITTED = (ROOT / "maps", ROOT / "src" / "valtoryn_bringup" / "maps")

    def test_the_committed_maps_are_what_the_generator_produces(self):
        """The map is committed in two places; both must equal the generator's output."""
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                pgm, yml = gen_map.generate_map(Path(tmp))
            for directory in self.COMMITTED:
                for generated in (pgm, yml):
                    with self.subTest(file=f"{directory.relative_to(ROOT)}/{generated.name}"):
                        self.assertEqual(
                            (directory / generated.name).read_bytes(),
                            generated.read_bytes(),
                            "regenerate with `python tools/gen_map.py` and commit both copies",
                        )

    def test_the_map_is_a_480_by_400_grid_with_all_three_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                pgm, _ = gen_map.generate_map(Path(tmp))
            data = pgm.read_bytes()
        self.assertTrue(data.startswith(b"P5\n480 400\n"))
        pixels = data[-480 * 400:]
        self.assertEqual(set(pixels), {0, 205, 254}, "occupied, unknown and free")


class HilCheckTests(unittest.TestCase):
    def test_the_software_hil_loop_passes_for_the_reference_robot(self):
        results = run_hil_check.run_hil_check(ROBOT, verbose=False)
        failed = [c["name"] for c in results["checks"] if not c["ok"]]
        self.assertEqual(failed, [])
        names = " | ".join(c["name"] for c in results["checks"])
        for needle in ("enable", "velocity tracking", "odometry", "parity", "disable"):
            self.assertIn(needle, names)
        self.assertLess(results["metrics"]["max_velocity_error"], 0.15)

    def test_the_daemon_joints_come_from_the_drive_configuration(self):
        specs = run_hil_check.drive_joint_specs(ROBOT, 16.0)
        self.assertEqual(
            sorted((s.name, s.node_id) for s in specs),
            [("wheel_left_joint", 2), ("wheel_right_joint", 3)],
        )

    def test_the_parity_check_names_the_two_joints_of_the_drive(self):
        results = run_hil_check.run_hil_check(ROBOT, verbose=False)
        parity = next(c for c in results["checks"] if "parity" in c["name"])
        self.assertIn("wheel_left_joint", parity["detail"])
        self.assertIn("wheel_right_joint", parity["detail"])


class InterfaceParityTests(unittest.TestCase):
    """The comparison itself, so that a mismatch is known to fail (it once did not)."""

    BOTH = {"wheel_left_joint": {"velocity", "position"}, "wheel_right_joint": {"velocity", "position"}}
    FIELDS = {"position", "velocity", "state"}

    def parity(self, declared=None, daemon=("wheel_left_joint", "wheel_right_joint"), fields=None):
        return run_hil_check.interface_parity(
            self.BOTH if declared is None else declared, set(daemon), self.FIELDS if fields is None else fields
        )

    def test_matching_sets_pass(self):
        self.assertTrue(self.parity())

    def test_an_extra_urdf_wheel_fails(self):
        declared = {**self.BOTH, "wheel_rear_joint": {"velocity", "position"}}
        self.assertFalse(self.parity(declared=declared))

    def test_a_drive_the_urdf_does_not_declare_fails(self):
        self.assertFalse(self.parity(daemon=("wheel_left_joint", "wheel_right_joint", "wheel_x_joint")))

    def test_a_missing_interface_or_snapshot_field_fails(self):
        no_position = {**self.BOTH, "wheel_left_joint": {"velocity"}}
        self.assertFalse(self.parity(declared=no_position))
        self.assertFalse(self.parity(fields={"velocity"}))


if __name__ == "__main__":
    unittest.main()
