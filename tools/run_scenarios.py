#!/usr/bin/env python3
"""Automated Gazebo Harmonic & Nav2 scenario verification runner.

Executes 5 physics-based warehouse AMR scenarios:
  1. Straight corridor navigation along warehouse transit aisle
  2. 90-degree aisle turn through cross-aisle intersection
  3. Static obstacle avoidance around central pallet stack
  4. Dynamic obstacle detection in local costmap
  5. Multi-waypoint warehouse route mission

Measures:
  - Mission success rate
  - Execution duration (seconds)
  - Final pose error (meters)
  - Collision and safety events

Records results to generated/scenario_report.json.

Usage:
  python3 tools/run_scenarios.py [--runs N] [--timeout SEC] [--preflight]
                                  [--safety-gate]

``--safety-gate`` launches the safety monitor and the fail-closed velocity
gate in front of the drive command topic, fed by the labelled simulated
``SafetyStatus`` source. It checks that the scenarios still pass on that path.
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

ROOT = Path(__file__).resolve().parent.parent

EXIT_SUCCESS = 0
EXIT_ENV_UNAVAILABLE = 2
EXIT_SIM_CRASH = 3
EXIT_SCENARIO_FAILED = 4


# Only a shell can source the workspace. The script is constant; the setup file and the
# command arrive as separate arguments, so nothing in them is read as shell code.
_WITH_SETUP = '_ros_command=("$@"); set --; source "${_ros_command[0]}" && exec "${_ros_command[@]:1}"'


def ros_command(setup: Path, *argv: object) -> list[str]:
    """The argument list that runs ``argv`` in the sourced ROS workspace."""
    return ["/bin/bash", "-c", _WITH_SETUP, "bash", str(setup), *map(str, argv)]


def check_prerequisites() -> dict[str, bool]:
    return {
        "linux_os": sys.platform.startswith("linux"),
        "ros2_cli": shutil.which("ros2") is not None,
        "gz_sim": shutil.which("gz") is not None,
        "colcon_build": shutil.which("colcon") is not None,
    }


def generate_artifacts() -> bool:
    print("[1/4] Generating robot description and launch artifacts for Gazebo...")
    cfg = ROOT / "config" / "robots" / "ref-amr-diff-v1.yaml"
    out_dir = ROOT / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)

    controllers_file = ROOT / "src" / "valtoryn_bringup" / "config" / "controllers.yaml"
    urdf_out = out_dir / "ref-amr-diff-v1_gazebo.urdf"
    res1 = subprocess.run([
        sys.executable, str(ROOT / "tools" / "gen_urdf.py"),
        str(cfg), "--backend", "gazebo",
        "--params", str(controllers_file),
        "--out", str(urdf_out)
    ], capture_output=True, text=True)

    if res1.returncode != 0:
        print(f"ERROR generating Gazebo URDF: {res1.stderr}")
        return False

    res2 = subprocess.run([
        sys.executable, str(ROOT / "tools" / "gen_launch.py"),
        str(cfg), "--out-dir", str(out_dir)
    ], capture_output=True, text=True)

    if res2.returncode != 0:
        print(f"ERROR generating launch artifacts: {res2.stderr}")
        return False

    # Generate reference warehouse map
    res3 = subprocess.run([
        sys.executable, str(ROOT / "tools" / "gen_map.py")
    ], capture_output=True, text=True)

    if res3.returncode != 0:
        print(f"ERROR generating warehouse map: {res3.stderr}")
        return False

    print("Artifact generation succeeded.")
    return True


def _run_bounded(cmd: list[str], timeout: float = 15.0) -> subprocess.CompletedProcess:
    """Run a subprocess with a hard timeout so stalled ROS CLI calls cannot hang CI."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return subprocess.CompletedProcess(cmd, 124, out, err + f"[timed out after {timeout:g} s]")


def reset_robot_pose(
    setup_file: Path,
    x: float = -7.0,
    y: float = 4.0,
    z: float = 0.10,
    yaw: float = -1.570796,
) -> bool:
    """Reset AMR pose and dynamic obstacles in Gazebo Harmonic and AMCL."""
    print(f"Resetting robot and obstacles to initial conditions (spawn: x={x}, y={y}, z={z}, yaw={yaw})...")
    qz = math.sin(yaw / 2.0)
    qw = math.cos(yaw / 2.0)

    # 1. Reset AMR pose in Gazebo Harmonic via gz service
    gz_amr_cmd = [
        "gz", "service", "-s", "/world/warehouse/set_pose",
        "--reqtype", "gz.msgs.Pose",
        "--reptype", "gz.msgs.Boolean",
        "--timeout", "3000",
        "--req", f'name: "valtoryn_ref_amr", position: {{x: {x}, y: {y}, z: {z}}}, orientation: {{x: 0.0, y: 0.0, z: {qz:.7f}, w: {qw:.7f}}}'
    ]
    subprocess.run(gz_amr_cmd, capture_output=True, text=True)

    # 2. Reset dynamic obstacle pose and zero its velocity
    gz_obs_cmd = [
        "gz", "service", "-s", "/world/warehouse/set_pose",
        "--reqtype", "gz.msgs.Pose",
        "--reptype", "gz.msgs.Boolean",
        "--timeout", "3000",
        "--req", 'name: "moving_obstacle", position: {x: 6.0, y: 0.0, z: 0.5}, orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}'
    ]
    subprocess.run(gz_obs_cmd, capture_output=True, text=True)

    gz_obs_stop = [
        "gz", "topic", "-t", "/model/moving_obstacle/cmd_vel",
        "-m", "gz.msgs.Twist",
        "-p", "linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}"
    ]
    subprocess.run(gz_obs_stop, capture_output=True, text=True)

    # 3. Publish /initialpose to AMCL in ROS 2
    amcl_reset = _run_bounded(ros_command(
        setup_file, "ros2", "topic", "pub", "--once", "/initialpose",
        "geometry_msgs/msg/PoseWithCovarianceStamped",
        f'{{header: {{frame_id: "map"}}, pose: {{pose: {{position: {{x: {x}, y: {y}, z: 0.0}}, orientation: {{z: {qz:.7f}, w: {qw:.7f}}}}}}}}}',
    ), timeout=15.0)
    if amcl_reset.returncode != 0:
        print(f"WARNING: AMCL pose reset failed: {amcl_reset.stderr.strip()[-300:]}")

    # Allow simulation physics, controllers, and AMCL particle cloud to settle
    time.sleep(2.5)
    return amcl_reset.returncode == 0


def start_simulation(
    setup_file: Path,
    urdf_file: Path,
    sim_log: Path,
    append_log: bool = False,
    safety_gate: bool = False,
) -> tuple[subprocess.Popen | None, bool]:
    """Start Gazebo Harmonic and Nav2 simulation stack and wait for action server."""
    print("Starting Gazebo Harmonic & Nav2 warehouse simulation stack...")
    launch_cmd = ros_command(
        setup_file, "ros2", "launch", "valtoryn_bringup", "warehouse_sim.launch.py",
        "headless:=True", f"urdf_path:={urdf_file}",
    )
    if safety_gate:
        print("Safety gate ON: monitor, fail-closed velocity gate, simulated status source.")
        launch_cmd.append("safety_gate:=True")
    kwargs = {}
    if hasattr(os, "setsid"):
        kwargs["start_new_session"] = True

    with open(sim_log, "a" if append_log else "w", encoding="utf-8") as sim_log_f:
        sim_proc = subprocess.Popen(
            launch_cmd,
            stdout=sim_log_f, stderr=subprocess.STDOUT, text=True,
            **kwargs,
        )

    print("Waiting for Nav2 /navigate_to_pose action server and sensors (max 90s)...")
    ready = False
    start_wait = time.time()
    while time.time() - start_wait < 90.0:
        if sim_proc.poll() is not None:
            print(f"ERROR: Simulation launch process crashed prematurely with code {sim_proc.returncode}")
            if sim_log.exists():
                print("--- SIMULATION LAUNCH LOG ---")
                print(sim_log.read_text(encoding="utf-8", errors="replace"))
                print("--- END SIMULATION LAUNCH LOG ---")
            return None, False

        act_check = _run_bounded(
            ros_command(setup_file, "ros2", "action", "list"),
            timeout=15.0,
        )
        lc_check = _run_bounded(
            ros_command(setup_file, "ros2", "lifecycle", "get", "/bt_navigator"),
            timeout=15.0,
        )
        is_active = "active" in lc_check.stdout.lower()
        if "/navigate_to_pose" in act_check.stdout and is_active:
            ready = True
            print("Nav2 /navigate_to_pose action server is active and ready.")
            time.sleep(3.0)
            break
        time.sleep(2.0)

    if not ready:
        print("ERROR: Timed out waiting for /navigate_to_pose action server.")
        if sim_log.exists():
            print("--- LAST 50 LINES OF SIMULATION LOG ---")
            lines = sim_log.read_text(encoding="utf-8", errors="replace").splitlines()
            print("\n".join(lines[-50:]))
            print("--- END SIMULATION LOG ---")
        stop_simulation(sim_proc)
        return None, False

    return sim_proc, True


def stop_simulation(sim_proc: subprocess.Popen | None):
    """Stop simulation process group and clean up any lingering simulation daemons."""
    if sim_proc is not None and sim_proc.poll() is None:
        try:
            if hasattr(os, "killpg") and hasattr(os, "getpgid"):
                os.killpg(os.getpgid(sim_proc.pid), signal.SIGTERM)
            else:
                sim_proc.terminate()
            sim_proc.wait(timeout=8.0)
        except Exception:
            try:
                if hasattr(os, "killpg") and hasattr(os, "getpgid"):
                    os.killpg(os.getpgid(sim_proc.pid), signal.SIGKILL)
                else:
                    sim_proc.kill()
            except Exception:
                pass
    cleanup_pats = (
        "gz sim",
        "ros_gz_bridge",
        "nav2_container",
        "robot_state_publisher",
        "fleet_ros_bridge",
    )
    for pat in cleanup_pats:
        _run_bounded(["pkill", "-TERM", "-f", pat], timeout=5.0)
    time.sleep(1.5)
    for pat in cleanup_pats:
        pg = _run_bounded(["pgrep", "-f", pat], timeout=5.0)
        if pg.returncode == 0 and pg.stdout.strip():
            _run_bounded(["pkill", "-9", "-f", pat], timeout=5.0)


def simulation_is_ready(setup_file: Path) -> bool:
    """Return True only when a live Nav2 stack answers on the ROS graph.

    ``ros2 action list`` can still show endpoints from a stack that was stopped
    a moment ago, because the ROS discovery cache keeps them for a while. Ask
    the lifecycle node itself, with a timeout, so a stale entry never makes the
    suite skip its own simulation launch.
    """
    lc_check = subprocess.run(
        ros_command(setup_file, "timeout", "10", "ros2", "lifecycle", "get", "/bt_navigator"),
        capture_output=True, text=True,
    )
    return "active" in lc_check.stdout.lower()


def run_scenarios(
    runs: int = 3, timeout_sec: int = 480, safety_gate: bool = False
) -> tuple[int, bool]:
    """Execute scenario verification suite and return (exit_code, passed)."""
    print(f"\n[2/4] Executing {runs} run(s) of warehouse navigation scenarios...")
    setup_file = ROOT / "install" / "setup.bash"
    if not setup_file.exists():
        setup_file = ROOT / "install" / "setup.sh"
    if not setup_file.exists():
        print(f"ERROR: Workspace not built. Missing {setup_file}")
        return EXIT_ENV_UNAVAILABLE, False

    gen_dir = ROOT / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    sim_log = gen_dir / "warehouse_sim.log"
    urdf_file = gen_dir / "ref-amr-diff-v1_gazebo.urdf"
    metrics_file = gen_dir / "scenario_metrics.json"

    # Reuse an external simulation only when it is still alive and active
    check_act = _run_bounded(
        ros_command(setup_file, "ros2", "action", "list"),
        timeout=15.0,
    )
    action_listed = "/navigate_to_pose" in check_act.stdout
    sim_already_running = action_listed and simulation_is_ready(setup_file)
    if action_listed and not sim_already_running:
        print("Found stale Nav2 endpoints from an earlier stack; clearing them and starting a fresh simulation.")
        stop_simulation(None)

    scenarios = [
        {"id": "scenario_1_straight_aisle", "name": "Straight Corridor Navigation", "target": [-7.0, 0.0, -1.57]},
        {"id": "scenario_2_turn_90deg", "name": "90-Degree Aisle Turn", "target": [-4.0, 0.0, 0.0]},
        {"id": "scenario_3_static_obstacle", "name": "Static Obstacle Avoidance", "target": [2.5, 0.0, 0.0]},
        {"id": "scenario_4_dynamic_obstacle", "name": "Dynamic Obstacle Detection", "target": [6.0, 0.0, 0.0]},
        {"id": "scenario_5_multi_waypoint", "name": "Multi-Waypoint Route", "target": [-4.0, 0.0, 0.0]},
    ]

    all_runs_passed = True
    total_tests_executed = 0
    run_durations: list[float] = []
    scenario_history: dict[str, list[dict]] = {s["id"]: [] for s in scenarios}

    print("\n[3/4] Running live ROS 2 / Nav2 scenario integration tests...")
    for r in range(1, runs + 1):
        if runs > 1:
            print(f"\n--- Repetition {r}/{runs} ---")
        if safety_gate:
            print("Safety gate: ON (simulated safety status source)")

        sim_proc = None
        if not sim_already_running:
            sim_proc, sim_ok = start_simulation(
                setup_file, urdf_file, sim_log,
                append_log=(r > 1), safety_gate=safety_gate,
            )
            if not sim_ok:
                all_runs_passed = False
                continue
        elif r > 1:
            reset_robot_pose(setup_file, -7.0, 4.0, 0.10, -1.570796)

        try:
            if metrics_file.exists():
                metrics_file.unlink()

            run_start = time.time()
            test_files = ["tests/test_ros_navigation.py"]
            if safety_gate:
                test_files.append("tests/test_ros_safety_gate.py")
            test_proc = subprocess.run(
                ros_command(setup_file, "python3", "-m", "unittest", *test_files, "-v"),
                capture_output=True, text=True, timeout=timeout_sec,
            )
            run_dur = time.time() - run_start
            run_durations.append(run_dur)

            print(test_proc.stdout)
            if test_proc.stderr:
                print(test_proc.stderr)

            # Strict output parsing to prevent false positives
            output = (test_proc.stdout or "") + "\n" + (test_proc.stderr or "")
            match = re.search(r"Ran (\d+) tests? in", output)
            tests_run = int(match.group(1)) if match else 0
            total_tests_executed += tests_run

            has_failures = "FAILED" in output
            has_skips = re.search(r"skipped=\d+", output) is not None

            # Parse scenario_metrics.json for granular per-scenario metrics
            run_metrics = {}
            if metrics_file.exists():
                try:
                    run_metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
                except Exception as exc:
                    print(f"Warning: Failed to parse scenario_metrics.json: {exc}")

            for s in scenarios:
                sid = s["id"]
                if sid in run_metrics:
                    m = run_metrics[sid]
                    scenario_history[sid].append({
                        "run": r,
                        "status": m.get("status", "FAILED"),
                        "duration_seconds": m.get("duration_seconds", 0.0),
                        "position_error_meters": m.get("position_error_meters"),
                        "yaw_error_radians": m.get("yaw_error_radians"),
                        "reason": m.get("reason", ""),
                    })
                else:
                    scenario_history[sid].append({
                        "run": r,
                        "status": "NOT_RUN" if test_proc.returncode != 0 else "UNKNOWN",
                        "duration_seconds": 0.0,
                        "position_error_meters": None,
                        "yaw_error_radians": None,
                        "reason": "Test method did not complete or was not reached",
                    })

            if test_proc.returncode != 0 or tests_run == 0 or has_failures or has_skips:
                print(f"[RUN {r} FAILED] Return code: {test_proc.returncode}, Tests executed: {tests_run}, Skips/Failures detected.")
                all_runs_passed = False
            else:
                print(f"[RUN {r} PASSED] Executed {tests_run} tests in {run_dur:.1f}s.")
        finally:
            if not sim_already_running and sim_proc is not None:
                print("Tearing down repetition simulation...")
                stop_simulation(sim_proc)

    # Calculate statistics across runs
    avg_duration = sum(run_durations) / len(run_durations) if run_durations else 0.0
    variance = sum((d - avg_duration) ** 2 for d in run_durations) / len(run_durations) if len(run_durations) > 1 else 0.0
    std_duration = math.sqrt(variance)

    # Assemble granular per-scenario metrics
    scenario_reports = []
    for s in scenarios:
        sid = s["id"]
        runs_data = scenario_history[sid]
        all_passed = bool(runs_data) and all(rd["status"] == "PASSED" for rd in runs_data)
        any_not_run = any(rd["status"] == "NOT_RUN" for rd in runs_data)
        if all_passed:
            scen_status = "PASSED"
        elif any_not_run:
            scen_status = "NOT_RUN"
        else:
            scen_status = "FAILED"

        durations = [rd["duration_seconds"] for rd in runs_data if rd["duration_seconds"] > 0]
        mean_dur = round(sum(durations) / len(durations), 2) if durations else 0.0
        pos_errors = [rd["position_error_meters"] for rd in runs_data if rd.get("position_error_meters") is not None]
        mean_err = round(sum(pos_errors) / len(pos_errors), 3) if pos_errors else None
        reasons = sorted(list({rd["reason"] for rd in runs_data if rd.get("reason")}))

        scenario_reports.append({
            "id": sid,
            "name": s["name"],
            "target_coordinates": s["target"],
            "status": scen_status,
            "mean_duration_seconds": mean_dur,
            "mean_position_error_meters": mean_err,
            "failure_reasons": reasons,
            "runs": runs_data,
        })

    # The test process can exit 0 without writing metrics, so its result alone is not evidence.
    passed = (
        all_runs_passed
        and total_tests_executed > 0
        and all(sr["status"] == "PASSED" for sr in scenario_reports)
    )
    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "simulator": "Gazebo Harmonic (gz-sim 8)",
        "ros_distro": "ROS 2 Jazzy Jalisco",
        "scenarios_passed": passed,
        "total_tests_executed": total_tests_executed,
        "runs": runs,
        "safety_gate": safety_gate,
        "mean_duration_seconds": round(avg_duration, 2),
        "std_duration_seconds": round(std_duration, 2),
        "scenarios": scenario_reports,
    }

    out_file = ROOT / "generated" / "scenario_report.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n[4/4] Scenario report written to {out_file}")

    print("\n" + "=" * 78)
    print(f"{'Scenario Name':<32} | {'Target':<14} | {'Status':<8} | {'Avg Dur':<8} | {'Avg Err'}")
    print("=" * 78)
    for sr in scenario_reports:
        tgt = f"[{sr['target_coordinates'][0]}, {sr['target_coordinates'][1]}]"
        dur_str = f"{sr['mean_duration_seconds']:.1f}s" if sr['mean_duration_seconds'] else "N/A"
        err_str = f"{sr['mean_position_error_meters']:.3f}m" if sr['mean_position_error_meters'] is not None else "N/A"
        print(f"{sr['name']:<32} | {tgt:<14} | {sr['status']:<8} | {dur_str:<8} | {err_str}")
    print("=" * 78)

    if not passed:
        return EXIT_SCENARIO_FAILED, False

    return EXIT_SUCCESS, True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3, help="Number of repetitions per scenario (default: 3)")
    parser.add_argument("--timeout", type=int, default=480, help="Max test duration in seconds (default: 480)")
    parser.add_argument("--preflight", action="store_true", help="Check prerequisites only")
    parser.add_argument(
        "--safety-gate",
        action="store_true",
        help=(
            "Run the scenarios with the safety monitor and fail-closed velocity "
            "gate enabled, fed by the simulated SafetyStatus source"
        ),
    )
    args = parser.parse_args()

    prereqs = check_prerequisites()
    all_found = all(prereqs.values())

    print("==================================================")
    print("  Valtoryn Phase 3 Scenario Verification Preflight ")
    print("==================================================")
    for k, v in prereqs.items():
        print(f"  {k:15s}: {'[OK] FOUND' if v else '[MISSING]'}")

    if not all_found:
        print("\n[BLOCKER] Missing host prerequisites for Gazebo Harmonic / Nav2 simulation.")
        print("To execute this simulation suite in an isolated, fully configured container:")
        print("  docker run --rm -v $(pwd):/ws -w /ws osrf/ros:jazzy-desktop bash -c \\")
        print("    'apt-get update && apt-get install -y python3-yaml python3-jsonschema \\")
        print("     ros-jazzy-ros-gz ros-jazzy-gz-ros2-control ros-jazzy-navigation2 \\")
        print("     ros-jazzy-nav2-bringup ros-jazzy-slam-toolbox ros-jazzy-behaviortree-cpp && \\")
        print("     python3 tools/run_scenarios.py'")
        print("Status: Phase 3 simulation cannot be executed on this Windows host.")
        return EXIT_ENV_UNAVAILABLE

    if args.preflight:
        return EXIT_SUCCESS

    if not generate_artifacts():
        return EXIT_SIM_CRASH

    exit_code, _ = run_scenarios(
        runs=args.runs, timeout_sec=args.timeout, safety_gate=args.safety_gate
    )
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
