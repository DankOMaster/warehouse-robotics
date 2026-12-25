#!/usr/bin/env python3
"""Autonomous Navigation (Nav2) launch for Valtoryn Reference AMR.

Launches:
  1. Map Server and AMCL (localization)
  2. Controller, Planner, Behavior Server, BT Navigator (navigation)
  3. Collision Monitor (always started by Nav2; the last node before the drive or the safety gate)
"""
from __future__ import annotations

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from nav2_common.launch import RewrittenYaml

# Same name in safety_gate.launch.py; tests/test_motion_gate.py compares the two.
GATE_INPUT_TOPIC = "cmd_vel_monitored"


def find_file(relative_path: str) -> str:
    try:
        share = get_package_share_directory("valtoryn_bringup")
        p = Path(share) / relative_path
        if p.exists():
            return str(p)
    except Exception:
        pass
    ws_p = Path(__file__).resolve().parent.parent / relative_path
    if ws_p.exists():
        return str(ws_p)
    return str(Path(__file__).resolve().parent.parent.parent.parent / relative_path)


def _nav2_bringup(context):
    """Standard Nav2 bringup. Its collision monitor always runs and is the last node before the drive."""
    params_file = LaunchConfiguration("params_file")
    if LaunchConfiguration("safety_gate").perform(context).lower() == "true":
        # Only one node may publish the drive command. With the gate on, that is the gate.
        params_file = RewrittenYaml(
            source_file=params_file,
            param_rewrites={"cmd_vel_out_topic": GATE_INPUT_TOPIC},
        )
    return [
        GroupAction(
            actions=[
                IncludeLaunchDescription(
                    PythonLaunchDescriptionSource(
                        os.path.join(get_package_share_directory("nav2_bringup"), "launch", "bringup_launch.py")
                    ),
                    launch_arguments={
                        "map": LaunchConfiguration("map"),
                        "params_file": params_file,
                        "use_sim_time": LaunchConfiguration("use_sim_time"),
                        "autostart": LaunchConfiguration("autostart"),
                        "namespace": LaunchConfiguration("namespace"),
                        "use_namespace": LaunchConfiguration("use_namespace"),
                    }.items(),
                ),
            ]
        )
    ]


def generate_launch_description() -> LaunchDescription:
    default_map = find_file("maps/warehouse_map.yaml")
    default_params = find_file("config/nav2_params.yaml")

    declare_map = DeclareLaunchArgument("map", default_value=default_map, description="Full path to map yaml file")
    declare_params = DeclareLaunchArgument("params_file", default_value=default_params, description="Path to Nav2 params file")
    declare_sim_time = DeclareLaunchArgument("use_sim_time", default_value="True", description="Use simulation clock")
    declare_autostart = DeclareLaunchArgument("autostart", default_value="True", description="Automatically startup Nav2 stack")
    declare_safety_gate = DeclareLaunchArgument(
        "safety_gate", default_value="False",
        description="Send the collision monitor's output to the safety gate, not to the drive controller"
    )
    declare_namespace = DeclareLaunchArgument(
        "namespace", default_value="",
        description="ROS namespace for this Nav2 stack (multi-robot)"
    )
    declare_use_namespace = DeclareLaunchArgument(
        "use_namespace", default_value="False",
        description="Apply PushROSNamespace to the Nav2 stack (required with namespace)"
    )

    return LaunchDescription([
        declare_map,
        declare_params,
        declare_sim_time,
        declare_autostart,
        declare_safety_gate,
        declare_namespace,
        declare_use_namespace,
        OpaqueFunction(function=_nav2_bringup),
    ])

