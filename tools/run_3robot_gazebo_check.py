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
import math
import os
import re
import shutil
import signal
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

SAFETY_MIN_SEPARATION_M = 0.55
WORLD_POSE_TOPIC = "/world/warehouse_3robot_congestion/pose/info"
GZ_ROBOT_MODELS = {
    "amr_01": "valtoryn_ref_amr",
    "amr_02": "valtoryn_ref_amr_02",
    "amr_03": "valtoryn_ref_amr_03",
}


def parse_gz_robot_poses(text: str) -> dict[str, tuple[float, float]]:
    """Extract (x, y) base-link positions for the 3 AMRs from ``gz topic`` output."""
    model_to_id = {model: rid for rid, model in GZ_ROBOT_MODELS.items()}
    poses: dict[str, tuple[float, float]] = {}
    # Match each pose { ... name: "..." ... position { x: ... y: ... } ... } entry.
    for block in re.split(r"(?=pose\s*\{)", text):
        m_name = re.search(r'\bname:\s*"([^"]+)"', block)
        if not m_name:
            continue
        rid = model_to_id.get(m_name.group(1))
        if rid is None:
            continue
        m_pos = re.search(
            r"position\s*\{[^}]*\bx:\s*([-+0-9.eE]+)[^}]*\by:\s*([-+0-9.eE]+)",
            block,
            re.S,
        )
        if m_pos:
            poses[rid] = (float(m_pos.group(1)), float(m_pos.group(2)))
    return poses


def min_pairwise_distance(poses: dict[str, tuple[float, float]]) -> tuple[float | None, tuple[str, str] | None]:
    """Return the closest 2D Euclidean distance and pair across reported robot poses."""
    ids = sorted(poses)
    best_dist: float | None = None
    best_pair: tuple[str, str] | None = None
    for i, a in enumerate(ids):
        xa, ya = poses[a]
        for b in ids[i + 1 :]:
            xb, yb = poses[b]
            d = math.hypot(xa - xb, ya - yb)
            if best_dist is None or d < best_dist:
                best_dist = d
                best_pair = (a, b)
    return best_dist, best_pair


def _stop_process_cleanly(
    proc: subprocess.Popen,
    *,
    sig: int,
    timeout: float,
    label: str,
) -> int | None:
    """Signal a process cleanly and return its final exit code."""
    if proc.poll() is not None:
        return proc.returncode
    try:
        proc.send_signal(sig)
    except OSError:
        pass
    try:
        rc = proc.wait(timeout=timeout)
        print(f"  [teardown] {label} exited cleanly with code {rc}")
        return rc
    except subprocess.TimeoutExpired:
        print(f"  [teardown] {label} did not exit after {timeout:g}s; terminating...")
        if hasattr(os, "killpg"):
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except OSError:
                proc.terminate()
        else:
            proc.terminate()
        try:
            return proc.wait(timeout=8.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            return proc.wait(timeout=5.0)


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
    setup: Path,
    order_timeout: float = 900.0,
    min_separation: float = SAFETY_MIN_SEPARATION_M,
) -> tuple[bool, dict]:
    """Run 3 concurrent cross-aisle orders over ROS fleet bridge + validate VDA/physics."""
    print("[4/5] Starting 3-robot ROS fleet bridge & submitting stress orders...")
    bridge_log = ROOT / "generated" / "fleet_3robot_bridge.log"
    state_file = ROOT / "generated" / "vehicle_states_3robot.json"
    metrics_file = ROOT / "generated" / "fleet_3robot_metrics.json"
    metrics_file.unlink(missing_ok=True)
    facility_yaml = ROOT / "facilities" / "warehouse_3robot_congestion.yaml"
    bridge_cmd = (
        f"source {setup} && cd {ROOT} && "
        "exec python3 tools/fleet_ros_bridge.py "
        f"--facility {facility_yaml} "
        "--robot amr_01:pick_1:/:-1.570796 "
        "--robot amr_02:pick_2:/amr02:1.570796 "
        "--robot amr_03:aisle_s_mid:/amr03:0.0 "
        "--use-sim-time "
        f"--min-separation {min_separation:g} "
        f"--state-out {state_file} "
        f"--metrics-out {metrics_file}"
    )
    with open(bridge_log, "w", encoding="utf-8") as bf:
        bridge = subprocess.Popen(
            bridge_cmd,
            shell=True,
            executable="/bin/bash",
            stdout=bf,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    summary: dict = {
        "orders": {},
        "telemetry": {},
        "separation": {},
        "deadlock_recovery": {},
        "sim_time": {},
        "teardown": {},
        "bridge_log": str(bridge_log),
    }
    bridge_rc: int | None = None
    try:
        deadline = time.time() + 60.0
        while time.time() < deadline:
            if "/fleet/submit_order" in bash("ros2 service list", setup, 20).stdout:
                break
            time.sleep(2.0)
        else:
            print("  [FAIL] 3-robot fleet bridge services never appeared")
            return False, summary

        # Confirm bridge subscribes to /clock and runs with use_sim_time=True
        bridge_sim_param = bash_retry(
            "ros2 param get /fleet_bridge use_sim_time",
            setup,
            15,
            attempts=2,
            ok=lambda r: "true" in r.stdout.lower(),
        ).stdout
        print(f"  [clock] /fleet_bridge {bridge_sim_param.strip()}")

        nudge_dynamic_obstacle(setup)

        orders = [
            ("gz3-order-1", "wms:gz3:1", "pick_1", "drop_2", 5),
            ("gz3-order-2", "wms:gz3:2", "pick_2", "drop_1", 3),
            ("gz3-order-3", "wms:gz3:3", "aisle_s_mid", "charge_west", 1),
        ]
        for idx, (order_id, key, pickup, dropoff, prio) in enumerate(orders):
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
            # Allow coordinator tick to issue amr_03 siding yield for gz3-order-2 before order-3 arrives.
            if idx == 1:
                time.sleep(2.0)

        end = time.time() + order_timeout
        pending = {o[0] for o in orders}
        terminal: dict[str, str] = {}
        min_gz_sep: float | None = None
        min_gz_pair: tuple[str, str] | None = None
        gz_samples = 0
        poll_iter = 0
        t_orders_start = time.time()
        last_progress_log = t_orders_start
        while pending and time.time() < end:
            if poll_iter % 3 == 0:
                gz_pose_res = sh(
                    f"timeout 2 gz topic -e -n 1 -t {WORLD_POSE_TOPIC}",
                    timeout=4.0,
                )
                gz_poses = parse_gz_robot_poses(gz_pose_res.stdout)
                if len(gz_poses) >= 2:
                    gz_samples += 1
                    d, pair = min_pairwise_distance(gz_poses)
                    if d is not None and (min_gz_sep is None or d < min_gz_sep):
                        min_gz_sep = round(d, 4)
                        min_gz_pair = pair
            poll_iter += 1
            order_states: dict[str, str] = {}
            for order_id in list(pending):
                out = service_call(
                    setup,
                    "/fleet/order_status",
                    "valtoryn_interfaces/srv/GetOrderStatus",
                    f"{{order_id: '{order_id}'}}",
                )
                m = re.search(r"state[=:]\s*'?([A-Z_]+)'?", out)
                st = m.group(1) if m else ""
                order_states[order_id] = st or "?"
                if st in ("COMPLETED", "FAILED", "REJECTED", "CANCELLED"):
                    pending.discard(order_id)
                    terminal[order_id] = st
                    print(f"  [{'PASS' if st == 'COMPLETED' else 'FAIL'}] {order_id}: {st}")
            now_wall = time.time()
            if pending and now_wall - last_progress_log >= 30.0:
                elapsed = int(now_wall - t_orders_start)
                print(
                    f"  [wait {elapsed}s] pending={order_states} "
                    f"gz_min={min_gz_sep}m ({gz_samples} samples)"
                )
                last_progress_log = now_wall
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

        metrics: dict = {}
        try:
            metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"  [FAIL] cannot read {metrics_file}: {exc}")
            return False, summary

        bridge_min_sep = metrics.get("min_separation_m")
        candidates = [d for d in (min_gz_sep, bridge_min_sep) if isinstance(d, (int, float))]
        overall_min_sep = min(candidates) if candidates else None
        separation_ok = (
            overall_min_sep is not None
            and overall_min_sep >= min_separation
            and not metrics.get("collision_detected", False)
            and (gz_samples > 0 or int(metrics.get("separation_samples", 0)) > 0)
        )
        summary["separation"] = {
            "threshold_m": min_separation,
            "gz_min_m": min_gz_sep,
            "gz_min_pair": list(min_gz_pair or ()),
            "gz_samples": gz_samples,
            "bridge_min_m": bridge_min_sep,
            "bridge_min_pair": metrics.get("min_separation_pair", []),
            "overall_min_m": overall_min_sep,
            "collision_detected": bool(metrics.get("collision_detected", False)),
            "ok": separation_ok,
        }
        print(
            f"  [{'PASS' if separation_ok else 'FAIL'}] separation: "
            f"min={overall_min_sep}m (gz={min_gz_sep}m/{gz_samples} samples, "
            f"bridge={bridge_min_sep}m) >= {min_separation}m"
        )

        yield_actions = [
            a
            for a in metrics.get("deadlock_actions", ())
            if a.get("action") in ("yield_to_siding", "break_cycle_yield")
        ]
        yield_ok = len(yield_actions) >= 1
        summary["deadlock_recovery"] = {
            "yield_count": len(yield_actions),
            "actions": yield_actions,
            "ok": yield_ok,
        }
        print(f"  [{'PASS' if yield_ok else 'FAIL'}] deadlock yield under physics: count={len(yield_actions)}")

        clock_ok = (
            bool(metrics.get("use_sim_time"))
            and int(metrics.get("clock_msgs", 0)) > 0
            and ("true" in bridge_sim_param.lower() or not bridge_sim_param.strip())
        )
        summary["sim_time"] = {
            "use_sim_time": bool(metrics.get("use_sim_time")),
            "clock_msgs": int(metrics.get("clock_msgs", 0)),
            "sim_time_s": metrics.get("sim_time_s"),
            "ok": clock_ok,
        }
        print(f"  [{'PASS' if clock_ok else 'FAIL'}] sim /clock sync: clock_msgs={metrics.get('clock_msgs', 0)}")

        return (
            orders_ok and telemetry_ok and separation_ok and yield_ok and clock_ok,
            summary,
        )
    finally:
        bridge_rc = _stop_process_cleanly(
            bridge, sig=signal.SIGTERM, timeout=15.0, label="fleet_ros_bridge"
        )
        summary["teardown"]["bridge_exit_code"] = bridge_rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--order-timeout", type=int, default=900)
    parser.add_argument("--min-separation", type=float, default=SAFETY_MIN_SEPARATION_M)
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
        "exec ros2 launch valtoryn_bringup warehouse_sim.launch.py "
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
            start_new_session=True,
        )

    sim_rc: int | None = None
    all_ok = False
    summary: dict = {"teardown": {}}
    checks: dict[str, bool] = {}
    try:
        ok_ready, ready_msg = wait_three_ready(setup, timeout=float(args.timeout))
        print(f"Readiness: {ready_msg}")
        if not ok_ready:
            return EXIT_CHECK_FAILED

        print("[3/5] Verifying /clock, use_sim_time, 3x LiDAR/costmaps, and TF chains...")
        clk = bash_retry("timeout 10 ros2 topic echo --once /clock", setup, 15)
        scan1 = bash_retry("timeout 10 ros2 topic echo --once /scan --field ranges", setup, 20)
        scan2 = bash_retry("timeout 10 ros2 topic echo --once /amr02/scan --field ranges", setup, 20)
        scan3 = bash_retry("timeout 10 ros2 topic echo --once /amr03/scan --field ranges", setup, 20)
        cm1 = bash_retry("timeout 10 ros2 topic echo --once /local_costmap/costmap_raw --field metadata", setup, 20)
        cm2 = bash_retry("timeout 10 ros2 topic echo --once /amr02/local_costmap/costmap_raw --field metadata", setup, 20)
        cm3 = bash_retry("timeout 10 ros2 topic echo --once /amr03/local_costmap/costmap_raw --field metadata", setup, 20)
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
        sim_time_nodes = (
            "/controller_server",
            "/amr02/controller_server",
            "/amr03/controller_server",
            "/planner_server",
            "/amr02/planner_server",
            "/amr03/planner_server",
            "/amcl",
            "/amr02/amcl",
            "/amr03/amcl",
        )
        sim_time_ok = all(
            "true"
            in bash_retry(
                f"ros2 param get {node} use_sim_time",
                setup,
                10,
                attempts=2,
                ok=lambda r: "true" in r.stdout.lower(),
            ).stdout.lower()
            for node in sim_time_nodes
        )
        checks = {
            "/clock active": bool(clk.stdout.strip()),
            "nav2 use_sim_time=true": sim_time_ok,
            "robot1 /scan": bool(scan1.stdout.strip()),
            "robot2 /amr02/scan": bool(scan2.stdout.strip()),
            "robot3 /amr03/scan": bool(scan3.stdout.strip()),
            "robot1 local_costmap": bool(cm1.stdout.strip()),
            "robot2 local_costmap": bool(cm2.stdout.strip()),
            "robot3 local_costmap": bool(cm3.stdout.strip()),
            "amr02 TF chain": "Translation" in (tf2.stdout + tf2.stderr),
            "amr03 TF chain": "Translation" in (tf3.stdout + tf3.stderr),
        }
        for name, passed in checks.items():
            print(f"  [{'PASS' if passed else 'FAIL'}] {name}")

        fleet_ok, summary = run_three_robot_bridge_orders(
            setup,
            order_timeout=float(args.order_timeout),
            min_separation=float(args.min_separation),
        )
        all_ok = all(checks.values()) and fleet_ok
    finally:
        sig = getattr(signal, "SIGINT", signal.SIGTERM)
        sim_rc = _stop_process_cleanly(
            proc, sig=sig, timeout=30.0, label="warehouse_sim launch"
        )
        time.sleep(1.0)
        cleanup_pats = ("gz sim", "ros_gz_bridge", "nav2_container", "robot_state_publisher", "fleet_ros_bridge")
        for pat in cleanup_pats:
            pg = sh(["pgrep", "-f", pat], timeout=5.0)
            if pg.returncode == 0 and pg.stdout.strip():
                sh(["pkill", "-TERM", "-f", pat], timeout=5.0)
        time.sleep(1.5)
        stray = []
        for pat in cleanup_pats:
            pg = sh(["pgrep", "-f", pat], timeout=5.0)
            if pg.returncode == 0 and pg.stdout.strip():
                stray.append(pat)
                sh(["pkill", "-9", "-f", pat], timeout=5.0)

    bridge_rc = summary.get("teardown", {}).get("bridge_exit_code")
    sigint_code = getattr(signal, "SIGINT", 2)
    clean_sim_rc = sim_rc in (0, -sigint_code, 130)
    clean_teardown = (bridge_rc == 0) and clean_sim_rc and not stray
    summary.setdefault("teardown", {}).update(
        {
            "sim_exit_code": sim_rc,
            "stray_processes": stray,
            "clean_teardown": clean_teardown,
        }
    )
    print(
        f"  [{'PASS' if clean_teardown else 'FAIL'}] clean process teardown: "
        f"bridge_rc={bridge_rc}, sim_rc={sim_rc}, stray={stray}"
    )

    print("[5/5] Writing Gazebo 3-robot report...")
    final_ok = all_ok and clean_teardown
    report = {
        "scenario": "gazebo_3robot_congestion_live",
        "world": str(world_path.relative_to(ROOT)),
        "checks": checks,
        **summary,
        "passed": final_ok,
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Report written to {report_path}")
    if not final_ok:
        for label, lpath in (
            ("bridge", Path(summary.get("bridge_log", ""))),
            ("sim", sim_log),
        ):
            if lpath.is_file():
                tail = lpath.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
                for line in tail:
                    print(f"  {label}| {line}")
    return EXIT_SUCCESS if final_ok else EXIT_CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
