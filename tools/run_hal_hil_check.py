#!/usr/bin/env python3
"""Simulated hardware-in-the-loop (HIL) check for the fleet HAL.

Exercises command submission, sensor validation & staleness, communication-loss
safe stop, battery threshold rejection, navigation failure reporting, emergency
stop broadcast, command timeout, and recovery.

NOTE: Simulated HIL only — zero physical hardware validation is performed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from valtoryn_facility.hardware_hal import (
    CommandStatus,
    DriveKind,
    ExecutionMode,
    HardwareFleetBridge,
    RobotCommand,
    RobotHardwareConfig,
    SensorKind,
    SensorReading,
)

REPO = Path(__file__).resolve().parents[1]


def run_simulated_hil() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def _check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"scenario": name, "passed": bool(ok), "detail": detail})

    bridge = HardwareFleetBridge()
    cfg = RobotHardwareConfig(robot_id="amr_01", mode=ExecutionMode.SIMULATION, drive_kind=DriveKind.DIFFERENTIAL)
    adapter = bridge.register(cfg, t=0.0)
    adapter.sensors.register("lidar_1", SensorKind.LIDAR, max_age_s=2.0, required_for_motion=True, simulated=True)
    adapter.sensors.ingest(SensorReading("lidar_1", SensorKind.LIDAR, 0.0, {"ranges": [1.0, 2.0]}, simulated=True))

    # 1. Valid MOVE succeeds.
    r_ok = adapter.execute_command(RobotCommand("c1", "amr_01", "MOVE", 0.5, {"linear_mps": 0.8}), now=0.5)
    _check("valid_move_acknowledged", r_ok.status == CommandStatus.ACKNOWLEDGED, r_ok.detail)

    # 2. Overspeed rejected by safety gate.
    r_spd = adapter.execute_command(RobotCommand("c2", "amr_01", "MOVE", 0.6, {"linear_mps": 9.9}), now=0.6)
    _check("overspeed_rejected", r_spd.status == CommandStatus.REJECTED_SAFETY, r_spd.detail)

    # 3. Invalid NaN sensor reading blocks motion.
    adapter.sensors.ingest(SensorReading("lidar_1", SensorKind.LIDAR, 0.7, float("nan"), simulated=True))
    r_sens = adapter.execute_command(RobotCommand("c3", "amr_01", "MOVE", 0.8, {"linear_mps": 0.5}), now=0.8)
    _check("corrupt_sensor_blocks_motion", r_sens.status == CommandStatus.REJECTED_SAFETY, r_sens.detail)
    adapter.sensors.ingest(SensorReading("lidar_1", SensorKind.LIDAR, 0.9, {"ranges": [1.2]}, simulated=True))

    # 4. Command timeout handled safely.
    r_to = adapter.execute_command(RobotCommand("c4", "amr_01", "MOVE", 0.0, {"linear_mps": 0.5}, timeout_s=1.0), now=5.0)
    _check("command_timeout_handled", r_to.status == CommandStatus.TIMED_OUT, r_to.detail)

    # 5. Low battery rejected.
    adapter.battery_soc = 0.05
    r_bat = adapter.execute_command(RobotCommand("c5", "amr_01", "NAVIGATE", 1.0, {"goal_node": "drop_1"}), now=1.0)
    _check("low_battery_rejected", r_bat.status == CommandStatus.REJECTED_SAFETY, r_bat.detail)
    adapter.battery_soc = 0.80

    # 6. Navigation failure on missing goal.
    r_nav = adapter.execute_command(RobotCommand("c6", "amr_01", "NAVIGATE", 1.0, {}), now=1.0)
    _check("missing_nav_goal_fails", r_nav.status == CommandStatus.FAILED, r_nav.detail)

    # 7. Communication loss triggers safe stop.
    r_comm = adapter.execute_command(RobotCommand("c7", "amr_01", "MOVE", 20.0, {"linear_mps": 0.5}), now=20.0)
    _check("comm_loss_safe_stop", r_comm.status == CommandStatus.REJECTED_SAFETY and adapter.nav_state == "SAFE_STOP", r_comm.detail)

    # 8. Emergency stop broadcast engages E-stop.
    bridge.broadcast_estop(t=21.0)
    _check("estop_broadcast_engaged", adapter.estop_active and adapter.nav_state == "ESTOPPED")

    # 9. Hardware mode requires explicit opt-in.
    blocked_hw = False
    try:
        RobotHardwareConfig(robot_id="hw_01", mode=ExecutionMode.HARDWARE_ADAPTER)
    except ValueError:
        blocked_hw = True
    _check("hardware_mode_requires_opt_in", blocked_hw)

    passed = sum(1 for c in checks if c["passed"])
    return {
        "evidence_level": "simulated_hil",
        "physical_hardware_validated": False,
        "passed": passed,
        "total": len(checks),
        "all_passed": passed == len(checks),
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run simulated HAL HIL checks.")
    parser.add_argument(
        "--out",
        default=str(REPO / "generated" / "hal_hil_report.json"),
        help="Path for JSON report output.",
    )
    args = parser.parse_args(argv)
    res = run_simulated_hil()
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
