#!/usr/bin/env python3
"""The Nav2 docks must exist: a known plugin, at a charger of the facility (ROS-03, ROS-17).

Static check of the configuration files. No docking has been run.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIGS = sorted((ROOT / "src/valtoryn_bringup/config").glob("nav2_params*.yaml"))


def docking(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["docking_server"]["ros__parameters"]


class DockConfigTests(unittest.TestCase):
    def test_all_three_robots_are_checked(self) -> None:
        self.assertEqual(len(CONFIGS), 3)

    def test_the_dock_type_names_a_configured_plugin(self) -> None:
        # Nav2 looks the plugin up by its instance name, not by its class.
        for path in CONFIGS:
            params = docking(path)
            for dock in params["docks"]:
                with self.subTest(path.name, dock=dock):
                    self.assertIn(params[dock]["type"], params["dock_plugins"])

    def test_every_dock_is_at_a_charger(self) -> None:
        facility = yaml.safe_load((ROOT / "facilities/warehouse_ref.yaml").read_text(encoding="utf-8"))
        chargers = [[n["pose"]["x"], n["pose"]["y"], n["pose"]["theta"]]
                    for n in facility["nodes"] if n["node_type"] == "charging"]
        for path in CONFIGS:
            params = docking(path)
            for dock in params["docks"]:
                with self.subTest(path.name, dock=dock):
                    self.assertIn(params[dock]["pose"], chargers)


if __name__ == "__main__":
    unittest.main()
