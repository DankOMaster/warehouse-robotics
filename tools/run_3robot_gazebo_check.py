#!/usr/bin/env python3
"""Live 3-robot Gazebo Harmonic & Nav2 congestion stress check.

Launches ``warehouse_sim.launch.py fleet:=True third_robot:=True`` against
``worlds/warehouse_3robot_congestion.sdf`` with all three namespaced AMRs:
  * ``amr_01`` (/)      at ``pick_1``      (-7.0,  4.0, yaw=-1.570796)
  * ``amr_02`` (/amr02) at ``pick_2``      (-7.0, -4.0, yaw= 1.570796)
  * ``amr_03`` (/amr03) at ``aisle_s_mid`` ( 0.0, -2.9, yaw= 0.0)

Then connects ``tools/fleet_ros_bridge.py`` over ``facilities/warehouse_3robot_congestion.yaml``,
drives dynamic bypass obstacles via Gazebo bridges, submits three concurrent
cross-aisle + dual-charging-bay transport orders via ``/fleet/submit_order``,
and asserts every order reaches ``COMPLETED`` with live VDA 5050 v3 telemetry
for all three robots.

Requires Linux + ROS 2 Jazzy + Gazebo Harmonic + built ``install/setup.bash``.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from valtoryn_tooling.run_multi_robot_check import (
    EXIT_CHECK_FAILED,
    EXIT_ENV_UNAVAILABLE,
    EXIT_SIM_CRASH,
    EXIT_SUCCESS,
    bash,
    bash_retry,
    service_call,
    sh,
)

ROOT = Path(__file__).resolve().parent.parent


def generate_three_robot_artifacts() -> bool:
    """Generate URDFs for all 3 AMRs, launch templates, and map artifacts."""
    print("[1/5] Generating URDFs (amr_01, amr02, amr03), launch, and map artifacts...")
    cfg = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
    out = ROOT / "generated"
    out.mkdir(parents=True, exist_ok=True)
    steps = [
        [
            sys.executable,
            "tools/gen_urdf.py",
            str(cfg),
            "--backend",
            "gazebo",
            "--params",
            "src/valtoryn_bringup/config/controllers.yaml",
            "--out",
            str(out / "ref-amr-diff-v1_gazebo.urdf"),
        ],
        [
            sys.executable,
            "tools/gen_urdf.py",
            str(cfg),
            "--backend",
            "gazebo",
            "--params",
            "src/valtoryn_bringup/config/controllers_amr02.yaml",
            "--namespace",
            "amr02",
            "--out",
            str(out / "ref-amr02_gazebo.urdf"),
        ],
        [
            sys.executable,
            "tools/gen_urdf.py",
            str(cfg),
            "--backend",
            "gazebo",
            "--params",
            "src/valtoryn_bringup/config/controllers_amr03.yaml",
            "--namespace",
            "amr03",
            "--out",
            str(out / "ref-amr03_gazebo.urdf"),
        ],
        [sys.executable, "tools/gen_launch.py", str(cfg), "--out-dir", str(out)],
        [sys.executable, "tools/gen_map.py"],
    ]
    for cmd in steps:
        res = sh(cmd, timeout=60)
        if res.returncode != 0:
            print(f"ERROR: {' '.join(cmd)}\n{res.stderr}")
            return False
    print("3-robot URDF and map artifacts generated.")
    return True


def wait_three_ready(setup: Path, timeout: float = 240.0) -> tuple[bool, str]:
    """Wait until all 3 NavigateToPose servers and bt_navigator lifecycles are active."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        actions = bash("ros2 action list", setup, timeout=20).stdout
        if (
            "/navigate_to_pose" in actions
            and "/amr02/navigate_to_pose" in actions
            and "/amr03/navigate_to_pose" in actions
        ):
            lc1 = bash("ros2 lifecycle get /bt_navigator", setup, timeout=15).stdout.lower()
            lc2 = bash("ros2 lifecycle get /amr02/bt_navigator", setup, timeout=15).stdout.lower()
            lc3 = bash("ros2 lifecycle get /amr03/bt_navigator", setup, timeout=15).stdout.lower()
            if "active" in lc1 and "active" in lc2 and "active" in lc3:
                time.sleep(2.0)
                return True, "all 3 navigate_to_pose servers active"
        time.sleep(4.0)
    return False, "timed out waiting for all 3 Nav2 stacks to activate"


def nudge_dynamic_obstacle(setup: Path) -> None:
    """Nudge the Gazebo dynamic obstacle sideways on the open east floor, then stop it.

    It is parked beside, not on, the east lane (x=6.0), so Nav2 sees a live obstacle
    near the route without the robot being driven into it.
    """
    move_cmd = (
        "ros2 topic pub --times 4 /model/moving_obstacle/cmd_vel "
        "geometry_msgs/msg/Twist "
        "'{linear: {x: -0.3, y: 0.0, z: 0.0}, angular: {z: 0.0}}' "
        "--rate 4"
    )
    stop_cmd = (
        "ros2 topic pub --once /model/moving_obstacle/cmd_vel "
        "geometry_msgs/msg/Twist "
        "'{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {z: 0.0}}'"
    )
    bash(move_cmd, setup, timeout=15)
    bash(stop_cmd, setup, timeout=10)


def run_three_robot_bridge_orders(
    setup: Path, order_timeout: float = 480.0
) -> tuple[bool, dict]:
    """Run 3 concurrent cross-aisle orders over ROS fleet bridge + validate VDA states."""
    print("[4/5] Starting 3-robot ROS fleet bridge & submitting stress orders...")
    bridge_log = ROOT / "generated" / "fleet_3robot_bridge.log"
    state_file = ROOT / "generated" / "vehicle_states_3robot.json"
    facility_yaml = ROOT / "facilities" / "warehouse_3robot_congestion.yaml"
    bridge_cmd = (
        f"source {setup} && cd {ROOT} && "
        "python3 tools/fleet_ros_bridge.py "
        f"--facility {facility_yaml} "
        "--robot amr_01:pick_1:/ "
        "--robot amr_02:pick_2:/amr02 "
        "--robot amr_03:aisle_s_mid:/amr03 "
        f"--state-out {state_file}"
    )
    with open(bridge_log, "w", encoding="utf-8") as bf:
        bridge = subprocess.Popen(
            bridge_cmd,
            shell=True,
            executable="/bin/bash",
            stdout=bf,
            stderr=subprocess.STDOUT,
        )

    summary: dict = {"orders": {}, "telemetry": {}, "bridge_log": str(bridge_log)}
    try:
        deadline = time.time() + 60.0
        while time.time() < deadline:
            if "/fleet/submit_order" in bash("ros2 service list", setup, 20).stdout:
                break
            time.sleep(2.0)
        else:
            print("  [FAIL] 3-robot fleet bridge services never appeared")
            return False, summary

        nudge_dynamic_obstacle(setup)

        orders = [
            ("gz3-order-1", "wms:gz3:1", "pick_1", "drop_2", 5),
            ("gz3-order-2", "wms:gz3:2", "pick_2", "drop_1", 3),
            ("gz3-order-3", "wms:gz3:3", "aisle_s_mid", "charge_east", 1),
        ]
        for order_id, key, pickup, dropoff, prio in orders:
            req = (
                "{"
                f"order_id: '{order_id}', idempotency_key: '{key}', "
                "task_type: 'move_pallet', "
                "required_capabilities: ['navigation.autonomous', 'traffic.route_following'], "
                f"pickup_node: '{pickup}', dropoff_node: '{dropoff}', "
                f"require_verified: true, priority: {prio}"
                "}"
            )
            submit = bash_retry(
                f"ros2 service call /fleet/submit_order valtoryn_interfaces/srv/SubmitOrder '{req}'",
                setup,
                timeout=30.0,
                attempts=3,
                ok=lambda r: r.returncode == 0
                and ("accepted: true" in r.stdout.lower() or "accepted=true" in r.stdout.lower()),
            )
            print(f"  [fleet] submit {order_id}: {(submit.stdout + submit.stderr).strip()[-140:]}")

        end = time.time() + order_timeout
        pending = {o[0] for o in orders}
        terminal: dict[str, str] = {}
        while pending and time.time() < end:
            for order_id in list(pending):
                out = service_call(
                    setup,
                    "/fleet/order_status",
                    "valtoryn_interfaces/srv/GetOrderStatus",
                    f"{{order_id: '{order_id}'}}",
                )
                m = re.search(r"state[=:]\s*'?([A-Z_]+)'?", out)
                st = m.group(1) if m else ""
                if st in ("COMPLETED", "FAILED", "REJECTED", "CANCELLED"):
                    pending.discard(order_id)
                    terminal[order_id] = st
                    print(f"  [{'PASS' if st == 'COMPLETED' else 'FAIL'}] {order_id}: {st}")
            if pending:
                time.sleep(5.0)
        for oid in pending:
            terminal[oid] = "TIMEOUT"
            print(f"  [FAIL] {oid}: timed out")
        summary["orders"] = terminal
        orders_ok = all(terminal.get(o[0]) == "COMPLETED" for o in orders)

        telemetry_ok = True
        try:
            states = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"  [FAIL] cannot read {state_file}: {exc}")
            return False, summary

        for rid in ("amr_01", "amr_02", "amr_03"):
            doc = states.get(rid, {})
            soc = (doc.get("powerSupply") or {}).get("stateOfCharge")
            good = (
                doc.get("version") == "3.0.0"
                and "nodeStates" in doc
                and isinstance(soc, (int, float))
                and soc < 95.0
            )
            telemetry_ok = telemetry_ok and good
            summary["telemetry"][rid] = {"stateOfCharge": soc, "ok": good}
            print(f"  [{'PASS' if good else 'FAIL'}] telemetry {rid}: stateOfCharge={soc}")

        return orders_ok and telemetry_ok, summary
    finally:
        if bridge.poll() is None:
            bridge.terminate()
            try:
                bridge.wait(timeout=10)
            except subprocess.TimeoutExpired:
                bridge.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--order-timeout", type=int, default=480)
    args = parser.parse_args(argv)

    prereqs = {
        "linux": sys.platform.startswith("linux"),
        "ros2": shutil.which("ros2") is not None,
        "gz": shutil.which("gz") is not None,
        "colcon": shutil.which("colcon") is not None,
    }
    print("Preflight:", {k: ("OK" if v else "MISSING") for k, v in prereqs.items()})
    if not all(prereqs.values()):
        print("Missing prerequisites; run inside ROS 2 Jazzy + Gazebo Harmonic container.")
        return EXIT_ENV_UNAVAILABLE

    setup = ROOT / "install" / "setup.bash"
    if not setup.exists():
        setup = ROOT / "install" / "setup.sh"
    if not setup.exists():
        print("Workspace not built (install/setup.bash missing).")
        return EXIT_ENV_UNAVAILABLE

    if not generate_three_robot_artifacts():
        return EXIT_SIM_CRASH

    gen = ROOT / "generated"
    sim_log = gen / "fleet_3robot_sim.log"
    report_path = gen / "gazebo_3robot_report.json"
    world_path = ROOT / "worlds" / "warehouse_3robot_congestion.sdf"
    launch_cmd = (
        f"source {setup} && "
        "ros2 launch valtoryn_bringup warehouse_sim.launch.py "
        f"headless:=True fleet:=True third_robot:=True "
        f"world:={world_path} "
        f"urdf_path:={gen / 'ref-amr-diff-v1_gazebo.urdf'} "
        f"robot2_urdf_path:={gen / 'ref-amr02_gazebo.urdf'} "
        f"robot3_urdf_path:={gen / 'ref-amr03_gazebo.urdf'} "
        "robot3_x_pose:=0.0 robot3_y_pose:=-2.9 robot3_yaw:=0.0"
    )
    print("[2/5] Launching 3-robot Gazebo Harmonic & Nav2 stack...")
    with open(sim_log, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            launch_cmd,
            shell=True,
            executable="/bin/bash",
            stdout=lf,
            stderr=subprocess.STDOUT,
        )

    try:
        ok_ready, ready_msg = wait_three_ready(setup, timeout=float(args.timeout))
        print(f"Readiness: {ready_msg}")
        if not ok_ready:
            return EXIT_CHECK_FAILED

        print("[3/5] Verifying 3x LiDAR scans and disjoint TF chains...")
        scan1 = bash_retry("timeout 10 ros2 topic echo --once /scan --field ranges", setup, 20)
        scan2 = bash_retry("timeout 10 ros2 topic echo --once /amr02/scan --field ranges", setup, 20)
        scan3 = bash_retry("timeout 10 ros2 topic echo --once /amr03/scan --field ranges", setup, 20)
        tf2 = bash_retry(
            "timeout 10 ros2 run tf2_ros tf2_echo amr02_odom amr02_base_link",
            setup,
            20,
            ok=lambda r: "Translation" in (r.stdout + r.stderr),
        )
        tf3 = bash_retry(
            "timeout 10 ros2 run tf2_ros tf2_echo amr03_odom amr03_base_link",
            setup,
            20,
            ok=lambda r: "Translation" in (r.stdout + r.stderr),
        )
        checks = {
            "robot1 /scan": bool(scan1.stdout.strip()),
            "robot2 /amr02/scan": bool(scan2.stdout.strip()),
            "robot3 /amr03/scan": bool(scan3.stdout.strip()),
            "amr02 TF chain": "Translation" in (tf2.stdout + tf2.stderr),
            "amr03 TF chain": "Translation" in (tf3.stdout + tf3.stderr),
        }
        for name, passed in checks.items():
            print(f"  [{'PASS' if passed else 'FAIL'}] {name}")

        fleet_ok, summary = run_three_robot_bridge_orders(
            setup, order_timeout=float(args.order_timeout)
        )

        print("[5/5] Writing Gazebo 3-robot report...")
        all_ok = all(checks.values()) and fleet_ok
        report = {
            "scenario": "gazebo_3robot_congestion_live",
            "world": str(world_path.relative_to(ROOT)),
            "checks": checks,
            **summary,
            "passed": all_ok,
        }
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Report written to {report_path}")
        if not all_ok:
            for label, lpath in (
                ("bridge", Path(summary.get("bridge_log", ""))),
                ("sim", sim_log),
            ):
                if lpath.is_file():
                    tail = lpath.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
                    for line in tail:
                        print(f"  {label}| {line}")
        return EXIT_SUCCESS if all_ok else EXIT_CHECK_FAILED
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        for pat in ("gz sim", "ros_gz_bridge", "nav2_container", "robot_state_publisher"):
            subprocess.run(["pkill", "-9", "-f", pat], capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
