#!/usr/bin/env python3
"""Simulation bringup launch for Valtoryn Reference AMR in Gazebo Harmonic.

Launches:
  1. Gazebo Harmonic with worlds/warehouse.sdf (headless or GUI)
  2. Robot model spawn via ros_gz_sim create
  3. robot_state_publisher
  4. ros_gz_bridge (/clock, /scan)
  5. Controller spawners (joint_state_broadcaster, diff_drive_controller)
"""
from __future__ import annotations

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
    OpaqueFunction,
    RegisterEventHandler,
)
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def find_file(relative_path: str) -> str:
    # Look in package share first, then source workspace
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
    root_p = Path(__file__).resolve().parent.parent.parent.parent / relative_path
    return str(root_p)


def find_generated(filename: str) -> str:
    # generated/ is a build artifact at the repository root and is not
    # installed into the share space, so walk up from this file (which may
    # live under install/.../share/) until a generated/ dir contains it.
    for base in Path(__file__).resolve().parents:
        cand = base / "generated" / filename
        if cand.exists():
            return str(cand)
    return str(Path(__file__).resolve().parents[3] / "generated" / filename)


def _read_urdf(path: str, requested: str = "", ns: str = "") -> str:
    if not os.path.exists(path):
        tried = f"{requested} (and {path})" if requested and requested != path else path
        extra = f" --namespace {ns} --params src/valtoryn_bringup/config/controllers_{ns}.yaml" if ns else ""
        raise RuntimeError(
            f"Missing URDF file: {tried}. "
            "Generate it with: python tools/gen_urdf.py "
            f"config/robots/ref-amr-diff-v1.yaml --backend gazebo{extra} --out {path}"
        )
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def launch_setup(context, *args, **kwargs):
    headless = LaunchConfiguration("headless").perform(context).lower() == "true"
    x_pose = LaunchConfiguration("x_pose").perform(context)
    y_pose = LaunchConfiguration("y_pose").perform(context)
    z_pose = LaunchConfiguration("z_pose").perform(context)
    yaw = LaunchConfiguration("yaw").perform(context)
    world_path = LaunchConfiguration("world").perform(context)

    # Resolve world path if not absolute
    if not os.path.isabs(world_path):
        world_path = find_file(world_path)

    # URDF generation or load
    requested_urdf = LaunchConfiguration("urdf_path").perform(context)
    urdf_path = requested_urdf
    if not urdf_path or not os.path.exists(urdf_path):
        # Fall back to generated or default location
        candidate = find_generated("ref-amr-diff-v1_gazebo.urdf")
        if os.path.exists(candidate):
            urdf_path = candidate
        else:
            urdf_path = find_generated("spike_robot.urdf")

    robot_description = _read_urdf(urdf_path, requested=requested_urdf)

    # 1. Gazebo Harmonic Launch
    gz_args = f"-r {world_path}"
    if headless:
        gz_args = f"-s -r {world_path}"

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("ros_gz_sim"), "launch", "gz_sim.launch.py")
        ),
        launch_arguments={"gz_args": gz_args}.items(),
    )

    # 2. Spawn AMR model in Gazebo
    spawn_robot = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name", "valtoryn_ref_amr",
            "-string", robot_description,
            "-x", x_pose,
            "-y", y_pose,
            "-z", z_pose,
            "-Y", yaw,
        ],
        output="screen",
    )

    # 3. Robot State Publisher
    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{
            "robot_description": robot_description,
            "use_sim_time": True,
        }],
        output="screen",
    )

    # 4. ROS-Gazebo Parameter Bridge (/clock, /scan, dynamic obstacles cmd_vel)
    gz_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
            "/model/moving_obstacle/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
            "/model/dynamic_obstacle_bypass/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )

    # 5. Controller Spawners
    spawner_jsb = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager", "/controller_manager",
            "--controller-manager-timeout", "30",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )

    spawner_ddc = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "diff_drive_controller",
            "--controller-manager", "/controller_manager",
            "--controller-manager-timeout", "30",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )

    # Launch diff drive controller after joint state broadcaster
    delayed_ddc = RegisterEventHandler(
        OnProcessExit(
            target_action=spawner_jsb,
            on_exit=[spawner_ddc],
        )
    )

    actions = [
        gz_sim,
        spawn_robot,
        robot_state_publisher,
        gz_bridge,
        spawner_jsb,
        delayed_ddc,
    ]

    actions += _safety_gate_actions("")

    # Optional second and third namespaced robots (multi-robot fleet simulation).
    extra_robots = [
        ("second_robot", "robot2", "amr02", "valtoryn_ref_amr_02", "ref-amr02_gazebo.urdf"),
        ("third_robot", "robot3", "amr03", "valtoryn_ref_amr_03", "ref-amr03_gazebo.urdf"),
    ]
    for flag_arg, prefix, ns, model_name, default_urdf in extra_robots:
        if LaunchConfiguration(flag_arg).perform(context).lower() == "true":
            actions += _build_extra_robot_actions(
                context, prefix, ns, model_name, default_urdf
            )
            actions += _safety_gate_actions(ns)

    return actions


def _safety_gate_actions(ns: str) -> list:
    """Safety gate for the robot in namespace ``ns`` (issue #88), started only with ``safety_gate:=True``.

    Off by default: simulation has no safety domain, and without a SafetyStatus
    source the gate holds the robot at zero velocity. The group is scoped so that
    ``namespace`` does not reach the Nav2 launch files included afterwards.
    """
    return [
        GroupAction(
            actions=[
                IncludeLaunchDescription(
                    PythonLaunchDescriptionSource(
                        os.path.join(
                            get_package_share_directory("valtoryn_bringup"),
                            "launch",
                            "safety_gate.launch.py",
                        )
                    ),
                    launch_arguments={
                        "namespace": ns,
                        "use_sim_time": "True",
                        # Simulation has no safety domain, so the gate is fed by a
                        # clearly labelled simulated source. Never use it on hardware.
                        "simulated_status": "True",
                    }.items(),
                )
            ],
            condition=IfCondition(LaunchConfiguration("safety_gate")),
        )
    ]


def _build_extra_robot_actions(
    context,
    prefix: str,
    ns: str,
    model_name: str,
    default_urdf_name: str,
) -> list:
    """Build Gazebo spawn, RSP, scan bridge, controllers and TF relay for a namespaced AMR."""
    requested_urdf = LaunchConfiguration(f"{prefix}_urdf_path").perform(context)
    urdf_path = requested_urdf
    if not urdf_path or not os.path.exists(urdf_path):
        urdf_path = find_generated(default_urdf_name)
    robot_description = _read_urdf(urdf_path, requested=requested_urdf, ns=ns)

    x = LaunchConfiguration(f"{prefix}_x_pose").perform(context)
    y = LaunchConfiguration(f"{prefix}_y_pose").perform(context)
    z = LaunchConfiguration(f"{prefix}_z_pose").perform(context)
    yaw = LaunchConfiguration(f"{prefix}_yaw").perform(context)

    spawn = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name", model_name,
            "-string", robot_description,
            "-x", x, "-y", y, "-z", z, "-Y", yaw,
        ],
        output="screen",
    )
    rsp = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{
            "robot_description": robot_description,
            "use_sim_time": True,
        }],
        remappings=[
            ("joint_states", f"/{ns}/joint_states"),
            ("robot_description", f"/{ns}/robot_description"),
            ("tf", f"/{ns}/tf"),
            ("tf_static", f"/{ns}/tf_static"),
        ],
        output="screen",
    )
    bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            f"/{ns}/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )
    spawner_jsb = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager", f"/{ns}/controller_manager",
            "--controller-manager-timeout", "30",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )
    spawner_ddc = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "diff_drive_controller",
            "--controller-manager", f"/{ns}/controller_manager",
            "--controller-manager-timeout", "30",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )
    delayed_ddc = RegisterEventHandler(
        OnProcessExit(
            target_action=spawner_jsb,
            on_exit=[spawner_ddc],
        )
    )
    tf_relay = Node(
        package="topic_tools",
        executable="relay",
        arguments=[
            "/tf", f"/{ns}/tf",
            "--qos-reliability", "reliable",
            "--qos-durability", "volatile",
            "--qos-history", "keep_last",
            "--qos-depth", "100",
        ],
        parameters=[{"use_sim_time": True}],
        output="screen",
    )
    return [spawn, rsp, bridge, spawner_jsb, delayed_ddc, tf_relay]


def generate_launch_description() -> LaunchDescription:
    default_world = find_file("worlds/warehouse.sdf")

    return LaunchDescription([
        DeclareLaunchArgument("headless", default_value="True", description="Run Gazebo headlessly (-s)"),
        DeclareLaunchArgument("world", default_value=default_world, description="Path to warehouse SDF world"),
        DeclareLaunchArgument("x_pose", default_value="-7.0", description="Spawn X coordinate (meters)"),
        DeclareLaunchArgument("y_pose", default_value="4.0", description="Spawn Y coordinate (meters)"),
        DeclareLaunchArgument("z_pose", default_value="0.10", description="Spawn Z coordinate (meters)"),
        DeclareLaunchArgument("yaw", default_value="-1.570796", description="Spawn Yaw orientation (radians)"),
        DeclareLaunchArgument("urdf_path", default_value="", description="Path to generated URDF description"),
        DeclareLaunchArgument(
            "safety_gate",
            default_value="False",
            description="Start the safety monitor and fail-closed velocity gate (needs a SafetyStatus source)",
        ),
        DeclareLaunchArgument("second_robot", default_value="False", description="Spawn a second namespaced AMR"),
        DeclareLaunchArgument("robot2_urdf_path", default_value="", description="Path to namespaced URDF for robot 2"),
        DeclareLaunchArgument("robot2_x_pose", default_value="-7.0", description="Robot 2 spawn X"),
        DeclareLaunchArgument("robot2_y_pose", default_value="-4.0", description="Robot 2 spawn Y"),
        DeclareLaunchArgument("robot2_z_pose", default_value="0.10", description="Robot 2 spawn Z"),
        DeclareLaunchArgument("robot2_yaw", default_value="1.570796", description="Robot 2 spawn yaw"),
        DeclareLaunchArgument("third_robot", default_value="False", description="Spawn a third namespaced AMR (amr03)"),
        DeclareLaunchArgument("robot3_urdf_path", default_value="", description="Path to namespaced URDF for robot 3"),
        DeclareLaunchArgument("robot3_x_pose", default_value="0.0", description="Robot 3 spawn X"),
        DeclareLaunchArgument("robot3_y_pose", default_value="-2.9", description="Robot 3 spawn Y"),
        DeclareLaunchArgument("robot3_z_pose", default_value="0.10", description="Robot 3 spawn Z"),
        DeclareLaunchArgument("robot3_yaw", default_value="0.0", description="Robot 3 spawn yaw"),
        OpaqueFunction(function=launch_setup),
    ])

