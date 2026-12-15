#!/usr/bin/env python3
"""High-density 3-robot congestion & dual-charging-bay Gazebo Harmonic launch scenario.

Paired with ``facilities/warehouse_3robot_congestion.yaml`` and
``worlds/warehouse_3robot_congestion.sdf``, this scenario spawns all three
namespaced AMRs (``amr_01``, ``amr02``, ``amr03``) plus two charging stations
(``charge_west``, ``charge_east``) so multi-way intersection contention and
re-routing can be exercised end-to-end.
"""
from __future__ import annotations

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    IncludeLaunchDescription,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "tools" / "fleet_ros_bridge.py").is_file():
            return parent
    return Path(__file__).resolve().parents[3]


def _world_file(root: Path) -> str:
    try:
        share = Path(get_package_share_directory("valtoryn_bringup"))
        cand = share / "worlds" / "warehouse_3robot_congestion.sdf"
        if cand.exists():
            return str(cand)
    except Exception:
        pass
    return str(root / "worlds" / "warehouse_3robot_congestion.sdf")


def generate_launch_description() -> LaunchDescription:
    headless = LaunchConfiguration("headless")
    urdf_path = LaunchConfiguration("urdf_path")
    robot2_urdf_path = LaunchConfiguration("robot2_urdf_path")
    robot3_urdf_path = LaunchConfiguration("robot3_urdf_path")
    run_bridge = LaunchConfiguration("run_bridge")

    root = _repo_root()
    warehouse_launch = os.path.join(
        get_package_share_directory("valtoryn_bringup"),
        "launch",
        "warehouse_sim.launch.py",
    )

    sim_and_nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(warehouse_launch),
        launch_arguments={
            "headless": headless,
            "world": _world_file(root),
            "fleet": "True",
            "third_robot": "True",
            "urdf_path": urdf_path,
            "x_pose": "-7.0",
            "y_pose": "4.0",
            "z_pose": "0.10",
            "yaw": "-1.570796",
            "robot2_urdf_path": robot2_urdf_path,
            "robot2_x_pose": "-7.0",
            "robot2_y_pose": "-4.0",
            "robot2_z_pose": "0.10",
            "robot2_yaw": "1.570796",
            "robot3_urdf_path": robot3_urdf_path,
            "robot3_x_pose": "0.0",
            "robot3_y_pose": "-2.9",
            "robot3_z_pose": "0.10",
            "robot3_yaw": "0.0",
        }.items(),
    )

    fleet_bridge = ExecuteProcess(
        cmd=[
            "python3",
            str(root / "tools" / "fleet_ros_bridge.py"),
            "--facility",
            str(root / "facilities" / "warehouse_3robot_congestion.yaml"),
            "--robot",
            "amr_01:pick_1:/",
            "--robot",
            "amr_02:pick_2:/amr02",
            "--robot",
            "amr_03:aisle_s_mid:/amr03",
        ],
        cwd=str(root),
        output="screen",
        condition=IfCondition(run_bridge),
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("headless", default_value="True"),
            DeclareLaunchArgument("urdf_path", default_value=""),
            DeclareLaunchArgument("robot2_urdf_path", default_value=""),
            DeclareLaunchArgument("robot3_urdf_path", default_value=""),
            DeclareLaunchArgument("run_bridge", default_value="True"),
            sim_and_nav2,
            fleet_bridge,
        ]
    )
