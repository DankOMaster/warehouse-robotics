# Development roadmap — Valtoryn platform

> **Status:** Active. Rebuilt on 24 December 2026 from the [QA audit](QA_AUDIT_2026-12-25.md) and research notes R09 to R14. The [implementation status](IMPLEMENTATION_STATUS.md) is the source of truth for what works; a plan here is not evidence.

This document has two parts: the milestones the project is working on with their exit criteria, and the long-term phases they belong to. The short version for contributors is [ROADMAP.md](../../ROADMAP.md). Repository clean-up steps are in the [quality roadmap](QUALITY_ROADMAP.md).

# Part 1: milestones

Order `[REC]`: milestone 1 first; 2 to 5 may overlap; 6 needs 5 and an independent safety channel. A milestone is done when every exit criterion has a test, a CI run or a recorded measurement. Finding IDs refer to the audit and its addendum.

## Milestone 1 — Commands and gates can be trusted

| Work | Findings | Exit criterion |
|---|---|---|
| One publisher of the drive command, for every robot: done in simulation 25 December 2026 | `ROS-01`, `ROS-02`, `ROS-19` | A ROS check counts exactly one publisher per robot, and a gate denial during navigation stops the robot in Gazebo |
| Docking configuration that can work: corrected 25 December 2026, no docking run yet | `ROS-03`, `ROS-17` | A configuration test checks the dock type and that each dock is at a charger |
| A collision monitor that reacts, or is documented as inactive ([#282](https://github.com/valtoryn/warehouse-robotics/issues/282)) | `ROS-18` | The chosen action is tested in the scenario suite, with results before and after |
| Order state stays correct after cancel, yield and restart | `PY-01`, `PY-05`, `PY-09`: fixed 25 December 2026 | A regression test for each |
| Checks fail when evidence is missing: fixed 25 December 2026 | `PY-02`, `PY-03`, `PY-04`, `ROS-12` | Missing metrics, a missing manifest, an empty identity and an unknown version range each give a failure |
| Lifecycle supervisor reports real states ([#281](https://github.com/valtoryn/warehouse-robotics/issues/281)) | `ROS-06` | It shows a stopped node as stopped |
| Paused robots get no new orders ([#278](https://github.com/valtoryn/warehouse-robotics/issues/278)) | Found 25 December 2026 | A free robot is preferred, and an order waits while the only robot is paused |

## Milestone 2 — Works with other fleet software

Evidence and gap numbers: [R10](../research/10-vda5050-conformance.md).

| Work | Findings | Exit criterion |
|---|---|---|
| Messages follow the 3.0.1 schemas in both directions ([#322](https://github.com/valtoryn/warehouse-robotics/issues/322), [#326](https://github.com/valtoryn/warehouse-robotics/issues/326)) | `VDA-01`, `VDA-03` | All implemented topics are validated in CI against vendored upstream schemas |
| Orders stop at the released base, or partly released orders are refused: refused since 25 December 2026 | `VDA-02` | A test with a horizon shows the robot never enters an unreleased node |
| Order identity (done 25 December 2026) and order updates ([#329](https://github.com/valtoryn/warehouse-robotics/issues/329)) | `PY-07`, gap G4 | Two robots may use the same `orderId`; an update extends the route or is refused with the specified error |
| Independent interoperability check ([#259](https://github.com/valtoryn/warehouse-robotics/issues/259)) | gate G-E | A dated report with versions and commands, including what failed |

## Milestone 3 — Ten robots in simulation

Evidence: [R11](../research/11-fleet-coordination-limits.md).

| Work | Findings | Exit criterion |
|---|---|---|
| Step time that does not grow with the queue ([#260](https://github.com/valtoryn/warehouse-robotics/issues/260)) | `PY-18` | Median step below 125 ms with 40 queued orders and ten robots, measured by `tools/benchmark_fleet.py` on a stated machine `[REC]` |
| Orders wait when the fleet is busy ([#330](https://github.com/valtoryn/warehouse-robotics/issues/330)) | `PY-19` | An ADR and a configurable queue limit |
| Windowed reservation as an alternative to whole-route reservation ([#331](https://github.com/valtoryn/warehouse-robotics/issues/331), [#332](https://github.com/valtoryn/warehouse-robotics/issues/332), [#333](https://github.com/valtoryn/warehouse-robotics/issues/333)) | ADR-015 | Same maps and seeds: more orders running at once, no lane violation and no deadlock. The current rule stays the default until then |
| Facility check for dead ends ([#261](https://github.com/valtoryn/warehouse-robotics/issues/261)) | R11 §2.5 | Reported by `tools/check_facility.py` |
| Log occupancy next to reservation | #112 | The difference is visible in a run report |

## Milestone 4 — One operator interface

Acceptance limits: [R14](../research/14-operator-interface-and-web-security.md).

| Work | Findings | Exit criterion |
|---|---|---|
| Correct the pages we have ([#350](https://github.com/valtoryn/warehouse-robotics/issues/350)) | `UI-01`, `UI-03`, `UI-04`, `UI-05`, `PY-12` | Sign-in works on every page, replay shows only recorded data, 3D memory is stable |
| Merge `/`, `/wms` and `/twin` ([#321](https://github.com/valtoryn/warehouse-robotics/issues/321)) | quality roadmap step 5.2 | One page at `/` covers the tasks of all three |
| Readable and reachable ([#317](https://github.com/valtoryn/warehouse-robotics/issues/317), [#318](https://github.com/valtoryn/warehouse-robotics/issues/318)) | `UI-02`, `UI-13` | Contrast at least 4.5:1, labels at least 12 px, no horizontal scrolling of controls at 320 px |

## Milestone 5 — Ready for the drive bench

Evidence: [R12](../research/12-drive-bus-bring-up.md). All of it runs on the virtual bus and remains software evidence.

| Work | Findings | Exit criterion |
|---|---|---|
| Reaction to a dead master ([#334](https://github.com/valtoryn/warehouse-robotics/issues/334)) | `DRV-01` | A master heartbeat exists, and a virtual drive that watches it stops when it ends |
| Controlled stop before power is removed ([#268](https://github.com/valtoryn/warehouse-robotics/issues/268)) | `DRV-02` | Tested with a decelerating and a silent virtual drive |
| Bus-off and error frames ([#266](https://github.com/valtoryn/warehouse-robotics/issues/266), [#267](https://github.com/valtoryn/warehouse-robotics/issues/267), [#335](https://github.com/valtoryn/warehouse-robotics/issues/335)) | `DRV-03`, `DRV-04` | Injected on the virtual bus and tested |
| Decide between our master and `ros2_canopen` ([#338](https://github.com/valtoryn/warehouse-robotics/issues/338)) | ADR needed | Both run the same fault tests; the ADR records the result |
| Client and master concurrency ([#336](https://github.com/valtoryn/warehouse-robotics/issues/336), [#337](https://github.com/valtoryn/warehouse-robotics/issues/337)) | `ROS-07`, `ROS-08`, #69 | No blocking connect in the control loop; consistent snapshots |

## Milestone 6 — First physical robot

Phases 5 and 6 below, issues #18 to #22. The order is: bench tests of one drive, IMU data, the independent safety channel, then vehicle runs. Every result is recorded with the hardware used. A safety function is never implemented in ROS.

## Ongoing: platform and upkeep

- Supported platforms are reviewed twice a year. Jazzy, Gazebo Harmonic and Ubuntu 24.04 are supported until May 2029 ([R13](../research/13-platform-support-and-eu-dates.md)).
- Promised Python versions and tested versions must agree (#274).
- Test coverage, module size and documentation volume are tracked in the [quality roadmap](QUALITY_ROADMAP.md).

# Part 2: long-term phases

## Phase 0 — Research, requirements and architecture

**Objective:** establish requirements, evidence discipline, interface boundaries, and a modular platform architecture.

**Status:** Baseline established. Research, architecture decision records, product requirements, hardware/interface specifications, and source registers are maintained under `docs/`. Requirements and design documents remain living specifications; a design statement is not proof of implementation.

## Phase 1 — Platform decisions and compatibility gates

| Gate | Current status | Remaining evidence |
|---|---|---|
| G-A — compute BSP and ROS distribution | **Decided:** ROS 2 Jazzy on Ubuntu 24.04 is the maintained baseline | Revisit only when the compute BSP or support window changes |
| G-B — driver availability | Jazzy baseline checked; candidate drivers identified | Final component selection and physical driver tests |
| G-C — integration spike | ROS 2 Jazzy integration spike passes in CI | Local host may still require a compatible Linux/ROS environment |
| G-D — ros2_control compatibility | Jazzy API selected and used by the current build | Reassess before changing ROS distribution |
| G-E — VDA 5050 v3 support | Thin JSON/MQTT gateway implemented as a prototype; known gaps against 3.0.1 are listed in [R10](../research/10-vda5050-conformance.md) | Milestone 2 |
| G-F — floor and wheel data | **Open** | Site measurements and supplier derating data |

## Phase 2 — Platform skeleton and hardware abstraction

**Objective:** provide a ROS-native platform boundary, repeatable configuration generation, and testable software/hardware interfaces.

**Status:** Core software and CI coverage are implemented. The repository contains Valtoryn interfaces, a differential-drive `ros2_control` plugin, lifecycle-supervision logic, task behavior-tree nodes, robot configuration/manifests, URDF/launch/parameter generation, and mock/Gazebo backends.

**Verified:** static/configuration checks, offline unit tests, ROS 2 Jazzy workspace build, integration spike, and Gazebo-related builds in CI.

**Remaining:** complete hardware-specific adapters and validation. The physical drive path is not validated: a software CiA 402 master (`PhysicalCiA402Drive`), a SocketCAN transport and a bench harness exist but have only been exercised against the virtual bus, the EDS mapping is a placeholder, and the daemon refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is passed. See [Hardware abstraction](../architecture/HARDWARE_ABSTRACTION.md) and issue [#18](https://github.com/valtoryn/warehouse-robotics/issues/18).

## Phase 3 — Single-robot autonomy in simulation

**Objective:** demonstrate the reference robot's sensing, localization, navigation, and task orchestration in the authored warehouse digital twin.

**Status:** Simulation scope completed and exercised in CI. The stack includes Gazebo Harmonic, `ros_gz`, `gz_ros2_control`, simulated LiDAR, Nav2, localization/SLAM configuration, and BehaviorTree.CPP navigation actions. CI executes the scenario suite, including corridor navigation, turning, static/dynamic obstacle response, and waypoint missions.

Docking and physical payload pick/drop remain explicit fail-closed stubs, and the Nav2 dock configuration has open defects (milestone 1). The simulation does not prove their functionality.

## Phase 4 — Facility and fleet software

**Objective:** add a shared facility model, capability-based dispatch, traffic reservations, multi-robot coordination, external order surfaces, and integration hooks.

**Status:** Software scope is implemented and exercised in CI:
- Versioned internal facility graph, zones, assets, validation, and route-cost calculation.
- Nav2 GeoJSON round-trip and structural RMF/LIF exports.
- Capability dispatch with default-deny behavior.
- Whole-route reservation/queue coordinator, order lifecycle, idempotency, ambiguous-outcome verification, charging, and simulated store-and-forward behavior.
- Deterministic software fleet simulation.
- ROS fleet bridge and two-robot Gazebo/Nav2 bring-up check.
- HTTP order API with optional bearer-token authentication (named credentials with per-route scopes), TLS, rate limiting, audit logging, optional atomic JSON persistence, and a runtime-only robot progress/ETA report with a lower-bound queue wait estimate.
- VDA 5050 v3 JSON/state builders and a thin pluggable MQTT gateway.

**Remaining:** VDA 5050 conformance and interoperability (milestone 2); upstream RMF/LIF import validation; real WMS contract validation; time-windowed reservations, deferred (ADR-015; the progress/ETA report exists, but delay and ETA do not propagate into reservations); validation of the implemented operator cancellation and VDA 5050 instant actions against a live master; persistence suitable for production use, secret rotation, audit retention and deployment hardening (credential scopes exist; see the facility layer document); multi-host throughput; richer horizon/action semantics; and physical fleet testing.

See [Facility and fleet layer](../architecture/FACILITY_AND_FLEET_LAYER.md).

## Phase 5 — First physical robot

**Objective:** complete the physical drive, sensing, power, compute, and independent safety interfaces, then collect component-level evidence.

**Software work present:** CiA 402 codec and virtual-drive model; software CiA 402 master, SocketCAN transport and bench harness (exercised only on the virtual bus); drive daemon and TCP protocol; C++ `ros2_control` daemon client; software HIL runner; parameter registry; safety-gate decision core, ROS adapter that keeps the three-way verdict, and a fail-closed velocity-gate consumer with a launch entry (issue #88).

**Not yet achieved:** physical CAN bench validation, real IMU driver/Allan variance, physical safety-domain channel, real-drive HIL, and E2 component measurements. The physical CAN path stays blocked until the master, transport and bench harness have been run and recorded against a real drive (issue #18).

Tracked work: [#18](https://github.com/valtoryn/warehouse-robotics/issues/18), [#19](https://github.com/valtoryn/warehouse-robotics/issues/19), and [#20](https://github.com/valtoryn/warehouse-robotics/issues/20).

## Phase 6 — Physical validation and second variant

**Software scope present:** a second dual-LiDAR robot variant configured without platform source changes; C3 identity-check tooling with simulation evidence labels; VDA-aligned vehicle factsheet export; E3 metric evaluation tooling; E4 site-pilot protocol and fail-closed site-vs-simulation evaluation tooling.

**Not yet achieved:** physical E3 vehicle data, an executed E4 site pilot, measured F-dimension thresholds, site agreement, and the required safety-case inputs. Software tooling does not constitute site or physical evidence.

Tracked work: [#21](https://github.com/valtoryn/warehouse-robotics/issues/21), [#22](https://github.com/valtoryn/warehouse-robotics/issues/22), and [#23](https://github.com/valtoryn/warehouse-robotics/issues/23).

## Phase 7 — Modularity expansion

**Objective:** expand beyond the reference differential-drive chassis, formalize mechanical/electrical module interfaces, and implement controlled reconfiguration for non-safety modules.

**Status:** Planned. No claim of omnidirectional, swerve, hot-swap, or general mechanical modularity is made today.

## Explicit non-goals and release constraints

- No physical validation, safety certification, or production-readiness claim without traceable evidence.
- No safety-rated stop path implemented through ROS.
- No claim that simulation, mock hardware, or software HIL substitutes for physical testing.
- No general-purpose runtime hot-plug or hot-reconfiguration of motion/safety modules.
- No public release should imply supported hardware until the hardware compatibility and safety evidence have been reviewed.

