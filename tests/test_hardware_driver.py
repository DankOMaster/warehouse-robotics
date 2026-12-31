#!/usr/bin/env python3
"""Tests for DriveDaemonTcpDriver, SimulatedDriverBackend, capabilities, and VDA E-stop."""
from __future__ import annotations

import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_drive.daemon import DriveDaemon, JointSpec
from valtoryn_facility.deployment_config import evaluate_deployment
from valtoryn_facility.exporters import vehicle_state
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.hardware_driver import (
    DriveDaemonTcpDriver,
    SimulatedDriverBackend,
    discover_robot_capabilities,
    interface_catalog,
    probe_runtime_dependencies,
)
from valtoryn_tooling._common import load_yaml

ROOT = Path(__file__).resolve().parent.parent


class HardwareDriverTests(unittest.TestCase):
    def _start_daemon(self, name: str, timeout: float = 0.2):
        daemon = DriveDaemon(
            bus_spec=f"virtual:{name}",
            joints=[
                JointSpec(name="wheel_left_joint", node_id=2, max_velocity=10.0),
                JointSpec(name="wheel_right_joint", node_id=3, max_velocity=10.0),
            ],
            control_period=0.005,
            command_timeout=timeout,
        )
        daemon.start_control_loop()
        thread = threading.Thread(target=daemon.serve_forever, args=("127.0.0.1", 0), daemon=True)
        thread.start()
        deadline = time.monotonic() + 2.0
        while daemon._listener is None and time.monotonic() < deadline:
            time.sleep(0.01)
        assert daemon._listener is not None
        port = daemon._listener.getsockname()[1]
        return daemon, port

    def test_physical_mode_driver_requires_opt_in(self) -> None:
        with self.assertRaises(ValueError):
            DriveDaemonTcpDriver("tcp://127.0.0.1:7700", simulated=False)
        driver = DriveDaemonTcpDriver(
            "tcp://127.0.0.1:7700", simulated=False, allow_unvalidated_hardware=True
        )
        self.assertFalse(driver.is_simulated)

    def test_tcp_driver_round_trip_against_real_daemon(self) -> None:
        daemon, port = self._start_daemon("drv-tcp")
        driver = DriveDaemonTcpDriver(f"tcp://127.0.0.1:{port}", simulated=True)
        try:
            driver.connect()
            self.assertEqual(driver.heartbeat()["type"], "heartbeat")
            self.assertIsNone(driver.read_battery_soc())
            self.assertIsNone(driver.read_estop_active())

            enabled = driver.enable()
            self.assertTrue(enabled["enabled"])
            snap = driver.send_velocity_command(
                {"wheel_left_joint": 1.5, "wheel_right_joint": -1.0}
            )
            self.assertAlmostEqual(snap["drives"]["wheel_left_joint"]["target_velocity"], 1.5, places=3)

            with self.assertRaises(ValueError):
                driver.send_velocity_command({"wheel_left_joint": float("nan")})

            fault = driver.inject_virtual_fault("wheel_left_joint", 0x7500)
            self.assertTrue(fault["drives"]["wheel_left_joint"]["fault"])
            disabled = driver.disable()
            self.assertFalse(disabled["enabled"])
        finally:
            driver.disconnect()
            daemon.stop()

    def test_simulated_driver_backend_contract(self) -> None:
        backend = SimulatedDriverBackend(("wheel_left_joint", "wheel_right_joint"), battery_soc=0.75)
        backend.connect()
        self.assertTrue(backend.is_simulated)
        self.assertEqual(backend.read_battery_soc(), 0.75)
        self.assertFalse(backend.read_estop_active())

        backend.enable()
        snap = backend.send_velocity_command({"wheel_left_joint": 2.0, "wheel_right_joint": 2.0})
        self.assertGreater(snap["drives"]["wheel_left_joint"]["position"], 0.0)

        backend.set_estop(True)
        self.assertTrue(backend.read_estop_active())
        with self.assertRaises(RuntimeError):
            backend.enable()
        with self.assertRaises(ValueError):
            backend.set_battery_soc(1.5)
        backend.disconnect()

    def test_capability_discovery_and_interface_catalog(self) -> None:
        cfg = load_yaml(ROOT / "config" / "robots" / "ref-amr-diff-v1-hil.yaml")
        drive_cfg = load_yaml(ROOT / "config" / "drives" / "ref-amr-diff-v1.yaml")
        caps = discover_robot_capabilities(cfg, drive_cfg)
        self.assertFalse(caps.physical_hardware_validated)
        self.assertEqual(caps.drive_kind, "differential")
        self.assertIn("lidar_2d", caps.supported_interfaces)
        self.assertIn("battery_telemetry", caps.supported_interfaces)
        self.assertIn("camera", caps.missing_interfaces)
        self.assertTrue(any("unconfigured" in n for n in caps.notes))

        catalog = interface_catalog()
        names = {item["name"] for item in catalog}
        for required in ("lidar_2d", "imu", "wheel_encoders", "motor_controllers", "battery_telemetry", "emergency_stop", "odometry", "camera", "localization"):
            self.assertIn(required, names)

    def test_probe_runtime_dependencies_handles_specless_stub(self) -> None:
        stub = types.ModuleType("rclpy")
        with mock.patch.dict("sys.modules", {"rclpy": stub}):
            deps = probe_runtime_dependencies()
        self.assertFalse(deps["rclpy"])

    def test_vda_vehicle_state_reports_estop_and_rejects_invalid_enum(self) -> None:
        fac = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
        state = vehicle_state(
            fac, "r1", "", 0, [], [], "", 0, emergency_stop="REMOTE", field_violation=True
        )
        self.assertEqual(state["safetyState"]["activeEmergencyStop"], "REMOTE")
        self.assertTrue(state["safetyState"]["fieldViolation"])
        with self.assertRaises(ValueError):
            vehicle_state(fac, "r1", "", 0, [], [], "", 0, emergency_stop="AUTOACK")

    def test_deployment_config_hil_and_hardware_validation(self) -> None:
        hil_ok = evaluate_deployment({"VALTORYN_PROFILE": "hil", "VALTORYN_CAN_BUS": "virtual:hil0"})
        self.assertTrue(hil_ok["valid"])
        hil_bad = evaluate_deployment({"VALTORYN_PROFILE": "hil", "VALTORYN_CAN_BUS": "socketcan:can0"})
        self.assertFalse(hil_bad["valid"])
        hw_bad = evaluate_deployment({"VALTORYN_PROFILE": "hardware", "VALTORYN_CAN_BUS": "virtual:v0"})
        self.assertFalse(hw_bad["valid"])
        hw_ok = evaluate_deployment({
            "VALTORYN_PROFILE": "hardware",
            "VALTORYN_API_TOKEN": "token-123",
            "VALTORYN_ROBOT_CONFIG": "config/robots/ref-amr-diff-v1.yaml",
            "VALTORYN_DRIVE_CONFIG": "config/drives/ref-amr-diff-v1.yaml",
            "VALTORYN_CAN_BUS": "socketcan:can0",
            "VALTORYN_ALLOW_UNVALIDATED_HARDWARE": "true",
        })
        self.assertTrue(hw_ok["valid"], hw_ok["issues"])


if __name__ == "__main__":
    unittest.main()
