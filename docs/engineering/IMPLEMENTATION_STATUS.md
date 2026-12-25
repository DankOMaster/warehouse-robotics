# Implementation status

> **Baseline: 12 December 2026, with later updates dated where they occur** (CI and workflows 16–21 December 2026; the 3D fleet view 21 December 2026; operator cancellation, VDA 5050 instant actions and the status documents re-checked 22 December 2026; defects from the December audit added 24 December 2026). This document is the authoritative summary of what is present in the repository, what CI has exercised, and what remains unvalidated. It supersedes older status snapshots in the work log and architecture-milestone report.

## Executive summary

Valtoryn Warehouse Robotics is an active robotics software and simulation project. It is substantially beyond a documentation-only prototype: the repository contains ROS 2 packages, configuration and URDF generation, a Gazebo Harmonic warehouse simulation, Nav2 autonomy, a two-robot Gazebo fleet bridge, a Python fleet coordinator, an HTTP order API, a VDA 5050 v3 MQTT gateway, drive-daemon software, and unit/integration test tooling.

The current evidence is still software and simulation evidence. **No physical robot has been validated, no safety function is certified, and the repository is not ready for production warehouse operation.** In particular, the SocketCAN/CiA 402 drive path exists in software (master, transport, bench harness) but has only been exercised on the virtual bus and never against a physical drive; the drive daemon must be used only with its virtual bus except for supervised bench bring-up.

A baseline [repository quality audit](REPO_QUALITY_AUDIT.md) and sequenced [quality roadmap](QUALITY_ROADMAP.md) (recorded 21 December 2026) document open quality debt across claims, documentation volume, oversized modules, overlapping web UIs, and repository hygiene. That roadmap's status table is the only record of its progress. A [second audit](QA_AUDIT_2026-12-25.md) with a Linux addendum (December 2026) lists the defects found and, in its resolution log, which are fixed. The one critical defect, two publishers of the drive command with the safety gate on (`ROS-01`), was fixed on 25 December 2026 and checked in Gazebo.

## Verification evidence

Automated checks run in four GitHub Actions workflows (CI/Simulation rewritten on 16 December 2026; Release CD and CI hardening added on 16 December 2026; the network-dependent vulnerability audit moved out of the CI gate into its own scheduled workflow on 20 December 2026; the earlier single `checks-and-ros-build` workflow no longer exists, and its run history no longer describes the current setup).

**CI** (`.github/workflows/ci.yml`) runs on every pull request, every push to the default branch and on `merge_group`. It is deterministic by construction and is the merge gate. A guard test (`tests/test_ci_workflows.py`) keeps live simulation out of it and enforces commit-SHA action pinning and container digest pinning. On pull requests a newer push supersedes the earlier run of the same pull request; runs on the default branch are keyed by commit and are not cancelled.

| CI job | What it covers |
|---|---|
| Python checks and unit tests | `ruff` lint, `mypy` type check, `shellcheck` on `.github/scripts/*.sh`, documentation/config/threshold/interface checks, facility model, software fleet simulation, single-lane stall acceptance scenario (unit level, mocked Nav2), HTTP API smoke test, benchmark smoke test, generators, kinematics, synthetic-log validation pipeline, coverage-gated unit tests (`coverage` >= 65%, `coverage.xml` uploaded), Python wheel build verification, CycloneDX 1.5 SBOM generation, the offline dependency license check, and the CiA 402 bench-harness self-test (simulated, virtual bus). Runs the offline suite from `.github/scripts/python-checks.sh`. |
| ROS 2 Jazzy build and tests | `cppcheck` C++ static analysis, ROS 2 Jazzy workspace build, integration spike, `colcon test` for `valtoryn_diff_drive`, `valtoryn_safety` and `valtoryn_task_bt`, and the safety-gate consumer check with a synthetic status. |
| Fleet API container build smoke test | Builds the `Dockerfile` Fleet API / WMS Dashboard image and runs `--self-check` inside the container. |
| VDA 5050 Mosquitto broker integration test | Starts a digest-pinned Eclipse Mosquitto 2 broker container and runs `tests.test_vda_mqtt_live` and `tools/mosquitto_smoke_check.py` with `paho-mqtt`. |
| CI result | One stable check that fails unless every job above succeeded. |

**Dependency audit** (`.github/workflows/audit.yml`) runs `pip-audit` against the pinned `requirements.txt` weekly and on demand only. It is deliberately not in the CI gate: its verdict changes when an advisory is published, with no change to the code, and it needs PyPI/OSV network access, so keeping it in the gate would turn unrelated pull requests red. A red run means a pinned dependency has a known advisory; the release workflow still re-runs the audit before a tagged release. The version pins themselves are checked by `tests/test_project_metadata.py` for presence, exact `==` form and agreement with the `pyproject.toml` ranges, without naming a version, so a Dependabot bump of a pin does not fail the suite.

**Release** (`.github/workflows/release.yml`) runs on `v*.*.*` tag pushes and manual dispatch. It re-verifies checks and tag/version alignment, runs `pip-audit` and license reporting, builds and checksums wheels/sdists plus a CycloneDX 1.5 SBOM (`tools/build_packages.py`, `tools/gen_sbom.py`), builds and publishes multi-arch `fleet-api` (`linux/amd64,linux/arm64`) and `ros-runtime` (`Dockerfile.ros`, `linux/amd64`) containers to GHCR, attests SLSA build provenance (`actions/attest-build-provenance`), and creates a GitHub Release with attached artifacts.

**Simulation** (`.github/workflows/simulation.yml`) runs weekly and on demand only, never on pull requests or pushes, and cannot block a merge. Each live check runs on its own runner: the Gazebo Harmonic/Nav2 scenario suite once with the simulated-status safety gate on and once plainly (three runs), the two-robot fleet bring-up without and with a gate per robot, and the three-robot congestion check. Physics and navigation timing vary between runs on shared runners: between 11 and 15 December 2026 the live Gazebo jobs accounted for 7 of the 21 failed runs of the old workflow (5 of them the three-robot job), including two pushes to the default branch. The other 14 failures were in the lint/unit-test step or the ROS build-and-test job, mostly on feature branches under development and on dependency-bump pull requests; they were not examined one by one. [EST] The live Gazebo jobs are the intermittent ones, the rest tracked code or dependency changes. A failed Simulation run is therefore informational and is not, by itself, evidence about a single commit.

First evidence for the rewritten CI: [run 49740732354](https://github.com/valtoryn/warehouse-robotics/actions/runs/49740732354) (pull request #192, commit `3ab953cbfff969f16b50aacc4f3d7c94890a6bb2`, 16 December 2026) passed both jobs and the `CI result` check, in about two minutes per job. The Simulation workflow can only be dispatched once it exists on the default branch, so its results are in the repository's Actions tab, not recorded here.

The GitHub API reported no branch protection on the default branch on 15 December 2026, so required checks and up-to-date branches are not enforced; two pull requests that each passed CI can still combine into a failing default branch (this happened on 12 December 2026). If protection is enabled later, require the `CI result` check.

This establishes that the committed software builds and the deterministic CI checks pass on the CI environment. Passing live simulations, when a Simulation run succeeds, are simulation evidence for the tested revision only. None of this establishes physical performance, hardware compatibility, functional safety, live VDA 5050 interoperability, or site readiness.

## Component status

| Area | Present implementation | Evidence and boundary |
|---|---|---|
| Configuration and modularity | Versioned robot configuration, module manifests and schemas; URDF/launch/parameter generators; a second dual-LiDAR variant | Static/configuration checks and generation tests pass. This is configuration-driven modularity, not a general runtime hot-swap system. |
| ROS 2 platform | `valtoryn_interfaces`, `valtoryn_diff_drive`, `valtoryn_lifecycle`, `valtoryn_task_bt`, `valtoryn_bringup` | Builds in the Jazzy CI workspace. Some interface definitions remain proposed contracts, and several lifecycle/safety integrations are incomplete. |
| Single-robot autonomy | Gazebo Harmonic, `gz_ros2_control`, LiDAR simulation, Nav2, AMCL/SLAM configuration, behavior-tree navigation | Physics-based scenarios run in the weekly Simulation workflow, not on pull requests. Since 22 December 2026 the simulated base is a two-wheel differential drive with two passive casters (issue #82); earlier results were produced on a 4-wheel skid-steer base. Docking and payload pick/drop behavior-tree nodes are explicit fail-closed stubs. |
| Multi-robot simulation | Two and three namespaced AMRs in Gazebo, facility/fleet ROS bridge, coordinated Nav2 goals | The two-robot bring-up and three-robot congestion checks run in the weekly Simulation workflow (last scheduled run, 21 December 2026, passed, on the previous 4-wheel base); they do not run on pull requests. On the two-wheel base the three-robot check passed 5 of 7 live runs and the others 7 of 7 ([SIMULATION_REQUIREMENTS.md](SIMULATION_REQUIREMENTS.md#known-differences-between-the-simulated-base-and-the-reference-hardware-description)). These are simulation results, not physical fleet validation. |
| Facility and coordination | Internal versioned facility graph, Dijkstra routing, zones, asset model, capability dispatch, reservation/queue coordinator, charging model, deterministic fleet simulator | Offline tests and software simulation pass. Whole-route reservations intentionally trade concurrency for a simple deadlock-free baseline. Reservations carry no time window. A robot-gateway progress/ETA report (`POST /robots/{id}/progress`) is stored per robot and exposed as `progress` and a lower-bound `wait_estimate`; it does not release, reorder or re-time a reservation. Operator cancellation is implemented (`FleetCoordinator.cancel_order`, `POST /orders/{id}/cancel`, VDA 5050 `cancelOrder`) ([ADR-015](../architecture/ARCHITECTURE_DECISION_RECORDS.md)). The single-lane stall acceptance scenario (SLS-1) runs at unit level with mocked Nav2 goal futures; it has no Gazebo run ([acceptance scenarios](ACCEPTANCE_SCENARIOS.md)). |
| Order API | Standard-library HTTP API with idempotent intake, query, outcome/verification callbacks, optional bearer-token authentication with named credentials and per-route scopes (`wms`, `operator`, `gateway:<robot_id>`, `admin`; a single legacy token acts as an admin credential), TLS, rate limiting, audit logging that records the credential name, and optional atomic JSON state persistence | Exercised over loopback HTTP in tests and CI. A valid credential without the route's scope gets HTTP 403. An empty `--token` or token file stops the server at start; an empty `VALTORYN_API_TOKEN` counts as not set, and the server then runs without authentication. Integer fields, SKUs and new robot ids are checked before anything changes; some `/v2` fields are still unchecked ([#352](https://github.com/valtoryn/warehouse-robotics/issues/352)). It is not a production WMS service or replicated database; secret rotation, audit retention and deployment behind a production identity and secret-management stack are not addressed. |
| VDA 5050 v3 | JSON exporters/state builder, MQTT gateway (`vda_mqtt.py`), embedded local MQTT 3.1.1 broker (`mqtt_broker.py`), and interactive bridge CLI (`tools/run_vda_bridge.py`) | Unit tests cover fake-client behavior plus `paho-mqtt` over loopback TCP against `LocalMqttBroker`. Topics are `vda5050/v3/{manufacturer}/{serialNumber}/{order,instantActions,state,connection}` as in v3.0.0 §4.3. Supported inbound `instantActions` (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`) update coordinator/order state and `instantActionStates`; unknown instant actions fail closed (`FAILED` + `on_error`). `close()` publishes `OFFLINE` retained at QoS 1 when connected; single-vehicle last will still uses `CONNECTIONBROKEN` (§7.7 specifies `CONNECTION_BROKEN`), and `order`/`instantActions` subscribe at QoS 1 (§4.1 specifies QoS 0). Not done: full horizon execution, external Mosquitto/live-master interoperability, and conformance certification. Measured against the 3.0.1 schemas, conforming `instantActions` messages are refused. Orders with a horizon and order updates are refused, because the gateway cannot stop at the end of the released base; [R10](../research/10-vda5050-conformance.md) lists all known gaps. |
| 3D fleet view (digital twin) | `/twin` web app (`frontend/`: React, TypeScript, Three.js; compiled build committed in `digital_twin/`, ADR-016); `twin_engine.py`, `pathfinding.py` (A*, Dijkstra, congestion-aware A*), `inventory.py`, `maintenance.py`, `coordination.py`, `orders_oms.py`, `snapshots.py`, `scenarios.py`, `scenario_builder.py`, a rule-based `assistant.py`; `/api/v1/v2/*` endpoints with `operator` / `wms` scope enforcement; `facilities/warehouse_ai2.yaml` | **Implemented, unit-tested, simulated; not physically validated.** `tests/test_warehouse_ai2.py`, `tests/test_advanced_warehouse_ai.py`, `tests/test_twin_review_fixes.py` and `tests/test_v2_authorization.py` run in the CI gate and exercise the software only. The e-stop, battery, energy, maintenance and robot-to-robot message features are simulated models, not measurements and not a safety function. The committed frontend build was reproduced byte for byte from `frontend/` with Node 22 on 21 December 2026, but no CI job rebuilds it, so a stale build would not be caught; the page was loaded in a browser once by hand (renders, no console errors) and has no automated browser test. No rendering-performance figure has been measured. |
| Drive software | CiA 402 codec, virtual CAN bus and virtual drive model, TCP JSON-lines daemon, C++ `ros2_control` client | Virtual-drive tests and software HIL test tooling exist. On the virtual bus the daemon hosts simulated slave drives; on any other bus it acts as the CiA 402 master of the drives (`PhysicalCiA402Drive`). The master path is tested only against virtual drives (E1). |
| Physical drive backend | C++ daemon client and generated physical-backend URDF configuration exist | **Implemented in software; not validated on real hardware.** `SocketCanBus` (per-COB-ID subscription and receive dispatch), the master-side `PhysicalCiA402Drive` and the bench harness `tools/run_drive_bench_check.py` exist; the hardware-only receive path is not covered by tests, the EDS mapping is a placeholder (`model: unconfigured`), and no physical run has been recorded. The daemon refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is passed. |
| Safety software | Pure decision gate, ROS adapter consuming a `SafetyStatus` message, and a fail-closed velocity gate | Unit tests cover allow/degraded/deny logic. The monitor publishes the three-way verdict, its reasons and `motion_allowed` on `/safety_gate_status` (the `Bool` on `/safety_gate` is kept for compatibility). The `safety_gate_consumer` node consumes the verdict and republishes the requested velocity: no fresh verdict, a stale verdict, `DENY`, or a request older than 0.5 s gives zero, and `ALLOW_DEGRADED` scales the request. `safety_gate.launch.py` starts both nodes. Simulation starts them only with `safety_gate:=True`, one pair per robot, between the Nav2 collision monitor and the drive controller. In that mode a clearly labelled `simulated_safety_status` node feeds the monitor; the scenario suite runs once with the gate on in CI (`tools/run_scenarios.py --safety-gate`). The simulated source is not a safety domain. A ROS-level check with a synthetic status also runs in CI. This is not the independent safety controller or physical safety channel, and it is not a safety-rated stop path. |
| Tooling and packaging | `pyproject.toml` metadata (Python 3.10 or newer, dependency ranges), exact pins in `requirements.txt` and `requirements-ci.txt`, editable install of `valtoryn_tooling` (`tools/`) and the four Python packages, `tools/build_packages.py`, `tools/gen_sbom.py`, `tools/audit_deps.py`, `Dockerfile`, `Dockerfile.ros`, and `.github/workflows/release.yml` | CI builds and verifies all Python wheels, generates a CycloneDX 1.5 SBOM, audits licenses and `pip-audit` advisories, and smoke-tests the `Dockerfile`; tagged releases build wheels/sdists with `SHA256SUMS.txt` and SBOM, attest SLSA provenance, and publish GHCR containers and a GitHub Release. |
| Physical validation | Hardware procurement/bench/site evidence | Not demonstrated in this repository. See open issues #18–#23. |

## Hardware and safety boundaries

The current robot configuration values include estimates and recommendations. They are not a frozen bill of materials or measured robot specification.

The physical drive chain must not be treated as available: although the ROS 2 hardware plugin contains a TCP client for the daemon, on the virtual bus the Python daemon hosts `VirtualCiA402Drive` slaves, and on a SocketCAN bus it would act as master through `PhysicalCiA402Drive`. That master path has been exercised only against virtual drives, so it is unvalidated software: the daemon refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is given, and even then there is no safety channel, no validated drive EDS and no hardware evidence.

The safety architecture deliberately separates protective functions from ROS. The safety-gate Python logic is useful software-side groundwork, but it does not implement or replace a safety-rated controller, protective scanner wiring, STO, brakes, emergency stop, risk assessment, or conformity assessment. A Boolean ROS topic is not a safety channel.

No robot should be operated near people or property on the basis of this repository alone.

## Open engineering work

The following GitHub issues track the principal physical-validation blockers:

| Issue | Scope |
|---|---|
| [#18](https://github.com/valtoryn/warehouse-robotics/issues/18) | Physical CAN bench validation of the drive-daemon/CiA 402 hardware path (software and harness exist; reopened because no physical run is recorded) |
| [#19](https://github.com/valtoryn/warehouse-robotics/issues/19) | IMU driver integration and Allan-variance measurement on a real sensor |
| [#20](https://github.com/valtoryn/warehouse-robotics/issues/20) | Physical safety-domain channel and MCU-link decision |
| [#21](https://github.com/valtoryn/warehouse-robotics/issues/21) | Physical E3 vehicle validation with ground truth, payload series and floor types |
| [#22](https://github.com/valtoryn/warehouse-robotics/issues/22) | E4 operating-site pilot; protocol/tooling exist, pilot data does not |
| [#23](https://github.com/valtoryn/warehouse-robotics/issues/23) | F-dimension thresholds derived from measured data. GitHub shows this issue closed (5 December 2026), but `tools/check_thresholds.py` reports 0 measured rows in `config/thresholds/f-dimensions.yaml` (15 proposed, 14 unresolved), so no measured threshold exists |

Other external validation remains open: live VDA 5050 master interoperability, importing RMF/LIF exports into upstream tools, validation against a real WMS, multi-host fleet throughput, physical floor/supplier measurements, and site-specific safety-case work.

## Evidence vocabulary

Use the following terms precisely:

- **Implemented:** code or configuration exists in the repository.
- **Build-tested:** compiled or built by the stated toolchain.
- **Simulated:** behavior exercised in a software or physics simulator; record the simulator and scenario.
- **Physically validated:** tested on the identified real hardware with retained measurement/evidence.
- **Safety-validated/certified:** only when a qualified assessment and traceable safety-case evidence support that exact claim.

The E0–E4 engineering evidence ladder and L0–L4 safety evidence ladder are separate. Simulation evidence never substitutes for physical validation or safety certification.

## Related documents

- [Development roadmap](DEVELOPMENT_ROADMAP.md)
- [Validation strategy](VALIDATION_STRATEGY.md)
- [Site pilot protocol](SITE_PILOT.md)
- [E3 threshold protocol (VS-1)](E3_THRESHOLD_PROTOCOL.md)
- [Fault-reaction matrix](FAULT_REACTION_MATRIX.md)
- [Acceptance scenarios](ACCEPTANCE_SCENARIOS.md)
- [CAN bench validation](CAN_BENCH_VALIDATION.md)
- [Hardware abstraction](../architecture/HARDWARE_ABSTRACTION.md)
- [Facility and fleet layer](../architecture/FACILITY_AND_FLEET_LAYER.md)
- [Work progress log](../WORK_PROGRESS.md)
