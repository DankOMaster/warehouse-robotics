# Architecture decision records — Valtoryn platform

> **Status:** Historical and active architecture decision records. Each ADR records the decision state at its
> own date; later ADRs may supersede earlier choices. The word "proposed" in an older ADR is not a statement
> about current implementation. See [TECHNOLOGY_DECISIONS.md](TECHNOLOGY_DECISIONS.md) for the current decision
> summary and [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md) for delivery evidence.
> Each ADR follows:
> context/requirements → alternatives → evidence → trade-offs → recommendation → risks → unresolved.
> Phase numbers in older records are from earlier plans; the [development roadmap](../engineering/DEVELOPMENT_ROADMAP.md#old-numbers) translates them.
> Numbering continues across the project; these are the architecture-phase ADRs.

---

## ADR-001 — ROS 2 as the robotics middleware

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Vendor-neutral platform; multiple chassis/locomotion; simulation=hardware parity; fleet
interoperability; long support horizon; active ecosystem.

**Alternatives.** ROS 2; ROS 1; custom middleware; Zenoh-only; micro-ROS-only.

**Evidence.** ROS 2 is Apache-2.0, federated, with lifecycle nodes, composition, pluginlib, ros2_control,
Nav2, SROS2 security, and the only open fleet ecosystem (Open-RMF) built on it [FACT R01-S06, R01-S13].
OTTO's public case study reports ROS 2 scaled where ROS 1 multi-master could not [FACT R01-S06].

**Trade-offs.** DDS complexity and Wi-Fi discovery issues are real [FACT R01-S06]; determinism is weaker than a
monolith (ROS authors state this). Mitigations: Discovery Server or Zenoh routers; RT path kept in ros2_control/MCU.

**Recommendation.** Adopt ROS 2. Do not build a parallel middleware.

**Risks.** Cross-distribution interop not guaranteed [FACT R01-S02]; third-party driver lag on new LTS.

**Unresolved.** Final distribution pin (see ADR-002).

---

## ADR-002 — ROS 2 distribution: Lyrical primary, Jazzy fallback

**Status:** Proposed — conditional on gates · **Date:** 2026-11-07

> Status note (2026-12-12): superseded in effect by ADR-013, which pins Jazzy; Lyrical is not the current target. Decision text below is unchanged.

**Requirements.** Support horizon ≥ product effort; Tier-1 platform for robot compute and dev host; ecosystem
maturity for Nav2/ros2_control/Gazebo pairing.

**Alternatives.** Humble (EOL May 2027), Jazzy (EOL May 2029), Kilted (EOL ~Dec 2026, non-LTS), Lyrical
(EOL May 2031, LTS), Rolling (never for deployment).

**Evidence.** Release/EOL dates verified against `rosdistro` and documentation sources [FACT R04-S01, R04-S11].
Lyrical is the only LTS pairing with Gazebo Jetty LTS (both to May 2031) [FACT R04-S14, R04-S15]. Lyrical is
~5.5 months old at decision date — third-party driver lag is the principal risk [FACT R04-S01].

**Trade-offs.** Lyrical maximises support life and pairs with Jetty LTS; Jazzy is more mature but ends May 2029
and pairs with Harmonic (EOL May 2029). Ubuntu 26.04 Tier-1 requirement may conflict with embedded BSPs
(Lyrical on Noble is Tier 3/source-build) [FACT R04-S03].

**Recommendation.** Target Lyrical; keep Jazzy as a documented fallback; avoid Lyrical-only features in core
code until Gates A–C pass (R04 §4.8). Record distro+rmw in every manifest.

**Risks.** Driver availability; BSP/OS mismatch; Nav2 plugin API churn (`nav2_ros_common` migration).

**Unresolved.** Gate A (compute BSP), Gate B (driver availability), Gate C (spike) — see TECHNOLOGY_DECISIONS §3.

---

## ADR-003 — ros2_control as the hardware-abstraction framework

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Swap hardware/simulator backends without forking robot software; standard interfaces;
real-time control loop; lifecycle-managed hardware.

**Alternatives.** ros2_control; custom HAL; micro-ROS-centric design; direct driver nodes.

**Evidence.** ros2_control provides Resource Manager + Controller Manager, pluginlib hardware components
(System/Sensor/Actuator), URDF `<ros2_control>` declarations, named command/state interfaces, enforced limits,
mock components for hardware-free testing, and documented simulator integrations incl. Gazebo [FACT R04-S25,
R02-S05..S12]. Nav2 and MoveIt-style stacks assume this boundary.

**Trade-offs.** Static hardware set per configuration (no URDF reload documented on Rolling docs — re-verify on
Lyrical, audit A-4); FINALIZED recovery needs process restart; safety-critical interfaces only planned
[R02-S08]. These constraints are accepted: they enforce the cold-reconfiguration (Tier 0) policy.

**Recommendation.** Adopt ros2_control; add the Valtoryn Chassis kinematics contract above it
(HARDWARE_ABSTRACTION §3); treat FINALIZED-restart as a tested recovery path.

**Risks.** Doc-version drift; plugin ABI per distro; CiA 402 stack immaturity for drive backends.

**Unresolved.** A-4 re-verification; swerve controller availability; drive-interface conformance.

---

## ADR-004 — Nav2 as the navigation stack, behind a Valtoryn interface

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Multi-kinematics planning/control; behaviour-tree orchestration; costmaps; docking; route
graphs; active maintenance; plugin extensibility.

**Alternatives.** Nav2; custom planner/controller; MoveIt (manipulator-oriented); BehaviourTree-only custom stack.

**Evidence.** Nav2 covers differential/omni/Ackermann/legged across DWB, TEB, RPP, MPPI, Smac planners;
behaviour trees with recovery ladder; costmap filters for keep-out/speed/lanes; docking server; route server over
GeoJSON graphs; Collision Monitor for non-safety stopping [FACT R01-S08..S09, R04-S38..S45]. Funded maintainer
(Open Navigation LLC) [FACT R01-S10].

**Trade-offs.** Single-robot scope — no inter-robot traffic coordination (fleet layer's job); 2D costmap-centric;
plugin API churn between distros; LGPL/BSD/Apache mixed licences require BOM tracking.

**Recommendation.** Adopt Nav2 behind a thin Valtoryn navigation interface so planners/controllers/BTs stay
swappable; per-distro plugin branches.

**Risks.** Repetitive-aisle localisation degradation observed in the Nav2 marathon paper [FACT R01-S07];
warehouse validation required (R05 F14).

**Unresolved.** Route-server vs VDA 5050 node/edge mapping; aisle localisation performance; per-plugin licence audit.

---

## ADR-005 — Gazebo Jetty + ros_gz as the default simulator

**Status:** Proposed · **Date:** 2026-11-07

> Status note (2026-12-12): the simulator in use is Gazebo Harmonic, not Jetty (ADR-013; `osrf/ros:jazzy-desktop` CI). Decision text below is unchanged.

**Requirements.** ROS 2-native integration; physics fidelity adequate for AMR validation; LTS alignment;
headless CI; sensor simulation.

**Alternatives.** Gazebo Jetty/Harmonic; Isaac Sim; Webots; MuJoCo; custom.

**Evidence.** Gazebo is the only simulator with an official ROS-distribution pairing table, vendor binaries,
`ros_gz` bridge and `gz_ros2_control` [FACT R04-S13..S22]. Jetty is LTS to May 2031, pairs with Lyrical
[R04-S14, R04-S15]. Alternatives: Isaac Sim needs RTX GPU and its licence terms were not fully read
[R04-S83..S86]; Webots/MuJoCo lack the ROS pairing depth [R04-S87..S90].

**Trade-offs.** Gazebo's wheel-ground fidelity is unvalidated for AMRs; an open determinism issue exists
(gz-sim #3349) → statistical gates required [FACT R05-S31]; native Windows unsupported → WSL2/dev container.

**Recommendation.** Gazebo Jetty default; keep simulator behind the HAL seam; author own warehouse world;
statistical regression gates; evaluate a second engine as model-form sensitivity check.

**Risks.** Fidelity gaps (F1–F20 thresholds all "no hardware data"); Open-RMF demo compatibility with Jetty
unresolved (R05 U5).

**Unresolved.** Jetty↔RMF/`gz_ros2_control` compatibility; DART friction-element behaviour (R05 U1–U3).

---

## ADR-006 — Fast DDS default RMW; Zenoh evaluated as fleet-scale option

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Multi-robot Wi-Fi fleets; discovery that survives warehouse WLAN; ROS 2 Tier-1 support.

**Alternatives.** Fast DDS (default); Cyclone DDS; Connext; rmw_zenoh; Zenoh-native without DDS.

**Evidence.** Default multicast discovery scales poorly and may fail on Wi-Fi [FACT R01-S06]; Fast DDS Discovery
Server and Zenoh router bridging are documented remedies [FACT R04-S62, R04-S57]. rmw_zenoh is Tier 1 since
Kilted/Lyrical but has documented QoS gaps and an SHM issue [FACT R04-S57..S59]. No official latency benchmark was
read [UNRESOLVED].

**Trade-offs.** Fast DDS is the best-supported default; Zenoh's router model suits WAN/multi-host but adds a
router dependency and QoS limitations.

**Recommendation.** Ship `rmw_fastrtps_cpp` as default; run an `rmw_zenoh` spike focused on multi-host bridging,
Wi-Fi behaviour and QoS gaps before any fleet-scale commitment.

**Risks.** Zenoh gaps (deadline/lifespan, TRANSIENT_LOCAL semantics); mixing RMWs is forbidden; domain-ID
management required.

**Unresolved.** Measured comparison on representative warehouse traffic — no benchmark exists in sources.

---

## ADR-007 — VDA 5050 v3 as external fleet protocol; internal facility model as source of truth

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Vendor-neutral fleet interoperability; heterogeneous robots sharing traffic space; future
WMS/fleet-control integration.

**Alternatives.** VDA 5050 internal; VDA 5050 external-only; MassRobotics AMR Interop; Open-RMF-native; custom protocol.

**Evidence.** VDA 5050 v3.0.0 (2026-03-18) defines order/state/factsheet topics over MQTT/JSON with node-edge
orders, corridors, zones, requests [FACT R01-S20, R02-S27]. It explicitly excludes safety and traffic-management
logic and has no security [FACT R01-S20]. Open libraries lag (vda5050_core supports v2.0.0) [FACT R01-S22].
MassRobotics standard is dormant/unlicensed [FACT R01-S25]. Open-RMF has no VDA 5050 support in the book read
[R01-S13..S16].

**Trade-offs.** VDA 5050 gives vendor neutrality but QoS 0, no security, order-graph semantics that must map to
the internal facility model; building a v3 gateway is real work.

**Recommendation.** Adopt VDA 5050 v3 as an *optional external gateway*; define one internal facility model
(SYSTEM_ARCHITECTURE §L6, MODULARITY_SPECIFICATION §9) with exporters; evaluate/contribute to `vda5050_core`;
build robot-side v3 gateway only if upstream stalls.

**Risks.** No conformance suite exists; library version lag; MQTT security profile must be built (NFR-4).

**Unresolved.** G-E gate; which VDA versions shipping robots actually speak; RMF↔VDA migration path maturity.

---

## ADR-008 — Fleet coordination: minimal baseline + optional Open-RMF

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Multi-robot traffic without collisions/deadlock; usable without heavyweight infrastructure;
path to Open-RMF for building-infrastructure coordination.

**Alternatives.** Open-RMF core; custom reservation coordinator; VDA 5050-only (fleet control external); MiR-style
resource locking.

**Evidence.** Open-RMF implements traffic scheduling with negotiation and fleet adapters but targets AGV-grid
fleets, is DDS-centred, Lyrical support unconfirmed, and showed maturity limits in a hospital field test
[FACT R01-S13..S19]. R07 finds no single deadlock mechanism suffices — combination of release/reservation,
mutexes, negotiation needed [FACT R07 §4.3]. Commercial systems use resource-based or MAPF-based coordination
[R01 §7].

**Trade-offs.** RMF gives building-infrastructure integration (doors/lifts) at the cost of DDS coupling and
unconfirmed distro support; a minimal coordinator is cheaper but less capable.

**Recommendation.** Define a Valtoryn fleet-coordination interface; implement a minimal reservation/queue
baseline; treat Open-RMF as an optional backend adapter. Never make robot-side software depend on RMF's runtime
(R01 §5.1 implication).

**Risks.** Deadlock/livelock in dense fleets; coordination scaling over Wi-Fi (R04 §4.6).

**Unresolved.** RMF Lyrical support; coordination algorithm choice for baseline (R07 §4.3 open items).

---

## ADR-009 — Declarative robot configuration + capability manifest (thin layer on ROS)

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Multiple robot variants without code forks; compatibility checking before runtime; fleet-visible
capability declaration; change control for safety-relevant config.

**Alternatives.** Per-robot forks; ROS-native only (xacro+launch+params); model-driven composition (RobMoSys);
runtime self-describing modules; layered config+manifest+HAL (candidate C in R02 §6).

**Evidence.** Clearpath `robot.yaml` and Husarion `components.yaml` converge on "one declarative config →
generated description+launch" [FACT R02-S47..S51]. VDA 5050 factsheet is the domain precedent for capability
manifests [FACT R02-S27]. CiA 402 shows declared≠verified conformance risk [FACT R02-S40]. ros2_control is
static per configuration [FACT R02-S06].

**Trade-offs.** Adds a generator+schema to maintain; drift risk if manifests are hand-written (mitigated by
generation); catalogue bottleneck for new module types.

**Recommendation.** Adopt candidate C as a *thin* layer on ROS-native artifacts (option B as foundation):
config source → generators → URDF/launch/params/manifests; C1–C5 compatibility gates; SemVer everywhere;
escape hatch flagged unvalidated.

**Risights.** Manifest/description drift; schema governance; quantified benefit unproven (R02 U6 — pilot
measurement planned).

**Unresolved.** Manifest schema v1 fields freeze; who approves schema changes; pilot measurement of integration effort.

---

## ADR-010 — Safety architecture boundary: certified safety domain outside ROS 2

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Personnel safety per applicable machinery standards; modularity must not weaken the safety
case; ROS software must never be the protective path.

**Alternatives.** Safety functions in ROS 2 nodes; custom safety MCU; certified safety controller + pre-certified
components (R08 Option B); ROS as safety channel via ros2_control "safety interfaces".

**Evidence.** R08 recommends a certified safety controller (Option B), pre-certified third-party scanners and
safety controllers, no first-party certification target, evidence ladder L0–L4 [REC R08 §3–§5]. ros2_control
documents safety-critical interfaces as planned, not delivered [FACT R02-S08]. Nav2 Collision Monitor explicitly
is not safety-certified [FACT R04-S44]. ISO 3691-4:2023 scope/verification applies to driverless trucks
[FACT R02-S56]; full text not inspected.

**Trade-offs.** Separate safety hardware adds cost and integration complexity; buys a defensible safety case
and keeps ROS free of RT-safety requirements.

**Recommendation.** Safety domain = certified controller + pre-certified scanners/STO/brakes/BMS protection;
ROS consumes safety state read-only; autonomy may request safe states but never command protective functions;
per-chassis safety case with reusable method/templates; "safety-ready" posture.

**Risks.** Cost; interface definition between safety domain and ROS (HA-6); tugger/trailer hazard analysis gap
(RESEARCH_AUDIT A-6); ISO 3691-4 normative content unread (A-5).

**Unresolved.** Safety-case ownership; which standards apply per deployment jurisdiction; trailer/towing analysis.

---

## ADR-011 — Languages: C++20 core, Python periphery, no Rust on robot path

**Status:** Proposed · **Date:** 2026-11-07

> Status note (2026-12-22): the repository follows this split. C++ is used in `valtoryn_diff_drive` and `valtoryn_task_bt` (about 2,000 lines); Python is about 79% of the Python, C++ and web source lines (tests included) and also carries the coordinator, planners and HTTP API, which is more than "periphery" suggests. ADR-013 pins ROS 2 Jazzy (Python 3.12), not Lyrical. The decision text below is unchanged; the language question is revisited in [LANGUAGE_AND_RUNTIME_STRATEGY.md](LANGUAGE_AND_RUNTIME_STRATEGY.md) (ADR-017, proposed).

**Requirements.** Real-time control code; broad ROS 2 ecosystem compatibility; maintainability by small team.

**Alternatives.** C++ only; Python only; Rust (rclrs); mixed.

**Evidence.** rclcpp is Quality Level 1 with ABI/API stability rules [FACT R04-S65]; rclrs has no stability
guarantee and is not a released ROS package [FACT R04-S66, R04-S11]; Lyrical requires C++20/Python 3.12–3.14
[FACT R04-S03]; real-time guidance centres on C++ allocation-free loops [FACT R04-S70..S71].

**Trade-offs.** C++ verbosity vs Python's unsuitability for RT loops; Rust's immaturity in ROS 2 today.

**Recommendation.** C++20 for hardware interfaces, controllers, Nav2 plugins, anything in the CM loop;
Python for launch, tools, tests, non-RT orchestration; Rust excluded from robot control path until rclrs matures.

**Risks.** Team C++ skill requirement; binding generation for interfaces.

**Unresolved.** None blocking.

---

## ADR-012 — Simulation evidence discipline: E0–E4 levels, statistical gates, no safety claims

**Status:** Proposed · **Date:** 2026-11-07

**Requirements.** Defensible simulation-to-hardware validation; no overclaiming; CI practicality.

**Alternatives.** Bitwise-determinism gates; single-run pass/fail; evidence-labelled levels; NASA-STD-7009B-aligned ladder.

**Evidence.** Gazebo run-to-run divergence reported (issue #3349) [FACT R05-S31]; NASA-STD-7009B provides the
validation vocabulary [FACT R05-S47]; R05 defines E0–E4 and F1–F20 fidelity dimensions; R08 defines L0–L4;
all consistent (RESEARCH_AUDIT).

**Trade-offs.** Statistical gates cost CI time (N repeats); labelled evidence reduces misleading dashboards but
requires discipline.

**Recommendation.** Adopt E0–E4 evidence levels on every simulation result; N-repeat statistical regression
gates; parameter provenance registry; simulation never cited as safety evidence; HIL and hardware campaigns
produce the referent data for E2+.

**Risks.** Over-reliance on simulation before hardware data exists; threshold-setting deferred to measurement.

**Unresolved.** All F-dimension thresholds pending hardware data (R05 §8 note).

---

## ADR-013 — ROS 2 distribution pin: Jazzy Jalisco for Phase 5 hardware bring-up

**Status:** Decided · **Date:** 2026-12-04 · **Supersedes:** ADR-002 conditional status

**Context.** ADR-002 targeted Lyrical with Jazzy as fallback, gated on G-A..G-C. Gate evidence
(DECISION_GATES.md) confirmed the hardware conflict: Jetson Orin Nano's shipping BSP (JetPack 7.2)
targets Ubuntu 24.04, while Lyrical requires Ubuntu 26.04. NVIDIA does not provide a 26.04 BSP and
historically lags Ubuntu LTS releases by 12–18 months.

**Decision.** Pin **ROS 2 Jazzy Jalisco** (LTS, supported to May 2029) on Ubuntu 24.04 LTS for both
physical robot compute and the simulation/dev host. This matches `config/robots/ref-amr-diff-v1.yaml`
(`ros_distro: jazzy`) and the CI image (`osrf/ros:jazzy-desktop`).

**Consequences.**
- All robot-side code targets Jazzy APIs; the Lyrical `ros2_control` 6.x breaking changes documented
  under G-D are out of scope until a future re-pin.
- Gazebo Harmonic (not Jetty) is the paired simulator — consistent with current CI.
- Migration path preserved: the config schema carries `ros_distro`/`rmw` per robot; a future
  Lyrical port is a configuration + API-compatibility exercise, not a redesign.
- Driver availability verified for Jazzy (G-B): `rplidar_ros`, `realsense2_camera`, `orbbec_camera`,
  `sick_safetyscanners2` (telemetry only), `ros2_canopen` 0.3.x.

**Revisit triggers.** NVIDIA ships a Jetson BSP on Ubuntu 26.04; Jazzy EOL approaches; a required
driver exists only on Lyrical.

---

## ADR-014 — Motor/drive backend: Valtoryn drive daemon over CiA 402/CANopen

**Status:** Decided for Phase 5 · **Date:** 2026-12-04 · **Resolves:** HA-4 (partially), enables Phase 5
deliverable "motor/drive integration"

> Status note (2026-12-12): the daemon, codec, master and bench harness are implemented and tested on the virtual
> bus only; no physical drive run is recorded (issue #18), and the daemon refuses a `socketcan:` bus unless
> `--allow-unvalidated-physical-bus` is passed. Decision text below is unchanged.

**Requirements.** Velocity command + position/velocity feedback per joint; current/torque limits;
status-word and fault reporting; STO/SS1 consumed read-only; identical command/state semantics
across mock, Gazebo, HIL, and physical backends (HARDWARE_ABSTRACTION §8); testable without hardware.

**Alternatives.**
1. **`ros2_canopen` upstream stack** (`canopen_402_driver` + `canopen_ros2_control`) — released for
   Jazzy (0.3.4), actively maintained, CiA 402 profile driver exists [FACT: ros2_canopen CHANGELOG
   0.3.x, Jazzy release 0.3.0-1]. Self-declared "not yet ready for production" [FACT: repo status].
2. **Vendor CAN-FD protocol** (ODrive-class) — `odrive_node` exists but binds to one vendor family;
   poor interchangeability for a modular platform.
3. **Valtoryn drive daemon** — own thin CiA 402/CANopen implementation in Python (`valtoryn_drive`),
   exposing a local control endpoint consumed by the ros2_control hardware component.

**Decision.** Adopt **CiA 402 over classic CANopen** as the primary drive profile (industrial
interchangeability per IEC 61800-7 alignment) with a **Valtoryn drive daemon** as the transport
owner: the daemon owns the CAN bus (socketcan on the robot, virtual bus in HIL/sim), implements the
CiA 402 state machine and PDO/SDO codec, and serves joint commands/state over a localhost endpoint.
`DiffDriveHardware` (`physical` backend) is a thin client of that endpoint, preserving the
ros2_control contract unchanged. `ros2_canopen` remains the documented fallback if drive-daemon
bring-up exposes protocol gaps; CAN-FD vendor protocols are supported only as per-module alternates.

**Consequences.**
- One protocol implementation, fully unit-testable offline (codec + virtual drive + virtual bus).
- HIL rig reuses the identical daemon + endpoint with a virtual bus — true interface parity.
- Segmented SDO (objects larger than 4 bytes) is implemented in both directions, so device
  identity/vendor objects can be read and written like a real master does.
- On a real bus the daemon is the CiA 402 *master* (`valtoryn_drive.master`): SDO client, RPDO1
  producer, TPDO1/TPDO2 consumer, heartbeat consumer and node-guard watchdog. The enable sequence
  waits for the statusword to confirm each transition instead of assuming it.
- PDO mapping, scaling and liveness deadlines are per-drive configuration
  (`config/drives/*.yaml`, `valtoryn_drive.eds`), not protocol constants, because they come from
  each drive's EDS. Defaults reproduce the Valtoryn layout so an unconfigured daemon is unchanged.
- Physical CAN bench validation is hardware-gated (issue #18); the C++ client fails closed on
  daemon disconnect. The procedure and harness are in
  [CAN bench validation](../engineering/CAN_BENCH_VALIDATION.md).
- CiA 402 conformance must still be verified per drive model (optional-function variance, R03-S48);
  per-drive conformance records belong in the parameter registry, and the bench tool emits them.

**Unresolved (hardware bring-up only).** SocketCAN bitrate/arbitration per drive EDS; the actual
PDO layout of the selected drive; heartbeat and node-guarding timeouts measured at the bench. None
of these can be settled from a development host — the mapping file ships as `[REC]`/`[UNRESOLVED]`
placeholders for that reason.

---

## ADR-015 — No time dimension in reservations: delay, ETA and cancellation propagation deferred

**Status:** Decided · **Date:** 2026-12-11 · **Resolves:** issue #115 · **Refines:** ADR-008

> Status update (2026-12-22): the cancellation gap described in the Context was closed on 2026-12-15 (commit `58be80a`): `FleetCoordinator.cancel_order`, `POST /orders/{id}/cancel` and the VDA 5050 `cancelOrder`, `startPause`, `stopPause`, `clearInstantActions` and `stateRequest` instant actions now exist. The decision itself (no time dimension in reservations; ETA and delay propagation deferred) is unchanged. The new paths are not validated against a live VDA 5050 master or a physical robot. The Context below is kept as written on 2026-12-11.

**Context.** The baseline coordinator reserves a whole route as a set of node and lane owners
(`coordinator.py`: `node_owner`, `edge_owner`, `_try_reserve`). Each entry maps an id to a robot id.
It holds no start time, no end time and no validity window. A route is reserved atomically at
dispatch and released as the robot reports nodes (`advance_to`).

Because of this, a delayed robot gives other robots no information. It keeps its reservations while
the delay lasts. Waiting orders stay `PENDING` with the detail "route held by another robot", and the
order API returns that text without an expected wait. Robot progress reaches the coordinator only as
discrete node reports (`POST /robots/{id}/position`, `POST /robots/{id}/completed` in `api.py`), so a
late robot is detected only by the absence of a report. Robot selection uses `Route.duration` from
the facility graph (`dispatch.py`); that is a static graph cost, not a live ETA.

Cancellation has the same gap. The coordinator has no cancel or release-by-operator operation. The
VDA 5050 gateway logs `instantActions` as unsupported and ignores them (`vda_mqtt.py`), so a
master's cancel or pause request is rejected visibly, never applied.

**Options.**
1. **Time-windowed reservations.** Reserve a node or lane for a time interval, replan on delay and
   resolve conflicts by negotiation.
2. **ETA-aware queue ordering.** Keep event-based reservations, but order the waiting queue and
   report a wait estimate from robot-reported ETAs.
3. **Keep the event-based model and add explicit delay/cancel reporting** without time windows.
4. **Keep the model unchanged and record the limitation only.**

**Evidence.** Open-RMF's traffic schedule is "a living database whose contents will change over time
to reflect delays, cancelations, or route changes"; every fleet manager must report the expected
itineraries of its vehicles, and a detected conflict starts a negotiation that a third-party judge
resolves [FACT R07-S04, opened 2026-12-11]. Its Full Control fleet-adapter contract lists "ETA to
destination", and the Read Only contract needs an ETA or average speed [FACT R07-S04]. RMF therefore
handles delay through two inputs this repository does not have: a live ETA/itinerary feed from every
robot, and an authority that can renegotiate and reissue itineraries. R07 §4.3 records the matching
trade-off: reservation approaches are predictable but need conservative reservations and cannot
reroute a released base, while schedule-and-negotiation approaches need live itineraries from every
fleet [FACT R07 §4.3].

**Decision.**
1. **Time-windowed reservations are out of scope** for the current software baseline. They need the
   live ETA feed and the negotiation authority above, and they would replace the property the
   baseline is built on: no robot holds a partial reservation while it waits (ADR-008).
2. **ETA-aware queue ordering is also not implemented.** The only ETA available today is the static
   graph route duration. It does not change when a robot is delayed, so ordering work by it would
   imply knowledge the system does not have. An order must not be given an arrival estimate.
3. **The baseline stays event-based**, with these documented consequences: no delay propagation, no
   ETA in queue details or order responses, and no operator cancellation.
4. **Delay reporting is the first follow-up, not time windows.** The smallest useful step is a
   timestamped progress/ETA report from the robot gateway with an optional delay reason. This step
   is now implemented (see below); time windows and ETA-aware ordering are still not implemented.

**Implemented follow-up — robot progress/ETA report.** `POST /api/v1/robots/{id}/progress` accepts
`eta_seconds` (finite, >= 0, or null) and an optional free-text `delay_reason` (at most 200
characters) for a robot that holds a reserved route. The coordinator stores one report per robot
(`ProgressReport` in `coordinator.py`) with the robot id, order id, current route index and length,
the reported ETA, the reason and the coordinator time of the report. A report is dropped when the
route ends and on restart: it is runtime state, not persisted state. `GET /robots/{id}`,
`GET /snapshot` and `GET /orders/{id}` expose the report as `progress`. A report is marked `stale`
after `progress_stale_after` seconds (default 60). For a `PENDING` order the order API returns
`wait_estimate`, computed as the longest *fresh* reported ETA among robots that hold a reservation
or a charge task. It is labelled `kind: lower_bound`; robots with no usable report are listed in
`unreported_robots` or `stale_robots` so a caller can see the bound is incomplete.

**What the report does not do.** It adds no start or end time to a reservation, so a delayed robot
still blocks its reserved route for as long as the delay lasts. It does not reorder the waiting
queue, preempt a robot, replan a route or cancel work; there is still no operator cancel operation.
It does not verify or extrapolate the robot's claim: the coordinator stores the number the robot
sends, and a missing report is unknown, not zero. `wait_estimate` is not an arrival time for a
queued order, because that order has no assigned robot and no fixed route yet, and is not a
commitment to a WMS. Staleness uses coordinator time from the caller, not a synchronised
wall clock.

**Consequences.**
- A delayed robot blocks its reserved route for as long as it is late; throughput on shared aisles
  falls. This is already the accepted cost of the deadlock-free baseline.
- A WMS or operator must not read `queue_detail` as an ETA, and must not expect a cancel to work.
  To stop work, the order is failed or parked for verification, or the robot is held
  (`report_outcome`, `RobotHold`).
- The order and robot responses gained `progress` and `wait_estimate` fields; the reservation
  snapshot, reservation keys and queue order are unchanged. A caller must treat both new fields as
  live reporting, not as a time window on any node or lane.

**Risks.** A long delay or a lost robot keeps reservations and starves the queue until a human
resolves it. A site contract that requires live ETAs or cancellation cannot be met by the current
baseline.

**Revisit triggers.** Any of the following reopens options 1 and 2: a robot gateway that reports a
timestamped ETA and delay reason; a second fleet that needs negotiated conflict resolution; a site
or WMS contract that requires arrival estimates or operator cancellation; measured queue starvation
from delays in a multi-robot campaign.

**Unresolved.** Whether a target site requires delay propagation in its WMS contract; whether VDA
5050 `cancelOrder`/`startPause` support is required for master interoperability.

---

## ADR-016 — 3D digital twin frontend: React + TypeScript + Three.js, committed reproducible build

**Status:** Decided · **Date:** 2026-12-21 · **Context:** pull request #208 (3D fleet view)

**Context.** The fleet server is a standard-library HTTP server (`api.py`) with dependency-free
HTML/JS dashboards (`/`, `/wms`). The 3D fleet view work adds an interactive 3D view of the warehouse
(`/twin`): racks, docks, robots with route and congestion overlays, camera modes, replay and a set of
control panels. CLAUDE.md requires a recorded justification before adding a framework or dependencies.

**Options.**
1. **Extend the dependency-free approach** (vanilla JS with canvas or SVG, 2D only).
2. **React 18 + TypeScript + Three.js + Zustand + Tailwind, built with Vite; commit the build output**
   so the Python server and wheel need no Node at runtime.
3. **Require Node at runtime** (run a dev/SSR server next to the Python server).
4. **Python-side 3D** (a plotting or visualization library rendered to the browser).

**Evidence.**
- The five packages that end up in the shipped bundle are MIT or ISC licensed: `react` 18.3.1,
  `react-dom` 18.3.1, `three` 0.170.0, `zustand` 5.1.0 (MIT) and `lucide-react` 0.468.0 (ISC)
  [FACT `frontend/package-lock.json`, read 2026-12-21]. Build-time tools (Vite 6.4.6, TypeScript
  5.9.3, Tailwind 3.4.19 and their dependencies) are not shipped; the lockfile lists MIT, ISC,
  BSD-3-Clause, Apache-2.0 and one CC-BY-4.0 package among them [FACT same file].
- With Node 22.23.5 and npm 10.9.9, `npm ci` followed by `npm run build` (`tsc && vite build`)
  reproduced the committed `digital_twin/` output byte for byte, twice [FACT run 2026-12-21].
  The build is 794 kB of JavaScript (209 kB gzip) and 25 kB of CSS [FACT Vite output].
- Option 1 cannot show the 3D scene the feature is for. Option 3 adds a second runtime process to
  every deployment. Option 4 was not prototyped [UNRESOLVED].
- No rendering-performance measurement exists. Claims such as a frame rate are not made [UNRESOLVED].

**Trade-offs.** A JavaScript toolchain (about 200 locked packages, almost all build-time) enters a
Python project. A committed minified bundle cannot be reviewed line by line; its trustworthiness rests
on the reproducible build above, not on reading it. The server and the wheel stay Node-free.

**Recommendation.** Option 2, with these conditions [REC]:
1. The whole `digital_twin/` output is committed together with `frontend/` changes (asset names carry
   a content hash, so a partial update breaks the page).
2. `tools/build_packages.py` fails the wheel build if `digital_twin/index.html` or any asset it
   references is missing from the facility wheel.
3. Every interactive page shows the AGPL-3.0-only notice and source link; `/twin` does so from
   `frontend/index.html`, outside the React root. `tests/test_project_metadata.py` checks both the
   source and the build output.
4. Third-party notices for the shipped packages are kept in `THIRD_PARTY_NOTICES.md`.

**Risks.** No CI job rebuilds the bundle and compares it, so a source change committed without a
rebuild would not be caught. Dependabot is not configured for the npm ecosystem
(`.github/dependabot.yml` covers `github-actions`, `pip` and `docker`), so frontend dependencies
receive no automated updates or advisories. The committed bundle carries no per-library license
banners.

**Unresolved.** Whether to add a scheduled rebuild-and-compare job and an npm Dependabot entry;
whether the MIT/ISC notice obligations are met for the redistributed bundle by
`THIRD_PARTY_NOTICES.md` and the lockfile alone (not legally reviewed); browser-level automated
tests of the twin (the page was loaded once by hand with no console errors).


---

## ADR-017 — Consolidated operator UI shell, Python 3.12 floor, and language boundary

**Status:** Proposed · **Date:** 2026-12-21 · **Post-pilot review:** 2026-12-26 (remains `Proposed`: Python 3.12 floor migration, single-UI merge, and benchmark-gated Rust triggers have not yet been executed or measured on target `arm64` hardware) · **Context:** [Repository quality audit](../engineering/REPO_QUALITY_AUDIT.md), [Quality roadmap](../archive/QUALITY_ROADMAP.md), and [Language and runtime strategy](LANGUAGE_AND_RUNTIME_STRATEGY.md)

**Context.** The repository currently serves three overlapping web interfaces (`/`, `/wms`, `/twin`) across two polling APIs (`/api/v1/dashboard/state` and `/api/v1/v2/state`), commits an unverified Vite/React/Three.js bundle alongside `2,912` lines of unmonitored npm lockfile (`ADR-016`), declares a `requires-python = ">=3.10"` floor after Python 3.10 reached end-of-life (`2026-10-01` `[FACT LRS-S01]`), and splits Python/C++ work across `42,909` lines of Python and `1,997` lines of C++ without explicit runtime migration gates `[FACT]`.

**Options.**
1. **Keep the three web UIs and current Python `3.10` floor unchanged** while patching individual defects.
2. **Consolidate to one device-served Web/PWA operator shell on `/`, raise the Python floor to `>=3.12` (EOL Oct 2028, matching Jazzy/Ubuntu 24.04), keep C++ on ROS/RT paths and Python on tooling/glue, and gate any Rust (`PyO3` / `socketcan-rs`) migration on measured benchmarks.**
3. **Adopt a native desktop wrapper (`Electron`, `CEF`, `Tauri v2`, or `Qt/Flutter`) and rewrite fleet coordination in Rust immediately.**

**Evidence.**
- Live inspection at `1440x900` and `390x844` confirmed `/wms` clips `warehouse_ai2.yaml` nodes and renders invisible active buttons (`--accent` undefined), while `/twin` collapses its 3D `<canvas>` to `0px` width on `390x844` mobile and clips `E-STOP` off-screen (`REPO_QUALITY_AUDIT.md` `D-01`, `D-02`) `[FACT]`.
- Python `3.10` reached EOL on `2026-10-01`; Python `3.12` is supported through `2028-10` and matches ROS 2 Jazzy (`ci.yml`) `[FACT LRS-S01]`, `[LRS-S02]`.
- `ros2_rust` (`rclrs v0.8.0`) explicitly documents no stability guarantees yet and is absent from `rosdistro` binaries `[FACT LRS-S06]`, `[LRS-S08]`; `goroslib` is archived and `rclgo` lacks releases `[FACT LRS-S12]`, `[LRS-S13]`.
- Plain Web/PWA introduces zero additional client binary footprint or desktop runtime license risk (`Electron`/`CEF` add `80–200+ MB` Chromium payloads; `Qt WebEngine` pulls Chromium `LGPL-2.1` duties `[FACT LRS-S21]`; `Tauri v2` Linux `webkit2gtk` WebGL behavior varies across distros `[FACT LRS-S18]`).

**Trade-offs.** Retiring `/wms` and consolidating `/` + `/twin` into one task-first operator UI reduces duplicated UI surface (`9,638` lines across `3` stacks) and simplifies maintenance for two maintainers, at the cost of a one-time UI refactor (`QUALITY_ROADMAP.md` Phase 5) and settling whether the unified `/` shell keeps an optional lazy Three.js 3D view (requiring CI npm verification) or stays Vanilla SVG 2D. Raising the Python floor to `3.12` drops EOL `3.10`/`3.11` environments cleanly because Jazzy already targets `3.12`. Deferring Rust keeps build complexity low today while defining concrete benchmark triggers before adding `PyO3`/`maturin` or `socketcan-rs`.

**Proposal `[REC]`.**
1. **Language boundary:** Keep C++ (`C++17`/`C++20`) exclusively for `ros2_control` plugins, Nav2 plugins, and BehaviorTree.CPP nodes; confine Python (`>=3.12`) to tooling, tests, configuration generators, ROS lifecycle supervision, and single-host coordinator prototyping; keep `rclrs` and Go out of the ROS robot path.
2. **UI & desktop runtime:** Standardize on **one plain Web / PWA operator UI served at `/`** (retiring `/wms` and eliminating duplicated panels/endpoints), with zero native desktop wrapper (`Electron`/`CEF`/`Tauri`/`Qt`/`Flutter`).
3. **Measure-first migrations:** Require recorded `benchmark_fleet.py`, `run_drive_bench_check.py`, or Chrome DevTools performance baselines (`QUALITY_ROADMAP.md` Phase 7) before migrating any hot loop (`coordinator`/`pathfinding` via `PyO3`, or `valtoryn_drive` via `socketcan-rs`) to Rust.

**Risks.** If consolidated `/` keeps Three.js 3D via Vite/TypeScript, failing to enforce CI rebuild checks and npm Dependabot would preserve supply-chain drift (`ADR-016` risk). Dropping Python `3.10` breaks local hosts still running Ubuntu `22.04` system Python outside containers.

**Unresolved.** Whether the single consolidated `/` UI retains Three.js 3D behind a lazy toggle (kept under CI bundle checks + npm Dependabot) or reverts to dependency-free 2D SVG (`QUALITY_ROADMAP.md` Step 5.2); measured `30`-robot Python coordinator latency and physical CAN loop jitter (`issue #18`).

---

## ADR-018 — Exa for finding and watching sources

**Status:** Proposed · **Date:** 2026-12-29 · **Not implemented:** no code in the repository calls Exa.

**Context.** The documents cite more than 500 sources in the [source register](../references/SOURCES.md). `python tools/check_docs.py --external` tells whether an address answers, but not whether the page has changed or a newer version exists. An example: research note R07, written in November 2026, names VDA 5050 3.0.0 as the released version. Version 3.0.1 followed on 2 December 2026. Later phases need more outside information: data sheets for the drive bench (step 6.7), rules for machines (step 7.1) and security advisories (step 9.5).

**Options.**
1. **Search by hand**, as today. No cost and no dependency, but nobody notices a changed page.
2. **A script that stores a hash of each page.** No outside service, but it reports every change of a date or a menu, does not find new sources, and needs its own code for PDF files.
3. **Exa**, a web search API that also returns page text and watches pages.

**Evidence.** From the Exa documentation, read on 2026-12-29:
- Search takes a question in natural language and returns pages with their text [FACT, [Search](https://exa.ai/docs/search/quickstart)]. Its index includes papers, preprints and patents [FACT, [Research publications](https://exa.ai/docs/search/data/research)].
- Contents returns the text of a given address, PDF files included [FACT, [Contents](https://exa.ai/docs/contents/quickstart)].
- URL monitors check named pages on a schedule and send the difference to a webhook [FACT, [URL monitors](https://exa.ai/docs/monitors/url-monitors)].
- Snapshot returns a stored version of a page from a chosen date. It is not part of the free plan, and the pay-as-you-go plan goes back 8 months [FACT, [Snapshot](https://exa.ai/docs/search/snapshot)].
- The hosted MCP server offers search and page reading without a key, at a limited rate [FACT, [MCP](https://exa.ai/docs/get-started/exa-mcp)].
- Contents costs $1 for 1,000 pages, and the default search $7 for 1,000 requests [FACT, [Pricing](https://exa.ai/docs/admin/pricing)]. Reading 576 sources once is about $0.58 [CALC: 576 / 1,000 x $1, one content type].

A trial with three requests on 2026-12-29 through the MCP server, without a key: a question about the newest VDA 5050 version returned the release page of 3.0.1 first. A question about CiA 402 drives returned four product documents of drives with STO and one commissioning manual, all PDF files. Reading one of these data sheets returned its text, but the columns of its tables were partly mixed. Three requests show that it can work, not how reliable it is.

**Trade-offs.** Exa is a commercial service outside the project, so prices and features can change, and results are not repeatable. In return, one service covers finding, reading and watching. Mixed table columns mean that a value from a data sheet must be checked in the original file.

**Proposal `[REC]`.**
1. Use option 3 for research and documents only. Nothing in `src/`, no robot, fleet, API or safety function, and no required CI check depends on it.
2. Call the HTTP API with the Python standard library, so no package is added. Using `exa-py` would need a change of this record.
3. Read the key from the environment variable `EXA_API_KEY`. It is never stored in the repository, and pull requests from forks never see it. Without a key, a tool stops with a clear message.
4. Send only public addresses and general questions. No site data, customer data, personal data or unpublished vulnerabilities.
5. A result is a hint. It becomes a source only after a person has read the page and recorded it as [CONTRIBUTING.md](../../CONTRIBUTING.md) requires. No tool changes a document or a source entry by itself.
6. Contributors do not need an account.

**Risks.** Wrong or missing results that look complete; a cost that grows with a schedule that is too frequent; dependence on one provider. Limits: a fixed list of pages, a cap on requests per run, and option 1 as the way back.

**Unresolved.** How many changes the monitors miss or report without reason; where the webhook of a monitor would run, since the project has no public server; how often pages should be checked; which plan is needed for Snapshot.
