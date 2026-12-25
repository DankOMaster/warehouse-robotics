# R09 — ROS 2 Jazzy and Nav2 Integration Contracts

> **Status:** Research note dated 2026-12-24, checked against commit `4077d0b`. It compares what our launch files and
> parameters assume with what the upstream Jazzy sources do. Defects named here are open unless
> [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md) says otherwise.
> **Workstream:** R09 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source or cited file in this repository · **[CALC]** calculated · **[EST]** estimate ·
**[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established. All robot evidence is Gazebo simulation.

## 1. Scope and method

Question: which upstream behaviours must our bringup respect so that one, and only one, component can move the robot?
The upstream Jazzy sources were read directly. Runtime statements come from the logs of the repository's Simulation
workflow run `51451285770` on commit `da202cc`. This extends R04 (software stack) and does not repeat it.

## 2. Findings

### 2.1 The collision monitor cannot be switched off with the argument we pass

- [FACT] `nav2_bringup` on Jazzy has no `use_collision_monitor` argument [R09-S01], and its navigation launch always starts
  `collision_monitor` [R09-S02].
- [FACT] `IncludeLaunchDescription` raises an error only for a *missing required* argument. An unknown argument is set as a
  launch configuration and nothing reads it [R09-S03].
- [FACT] `warehouse_sim.launch.py` passes `use_collision_monitor:=False` when the safety gate is on, expecting the gate to
  become the only publisher of `/diff_drive_controller/cmd_vel`.
- [FACT] The log of the safety-gate job shows the lifecycle manager activating `collision_monitor` while
  `safety_gate_consumer` is logging `motion gate allow`. Both publish the drive command.

So with the gate enabled there are two publishers, and a `DENY` from the gate competes with live commands from the
monitor. The scheduled safety-gate job passes anyway because its scenarios never require a denial to stop the robot; CI
tests denial only with the gate nodes on their own, without Nav2. This confirms audit finding ROS-01.

### 2.2 The collision monitor polygons do nothing

- [FACT] All polygons in our three Nav2 parameter files use `action_type: "none"`, which upstream maps to `DO_NOTHING`
  [R09-S04]. The upstream default configuration uses a footprint polygon with `approach` [R09-S05].
- [FACT] The node still forces a stop when a configured source is invalid or times out [R09-S06].

In our configuration the monitor is a data-freshness check. It does not react to obstacles, although one polygon is called
`PolygonStop`.

### 2.3 Docking by dock ID would be refused

- [FACT] `DockDatabase` finds the plugin of a dock by the plugin's *instance name* [R09-S07]; the upstream README shows
  `type` set to such a name [R09-S08].
- [FACT] Our files name the instance `simple_charging_dock` but set `type: "opennav_docking::SimpleChargingDock"`, which is
  the class name. The lookup cannot match, so a request by dock ID should end in "Dock requested has no valid plugin!".
- [FACT] The same files place `station_dock` at (-7.0, 4.0), the position of `pick_1`. This includes the default
  single-robot file, which audit finding ROS-03 did not list.
- [UNRESOLVED] No docking goal has been sent, so the refusal is read from source, not observed.

### 2.4 TF relays and namespaces

- [FACT] `topic_tools relay` takes an input and output topic and the parameters `input_topic`, `output_topic` and `lazy`
  [R09-S09]. The QoS arguments our launch files pass are not documented options.
- [FACT] One three-robot CI run produced about 12,200 relay warnings about mixed durability on `/tf`.
- [FACT] Nav2 remaps `/tf` to a relative `tf` [R09-S02], so each namespaced robot expects its own TF topic. Our URDF
  generator documents a shared global `/tf`. The relays bridge two designs that disagree.

### 2.5 Two log messages that look alarming and one that matters

- [FACT] "CRITICAL FAILURE: SERVER … IS DOWN after not receiving a heartbeat" appears four times in the three-robot log,
  each time within 0.6 s *after* the launch received SIGINT. It is shutdown noise, not a control fault. Nav2's lifecycle
  manager watches servers through bonds with a 4 s default timeout [R09-S10].
- [FACT] `diff_drive_controller` drops commands older than `cmd_vel_timeout`, 0.5 s by default [R09-S11]. The runs log 135
  dropped commands and 48 "Velocity command timed out. Braking." messages.
- [UNRESOLVED] Whether those drops come from CI load, clock handling or the relays has not been measured.

### 2.6 What a single command path looks like upstream

- [FACT] `twist_mux` exists for this problem: it takes prioritised velocity topics and *locks* that block lower
  priorities, and publishes one output [R09-S12].

## 3. Recommendations for Valtoryn

1. [REC] Keep the monitor and place it *before* the gate: `cmd_vel_smoothed` → collision monitor → gate → controller. Give
   the monitor's `cmd_vel_out_topic` a different name when the gate is on, and remove the dead argument.
2. [REC] Add a test that counts publishers of the drive command topic at run time and fails unless it is exactly one, and a
   scenario in which the gate denies motion and the robot must stop.
3. [REC] Give the stop polygon a real action, then measure the scenario suite again before and after. Do not rename the
   polygon to hide the problem.
4. [REC] Set `type: "simple_charging_dock"` and move the dock to a charger node. Add one docking goal to the simulation.
5. [REC] Choose one TF design. A namespaced `/tf` per robot follows Nav2 and removes the relays; record it as an ADR.

**Update, 25 December 2026:** recommendations 1 and 2 are implemented, and the configuration part of 4. The findings above describe the code before that change.

## 4. Limitations of this research

The Nav2 documentation site could not be read page by page, so findings cite source code on the `jazzy` branch, which can
move. No ROS environment was available locally; runtime claims depend on CI logs of one run.

## 5. Unresolved questions

1. Which component causes the 135 dropped velocity commands?
2. Does docking by ID fail as the source says it must?
3. How far does a simulated robot travel between a gate denial and standstill?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R09-S01 | nav2_bringup bringup_launch.py (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_bringup/launch/bringup_launch.py | n/a (branch head) | 2026-12-24 | Declared launch arguments |
| R09-S02 | nav2_bringup navigation_launch.py (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_bringup/launch/navigation_launch.py | n/a (branch head) | 2026-12-24 | Collision monitor always started; TF remapping |
| R09-S03 | launch IncludeLaunchDescription (jazzy) | Open Robotics / ros2 | https://raw.githubusercontent.com/ros2/launch/jazzy/launch/launch/actions/include_launch_description.py | n/a (branch head) | 2026-12-24 | Handling of unknown and missing arguments |
| R09-S04 | nav2_collision_monitor polygon.cpp (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_collision_monitor/src/polygon.cpp | n/a (branch head) | 2026-12-24 | Meaning of `action_type` |
| R09-S05 | nav2_bringup nav2_params.yaml (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_bringup/params/nav2_params.yaml | n/a (branch head) | 2026-12-24 | Upstream default polygon |
| R09-S06 | nav2_collision_monitor collision_monitor_node.cpp (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_collision_monitor/src/collision_monitor_node.cpp | n/a (branch head) | 2026-12-24 | Stop on invalid source |
| R09-S07 | opennav_docking dock_database.cpp (jazzy) | Nav2 / Open Navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_docking/opennav_docking/src/dock_database.cpp | n/a (branch head) | 2026-12-24 | Dock plugin lookup by instance name |
| R09-S08 | nav2_docking README (jazzy) | Nav2 / Open Navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_docking/README.md | n/a (branch head) | 2026-12-24 | Example dock configuration |
| R09-S09 | topic_tools README (jazzy) | ros-tooling | https://raw.githubusercontent.com/ros-tooling/topic_tools/jazzy/README.md | n/a (branch head) | 2026-12-24 | Relay arguments and parameters |
| R09-S10 | nav2_lifecycle_manager lifecycle_manager.cpp (jazzy) | Nav2 / ros-navigation | https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_lifecycle_manager/src/lifecycle_manager.cpp | n/a (branch head) | 2026-12-24 | Bond timeout |
| R09-S11 | diff_drive_controller parameters (jazzy) | ros-controls | https://raw.githubusercontent.com/ros-controls/ros2_controllers/jazzy/diff_drive_controller/src/diff_drive_controller_parameter.yaml | n/a (branch head) | 2026-12-24 | Command timeout default |
| R09-S12 | twist_mux README | ros-teleop | https://raw.githubusercontent.com/ros-teleop/twist_mux/rolling/README.md | n/a (branch head) | 2026-12-24 | Priorities and locks for velocity topics |

### Sources that could not be inspected (not cited)

- Nav2 documentation pages for the collision monitor and docking server: the paths tried returned 404.
