#!/usr/bin/env python3
"""Unit and simulated-HIL tests for the fleet Hardware Abstraction Layer."""
from __future__ import annotations

import unittest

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

try:
    from valtoryn_tooling.run_hal_hil_check import run_simulated_hil
except ModuleNotFoundError:
    from run_hal_hil_check import run_simulated_hil  # type: ignore[no-redef]


class HardwareHalTests(unittest.TestCase):
    def test_hardware_mode_disabled_by_default(self) -> None:
        cfg = RobotHardwareConfig(robot_id="r1")
        self.assertEqual(cfg.mode, ExecutionMode.SIMULATION)
        with self.assertRaises(ValueError):
            RobotHardwareConfig(robot_id="hw1", mode=ExecutionMode.HARDWARE_ADAPTER)
        hw_cfg = RobotHardwareConfig(
            robot_id="hw1",
            mode=ExecutionMode.HARDWARE_ADAPTER,
            drive_kind=DriveKind.OMNIDIRECTIONAL,
            allow_unvalidated_hardware=True,
        )
        bridge = HardwareFleetBridge()
        ad = bridge.register(hw_cfg, t=0.0)
        self.assertFalse(ad.is_simulated)

    def test_sensor_validation_and_simulated_labeling(self) -> None:
        bridge = HardwareFleetBridge()
        ad = bridge.register(RobotHardwareConfig(robot_id="r1"), t=0.0)
        ad.sensors.register("imu_1", SensorKind.IMU, max_age_s=1.0, required_for_motion=True, simulated=True)
        bad = ad.sensors.ingest(SensorReading("imu_1", SensorKind.IMU, 0.1, float("nan"), simulated=True))
        self.assertFalse(bad.valid)
        self.assertTrue(bad.simulated)
        self.assertEqual(ad.sensors.unhealthy_required(0.2), ["imu_1"])

    def test_estop_and_read_commands_work_under_fault(self) -> None:
        bridge = HardwareFleetBridge()
        ad = bridge.register(RobotHardwareConfig(robot_id="r1"), t=0.0)
        ad.set_estop(True, 0.5)
        self.assertEqual(
            ad.execute_command(RobotCommand("m1", "r1", "MOVE", 0.5, {"linear_mps": 0.4}), now=0.5).status,
            CommandStatus.REJECTED_SAFETY,
        )
        self.assertEqual(
            ad.execute_command(RobotCommand("d1", "r1", "DIAGNOSTICS", 0.5), now=0.5).status,
            CommandStatus.ACKNOWLEDGED,
        )

    def test_simulated_hil_harness_all_scenarios_pass(self) -> None:
        report = run_simulated_hil()
        self.assertTrue(report["all_passed"], report["checks"])
        self.assertFalse(report["physical_hardware_validated"])


if __name__ == "__main__":
    unittest.main()
