# Hardware Integration, HIL Testing, and Deployment Readiness Guide

> **Status:** Software-only implementation and simulated/virtual-bus HIL checks.
> **No physical robot, CAN drive, IMU, LiDAR, BMS, or independent safety channel
> has been physically validated or safety-certified.** Do not operate hardware
> around people or property on the basis of this repository.

## 1. Architecture and Reuse

This subsystem extends existing repository packages without adding duplicate
abstraction layers or external dependencies:

- `src/valtoryn_facility/valtoryn_facility/connection_manager.py`: bounded
  connection state machine (`DISCONNECTED`, `CONNECTING`, `CONNECTED`,
  `DEGRADED`, `RECOVERING`, `FAULTED`, `SHUTDOWN`), monotonic heartbeat timeouts,
  exponential-backoff recovery with hard retry limits, and a bounded error ring
  buffer.
- `src/valtoryn_facility/valtoryn_facility/hardware_driver.py`: `DriverBackend`
  protocol, `DriveDaemonTcpDriver` (TCP JSON-lines client for `DriveDaemon`),
  `SimulatedDriverBackend`, runtime dependency probing, capability discovery,
  and the `SUPPORTED_HARDWARE_INTERFACES` catalog.
- `src/valtoryn_facility/valtoryn_facility/hardware_hal.py`: fleet-level
  `RobotHardwareAdapter`, `HardwareSafetyValidator`, recursive finite-number
  sensor validation, acceleration-limit checks, E-stop confirmation interlock,
  startup readiness check, controlled shutdown, and `HardwareFleetBridge`
  (`register_driver`, `readiness_check`).
- `src/valtoryn_drive/valtoryn_drive/`: CiA 402 protocol codec (`OD_ERROR_REGISTER = 0x1001`,
  `OD_IDENTITY_PRODUCT = 0x1018:02` `[FACT]`), virtual CAN bus, master-side
  per-node NMT addressing, non-finite velocity refusal, segmented SDO download
  deadline/toggle checks, standard 8-byte virtual EMCY framing, and partial-zero
  command watchdog preservation.
- `src/valtoryn_diff_drive/`: strict JSON numeric/bool parsing, `EINTR`-safe
  socket I/O, JSON escaping of joint names, propagation of daemon
  `control_fault`, `bus_state == "bus_off"`, and `heartbeat_ok == false`, and
  error-reply checking in `disable()`.
- `src/valtoryn_safety/`: `verdict_from_gate_message()` cross-checking
  `motion_allowed` against `verdict` and stamp-based freshness in
  `safety_gate_consumer_node.py`.
- `src/valtoryn_facility/valtoryn_facility/exporters.py`: VDA 5050 v3
  `vehicle_state()` accepts `emergency_stop` (`MANUAL`, `REMOTE`, `NONE`) and
  `field_violation` instead of hardcoding `"NONE"`.

## 2. Supported Hardware Interfaces

| Interface | Standard ROS / Protocol Interface | Repository Status | Notes |
|---|---|---|---|
| LiDAR (2D) | `sensor_msgs/msg/LaserScan` (`/scan`) | `gazebo_only` | No physical LiDAR driver validated; `/scan_rear` not yet wired into Nav2 costmap. |
| IMU | `sensor_msgs/msg/Imu` (`/imu/data`) | `not_implemented_physical` | `gz-sim-imu-system` world plugin only; `tools/allan_variance.py` exists offline. |
| Wheel encoders | `ros2_control` position/velocity (TPDO1 `0x6064`/`0x606C`) | `implemented_virtual` | Mock loopback, Gazebo, and `VirtualCanBus` only. |
| Motor controllers | CiA 402 RPDO1/TPDO2/SDO/NMT via `DriveDaemon` | `implemented_virtual` | Physical `socketcan:` blocked behind `--allow-unvalidated-physical-bus` and real EDS. |
| Battery telemetry | `sensor_msgs/msg/BatteryState` / `SafetyStatus.battery_soc` | `software_contract` | `DriveDaemonTcpDriver.read_battery_soc()` returns `None` rather than fabricating data. |
| Emergency stop | `valtoryn_interfaces/msg/SafetyStatus` (read-only) | `software_groundwork` | Independent certified E-stop/STO must live outside ROS. `DriveDaemonTcpDriver.read_estop_active()` returns `None`. |
| Odometry | `nav_msgs/msg/Odometry` (`/diff_drive_controller/odom`) | `implemented_virtual` | Nominal `wheel_separation_multiplier = 1.0` `[EST]`; no EKF configured. |
| Camera | `sensor_msgs/msg/Image` / `PointCloud2` | `not_implemented_physical` | URDF generator currently emits 2D `gpu_lidar` only. |
| Localization | `tf` (`map->odom->base_link`), AMCL / SLAM Toolbox | `gazebo_only` | Simulated in Gazebo Harmonic only. |

## 3. Robot Configuration Profiles and Validation

`schemas/robot-config.schema.json` supports optional backward-compatible sections:
`dimensions`, `kinematics`, `battery`, `hardware`, and `navigation`. Cross-field
profile/backend rules (`simulation`+`physical` and `hardware`+`mock`/`gazebo`)
are enforced by `tools/check_config.py` and `tools/check_hardware_profile.py`.

Example HIL profile: `config/robots/ref-amr-diff-v1-hil.yaml`.
Environment templates: `config/deployments/hil.env.example` and
`config/deployments/hardware.env.example`.

Validate profiles, drive configs, capability discovery, and deployment templates:

```bash
python tools/check_config.py
python tools/check_hardware_profile.py
python tools/check_hardware_profile.py --report-json
python tools/gen_launch.py config/robots/ref-amr-diff-v1.yaml --backend physical --out-dir generated/
```

Passing `--backend physical` (or a `profile: hardware` config) generates Nav2
parameters with `use_sim_time: false` automatically.

> **Known config mismatch:** `config/drives/ref-amr-diff-v1.yaml` names joints
> `wheel_left` / `wheel_right`, while `tools/gen_urdf.py` and
> `tools/gen_launch.py` emit `wheel_left_joint` / `wheel_right_joint`.
> `tools/check_hardware_profile.py` surfaces this mismatch as a warning and must
> be resolved before physical `ros2_control` bring-up.

## 4. Hardware-in-the-Loop (HIL) Test Tiers

Run reproducible tiered HIL checks via `tools/run_hil_suite.py`:

```bash
python tools/run_hil_suite.py --tier offline,virtual_drive --out generated/hil_suite_report.json
python tools/run_hil_suite.py --tier all
```

| Tier | What runs | Hardware needed | Result when unavailable |
|---|---|---|---|
| `offline` | Profile validation, capability discovery, HAL limits (speed/accel/battery), nested NaN sensor checks, E-stop interlock, controlled shutdown, bounded connection recovery, VDA 5050 E-stop reporting, deployment profile checks | None | Executes deterministically |
| `virtual_drive` | Real TCP `DriveDaemonTcpDriver` against live in-process `DriveDaemon` on `VirtualCanBus` (ephemeral loopback port): enable, non-fabricated battery/E-stop, partial-zero watchdog preservation, virtual fault injection, disable | None | Executes deterministically |
| `ros_control` | ROS 2 Jazzy `ros2_control` and Nav2 integration | ROS 2 Jazzy (`tools/run_spike.py`, `colcon test`) | Reported honestly as `skipped` |
| `physical_hardware` | Real SocketCAN / CiA 402 bench conformance | Physical drive, real EDS, `python-can`, hardwired E-stop/STO | Reported honestly as `requires_physical_hardware` |

## 5. Hardware Requirements for Physical Bench Bring-Up

Before enabling physical flags (`--allow-unvalidated-physical-bus` and/or
`VALTORYN_ALLOW_UNVALIDATED_HARDWARE=true`), satisfy all prerequisites in
[DRIVE_BENCH_BRINGUP_RUNBOOK.md](DRIVE_BENCH_BRINGUP_RUNBOOK.md) and
[CAN_BENCH_VALIDATION.md](CAN_BENCH_VALIDATION.md):

- Independent hardwired dual-channel E-stop and verified STO outside ROS.
- Current-limited power supply, disconnect switch, and wheels lifted/secured.
- Real vendor EDS values replacing `model: unconfigured` in `config/drives/*.yaml`.
- Aligned joint names between URDF, `controllers.yaml`, and drive YAML.
- Proper CAN termination (120 Ohm each end) and common reference ground `[FACT]`.
- Scoped API credentials and TLS configuration for `VALTORYN_PROFILE=hardware`.

## 6. Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| `refusing a non-virtual CAN bus` | Fail-closed physical guard on `DriveDaemon` | Use `--bus virtual:hil0` for development, or pass `--allow-unvalidated-physical-bus` only on a supervised bench. |
| `unknown joint` error from `DriveDaemon` | Joint-name mismatch between URDF (`wheel_left_joint`) and drive config (`wheel_left`) | Run `python tools/check_hardware_profile.py` and align joint names in config. |
| `connection ... is FAULTED; call reset()` | Retry budget exhausted in `ConnectionManager` | Diagnose link/driver loss, confirm safe state, then call `reset(operator_confirmed=True)`. |
| `clear_estop()` returns `False` | Missing operator or hardware clearance confirmation | Verify physical E-stop/safety domain reset first; pass `operator_confirmed=True` (and `hardware_cleared=True` on non-simulated adapters). |
| `use_sim_time: true` on hardware | Generated using simulation defaults | Regenerate with `tools/gen_launch.py <cfg> --backend physical --use-sim-time false`. |
| `ros_control` reported `skipped` or `physical_hardware` reported `requires_physical_hardware` | Expected on hosts without ROS 2 or physical hardware | Run `ros-build-and-test` in CI / Ubuntu 24.04 Jazzy, or run `tools/run_drive_bench_check.py --bus socketcan:can0` on bench hardware. |

See also [HARDWARE_ABSTRACTION.md](../architecture/HARDWARE_ABSTRACTION.md),
[HARDWARE_INTERFACE_SPECIFICATION.md](HARDWARE_INTERFACE_SPECIFICATION.md), and
[DEPLOYMENT_AND_ROLLBACK.md](DEPLOYMENT_AND_ROLLBACK.md).
