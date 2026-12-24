# R12 — Drive Bus Bring-Up: What to Fix Before Real Hardware

> **Status:** Research note dated 2026-12-24, checked against commit `4077d0b`. No physical drive, CAN adapter or IMU was
> used. Results come from the virtual bus and from reading source code. Nothing here is safety-rated.
> **Workstream:** R12 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source, cited file, or a result reproduced on the virtual bus · **[CALC]** calculated ·
**[EST]** estimate · **[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established.

## 1. Scope and method

R02 and R03 cover drives, CiA 402 and sensors in general. This note looks at one question for issues #18 to #20: how does
our software master (`valtoryn_drive`) behave when the bus or the computer misbehaves? Each behaviour below was reproduced
with `PhysicalCiA402Drive` against `VirtualCiA402Drive`, or by passing a constructed frame to `SocketCanBus`.

## 2. Findings

### 2.1 A dead master leaves the wheels turning

- [FACT] After a 5 rad/s command, all master traffic was stopped. Two seconds later the virtual drive was still in
  `operation_enabled` at 5 rad/s.
- [FACT] The daemon's 0.5 s command watchdog runs inside the daemon. It covers a silent ROS client, not a daemon that has
  crashed or a cable that has come off.
- [FACT] CANopen defines a heartbeat that tells its consumers whether a producer is alive [R12-S01]. Our master consumes the
  drive's heartbeat but produces none, and the bring-up sequence does not configure the drive to watch for one.

### 2.2 `disable()` cancels its own quick stop

- [FACT] `disable()` sends *quick stop* and, 0.03 ms later in our run, *disable voltage*. The drive passed through
  `quick_stop_active` straight to `switch_on_disabled` with the wheel still at 5 rad/s.
- [FACT] In the CiA 402 state machine as implemented by the independent `canopen` library, *disable voltage* leaves
  `QUICK STOP ACTIVE` for `SWITCH ON DISABLED` [R12-S02]. Power is removed, so the robot coasts instead of braking.

### 2.3 CAN error frames are misread

- [FACT] `python-can` enables kernel error frames by default and marks them with `is_error_frame`; for these frames the
  identifier holds the error class [R12-S03]. Our `SocketCanBus._dispatch` never checks the flag.
- [FACT] The kernel's *bus off* class is `0x40` [R12-S04]. Nothing subscribes to that identifier, so our master does not
  notice that the controller has left the bus.
- [FACT] Some classes match real identifiers. "Bus error" with "lost arbitration" is `0x82`, which is the emergency message
  of node 2, one of our two wheel drives. Injecting it latched a drive fault that no drive had reported.
- [FACT] By default a controller stays in *bus off*. Automatic restart needs `restart-ms` to be set, or the application must
  watch error frames and restart the controller itself [R12-S05].

### 2.4 "Error reset" is treated as an error

[FACT] An emergency message with code `0x00xx` means that the error has cleared [R12-S06]. Our `_on_emcy` sets the fault
flag for every emergency message, including this one. The next status message corrects the flag.

### 2.5 Options for the ROS side

- [FACT] `ros2_canopen` supports Jazzy, offers a `ros2_control` system interface for CiA 402 drives, and can be tested on a
  virtual CAN interface. Its README says it is not yet ready for production use [R12-S07].
- [FACT] `ros2_control` can run a slow hardware component in its own thread, with periodicity statistics
  [R12-S08]. This matters if bus access blocks, as audit finding ROS-08 reports for our daemon client.

### 2.6 Measuring the sensors

- [FACT] The `allan_variance_ros` tool asks for at least three hours of stationary IMU data on a damped surface [R12-S09].
- [FACT] `robot_localization` advises fusing velocity rather than position when wheel odometry provides both, and giving
  real covariances instead of large values to hide a signal [R12-S10].

## 3. Recommendations for Valtoryn

1. [REC] Treat loss of the master as the first bench test: produce a master heartbeat, configure the drive's consumer
   heartbeat and its reaction, unplug the cable, and record the time and distance to standstill.
2. [REC] In `disable()`, send quick stop, wait for standstill or a deadline, then remove voltage. Report which of the two
   happened.
3. [REC] Separate error frames in `SocketCanBus`: raise a bus fault on *bus off*, count the rest, and never pass them to
   identifier subscribers. Set `restart-ms` to 0 and recover only through a deliberate enable.
4. [REC] Make the virtual bus able to produce these faults, so that each one has a test before hardware arrives.
5. [REC] Compare our master with `ros2_canopen` on the same virtual drive before writing more protocol code. If it passes
   the same fault tests, prefer it; record the result in an ADR.
6. [REC] Keep safe torque off outside this software. None of these fixes replaces it (see R08).

## 4. Limitations of this research

The CiA documents are sold or restricted and their full text was not inspected; statements rest on CiA's public pages and
on independent open-source implementations. The virtual drive holds its speed exactly, which a real drive may not.

## 5. Unresolved questions

1. Which drive will be used, and does it support a consumer heartbeat with a configurable reaction?
2. Which quick-stop reaction does that drive use by default?
3. What bus load do two drives and an IMU create at the chosen bit rate?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R12-S01 | Error control protocols | CAN in Automation (CiA) | https://www.can-cia.org/can-knowledge/error-control-protocols | n/a (not stated) | 2026-12-24 | Purpose of the heartbeat protocol |
| R12-S02 | canopen profiles/p402.py | canopen-python project | https://raw.githubusercontent.com/canopen-python/canopen/master/canopen/profiles/p402.py | n/a (branch head) | 2026-12-24 | CiA 402 transition table |
| R12-S03 | python-can socketcan.py | hardbyte / python-can | https://raw.githubusercontent.com/hardbyte/python-can/main/can/interfaces/socketcan/socketcan.py | n/a (branch head) | 2026-12-24 | Error frames enabled by default; identifier masking |
| R12-S04 | linux/can/error.h | Linux kernel | https://raw.githubusercontent.com/torvalds/linux/master/include/uapi/linux/can/error.h | n/a (branch head) | 2026-12-24 | Error class values |
| R12-S05 | SocketCAN | Linux kernel documentation | https://docs.kernel.org/networking/can.html | n/a (not stated) | 2026-12-24 | Bus-off recovery and `restart-ms` |
| R12-S06 | canopen emcy.py | canopen-python project | https://raw.githubusercontent.com/canopen-python/canopen/master/canopen/emcy.py | n/a (branch head) | 2026-12-24 | Meaning of emergency code 0x00xx |
| R12-S07 | ROS2 CANopen README | ROS-Industrial | https://raw.githubusercontent.com/ros-industrial/ros2_canopen/master/README.md | n/a (branch head) | 2026-12-24 | Supported distributions, interfaces, maturity |
| R12-S08 | Running Hardware Components Asynchronously (jazzy) | ros-controls | https://raw.githubusercontent.com/ros-controls/ros2_control/jazzy/hardware_interface/doc/asynchronous_components.rst | n/a (branch head) | 2026-12-24 | Asynchronous hardware components |
| R12-S09 | Allan Variance ROS README | Oxford Dynamic Robot Systems Group (ori-drs) | https://raw.githubusercontent.com/ori-drs/allan_variance_ros/master/README.md | n/a (branch head) | 2026-12-24 | Recording length and method |
| R12-S10 | Preparing Your Data for Use with robot_localization (jazzy) | cra-ros-pkg | https://raw.githubusercontent.com/cra-ros-pkg/robot_localization/jazzy-devel/doc/preparing_sensor_data.rst | n/a (branch head) | 2026-12-24 | Fusing odometry; covariances |

### Sources that could not be inspected (not cited)

- CiA 301, CiA 402-2 and IEC 61800-7-201: full text not inspected.
