# Product requirements — Valtoryn Warehouse Robotics platform

> **Status:** Product requirements and target scope. The requirements are not a claim that a complete product
> exists: several software requirements have partial implementations, while mechanical modularity, physical
> validation, safety certification, and production integrations remain open. Use
> [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md) for requirement-adjacent delivery evidence.
> **Basis:** audited research R01–R08 ([RESEARCH_AUDIT.md](../archive/RESEARCH_AUDIT.md)); all requirements are proposals for owner approval.
> **Evidence tags:** [FACT]/[CALC]/[EST]/[REC]/[UNRESOLVED] as defined in CONTRIBUTING.md; source citations use the research IDs.
> **Current status** (added 22 December 2026, checked against the code and [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md)): *Implemented* means the code exists and the CI gate exercises it; *Simulated* means exercised in Gazebo/Nav2 or the software simulator; *Partial* means part of the requirement exists; *Proposed* means nothing is implemented. Nothing in these tables is physically validated, and no row is a safety claim.

## 1. Product statement

A vendor-neutral, open-source, **fully modular autonomous warehouse robotics platform**: one software platform that
runs on different robot chassis, locomotion types, sensor sets and payload modules, from simulation through
hardware-in-the-loop to physical deployment. The first reference implementation is a modular differential-drive AMR.
Software modularity is delivered first; mechanical modularity is introduced progressively.

## 2. Scope

**In scope (proposed):**

- Robot-side autonomy software: hardware abstraction, locomotion control, localisation, mapping, navigation,
  task logic, diagnostics, fleet-facing interfaces.
- A robot configuration and capability-manifest layer enabling multiple robot variants from one platform.
- A simulation/digital-twin environment using the same software stack as hardware.
- Fleet-facing interoperability: a VDA 5050 v3 gateway and an internal facility model with exporters.
- Fleet coordination: a minimal reservation-based baseline coordinator plus an optional Open-RMF integration path.
- Warehouse task/order model and a WMS-facing API.
- Diagnostics, lifecycle management, configuration and version management.

**Out of scope (explicitly):**

- Safety certification or safety-rated software. Safety functions live in separate certified hardware; the platform
  consumes safety state only (R08 §4). No requirement here may be read as a safety claim.
- A new middleware, navigation stack, simulator, or safety layer (R01 §8 "do not build").
- Commercial fleet-manager feature breadth (R01 §7 implication).
- Physical hardware production: this milestone defines requirements and specifications, not a product.

## 3. Functional requirements

### 3.1 Modularity

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| FR-M1 | The platform shall run unmodified on at least two robot configurations (chassis/sensor/payload variants) selected by configuration, not code forks. | R02 §6, §7.2 [REC] | Implemented — two configurations (`ref-amr-diff-v1`, `-v2`) are generated and validated from configuration; checks and generation tests run in the CI gate. Both are differential-drive variants. |
| FR-M2 | Locomotion shall be a pluggable chassis module; differential drive is the first implementation; omnidirectional and other kinematics must be addable without changing planner interfaces. | R03 §15.1–15.2, R04 §4.1 [REC] | Partial — differential drive is implemented; no omnidirectional or other kinematics exists, so "without changing planner interfaces" is untested. |
| FR-M3 | Every module shall expose a lifecycle contract (configure/activate/deactivate/cleanup, error state) and a capability manifest. | R02 R3, R9 [REC] | Partial — `valtoryn_lifecycle` supervision logic and module manifests exist; several lifecycle and safety integrations are incomplete (IMPLEMENTATION_STATUS). |
| FR-M4 | The capability manifest shall be generated or validated against the robot description, never solely hand-written. | R02 §5.2 M3, F2 [REC] | Implemented — `tools/check_config.py` validates manifests against the robot description; it runs in the CI gate. |
| FR-M5 | Compatibility shall be checked at four gates: schema (C1), static resolution (C2), bring-up identity (C3), runtime monitoring (C4); safety-relevant changes pass a re-validation gate (C5). | R02 §5.4, R12 [REC] | Partial — C1 schema conformance and a C2-lite static check run in the CI gate (`check_config.py`); a bring-up identity check exists (`check_identity.py`). No runtime-monitoring gate (C4) and no safety re-validation gate (C5) was found in the code. |
| FR-M6 | Robot configuration shall be the single source of truth; URDF/xacro, launch files, controller parameters and manifest exports are generated artifacts. | R02 R5–R6, Clearpath/Husarion precedent [FACT R02-S47..S51] | Implemented — URDF, launch files and parameters are generated from the robot configuration (`gen_urdf.py`, `gen_launch.py`); smoke-tested in the CI gate. |
| FR-M7 | Software modularity shall use only ROS-native mechanisms (composable lifecycle nodes, pluginlib, ros2_control). No custom plugin runtime. | R02 §5.5 P3, R15 [REC] | Implemented — ros2_control and pluginlib are used and there is no custom plugin runtime. This is a design constraint; no test enforces it. |

### 3.2 Autonomy (reference robot)

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| FR-A1 | The reference robot shall navigate autonomously in a structured warehouse environment using Nav2 (planners, controllers, costmaps, behaviour trees, docking) behind a Valtoryn navigation interface. | R01 §3, R04 §4.1, R06 §8.1 [REC] | Simulated — Nav2 navigates the reference robot in Gazebo scenarios (Simulation workflow). Docking behavior-tree nodes are fail-closed stubs. Whether Nav2 sits behind a Valtoryn navigation interface was not re-verified [UNRESOLVED]. |
| FR-A2 | Localisation and mapping shall be swappable (`map→odom` provider interface); SLAM Toolbox preferred for map building; AMCL or slam_toolbox localisation mode for operation. | R04 §4.1, R06 §8.5 [REC] | Partial — AMCL and SLAM Toolbox configuration exist and run in simulation; the `map→odom` provider interface was not re-verified [UNRESOLVED]. |
| FR-A3 | Payload state (identity, mass, geometry) shall be a first-class input that can switch footprint, costmap filters, speed limits and collision-monitor zones. | R06 §8.7, R07 §4.1 [REC] | Proposed — not implemented; payload pick/drop behavior-tree nodes are fail-closed stubs (IMPLEMENTATION_STATUS). |
| FR-A4 | Facility assets (map, filter masks, route graph, dock database) shall be versioned independently of software releases. | R06 §8.6 [REC] | Partial — the facility model carries a `facility_map_version`; independent release of facility assets was not verified [UNRESOLVED]. |

### 3.3 Warehouse operations and fleet

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| FR-F1 | The platform shall maintain one internal facility model (nodes, edges, zones, docks, keep-out/speed rules) with exporters to LIF, RMF graph and Nav2 GeoJSON formats. | R07 §4.3.5 [REC]; reconciles R06/R07 split per RESEARCH_AUDIT | Implemented — one facility model with `to_nav2_geojson` (and `from_nav2_geojson`), `to_rmf_nav_graph` and `to_lif` in `exporters.py`, unit-tested in the CI gate. Import into a real RMF or LIF consumer is not validated. |
| FR-F2 | Fleet-to-robot communication shall support VDA 5050 v3 as an optional external gateway, never as the internal architecture. | R01 §5.3, R07 §4.3 [REC] | Implemented — optional VDA 5050 v3 gateway (`vda_mqtt.py`); unit tests, an embedded broker and a Mosquitto container in CI. No live fleet master has been tested. |
| FR-F3 | The robot shall complete an accepted order's released "base" safely with no network connectivity (store-and-forward semantics per VDA 5050 order model). | R07 §4.2 [REC] | Implemented — an offline robot continues its released base (`go_offline`, `comms_lost`); unit tests only, not validated on a robot. |
| FR-F4 | Fleet coordination shall have a minimal built-in baseline (resource reservation, queueing, deadlock avoidance) usable without Open-RMF; Open-RMF shall be an optional backend. | R01 §8, R07 §4.3 [REC] | Implemented — reservations, queueing and deadlock handling in `coordinator.py`; unit tests, software simulation and the Gazebo fleet checks. There is no Open-RMF backend (proposed). |
| FR-F5 | Task allocation shall use capability matching with default-deny semantics: type profile, instance state and task requirements, fail-closed on unassignable. | R07 §4.1 [REC] | Implemented — capability-based dispatch (`dispatch.py`) that rejects or queues what it cannot assign; unit tests in the CI gate. |
| FR-F6 | Task/order lifecycle shall support idempotency keys and an explicit `NEEDS_VERIFICATION` state for ambiguous pick/drop outcomes. | R07 §4.4 [REC] | Implemented — idempotency keys and a `NEEDS_VERIFICATION` state in the order API and coordinator; unit tests in the CI gate. |
| FR-F7 | A WMS-facing task/order API shall exist; no open equivalent was found (R01 §8 "Build"). | R01 §8 [REC] | Implemented — HTTP order API (`api.py`), exercised over loopback; no real WMS contract has been validated. |

### 3.4 Simulation and validation

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| FR-S1 | The same robot software stack shall run unchanged in simulation and on hardware; only the hardware-abstraction backend differs. | R02 §5.6, R05 §5.1, Husarion precedent [FACT R02-S50] | Partial — the same ROS stack runs in Gazebo with a simulated backend; the physical backend is generated but not validated on hardware (IMPLEMENTATION_STATUS), so the requirement is not demonstrated. |
| FR-S2 | Simulation parameters shall carry provenance (datasheet/measured/assumed) and uncertainty; results carry an evidence level (E0–E4). | R05 §5.3–5.4, §7 [REC] | Partial — results carry an evidence level (ADR-012; reports print `evidence: simulated`) and some configurations record parameter provenance; whether uncertainty is carried was not verified [UNRESOLVED]. |
| FR-S3 | Regression testing shall use statistical gates (N repeats, fixed seeds), never bitwise determinism. | R05 §3.12, §5.7 [REC] | Partial — `tools/run_scenarios.py --runs N` repeats scenarios (default 3, CI uses 3); no fixed seeds were found in the runner and no statistical acceptance gate exists. |
| FR-S4 | Fault injection (sensor loss, comms outage, low battery, payload change, drive faults) shall be a first-class scenario capability. | R05 §8 F-series, R06 §8.8 [REC] | Partial — comms loss, obstacles, stalls and charge-abort scenarios exist; a full fault-injection set (sensor loss, drive faults, payload change) was not found [UNRESOLVED]. |
| FR-S5 | HIL testing shall exercise real compute/firmware/drives against a simulated plant. | R05 §6 [REC] | Partial — `tools/run_hil_check.py` and the virtual-bus drive daemon give software HIL tooling (E1); no real compute, firmware or drive has been exercised. |

### 3.5 Diagnostics, lifecycle, configuration

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| FR-D1 | Every module shall expose lifecycle state, diagnostics and a liveness bond to its supervisor. | R02 R3, Nav2 bond precedent [FACT R02-S13] | Partial — `lifecycle_supervisor.py` supervises with liveness logic; it was not verified as a per-module bond, and several integrations are incomplete (IMPLEMENTATION_STATUS). |
| FR-D2 | The platform shall record rosbag2/MCAP of simulation and field runs, with snapshot capture for faults. | R04 §4.4 [REC] | Proposed — not implemented; no rosbag2 or MCAP recording code was found in `src/` or `tools/`. |
| FR-D3 | Configuration changes to safety-relevant fields shall fail a re-validation gate (C5) until a person records re-validation. | R02 R21, §5.4 C5 [REC] | Proposed — not implemented; the manifest schema has a `safety` block, but no gate that fails on safety-field changes until a person records re-validation was found. |
| FR-D4 | Module identity shall distinguish unit identity (serial/UUID) from type identity (reverse-domain name + version); bring-up verifies observed vs declared identity and fails closed on motion/safety paths. | R02 §5.1 I1+I2, §5.4 C3 [REC] | Partial — `tools/check_identity.py` checks declared against observed identity; fail-closed behavior on a running robot's motion and safety paths was not verified [UNRESOLVED]. |

## 4. Non-functional requirements

| ID | Requirement | Basis | Current status |
|---|---|---|---|
| NFR-1 | Licence: AGPL-3.0-only platform; dependency licence audit (Nav2 mixed LGPL/Apache/BSD; SLAM Toolbox LGPL-2.1) before any release. | README, R01 §3.5 [FACT] | Implemented — AGPL-3.0-only is declared and tested; an offline dependency license audit runs in the CI gate and a vulnerability audit weekly. The pre-release license review is still open (THIRD_PARTY_NOTICES is best-effort). |
| NFR-2 | Determinism where required: motor control loop at fixed rate via ros2_control RT settings; ROS graph is not the real-time path for safety functions. | R04 §2.2, R08 §4 | Proposed — no real-time measurement exists and the `ros2_control` hardware path is not validated on hardware; Phase 7 of the quality roadmap adds baselines. |
| NFR-3 | Versioning: SemVer for platform, manifest schema and Valtoryn-defined interfaces; no breaking change within a released line; record ROS distro + rmw in every manifest. | R02 §5.3, R13 [REC] | Partial — versions are declared (platform 0.1.0, versioned manifest schema, ROS distro and rmw fields in configurations); no check enforces SemVer compatibility [UNRESOLVED]. |
| NFR-4 | Security: documented TLS/mTLS profile for fleet MQTT links; DDS-Security available via SROS2; no VDA 5050 security assumptions (spec has none). | R01 §8 security row, R01-S20 [FACT] | Partial — the VDA gateway accepts a TLS configuration and warns when credentials go out without it, and the HTTP API supports TLS. No documented mTLS profile for fleet MQTT links and no SROS2 configuration were found. |
| NFR-5 | Quality: REP-2004-style quality declarations for Valtoryn packages; target Level 3 initially, Level 2 for core interface packages. | R04 §4.4 [REC] | Proposed — not implemented; no `QUALITY_DECLARATION.md` was found for Valtoryn packages. |
| NFR-6 | Portability: Linux/Ubuntu primary; Windows 11 host supported via WSL2/dev container; native Windows not a target for Gazebo/ros2_control. | R04 §4.5 [REC] | Partial — Linux and Ubuntu are exercised in CI and `Dockerfile.ros` exists; no `.devcontainer` or WSL2 setup was found in the repository. |
| NFR-7 | Safety posture: platform is "safety-ready" — it must not impede a separate certified safety layer, must consume its state, and must never claim safety function. | R08 §3–§5 [REC] | Implemented as a posture — `SAFETY_DISCLAIMER.md`, fail-closed gate software and no safety claim; no certified safety layer is integrated (IMPLEMENTATION_STATUS, Safety software). |

## 5. Constraints and dependencies

| ID | Constraint | Basis |
|---|---|---|---|
| C-1 | ROS 2 distribution: **Jazzy Jalisco** on Ubuntu 24.04 (LTS to May 2029) is the pinned baseline (ADR-013, which supersedes the conditional Lyrical-primary status of ADR-002); Lyrical is tracked, not targeted. | ADR-013, DECISION_GATES.md; R04 §4.1 |
| C-2 | Gazebo Harmonic (gz-sim 8, LTS to May 2029) paired with Jazzy via `ros_gz`/`gz_ros2_control`; this is the CI simulation baseline. Jetty is not the current target. | ADR-013, R04 §4.1, R05 §5.2 |
| C-3 | ros2_control hardware set is static per configuration (no URDF reload documented) → cold reconfiguration is the default tier. | R02 §3.2, §5.6 |
| C-4 | Nav2 collision monitor and all ROS components are explicitly not safety-certified. | R04 §2.3 [FACT R04-S44] |
| C-5 | Open-RMF Lyrical support unconfirmed; do not depend on it. | R01 §5.1 [UNRESOLVED] |
| C-6 | No physical robot has been built or validated; all performance numbers in engineering specs are [EST]/[CALC] until measured. Software and simulation evidence is in [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md). | Project status |

## 6. Success criteria for the architecture milestone

1. Every requirement above traceable to audited research (done via basis column).
2. Architecture documents define all layers, interfaces, data ownership and lifecycle rules without inventing
   requirements (see SYSTEM_ARCHITECTURE, MODULARITY_SPECIFICATION).
3. Reference-robot and hardware-interface specs contain only sourced/calculated/estimated values, each labelled.
4. `python tools/check_docs.py` passes with 0 errors.
