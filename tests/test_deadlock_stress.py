#!/usr/bin/env python3
"""Tests for 3-robot head-on deadlock resolution, dynamic re-routing, and amr03 bringup."""
from __future__ import annotations

import ast
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import OrderRequest
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.state_io import load_state, save_state
from valtoryn_tooling.deadlock_stress_scenario import (
    MOVE_CAPABILITIES,
    build_three_robot_fleet,
    run_offline_stress_test,
)

ROOT = Path(__file__).resolve().parent.parent


class DeadlockAndReroutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")

    def test_offline_stress_scenario_passes_all_criteria(self) -> None:
        report = run_offline_stress_test(max_seconds=200.0)
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["violations"], [])
        self.assertEqual(
            [c["pass"] for c in report["criteria"]],
            [True, True, True, True, True],
        )
        p4 = [p for p in report["phases"] if p["id"] == "phase_4_3robot_congestion_and_dual_chargers"][0]
        self.assertEqual(p4["claimed_chargers"], ["charge_east", "charge_west"])
        self.assertGreaterEqual(p4["charge_cycles"], 2)

    def test_reroute_returns_false_when_all_bypasses_blocked(self) -> None:
        c = FleetCoordinator(
            self.facility,
            build_three_robot_fleet(
                {"amr_01": "west_n", "amr_02": "drop_2", "amr_03": "charge_west"}
            ),
        )
        o = c.submit(
            OrderRequest(
                "r-fail", "rk-1", "move_pallet", MOVE_CAPABILITIES,
                "west_n", "east_n", robot_id="amr_01",
            ),
            0.0,
        )
        c.assign_pending(0.5)
        c.advance_to("amr_01", "aisle_w_n", 1.0)
        c.set_dynamic_obstacle(
            nodes=("aisle_n_mid", "aisle_c_mid", "aisle_s_mid"),
            reason="all aisles blocked",
            t=1.5,
        )
        self.assertFalse(c.reroute_robot("amr_01", t=1.5))
        # Reservations stay safely intact on original route until obstacle clears.
        self.assertEqual(c.routes["amr_01"], o.route_nodes)
        self.assertIn("aisle_w_n", c.node_owner)

    def test_dynamic_obstacle_and_yield_persist_across_state_io(self) -> None:
        c = FleetCoordinator(
            self.facility,
            build_three_robot_fleet(
                {"amr_01": "west_n", "amr_02": "east_n", "amr_03": "aisle_s_mid"}
            ),
        )
        c.set_dynamic_obstacle(nodes=("aisle_c_mid",), reason="test_obs", t=1.0)
        c.yield_to_siding("amr_02", avoid_nodes={"west_n", "aisle_w_n"}, t=2.0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            save_state(c, path)
            restored = load_state(self.facility, path)
        self.assertEqual(restored.dynamic_blocked_nodes, {"aisle_c_mid": "test_obs"})
        self.assertEqual(restored.yield_tasks, c.yield_tasks)
        self.assertEqual(restored.orders, [])

    def test_yield_to_siding_preserves_active_order_when_reserve_unavailable(self) -> None:
        c = FleetCoordinator(
            self.facility,
            build_three_robot_fleet(
                {"amr_01": "pick_1", "amr_02": "pick_2", "amr_03": "charge_west"}
            ),
        )
        o = c.submit(
            OrderRequest(
                "y-keep", "yk-1", "move_pallet", MOVE_CAPABILITIES,
                "pick_1", "drop_1", robot_id="amr_01",
            ),
            0.0,
        )
        c.assign_pending(0.5)
        orig_nodes = dict(c.node_owner)
        orig_edges = dict(c.edge_owner)
        # Simulate another robot taking the siding node between route selection and reserve.
        c._can_reserve_yield = lambda *a, **kw: False  # type: ignore[method-assign]
        self.assertIsNone(c.yield_to_siding("amr_01", t=1.0))
        self.assertEqual(c.active_order("amr_01"), o)
        self.assertEqual(o.state.value, "IN_PROGRESS")
        self.assertEqual(c.node_owner, orig_nodes)
        self.assertEqual(c.edge_owner, orig_edges)

    def test_finish_yield_cooldown_suppresses_immediate_reyield(self) -> None:
        c = FleetCoordinator(
            self.facility,
            build_three_robot_fleet(
                {"amr_01": "pick_1", "amr_02": "pick_2", "amr_03": "charge_west"}
            ),
        )
        siding = c.yield_to_siding("amr_01", t=1.0)
        self.assertIsNotNone(siding)
        c._finish_yield("amr_01", t=2.0, cooldown_s=15.0)
        self.assertNotIn("amr_01", c.yield_tasks)
        self.assertIsNone(c.yield_to_siding("amr_01", t=10.0))
        self.assertIsNotNone(c.yield_to_siding("amr_01", t=17.0))


class BringupAndWorldAssetTests(unittest.TestCase):
    def test_amr03_configs_are_valid_and_namespaced(self) -> None:
        ctrl = yaml.safe_load(
            (ROOT / "src" / "valtoryn_bringup" / "config" / "controllers_amr03.yaml").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            ctrl["diff_drive_controller"]["ros__parameters"]["base_frame_id"],
            "amr03_base_link",
        )
        self.assertEqual(
            ctrl["diff_drive_controller"]["ros__parameters"]["odom_frame_id"],
            "amr03_odom",
        )
        nav2 = yaml.safe_load(
            (ROOT / "src" / "valtoryn_bringup" / "config" / "nav2_params_amr03.yaml").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(nav2["amcl"]["ros__parameters"]["scan_topic"], "/amr03/scan")
        self.assertEqual(nav2["amcl"]["ros__parameters"]["base_frame_id"], "amr03_base_link")
        self.assertEqual(
            nav2["collision_monitor"]["ros__parameters"]["cmd_vel_out_topic"],
            "/amr03/diff_drive_controller/cmd_vel",
        )

    def test_world_has_dynamic_bypass_obstacle_and_matches_bringup_copy(self) -> None:
        sdf_root = ROOT / "worlds" / "warehouse.sdf"
        sdf_pkg = ROOT / "src" / "valtoryn_bringup" / "worlds" / "warehouse.sdf"
        self.assertEqual(sdf_root.read_bytes(), sdf_pkg.read_bytes())
        tree = ET.fromstring(sdf_root.read_text(encoding="utf-8"))
        models = {m.attrib.get("name") for m in tree.findall(".//model")}
        self.assertIn("moving_obstacle", models)
        self.assertIn("dynamic_obstacle_bypass", models)

    def test_launch_files_parse_cleanly(self) -> None:
        for rel in (
            "src/valtoryn_bringup/launch/sim_bringup.launch.py",
            "src/valtoryn_bringup/launch/warehouse_sim.launch.py",
            "src/valtoryn_bringup/launch/deadlock_stress_test.launch.py",
            "src/valtoryn_bringup/launch/congestion_3robot.launch.py",
        ):
            path = ROOT / rel
            text = path.read_text(encoding="utf-8")
            ast.parse(text, filename=str(path))
        stress = (
            ROOT / "src" / "valtoryn_bringup" / "launch" / "deadlock_stress_test.launch.py"
        ).read_text(encoding="utf-8")
        self.assertIn("third_robot", stress)
        self.assertIn("deadlock_stress_scenario.py", stress)
        congestion_launch = (
            ROOT / "src" / "valtoryn_bringup" / "launch" / "congestion_3robot.launch.py"
        ).read_text(encoding="utf-8")
        self.assertIn("warehouse_3robot_congestion.yaml", congestion_launch)
        self.assertIn("warehouse_3robot_congestion.sdf", congestion_launch)

    def test_congestion_facility_and_world_dual_chargers(self) -> None:
        fac = load_facility(ROOT / "facilities" / "warehouse_3robot_congestion.yaml")
        errs, warns = fac.validate()
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])
        chargers = sorted(a.parent_node for a in fac.assets_of_type("charging_station"))
        self.assertEqual(chargers, ["charge_east", "charge_west"])

        sdf_root = ROOT / "worlds" / "warehouse_3robot_congestion.sdf"
        sdf_pkg = (
            ROOT / "src" / "valtoryn_bringup" / "worlds" / "warehouse_3robot_congestion.sdf"
        )
        self.assertEqual(sdf_root.read_bytes(), sdf_pkg.read_bytes())
        tree = ET.fromstring(sdf_root.read_text(encoding="utf-8"))
        models = {m.attrib.get("name") for m in tree.findall(".//model")}
        self.assertIn("station_charge_west", models)
        self.assertIn("station_charge_east", models)

    def test_live_3robot_gazebo_check_ci_job_and_artifacts(self) -> None:
        from valtoryn_tooling import run_3robot_gazebo_check as check3

        wf = yaml.safe_load(
            (ROOT / ".github" / "workflows" / "simulation.yml").read_text(encoding="utf-8")
        )
        legs = wf["jobs"]["simulation"]["strategy"]["matrix"]["include"]
        commands = "\n".join(str(leg.get("run", "")) for leg in legs)
        self.assertIn("tools/run_3robot_gazebo_check.py", commands)
        # Missing ROS/Gazebo prerequisites on offline Windows/non-ROS hosts return EXIT_ENV_UNAVAILABLE (2)
        if not (ROOT / "install" / "setup.bash").exists():
            self.assertEqual(check3.main(["--timeout", "10"]), check3.EXIT_ENV_UNAVAILABLE)

        with tempfile.TemporaryDirectory() as tmp:
            out_urdf = Path(tmp) / "ref-amr03_gazebo.urdf"
            res = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "gen_urdf.py"),
                    str(ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"),
                    "--backend",
                    "gazebo",
                    "--params",
                    str(ROOT / "src" / "valtoryn_bringup" / "config" / "controllers_amr03.yaml"),
                    "--namespace",
                    "amr03",
                    "--out",
                    str(out_urdf),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            urdf3 = out_urdf.read_text(encoding="utf-8")
            self.assertIn("<namespace>amr03</namespace>", urdf3)
            self.assertIn("amr03/scan", urdf3)
            self.assertIn("controllers_amr03.yaml", urdf3)

    def test_all_three_nav2_configs_hardened_for_sim_time_and_cpu_load(self) -> None:
        from valtoryn_tooling import run_3robot_gazebo_check as check3

        for rel in (
            "nav2_params.yaml",
            "nav2_params_amr02.yaml",
            "nav2_params_amr03.yaml",
        ):
            cfg = yaml.safe_load(
                (ROOT / "src" / "valtoryn_bringup" / "config" / rel).read_text(encoding="utf-8")
            )
            for key in (
                "amcl",
                "map_server",
                "controller_server",
                "planner_server",
                "behavior_server",
                "bt_navigator",
                "waypoint_follower",
                "velocity_smoother",
                "collision_monitor",
                "docking_server",
                "lifecycle_manager_localization",
                "lifecycle_manager_navigation",
            ):
                self.assertTrue(cfg[key]["ros__parameters"]["use_sim_time"], (rel, key))
            self.assertEqual(cfg["controller_server"]["ros__parameters"]["controller_frequency"], 10.0)
            self.assertEqual(cfg["docking_server"]["ros__parameters"]["controller_frequency"], 10.0)
            self.assertGreaterEqual(cfg["amcl"]["ros__parameters"]["transform_tolerance"], 0.5)
            self.assertGreaterEqual(
                cfg["controller_server"]["ros__parameters"]["FollowPath"]["transform_tolerance"],
                0.5,
            )
            self.assertGreaterEqual(cfg["behavior_server"]["ros__parameters"]["transform_tolerance"], 0.5)
            self.assertGreaterEqual(cfg["collision_monitor"]["ros__parameters"]["transform_tolerance"], 0.5)
            self.assertTrue(cfg["local_costmap"]["local_costmap"]["ros__parameters"]["use_sim_time"])
            self.assertGreaterEqual(
                cfg["local_costmap"]["local_costmap"]["ros__parameters"]["transform_tolerance"],
                0.5,
            )
            self.assertTrue(cfg["global_costmap"]["global_costmap"]["ros__parameters"]["use_sim_time"])
            self.assertGreaterEqual(
                cfg["global_costmap"]["global_costmap"]["ros__parameters"]["transform_tolerance"],
                0.5,
            )

        gz_sample = """
pose {
  name: "warehouse_floor"
  position { x: 0.0 y: 0.0 z: 0.0 }
}
pose {
  name: "valtoryn_ref_amr"
  position { x: -4.8 y: 2.9 z: 0.1 }
}
pose {
  name: "valtoryn_ref_amr_02"
  position { x: -4.8 y: -2.9 z: 0.1 }
}
pose {
  name: "valtoryn_ref_amr_03"
  position { x: 0.0 y: -2.9 z: 0.1 }
}
"""
        poses = check3.parse_gz_robot_poses(gz_sample)
        self.assertEqual(set(poses), {"amr_01", "amr_02", "amr_03"})
        dist, pair = check3.min_pairwise_distance(poses)
        self.assertGreaterEqual(dist, check3.SAFETY_MIN_SEPARATION_M)
        self.assertEqual(pair, ("amr_02", "amr_03"))

        colliding_dist, colliding_pair = check3.min_pairwise_distance(
            {"amr_01": (0.0, 0.0), "amr_02": (0.3, 0.2), "amr_03": (5.0, 0.0)}
        )
        self.assertLess(colliding_dist, check3.SAFETY_MIN_SEPARATION_M)
        self.assertEqual(colliding_pair, ("amr_01", "amr_02"))


if __name__ == "__main__":
    unittest.main()
