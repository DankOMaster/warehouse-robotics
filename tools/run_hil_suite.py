#!/usr/bin/env python3
"""Reproducible hardware-in-the-loop (HIL) test suite runner.

Separates tests into explicit tiers and never fabricates pass results for
unavailable ROS 2 or physical hardware environments:

- ``offline``: HAL, safety limits, accel limits, sensor validation, E-stop,
  battery telemetry, state transitions, bounded connection recovery, robot
  profile validation, and capability discovery.
- ``virtual_drive``: end-to-end TCP ``DriveDaemonTcpDriver`` against a live
  in-process ``DriveDaemon`` on ``VirtualCanBus`` (ephemeral loopback port).
- ``ros_control``: reports ``skipped`` when ``rclpy``/``ros2`` is absent.
- ``physical_hardware``: reports ``requires_physical_hardware`` unless an
  explicit SocketCAN bus and opt-in flag are supplied.

Usage:
  python tools/run_hil_suite.py --tier offline,virtual_drive --out generated/hil_suite_report.json
  python tools/run_hil_suite.py --tier all
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any

from valtoryn_drive.daemon import DriveDaemon, JointSpec
from valtoryn_facility.connection_manager import ConnectionConfig, ConnectionManager, ConnectionState
from valtoryn_facility.deployment_config import evaluate_deployment
from valtoryn_facility.exporters import vehicle_state
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.hardware_driver import (
    DriveDaemonTcpDriver,
    SimulatedDriverBackend,
    discover_robot_capabilities,
)
from valtoryn_facility.hardware_hal import (
    CommandStatus,
    DriveKind,
    ExecutionMode,
    HardwareFleetBridge,
    RobotCommand,
    RobotHardwareConfig,
    SafetyLimits,
    SensorKind,
    SensorReading,
)
from valtoryn_safety.safety_gate import Verdict, verdict_from_gate_message
try:
    from valtoryn_tooling._common import load_yaml
    from valtoryn_tooling.check_hardware_profile import ROBOT_SCHEMA_PATH, validate_robot_profile
except ModuleNotFoundError:
    from _common import load_yaml  # type: ignore[no-redef]
    from check_hardware_profile import ROBOT_SCHEMA_PATH, validate_robot_profile  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROBOT = ROOT / "config" / "robots" / "ref-amr-diff-v1-hil.yaml"
DEFAULT_FACILITY = ROOT / "facilities" / "warehouse_ref.yaml"


def _rec(tier: str, name: str, status: str, detail: str = "") -> dict[str, str]:
    return {"tier": tier, "check": name, "status": status, "detail": detail}


def _run_offline_tier(robot_path: Path) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append(_rec("offline", name, "passed" if ok else "failed", detail))

    # 1. Profile validation & capability discovery
    cfg = load_yaml(robot_path)
    schema = load_yaml(ROBOT_SCHEMA_PATH)
    errs, _warns = validate_robot_profile(cfg, schema, str(robot_path))
    check("robot_profile_valid", not errs, "; ".join(errs) or "ok")
    caps = discover_robot_capabilities(cfg)
    check("capability_discovery_not_claiming_physical_val", not caps.physical_hardware_validated)

    # 2. Interchangeable simulated backend through HardwareFleetBridge
    bridge = HardwareFleetBridge()
    sim_backend = SimulatedDriverBackend(("wheel_left_joint", "wheel_right_joint"), battery_soc=0.82)
    hw_cfg = RobotHardwareConfig(
        robot_id="hil_sim_01",
        mode=ExecutionMode.SIMULATION,
        drive_kind=DriveKind.DIFFERENTIAL,
        limits=SafetyLimits(max_linear_mps=1.2, max_angular_rps=1.5, max_linear_accel_mps2=0.5, min_battery_soc=0.20),
    )
    adapter = bridge.register_driver(hw_cfg, sim_backend, t=0.0)
    adapter.sensors.register("lidar", SensorKind.LIDAR, max_age_s=1.0, required_for_motion=True, simulated=True)
    adapter.sensors.ingest(SensorReading("lidar", SensorKind.LIDAR, 0.0, {"ranges": [1.0, 2.5]}, simulated=True))
    check("startup_readiness_ok", adapter.startup_check(0.1)["ready"])

    # 3. Nested NaN sensor detection
    bad_scan = adapter.sensors.ingest(SensorReading("lidar", SensorKind.LIDAR, 0.2, {"ranges": [1.0, float("nan")]}, simulated=True))
    check("nested_nan_sensor_rejected", not bad_scan.valid)
    adapter.sensors.ingest(SensorReading("lidar", SensorKind.LIDAR, 0.3, {"ranges": [1.5, 2.0]}, simulated=True))

    # 4. Acceleration limit + valid velocity command
    over_acc = adapter.execute_command(RobotCommand("c1", "hil_sim_01", "MOVE", 0.3, {"linear_mps": 0.5, "linear_accel_mps2": 2.0}), now=0.3)
    check("accel_limit_enforced", over_acc.status == CommandStatus.REJECTED_SAFETY and "accel_exceeded" in over_acc.detail, over_acc.detail)
    sim_backend.enable()
    adapter.record_heartbeat(0.4)
    ok_move = adapter.execute_command(RobotCommand("c2", "hil_sim_01", "MOVE", 0.4, {"linear_mps": 0.5, "linear_accel_mps2": 0.4, "joint_commands": {"wheel_left_joint": 2.0, "wheel_right_joint": 2.0}}), now=0.4)
    check("move_command_reaches_backend", ok_move.status == CommandStatus.ACKNOWLEDGED, ok_move.detail)
    adapter.record_heartbeat(0.4)

    # 5. Battery telemetry rejection & E-stop interlock
    adapter.battery_soc = 0.10
    low_bat = adapter.execute_command(RobotCommand("c3", "hil_sim_01", "NAVIGATE", 0.5, {"goal_node": "n1"}), now=0.5)
    check("low_battery_blocks_navigation", low_bat.status == CommandStatus.REJECTED_SAFETY and "battery_below_limit" in low_bat.detail, low_bat.detail)
    adapter.battery_soc = 0.85
    bridge.broadcast_estop(t=0.6)
    denied = not adapter.clear_estop(operator_confirmed=False, t=0.7)
    cleared = adapter.clear_estop(operator_confirmed=True, t=0.8)
    check("estop_interlock_and_clear", denied and cleared and adapter.nav_state == "IDLE")

    # 6. Controlled shutdown blocks subsequent motion
    adapter.controlled_shutdown(t=0.9)
    post_sd = adapter.execute_command(RobotCommand("c4", "hil_sim_01", "MOVE", 1.0, {"linear_mps": 0.2}), now=1.0)
    check("controlled_shutdown_blocks_motion", post_sd.status == CommandStatus.REJECTED_SAFETY)

    # 7. Bounded connection loss and recovery
    conn = ConnectionManager("hil_link", ConnectionConfig(comm_timeout_s=1.0, max_retries=2, initial_backoff_s=0.1))
    conn.begin_connect(now=0.0)
    conn.mark_connected(now=0.0)
    timed_out = conn.check_timeout(now=2.0)
    conn.record_failure("drop_1", now=2.0)
    conn.record_failure("drop_2", now=2.2)
    latched = conn.record_failure("drop_3", now=2.6) == ConnectionState.FAULTED
    check("connection_bounded_recovery_and_fault_latch", timed_out and latched)

    # 8. Safety gate message consistency + VDA 5050 E-stop propagation
    mismatch_denied = verdict_from_gate_message(0, False) == Verdict.DENY
    fac = load_facility(DEFAULT_FACILITY)
    vda_state = vehicle_state(fac, "hil_sim_01", "", 0, [], [], "", 0, emergency_stop="MANUAL", field_violation=True)
    check("safety_gate_and_vda_estop_propagation", mismatch_denied and vda_state["safetyState"]["activeEmergencyStop"] == "MANUAL")

    # 9. Deployment profile mode validation
    bad_hw = not evaluate_deployment({"VALTORYN_PROFILE": "hardware", "VALTORYN_CAN_BUS": "virtual:v0"})["valid"]
    check("hardware_profile_rejects_virtual_bus", bad_hw)
    return results


def _run_virtual_drive_tier() -> list[dict[str, str]]:
    results: list[dict[str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append(_rec("virtual_drive", name, "passed" if ok else "failed", detail))

    daemon = DriveDaemon(
        bus_spec="virtual:hil-suite",
        joints=[
            JointSpec(name="wheel_left_joint", node_id=2, max_velocity=10.0),
            JointSpec(name="wheel_right_joint", node_id=3, max_velocity=10.0),
        ],
        control_period=0.005,
        command_timeout=0.15,
    )
    daemon.start_control_loop()
    thread = threading.Thread(target=daemon.serve_forever, args=("127.0.0.1", 0), daemon=True)
    thread.start()
    deadline = time.monotonic() + 2.0
    while daemon._listener is None and time.monotonic() < deadline:
        time.sleep(0.01)
    if daemon._listener is None:
        daemon.stop()
        return [_rec("virtual_drive", "daemon_startup", "failed", "listener did not bind")]
    port = daemon._listener.getsockname()[1]
    driver = DriveDaemonTcpDriver(f"tcp://127.0.0.1:{port}", simulated=True)
    try:
        driver.connect()
        en = driver.enable()
        check("daemon_enable", bool(en.get("enabled")))
        check("no_fabricated_battery_or_estop", driver.read_battery_soc() is None and driver.read_estop_active() is None)

        # Partial zero command must NOT disarm watchdog for still-moving joint.
        driver.send_velocity_command({"wheel_left_joint": 2.0, "wheel_right_joint": 2.0})
        driver.send_velocity_command({"wheel_left_joint": 0.0})
        time.sleep(0.30)
        after_wd = driver.read_state()
        wd_zeroed = (
            after_wd["drives"]["wheel_right_joint"]["target_velocity"] == 0.0
            and after_wd["watchdog_trips"] >= 1
        )
        check("partial_zero_preserves_watchdog", wd_zeroed, f"trips={after_wd['watchdog_trips']}")

        # Fault injection halts the drive and reports fault flag.
        fault_snap = driver.inject_virtual_fault("wheel_left_joint", 0x7500)
        check("virtual_fault_injection", bool(fault_snap["drives"]["wheel_left_joint"]["fault"]))

        # Controlled disable clears enabled state.
        dis = driver.disable()
        check("daemon_controlled_disable", not bool(dis.get("enabled")))
    except Exception as exc:  # noqa: BLE001 - capture failure cleanly in report
        check("virtual_drive_unexpected_error", False, f"{type(exc).__name__}: {exc}")
    finally:
        driver.disconnect()
        daemon.stop()
    return results


def _run_ros_control_tier() -> list[dict[str, str]]:
    if shutil.which("ros2") is None or importlib.util.find_spec("rclpy") is None:
        return [
            _rec(
                "ros_control",
                "ros2_control_and_nav2_integration",
                "skipped",
                "ROS 2 (ros2 CLI / rclpy) is not installed in this environment; runs in CI ros-build-and-test job",
            )
        ]
    return [
        _rec(
            "ros_control",
            "ros2_control_and_nav2_integration",
            "skipped",
            "Use tools/run_spike.py and colcon test inside sourced ROS 2 Jazzy workspace",
        )
    ]


def _run_physical_hardware_tier(bus_spec: str | None, allow_hw: bool) -> list[dict[str, str]]:
    if not bus_spec or not allow_hw:
        return [
            _rec(
                "physical_hardware",
                "socketcan_bench_conformance",
                "requires_physical_hardware",
                "Physical CAN drive, real EDS file, hardwired E-stop/STO, and explicit --bus/--allow-unvalidated-physical-bus required",
            )
        ]
    if importlib.util.find_spec("can") is None:
        return [
            _rec(
                "physical_hardware",
                "socketcan_bench_conformance",
                "skipped",
                "optional python-can package is not installed",
            )
        ]
    return [
        _rec(
            "physical_hardware",
            "socketcan_bench_conformance",
            "requires_physical_hardware",
            f"Run tools/run_drive_bench_check.py --bus {bus_spec} on supervised bench hardware",
        )
    ]


def run_hil_suite(
    tiers: list[str],
    *,
    robot_path: Path = DEFAULT_ROBOT,
    bus_spec: str | None = None,
    allow_unvalidated_physical_bus: bool = False,
) -> dict[str, Any]:
    selected = {"offline", "virtual_drive", "ros_control", "physical_hardware"} if "all" in tiers else set(tiers)
    checks: list[dict[str, str]] = []
    if "offline" in selected:
        checks.extend(_run_offline_tier(robot_path))
    if "virtual_drive" in selected:
        checks.extend(_run_virtual_drive_tier())
    if "ros_control" in selected:
        checks.extend(_run_ros_control_tier())
    if "physical_hardware" in selected:
        checks.extend(_run_physical_hardware_tier(bus_spec, allow_unvalidated_physical_bus))

    counts = {
        state: sum(1 for c in checks if c["status"] == state)
        for state in ("passed", "failed", "skipped", "requires_physical_hardware")
    }
    return {
        "evidence_level": "simulated_hil",
        "physical_hardware_validated": False,
        "tiers": sorted(selected),
        "counts": counts,
        "all_executed_passed": counts["failed"] == 0,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run tiered HIL integration test suite.")
    parser.add_argument("--tier", default="offline,virtual_drive", help="Comma-separated tiers or 'all'.")
    parser.add_argument("--robot-config", default=str(DEFAULT_ROBOT), help="Robot config YAML path.")
    parser.add_argument("--bus", default=None, help="Optional SocketCAN bus spec (e.g. socketcan:can0).")
    parser.add_argument("--allow-unvalidated-physical-bus", action="store_true")
    parser.add_argument("--out", default=None, help="Optional path to write JSON report.")
    args = parser.parse_args(argv)

    tiers = [t.strip() for t in args.tier.split(",") if t.strip()]
    report = run_hil_suite(
        tiers,
        robot_path=Path(args.robot_config),
        bus_spec=args.bus,
        allow_unvalidated_physical_bus=args.allow_unvalidated_physical_bus,
    )
    rendered = json.dumps(report, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if report["all_executed_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
