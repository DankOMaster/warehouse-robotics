#!/usr/bin/env python3
"""The simulated reference platform is a two-wheel differential drive (issue #82).

Two driven wheels on the axle line and two passive ball casters. These checks
keep the URDF generator, the checked-in controller files and the chassis module
manifest describing the same platform, and keep the 4-wheel skid-steer layout
from coming back. They are static: no Gazebo run is involved, so they say nothing
about how the platform behaves in physics.
"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from valtoryn_tooling import gen_urdf

ROOT = Path(__file__).resolve().parent.parent
ROBOT = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
MANIFEST = ROOT / "modules" / "com.valtoryn.chassis.differential" / "manifest.yaml"
CONTROLLERS = ROOT / "src" / "valtoryn_bringup" / "config"
DRIVES = ROOT / "config" / "drives" / "ref-amr-diff-v1.yaml"


def robot_config() -> dict:
    return yaml.safe_load(ROBOT.read_text(encoding="utf-8"))


def chassis(config: dict) -> dict:
    return next(m for m in config["modules"] if m["type"].endswith("chassis.differential"))["parameters"]


def xyz(element: ET.Element) -> tuple[float, float, float]:
    x, y, z = (float(v) for v in element.get("xyz").split())
    return x, y, z


def control_joints(urdf: ET.Element) -> list[str]:
    return [j.get("name") for j in urdf.findall("./ros2_control/joint")]


class PlatformStructureTests(unittest.TestCase):
    def setUp(self):
        self.config = robot_config()
        self.params = chassis(self.config)
        self.urdf = gen_urdf.generate(self.config, backend_override="gazebo")

    def test_exactly_two_driven_wheel_joints(self):
        continuous = [j.get("name") for j in self.urdf.findall("joint") if j.get("type") == "continuous"]
        self.assertEqual(sorted(continuous), ["wheel_left_joint", "wheel_right_joint"])
        self.assertEqual(sorted(control_joints(self.urdf)), ["wheel_left_joint", "wheel_right_joint"])

    def test_no_four_wheel_names_remain(self):
        text = ET.tostring(self.urdf, encoding="unicode")
        for old in ("wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr"):
            self.assertNotIn(old, text)

    def test_wheels_sit_on_the_axle_line_at_half_the_separation(self):
        half = self.params["wheel_separation"] / 2.0
        for side, sign in (("left", +1), ("right", -1)):
            joint = next(j for j in self.urdf.findall("joint") if j.get("name") == f"wheel_{side}_joint")
            x, y, z = xyz(joint.find("origin"))
            self.assertAlmostEqual(x, 0.0, places=6)
            self.assertAlmostEqual(y, sign * half, places=6)
            self.assertAlmostEqual(z, self.params["wheel_radius"], places=6)

    def test_two_passive_casters_front_and_rear_touch_the_floor(self):
        base = self.urdf.find("link[@name='base_link']")
        casters = {c.get("name"): c for c in base.findall("collision") if c.get("name", "").startswith("caster_")}
        self.assertEqual(sorted(casters), ["caster_front_collision", "caster_rear_collision"])
        xs = []
        for collision in casters.values():
            radius = float(collision.find("geometry/sphere").get("radius"))
            x, y, z = xyz(collision.find("origin"))
            xs.append(x)
            self.assertAlmostEqual(y, 0.0, places=6)
            self.assertAlmostEqual(z, radius, places=6, msg="caster must touch the floor at z = 0")
        self.assertAlmostEqual(xs[0], -xs[1], places=6)
        self.assertGreater(abs(xs[0]), 0.0)
        # Casters are not joints and carry no control interface.
        self.assertFalse([j for j in self.urdf.findall("joint") if "caster" in j.get("name", "")])

    def test_caster_friction_is_far_below_wheel_friction(self):
        wheel = self.urdf.find(".//gazebo[@reference='wheel_left_link']")
        base = self.urdf.find(".//gazebo[@reference='base_link']")
        self.assertIsNotNone(base)
        self.assertLess(float(base.find("mu1").text) * 10, float(wheel.find("mu1").text))
        self.assertLess(float(base.find("mu2").text) * 10, float(wheel.find("mu2").text))
        # The wheels do not slide sideways: lateral friction is not the old 0.05.
        self.assertGreaterEqual(float(wheel.find("mu2").text), 0.5)

    def test_namespace_prefixes_both_wheels(self):
        urdf = gen_urdf.generate(self.config, backend_override="gazebo", namespace="amr02")
        self.assertEqual(
            sorted(control_joints(urdf)), ["amr02_wheel_left_joint", "amr02_wheel_right_joint"]
        )


class ConsistencyTests(unittest.TestCase):
    def test_controller_files_drive_exactly_the_generated_wheel_joints(self):
        config = robot_config()
        checked = 0
        for path in sorted(CONTROLLERS.glob("controllers*.yaml")):
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
            for block in _blocks(document):
                left, right = block["left_wheel_names"], block["right_wheel_names"]
                self.assertEqual(len(left), 1, path.name)
                self.assertEqual(len(right), 1, path.name)
                prefix = left[0][: -len("wheel_left_joint")]
                urdf = gen_urdf.generate(
                    config, backend_override="gazebo", namespace=prefix.rstrip("_") or None
                )
                with self.subTest(file=path.name, prefix=prefix):
                    self.assertEqual(sorted(control_joints(urdf)), sorted([left[0], right[0]]))
                checked += 1
        self.assertGreaterEqual(checked, 9, "controller blocks went missing; test is stale")

    def test_manifest_declares_the_two_wheel_frames_and_no_others(self):
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
        declared = set(manifest["frames"]["declared"])
        wheel_frames = {f for f in declared if f.startswith("wheel_")}
        self.assertEqual(wheel_frames, {"wheel_left_link", "wheel_right_link"})
        urdf_links = {l.get("name") for l in gen_urdf.generate(robot_config()).findall("link")}
        self.assertTrue(wheel_frames <= urdf_links)

    def test_two_driven_wheels_match_the_two_drive_nodes(self):
        drives = yaml.safe_load(DRIVES.read_text(encoding="utf-8"))
        names = [d["name"] for d in _walk_for_drive_joints(drives)]
        self.assertEqual(sorted(names), ["wheel_left", "wheel_right"])
        self.assertEqual(
            sorted(control_joints(gen_urdf.generate(robot_config()))),
            sorted(f"{n}_joint" for n in names),
        )


def _blocks(node):
    if isinstance(node, dict):
        if "left_wheel_names" in node:
            yield node
        for value in node.values():
            yield from _blocks(value)


def _walk_for_drive_joints(node):
    """The drive config lists its joints as mappings with a name and a node_id."""
    if isinstance(node, dict):
        if "node_id" in node and "name" in node:
            yield node
        for value in node.values():
            yield from _walk_for_drive_joints(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_for_drive_joints(value)


if __name__ == "__main__":
    unittest.main()
