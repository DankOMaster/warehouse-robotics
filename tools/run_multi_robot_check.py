#!/usr/bin/env python3
"""Multi-robot Gazebo Harmonic verification: two namespaced AMRs, two Nav2 stacks.

Launches ``warehouse_sim.launch.py fleet:=True`` (one Gazebo world, two spawned
AMRs, per-robot gz_ros2_control/controller_manager/Nav2 namespaces), then checks:

  1. ``/navigate_to_pose`` and ``/amr02/navigate_to_pose`` action servers active
  2. ``/scan`` and ``/amr02/scan`` both publishing
  3. ``amr02_odom -> amr02_base_link`` TF chain exists (disjoint from robot 1)
  4. Each robot's drive command topic has exactly one publisher: its collision
     monitor, or with ``--safety-gate`` its safety gate
  5. One navigation goal per robot reaches its target (action SUCCEEDED)

This is a *simulation* check of the fleet bring-up path — not physical
validation. Requires the same Linux/ROS 2 Jazzy + Gazebo Harmonic host as
``run_scenarios.py``.

Usage:
  python3 tools/run_multi_robot_check.py [--timeout SEC] [--safety-gate]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

EXIT_SUCCESS = 0
EXIT_ENV_UNAVAILABLE = 2
EXIT_SIM_CRASH = 3
EXIT_CHECK_FAILED = 4


# Only a shell can source the workspace. The script is constant; the setup file and the
# command arrive as separate arguments, so nothing in them is read as shell code.
_WITH_SETUP = '_ros_command=("$@"); set --; source "${_ros_command[0]}" && exec "${_ros_command[@]:1}"'


def ros_command(setup: Path, *argv: object) -> list[str]:
    """The argument list that runs ``argv`` in the sourced ROS workspace."""
    return ["/bin/bash", "-c", _WITH_SETUP, "bash", str(setup), *map(str, argv)]


def sh(cmd: list[str], timeout: float = 30.0) -> subprocess.CompletedProcess:
    """Run a command; a timeout is returned as ``returncode=124``, never raised.

    A slow ``ros2`` CLI start under CI load must not abort the whole check
    with a traceback (issue #137): callers decide what an empty/failed result
    means."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        def _text(value) -> str:
            if value is None:
                return ""
            return value.decode(errors="replace") if isinstance(value, bytes) else value

        return subprocess.CompletedProcess(
            cmd, 124, _text(exc.stdout),
            _text(exc.stderr) + f"[timed out after {timeout:g} s]",
        )


def bash(command: str | list[str], setup: Path, timeout: float = 30.0) -> subprocess.CompletedProcess:
    """Run one command in the sourced workspace. A string is split into words, not run by a shell."""
    argv = shlex.split(command) if isinstance(command, str) else command
    return sh(ros_command(setup, *argv), timeout=timeout)


def bash_retry(
    command: str | list[str],
    setup: Path,
    timeout: float = 30.0,
    attempts: int = 3,
    ok=lambda result: bool(result.stdout.strip()),
) -> subprocess.CompletedProcess:
    """Retry a data-availability probe a bounded number of times.

    A genuinely missing topic still fails after ``attempts`` tries; only a
    one-off slow CLI start is absorbed."""
    result = bash(command, setup, timeout)
    for _ in range(attempts - 1):
        if ok(result):
            break
        time.sleep(2.0)
        result = bash(command, setup, timeout)
    return result


def generate_artifacts() -> bool:
    print("[1/4] Generating URDF and launch artifacts...")
    cfg = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
    out = ROOT / "generated"
    out.mkdir(parents=True, exist_ok=True)
    steps = [
        [sys.executable, "tools/gen_urdf.py", str(cfg), "--backend", "gazebo",
         "--params", "src/valtoryn_bringup/config/controllers.yaml",
         "--out", str(out / "ref-amr-diff-v1_gazebo.urdf")],
        [sys.executable, "tools/gen_urdf.py", str(cfg), "--backend", "gazebo",
         "--params", "src/valtoryn_bringup/config/controllers_amr02.yaml",
         "--namespace", "amr02",
         "--out", str(out / "ref-amr02_gazebo.urdf")],
        [sys.executable, "tools/gen_launch.py", str(cfg), "--out-dir", str(out)],
        [sys.executable, "tools/gen_map.py"],
    ]
    for cmd in steps:
        res = sh(cmd, timeout=60)
        if res.returncode != 0:
            print(f"ERROR: {' '.join(cmd)}\n{res.stderr}")
            return False
    print("Artifacts generated.")
    return True


def wait_ready(setup: Path, timeout: float = 180.0) -> tuple[bool, str]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        actions = bash("ros2 action list", setup, timeout=20)
        names = actions.stdout
        if "/navigate_to_pose" in names and "/amr02/navigate_to_pose" in names:
            lc1 = bash("ros2 lifecycle get /bt_navigator", setup, timeout=15)
            lc2 = bash("ros2 lifecycle get /amr02/bt_navigator", setup, timeout=15)
            if "active" in lc1.stdout.lower() and "active" in lc2.stdout.lower():
                time.sleep(2.0)
                return True, "both navigate_to_pose servers active"
        time.sleep(3)
    return False, "timed out waiting for both action servers"


def send_goal(
    setup: Path,
    action: str,
    x: float,
    y: float,
    timeout: float = 120.0,
    attempts: int = 2,
) -> tuple[bool, str]:
    goal = json.dumps({
        "pose": {
            "header": {"frame_id": "map"},
            "pose": {"position": {"x": x, "y": y, "z": 0.0}},
        }
    })
    out = ""
    for attempt in range(attempts):
        res = bash(
            ["ros2", "action", "send_goal", action, "nav2_msgs/action/NavigateToPose", goal, "--feedback"],
            setup, timeout=timeout,
        )
        out = res.stdout + res.stderr
        if "Goal accepted" in out and ("Succeeded" in out or "succeeded" in out.lower()):
            return True, out.strip().splitlines()[-1] if out.strip() else "ok"
        if attempt + 1 < attempts:
            time.sleep(3.0)
    return False, out.strip()[-500:]


def service_call(setup: Path, svc: str, srv_type: str, request: str,
                 timeout: float = 30.0) -> str:
    res = bash(
        ["ros2", "service", "call", svc, srv_type, request],
        setup, timeout=timeout,
    )
    return res.stdout + res.stderr


def _stop_process_group(proc: subprocess.Popen | None, timeout: float = 10.0) -> None:
    """Terminate a spawned shell command and all child processes cleanly."""
    if proc is None or proc.poll() is not None:
        return
    try:
        if hasattr(os, "killpg") and hasattr(os, "getpgid"):
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        else:
            proc.terminate()
        proc.wait(timeout=timeout)
    except (ProcessLookupError, OSError):
        pass
    except subprocess.TimeoutExpired:
        try:
            if hasattr(os, "killpg") and hasattr(os, "getpgid"):
                kill_sig = getattr(signal, "SIGKILL", signal.SIGTERM)
                os.killpg(os.getpgid(proc.pid), kill_sig)
            else:
                proc.kill()
            proc.wait(timeout=5.0)
        except (ProcessLookupError, OSError, subprocess.TimeoutExpired):
            pass


def run_fleet_orders(setup: Path) -> bool:
    """Drive two facility orders through the ROS fleet bridge to COMPLETED."""
    print("  [fleet] starting fleet_ros_bridge...")
    bridge_log = ROOT / "generated" / "fleet_bridge.log"
    bridge_cmd = ros_command(
        setup, "python3", "tools/fleet_ros_bridge.py",
        "--robot", "amr_01:pick_1:/",
        "--robot", "amr_02:pick_2:/amr02",
        "--state-out", ROOT / "generated" / "vehicle_states.json",
    )
    popen_kwargs: dict[str, Any] = {"start_new_session": True} if hasattr(os, "setsid") else {}
    with open(bridge_log, "w", encoding="utf-8") as bf:
        bridge = subprocess.Popen(
            bridge_cmd, cwd=ROOT,
            stdout=bf, stderr=subprocess.STDOUT,
            **popen_kwargs,
        )
    try:
        # Wait for the order services to appear.
        deadline = time.time() + 60
        while time.time() < deadline:
            if "/fleet/submit_order" in bash("ros2 service list", setup, 20).stdout:
                break
            time.sleep(2)
        else:
            print("  [FAIL] fleet bridge services never appeared")
            if bridge_log.exists():
                tail = bridge_log.read_text(encoding="utf-8",
                                            errors="replace").strip().splitlines()
                for line in tail[-25:]:
                    print(f"    bridge| {line}")
            return False

        orders = [
            ("fleet-check-1", "wms:fc1:v1", "pick_1", "drop_1"),
            ("fleet-check-2", "wms:fc2:v1", "pick_2", "drop_2"),
        ]
        for order_id, key, pickup, dropoff in orders:
            req = (
                "{" +
                f"order_id: '{order_id}', idempotency_key: '{key}', "
                f"task_type: 'move_pallet', "
                "required_capabilities: ['navigation.autonomous', 'traffic.route_following'], "
                f"pickup_node: '{pickup}', dropoff_node: '{dropoff}', "
                "require_verified: true, priority: 0" +
                "}"
            )
            submit = bash_retry(
                ["ros2", "service", "call", "/fleet/submit_order", "valtoryn_interfaces/srv/SubmitOrder", req],
                setup,
                timeout=30.0,
                attempts=3,
                ok=lambda r: r.returncode == 0
                and ("accepted: true" in r.stdout.lower() or "accepted=true" in r.stdout.lower()),
            )
            out = submit.stdout + submit.stderr
            print(f"  [fleet] submit {order_id}: {out.strip()[-160:]}")

        # Poll both orders until COMPLETED/terminal or timeout.
        deadline = time.time() + 420
        pending = {o[0] for o in orders}
        terminal: dict[str, str] = {}
        while pending and time.time() < deadline:
            for order_id in list(pending):
                out = service_call(
                    setup, "/fleet/order_status",
                    "valtoryn_interfaces/srv/GetOrderStatus",
                    f"{{order_id: '{order_id}'}}",
                )
                # ros2 service call prints fields as `name: value` or
                # `name=value`; accept both.
                state = ""
                m = re.search(r"state[=:]\s*'?([A-Z_]+)'?", out)
                if m:
                    state = m.group(1)
                if state in ("COMPLETED", "FAILED", "REJECTED"):
                    pending.discard(order_id)
                    terminal[order_id] = state
                    print(f"  [{'PASS' if state == 'COMPLETED' else 'FAIL'}] "
                          f"fleet order {order_id}: {state}")
            if pending:
                time.sleep(5)
        for order_id in pending:
            print(f"  [FAIL] fleet order {order_id}: timed out")
        orders_ok = all(terminal.get(oid) == "COMPLETED" for oid, *_ in orders)

        # VDA 5050 vehicleState telemetry: the bridge mirrors each robot's
        # state doc to generated/vehicle_states.json every second; battery
        # must have drained below the 95% start via real odometry distance.
        telemetry_ok = True
        state_file = ROOT / "generated" / "vehicle_states.json"
        try:
            states = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"  [FAIL] fleet telemetry: cannot read {state_file}: {exc}")
            return orders_ok and False
        for rid in ("amr_01", "amr_02"):
            doc = states.get(rid, {})
            soc = (doc.get("powerSupply") or {}).get("stateOfCharge")
            good = (
                doc.get("version") == "3.0.0"
                and "nodeStates" in doc
                and isinstance(soc, (int, float))
                and soc < 95.0
            )
            telemetry_ok = telemetry_ok and good
            print(f"  [{'PASS' if good else 'FAIL'}] fleet telemetry {rid}: "
                  f"stateOfCharge={soc}")
        return orders_ok and telemetry_ok
    finally:
        _stop_process_group(bridge, timeout=10.0)


def publisher_nodes(topic_info: str) -> list[str]:
    """Node names of the publishers in the output of ``ros2 topic info -v``."""
    return re.findall(r"Node name: (\S+)(?:\n(?!Node name:).*)*?\nEndpoint type: PUBLISHER", topic_info)


def check_drive_publishers(setup: Path, safety_gate: bool) -> bool:
    """True when exactly the expected node commands the wheels of each robot."""
    expected = ["safety_gate_consumer" if safety_gate else "collision_monitor"]
    ok = True
    for ns in ("", "/amr02"):
        topic = f"{ns}/diff_drive_controller/cmd_vel"
        info = bash_retry(
            ["ros2", "topic", "info", "-v", topic], setup, 30,
            ok=lambda r: publisher_nodes(r.stdout) == expected,
        )
        found = publisher_nodes(info.stdout)
        ok = ok and found == expected
        print(f"  [{'PASS' if found == expected else 'FAIL'}] {topic} published by {found}, expected {expected}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument(
        "--safety-gate", action="store_true",
        help="run one fail-closed safety gate per robot, fed by a simulated status source",
    )
    args = parser.parse_args()

    prereqs = {
        "linux": sys.platform.startswith("linux"),
        "ros2": shutil.which("ros2") is not None,
        "gz": shutil.which("gz") is not None,
        "colcon": shutil.which("colcon") is not None,
    }
    print("Preflight:", {k: ("OK" if v else "MISSING") for k, v in prereqs.items()})
    if not all(prereqs.values()):
        print("Missing prerequisites; run on the ROS 2 Jazzy CI runner or container.")
        return EXIT_ENV_UNAVAILABLE

    setup = ROOT / "install" / "setup.bash"
    if not setup.exists():
        setup = ROOT / "install" / "setup.sh"
    if not setup.exists():
        print("Workspace not built (install/setup.bash missing).")
        return EXIT_ENV_UNAVAILABLE

    if not generate_artifacts():
        return EXIT_SIM_CRASH

    log = ROOT / "generated" / "fleet_sim.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    gen = ROOT / "generated"
    launch = ros_command(
        setup, "ros2", "launch", "valtoryn_bringup", "warehouse_sim.launch.py",
        "headless:=True", "fleet:=True",
        f"urdf_path:={gen / 'ref-amr-diff-v1_gazebo.urdf'}",
        f"robot2_urdf_path:={gen / 'ref-amr02_gazebo.urdf'}",
        *(["safety_gate:=True"] if args.safety_gate else []),
    )
    print("Launching fleet simulation (this takes a few minutes)...")
    popen_kwargs: dict[str, Any] = {"start_new_session": True} if hasattr(os, "setsid") else {}
    with open(log, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            launch,
            stdout=lf, stderr=subprocess.STDOUT,
            **popen_kwargs,
        )
    try:
        ok, msg = wait_ready(setup, timeout=args.timeout)
        print(f"Readiness: {msg}")

        # Always dump TF diagnostics: the amr02 odom->base_link transform is
        # the known fragile point of the namespaced bring-up.
        print("Diagnostics: ROS topics matching amr02/tf/odom:")
        topics = bash("ros2 topic list", setup, timeout=30)
        for line in topics.stdout.splitlines():
            if any(k in line for k in ("amr02", "tf", "odom")):
                print(f"  {line}")
        for t in ("/amr02/tf", "/tf", "/amr02/diff_drive_controller/odom", "/odom"):
            probe = bash(["timeout", "5", "ros2", "topic", "echo", "--once", t], setup, timeout=15)
            frames = "\n".join([line for line in probe.stdout.splitlines() if "frame_id" in line][:4])
            print(f"  probe {t}: {(frames + probe.stderr).strip()[:200] or '(no data)'}")

        if not ok:
            return EXIT_CHECK_FAILED

        # Sensor + TF checks
        scan1 = bash_retry("timeout 10 ros2 topic echo --once /scan --field ranges", setup, 20)
        scan2 = bash_retry(
            "timeout 10 ros2 topic echo --once /amr02/scan --field ranges", setup, 20
        )
        tf2 = bash_retry(
            "timeout 10 ros2 run tf2_ros tf2_echo amr02_odom amr02_base_link",
            setup, 20,
            ok=lambda r: "Translation" in (r.stdout + r.stderr),
        )
        # tf2_echo prints resolved transforms as "Translation:"/"Rotation:"
        # lines and does not echo the frame names, so a successful lookup is
        # detected by transform output rather than frame-id strings.
        checks = {
            "robot1 /scan": bool(scan1.stdout.strip()),
            "robot2 /amr02/scan": bool(scan2.stdout.strip()),
            "amr02 TF chain": "Translation" in (tf2.stdout + tf2.stderr),
        }
        for name, passed in checks.items():
            print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
        one_publisher = check_drive_publishers(setup, args.safety_gate)

        # One concurrent navigation goal per robot
        g1, d1 = send_goal(setup, "/navigate_to_pose", -5.0, 0.0)
        g2, d2 = send_goal(setup, "/amr02/navigate_to_pose", -5.0, -3.0)
        print(f"  [{'PASS' if g1 else 'FAIL'}] robot1 goal: {d1[:120]}")
        print(f"  [{'PASS' if g2 else 'FAIL'}] robot2 goal: {d2[:120]}")

        # Fleet order phase: the ROS bridge hosts the coordinator, executes
        # routes through each robot's Nav2 stack and reports order state.
        fleet_ok = run_fleet_orders(setup)

        all_ok = all(checks.values()) and one_publisher and g1 and g2 and fleet_ok
        print(f"Fleet sim log: {log}")
        return EXIT_SUCCESS if all_ok else EXIT_CHECK_FAILED
    finally:
        _stop_process_group(proc, timeout=10.0)
        cleanup_pats = (
            "gz sim",
            "ros_gz_bridge",
            "nav2_container",
            "robot_state_publisher",
            "fleet_ros_bridge",
        )
        for pat in cleanup_pats:
            sh(["pkill", "-TERM", "-f", pat], timeout=5.0)
        time.sleep(1.5)
        for pat in cleanup_pats:
            pg = sh(["pgrep", "-f", pat], timeout=5.0)
            if pg.returncode == 0 and pg.stdout.strip():
                sh(["pkill", "-9", "-f", pat], timeout=5.0)


if __name__ == "__main__":
    sys.exit(main())
