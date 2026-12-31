# Hardware abstraction — Valtoryn platform

> **Status:** Architecture specification with partial software implementation. Mock/Gazebo interfaces, the C++ ROS hardware plugin, a virtual CiA 402 model, a software CiA 402 master (`PhysicalCiA402Drive`), a python-can SocketCAN transport and a TCP drive client exist. The master and transport have only been exercised against the virtual bus; the physical SocketCAN/CiA 402 backend has never run against hardware and is not validated; do not infer physical readiness from generated URDF or a successful virtual-drive test. See [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md).
> **Basis:** R02 §3.2/§5, R03 §15, R04 §2.2, R05 §5.1, R08 §4.

## 1. Boundary definition

The hardware-abstraction layer (HAL, architecture layer L3) is the single seam between robot software and
physical or simulated hardware. Everything above it (autonomy, core, fleet, applications) is identical across
backends; everything below it is backend-specific.

```
robot software ──► ros2_control (Controller Manager + Resource Manager)
                        │ pluginlib hardware components
                        ▼
        ┌───────────────┼───────────────────┐
        ▼               ▼                   ▼
   real hardware   Gazebo (gz_ros2_control)  mock hardware
   (drivers, MCU,  (simulated joints,        (GenericSystem /
    safety read-    sensors, physics)         loopback for tests)
    only link)
```

- Real-time control runs inside ros2_control's controller manager loop (default 100 Hz, configurable via
  `update_rate`; RT scheduling via `thread_priority`, `cpu_affinity`, `lock_memory`) (R04 §2.2 [FACT]).
- Safety functions are **not** in this layer's command path: the safety domain is separate hardware; HAL only
  *reads* safety state (R08 §4).

## 2. ros2_control structure (adopted as-is)

| Element | Role | Basis |
|---|---|---|
| Resource Manager | Loads hardware components via pluginlib; manages lifecycle and command/state interfaces | R04 §2.2 [FACT] |
| Controller Manager | Loads/activates controllers; matches required↔provided interfaces; runs read→update→write loop | R04 §2.2 |
| Hardware component types | System (multi-DOF, one channel), Sensor (read-only), Actuator (1-DOF) | R04 §2.2 [FACT] |
| URDF `<ros2_control>` tag | Declares components, joints, sensors, `<gpio>`, command/state interfaces with types, min/max/initial values, groups | R02 §3.2 [FACT] |
| Interface data types | double default; float32, bool, int/uint 8–32 via `data_type` | R02 §3.2 [FACT] |
| Limit enforcement | `enforce_command_limits` default true; limits come from robot description — the description is an enforced input | R02 §3.2 [FACT] |
| `fallback_controllers` | Safety-relevant: configured per robot | R02 §3.2 |

**Known limitations (must re-verify on pinned Lyrical — RESEARCH_AUDIT A-4):** URDF reload unsupported;
hardware component reaching FINALIZED is unrecoverable without plugin reload and no reload service exists
(R02 §3.2, §5.6 [FACT on Rolling docs]). Design consequence: cold reconfiguration (Tier 0) is the default;
recovery from FINALIZED is a supervisor process restart, and this path must be tested (R02 R17).

## 3. Chassis kinematics interface (Valtoryn addition)

ros2_control abstracts joints, not locomotion class. Valtoryn adds a **Chassis** contract above it:

| Member | Content | Basis |
|---|---|---|
| `kinematics_type` | Extensible enum (DIFFERENTIAL, OMNIDIRECTIONAL, ACKERMANN, TRICYCLE, SWERVE, …) | R03 §2.1, VDA 5050 extensible kinematics [FACT R02-S27] |
| `forward/inverse` | Twist↔wheel mapping per chassis (diff: `v=r(uL+uR)/2`, `ω=r(uR−uL)/2d`; mecanum/omni/swerve/Ackermann formulas in R03 §2.1) | R03 §2.1 [CALC from R03-S25] |
| `odom` | Wheel odometry with per-chassis covariance; systematic-error calibration (UMBmark-style for diff drive) | R03 §2.2, R03-S29 [FACT] |
| `limits` | Wheel speed, acceleration, steering limits; declared in manifest | R02 R9 |
| `calibration` | Commissioning routine per chassis | R03 §15.1 [REC] |

Controllers used per kinematics (existing, R04 §2.2 [FACT]): `diff_drive_controller`,
`mecanum_drive_controller`, `omni_wheel_drive_controller`, `steering_controllers_library` (bicycle/tricycle/
Ackermann). No swerve controller located — swerve support is [UNRESOLVED] pending a custom controller or
upstream contribution (R03 unresolved #3).

## 4. Actuator and drive boundary

The interface is intended to support interchangeable drive families (R03 §15.6 [REC]); the currently implemented
CiA 402 path is a virtual-drive software model plus a master-side software adapter that has only been exercised against that model. Physical drive integration is tracked separately in issue #18.

| Backend | Interface | Status |
|---|---|---|
| CiA 402 over CANopen | Industrial drives (e.g. Oriental BLV-R class) | `ros2_canopen` self-declared "not yet ready for production" [FACT R03-S49]; needs conformance testing |
| CAN/CAN-FD | ODrive-class drives | `odrive_node` ROS 2 package exists [FACT R03-S46] |

Requirements on the interface: velocity/effort command + position/velocity feedback, current/torque limits,
STO status read-back (read-only to ROS), fault reporting. Functional-safety signals (STO, SS1, safe speed) are
consumed as *state*; actuation of them stays in the safety domain (R08 §4, R03 §15.5).

## 5. Sensor boundary

| Class | Examples (shortlist, not selected) | Notes |
|---|---|---|
| Safety LiDAR | SICK nanoScan3, Hokuyo UAM-05LPA | Safety outputs stay in safety domain; ROS driver publishes raw data only — raw ROS data carries no safety function [FACT R03-S03] |
| Navigation LiDAR | RPLIDAR S2E, Ouster OS1, Livox Mid-360 | Driver availability on pinned distro is Gate B (R04 §4.3) |
| IMU | Bosch BMI088 class | Mounted rigidly near rotation centre; Allan-variance calibration required [R03 §8] |
| Depth camera | RealSense D400, Orbbec Gemini, Luxonis OAK | Front obstacle/pallet-pocket sensing; minimum-Z drives mount height [R03 §9] |

Collision Monitor constraint (R08): Nav2 Collision Monitor may use only sensors **not shared** with the safety
layer; never configure it on safety-scanner data as if it were protective.

## 6. Power boundary

- Battery/BMS protection path is safety-relevant hardware, outside ROS command path (R03 §11, R08 §4).
- ROS-visible power interface: state of charge, pack voltage, charge state, fault flags — via a ros2_control
  Sensor/GPIO component or diagnostics.
- Charging handshake (digital, e.g. CAN) before charge current enable; contact-dock design is an open item
  (R03 unresolved #13).
- Simulation battery model is insufficient alone (no torque coupling, known Gazebo issues) → Valtoryn power
  model behind this seam (R05 §3.7).

## 7. Compute boundary

- Primary candidate: Jetson Orin class (AI workloads); ROS 2 Jazzy on Ubuntu 24.04 is the maintained software
  baseline following Gate G-A / ADR-013. The final compute board, JetPack/BSP, carrier and thermal configuration
  remain subject to supplier selection and hardware validation. Pi 5 remains a possible gateway/diagnostic node.
- MCU layer (STM32 class): hard real-time wheel/steer loops, brake and watchdog handling; micro-ROS optional
  convenience bridge, never a safety layer (R03 §12 [REC]).
- Real-time path: motor control inside ros2_control CM loop and/or MCU; ROS graph is not the RT path for
  anything safety-adjacent (R04 §2.8, R08 §4).

## 8. Backend conformance contract

Every backend (real, Gazebo, mock, HIL) must implement the same interface set for a given configuration:

| Requirement | Detail |
|---|---|
| Declarative backend selection | Selected in robot configuration via `target.backend` enum (`mock`, `gazebo`, `physical`) |
| Plugin mapping in URDF generator | `mock`: `<plugin>valtoryn_diff_drive/DiffDriveHardware</plugin>` with `mock_hardware: true`.<br>`gazebo`: `<plugin>gz_ros2_control/GazeboSimSystem</plugin>` with `<gazebo>` system plugin.<br>`physical`: `<plugin>valtoryn_diff_drive/DiffDriveHardware</plugin>` with `mock_hardware: false` + `drive_daemon_url` (ADR-014: thin TCP client of the Valtoryn drive daemon, which owns the CAN bus). |
| Same command/state interface names, types, units, limits | Limits enforced identically (mock may relax for testability, declared in config) |
| Same lifecycle semantics | configure→activate→read/write→deactivate→cleanup; error→FINALIZED |
| Physical backend availability | The C++ plugin contains a TCP daemon client and fails closed on connection/protocol/fault errors. On the virtual bus the daemon hosts `VirtualCiA402Drive` slaves; on a SocketCAN bus it acts as master through `PhysicalCiA402Drive` and refuses to start unless `--allow-unvalidated-physical-bus` is given (and `--allow-placeholder-eds` while the EDS mapping is a placeholder). The master path has never run against a physical drive. **Physical motion is not validated and must not be assumed available.** |
| Same diagnostics topics | Simulator reports simulated faults through the same path |
| Determinism label | Real: physical; sim: statistical (N-run gates per R05 §5.7) |

Mock hardware (`valtoryn_diff_drive/DiffDriveHardware`) supports software controller/launch testing, and Gazebo
physics simulation uses the standard `gz_ros2_control` system plugin. The C++ hardware component also contains a
TCP JSON-lines client for the Valtoryn drive daemon. On the virtual bus that daemon hosts `VirtualCiA402Drive`
objects; on a SocketCAN bus it would act as the CiA 402 master of the drives through `PhysicalCiA402Drive`, and it
refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is passed. The TCP path and
`tools/run_hil_check.py` demonstrate software interface behavior against virtual drives, and
`tools/run_drive_bench_check.py` is the harness for a future supervised bench run. None of them is a validated
physical backend or a physical HIL result.

## 9. Error handling contract

| Failure | Detected by | Response |
|---|---|---|
| Hardware component error | ros2_control `on_error` → FINALIZED | Supervisor restarts control process; robot requests safe state via task layer (never direct safety command) |
| Driver comms loss | Heartbeat/watchdog in driver | Lifecycle error; Nav2 bond-style degradation |
| Sensor dropout | Diagnostics + Nav2 costmap staleness | Costmap filters, degraded-mode policies per config |
| Safety state change | Read-only safety channel | Robot follows defined safe state for current mode; autonomy stack cannot override |
| Backend mismatch (sim vs declared profile) | Bring-up C3 identity check | Fail closed |

## 10. Open items (blocking freeze of this spec)

| ID | Item | Status |
|---|---|---|
| HA-1 | Re-verify "no URDF reload / FINALIZED unrecoverable" on Lyrical ros2_control docs | Open (A-4) |
| HA-2 | Chassis interface formal schema (message defs) | To be written with first implementation |
| HA-3 | Swerve controller availability | Unresolved (R03 #3) |
| HA-4 | CiA 402 conformance of chosen drives; `ros2_canopen` maturity | Unresolved (R03 #14) |
| HA-5 | MCU↔compute link choice (CAN vs Ethernet) and protocol | Open — decide with compute selection |
| HA-6 | Safety-state channel physical/electrical definition | Owned by safety case workstream (R08 programme) |


## 11. Current implementation status and hardware gate

The current verified backends are mock/software and Gazebo. The software drive model speaks the repository's CiA 402-like virtual protocol on an in-process bus. The ROS 2 hardware plugin can use a TCP client to exchange joint state/commands with that daemon, and the software HIL runner checks interface parity against the generated physical-backend URDF.

The real hardware path is still blocked:

1. No physical CAN bench result is present. The master (`PhysicalCiA402Drive`), `SocketCanBus` and `tools/run_drive_bench_check.py` have only been exercised on the virtual bus, and the hardware-only receive path is not covered by tests.
2. The EDS mapping is a placeholder (`model: unconfigured`); no vendor drive profile has been validated.
3. No physical safety channel exists.

At the fleet layer, `connection_manager.py`, `hardware_driver.py`, and the
extended `hardware_hal.py` now provide bounded connection recovery, a real TCP
`DriveDaemonTcpDriver` (returning `None` for unavailable BMS/E-stop channels
rather than fabricating telemetry), capability discovery, recursive sensor
finiteness checks, acceleration limits, E-stop confirmation interlocks, and
`HardwareFleetBridge.readiness_check()`. See
[HARDWARE_INTEGRATION_AND_HIL.md](../engineering/HARDWARE_INTEGRATION_AND_HIL.md)
for the HIL test tiers and troubleshooting guide.

A request to start the daemon on `socketcan:IFACE` is refused unless `--allow-unvalidated-physical-bus` is passed. This is intentional fail-closed behavior, so a bench bring-up cannot start by accident and no virtual result is mistaken for a real motor adapter. Issue [#18](https://github.com/valtoryn/warehouse-robotics/issues/18) tracks the physical CAN path and bench validation. Do not connect real motors or claim a physical backend until that issue is resolved with code and evidence.

The independent safety-domain boundary remains outside ROS. The repository's safety-gate code does not implement protective functions, STO, emergency-stop circuits, or safety certification.

## 12. Differential-drive assumptions and generalization boundary (issue #346)

Two robot configurations validate the configuration pipeline today, and **both use the differential-drive chassis** (`com.valtoryn.chassis.differential`): Config A (`ref-amr-diff-v1`, single LiDAR) and Config B (`ref-amr-diff-v2-dual-lidar`, dual LiDAR). No non-differential chassis or validated payload module exists yet.

| File | Current assumption | Classification | Change required per new chassis / sensor / payload |
|---|---|---|---|
| `schemas/robot-config.schema.json` | No top-level `chassis.kinematics_type` enum; chassis params are free-form | Interface gap | Add optional `kinematics_type` (default `differential`) keeping existing configs valid |
| `tools/gen_urdf.py` | Fails without `chassis.differential` (line 125); emits two driven wheels + two casters (`DRIVE_WHEELS`, `CASTERS`) | Reference-robot-specific | Dispatch geometry/joints/`ros2_control` plugins by `kinematics_type` (diff, mecanum, omni, Ackermann, swerve) |
| `tools/gen_launch.py` | Looks up `chassis.differential` (lines 31, 61); emits `diff_drive_controller`; hardcodes single `/scan` observation source in Nav2 local costmap | Reference-robot-specific + interface gap | Select controller plugin by `kinematics_type`; emit all declared `sensor.lidar_2d` topics into Nav2 costmap observation sources |
| `tools/check_config.py` | Checks schema, manifests, frames, mounts, backend consistency | Generic (reusable) | Extend C2 check to validate controller/kinematics compatibility and payload retention/safety flags |
| `src/valtoryn_diff_drive/` | Two-wheel `DiffDriveHardware` plugin and TCP daemon client | Reference-robot-specific | Keep as differential-drive baseline; add separate `ros2_control` component per locomotion family |
| `config/robots/ref-amr-diff-v2.yaml` | Reuses chassis/compute, varies sensor poses, topics (`/scan`, `/scan_rear`), rates, and ranges | Generic (config-only) | Proves zero-code sensor addition in URDF; `gen_launch.py` does not yet wire `/scan_rear` into Nav2 |

**What must change per dimension:**
- **Chassis / locomotion:** kinematics plugin, wheel/steer joints, `ros2_control` controller YAML, UMBmark/equivalent calibration, physical stopping-distance and stability tests (E3/L3 per chassis).
- **Sensor set:** module manifest, mount claim, frame/topic parameters, Gazebo sensor generation (`gen_urdf.py`), Nav2 costmap `observation_sources` (`gen_launch.py`), and driver integration (e.g. IMU issue `#19`). Never share a safety scanner with Nav2.
- **Payload module:** payload geometry/inertia/CoM limits, footprint & speed-limit switching (`FR-A3`), retention sensing, hazard analysis, and replacing fail-closed stubs (`dock_robot_stub.hpp`, `payload_stubs.hpp`) only after physical validation.
