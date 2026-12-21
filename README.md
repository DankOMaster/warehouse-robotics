# Valtoryn Warehouse Robotics

[![CI](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml)

Valtoryn Warehouse Robotics is an open engineering project for a modular autonomous warehouse robotics platform. The long-term objective is one reusable software platform that can support different chassis, locomotion systems, sensor configurations, and payload modules.

## Project ownership and maintainership

- **Project owner and steward:** Valtoryn
- **Project maintainers:** Ram Bhogesara and Pandit Bhavik

Valtoryn is the project owner and steward. **Copyright holders:** Valtoryn, Ram Bhogesara, and Pandit Bhavik. **Project maintainers:** Ram Bhogesara and Pandit Bhavik. The maintainers coordinate development, review contributions, maintain project documentation, and uphold the project's engineering, security, validation, and safety standards.

The project-authored work in this repository is licensed under the **GNU Affero General Public License, version 3 only (AGPL-3.0-only)**. The license permits use, study, modification, and redistribution, including commercial use, subject to its copyleft and network-source obligations. Third-party components remain under their own licenses. See [COPYRIGHT.md](COPYRIGHT.md), [RELICENSING.md](RELICENSING.md), and [MAINTAINERS.md](MAINTAINERS.md) for ownership, transition, and governance details.

> **Project status — 12 December 2026:** substantial ROS 2 and fleet software is implemented, and the reference warehouse has a passing Gazebo Harmonic/Nav2 two-robot simulation in CI. The repository is still a research and engineering prototype. It has no demonstrated physical robot validation, no safety certification, and no production deployment claim.

## What is in the repository

- **Configuration and modularity:** versioned robot configurations, module manifests, JSON schemas, and generators for URDF, launch files, and parameters.
- **ROS 2 platform:** interface packages, a differential-drive `ros2_control` component, lifecycle-supervision logic, behavior-tree task execution, and bring-up packages.
- **Autonomy simulation:** an authored warehouse world in Gazebo Harmonic, Nav2 navigation, localization/SLAM configuration, obstacle scenarios, and repeatable CI tests.
- **Fleet intelligence:** an internal versioned facility graph, route planning, capability-based dispatch, lane/node reservations, charging behavior, order lifecycle management, and a deterministic software fleet simulator.
- **Multi-robot simulation:** a ROS fleet bridge connecting the facility coordinator to two namespaced Nav2 robots in Gazebo.
- **Order integration & fleet dashboard:** a standard-library HTTP API with idempotency, optional bearer-token authentication with named credentials and scopes (`wms`, `operator`, `gateway:<robot_id>`, `admin`), TLS, rate limiting, audit logging, optional restart-safe JSON state persistence, and a zero-dependency 2D fleet dashboard (`/`).
- **External fleet integration:** VDA 5050 v3 JSON exporters, an MQTT gateway (`vda_mqtt.py`) supporting inbound orders and instant actions (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`), an embedded stdlib MQTT 3.1.1 local broker (`mqtt_broker.py`), and an interactive bridge runner (`tools/run_vda_bridge.py`). Unit tests cover fake-client behavior and loopback TCP `paho-mqtt` broker pub/sub; full horizon execution, live external master interoperability, and conformance certification remain unverified.
- **Drive development:** a CiA 402 codec, virtual CAN bus and virtual drive model, TCP drive daemon, and C++ ROS hardware client.

See the [implementation status](docs/engineering/IMPLEMENTATION_STATUS.md) for the component-by-component evidence, current limitations, and open work.

## WMS Dashboard, Analytics and Multi-Robot Congestion Features

This section covers an interactive WMS order builder, live KPI & bottleneck analytics, VDA 5050 v3 instant actions over HTTP and MQTT, and a 3-robot high-density congestion & deadlock stress suite:

### 1. Standalone WMS Order Dispatcher & Live KPI Dashboard (`/wms`)
- Self-contained frontend at [tools/wms_dashboard.html](tools/wms_dashboard.html) served by [tools/serve_fleet_api.py](tools/serve_fleet_api.py) at `/wms` (alongside the full control room at `/`):
  - **Order Builder (`wms` scope)**: Pickup/Drop-off/Priority dropdowns populated from `GET /api/v1/facility/map`, auto-generated `crypto.randomUUID()` `Idempotency-Key` headers (with replay testing), and an inline Bearer Token switcher (`wms` / `operator` / `admin`) verified via `GET /api/v1/auth/whoami`.
  - **Live Utilization & Bottleneck KPIs (1,000 ms poll)**: Tracks Active vs. Idle vs. Charging percentages, end-to-end Average Order Cycle Time, orders/hour throughput, and a 2D Node Congestion Heatmap.
  - **VDA 5050 Instant Actions (`operator` / `admin`)**: One-click `startPause`, `stopPause`, and `cancelOrder` controls on every robot card.

![WMS Order Dispatcher and Live KPI Dashboard](docs/images/wms-dispatcher-dashboard.png)

### 2. Multi-Stop Graph Control Room & Queue Manager (`/`)
- Pure stdlib/vanilla HTML-CSS-SVG frontend served directly at `/` (`--sim` enables the live background simulator; `--robots 3` or dual-charger facilities spawn 3 AMRs).
- **Interactive Multi-Stop Graph Builder & Queue Manager**: Toggle **Pick Stops on Map** to select pickup/intermediate/drop-off nodes directly on the 2D facility graph, preview numbered dashed stop chains live, assign priority levels (`P<n>`), manage the `PENDING` queue, and dispatch chained legs via `POST /api/v1/orders` and `POST /api/v1/dispatch`.

![Interactive WMS Order Builder and Live Facility Graph](docs/images/wms-order-builder.png)

### 3. Live Fleet KPI & Bottleneck Analytics Panel
- New `GET /api/v1/analytics` endpoint and **KPIs & Bottlenecks** dashboard tab streaming real-time order cycle time, queue wait time, per-robot utilization %, active/idle/charging counts, battery charge cycles, lane/node reservation durations, and contention wait hotspots with an optional **Bottleneck Heatmap** overlay on the 2D facility map.

![Live Fleet KPI and Bottleneck Analytics Panel](docs/images/kpi-bottleneck-analytics.png)

### 4. 3-Robot High-Density Congestion, Deadlock Resolution & Dual Charging Bays
- Added a third namespaced AMR (`amr03` configs in [src/valtoryn_bringup/config/controllers_amr03.yaml](src/valtoryn_bringup/config/controllers_amr03.yaml) and [src/valtoryn_bringup/config/nav2_params_amr03.yaml](src/valtoryn_bringup/config/nav2_params_amr03.yaml)), dynamic bypass obstacles in [worlds/warehouse.sdf](worlds/warehouse.sdf), and a duplicated high-density dual-charger facility/world configuration ([facilities/warehouse_3robot_congestion.yaml](facilities/warehouse_3robot_congestion.yaml), [worlds/warehouse_3robot_congestion.sdf](worlds/warehouse_3robot_congestion.sdf), [src/valtoryn_bringup/launch/congestion_3robot.launch.py](src/valtoryn_bringup/launch/congestion_3robot.launch.py), [src/valtoryn_bringup/launch/deadlock_stress_test.launch.py](src/valtoryn_bringup/launch/deadlock_stress_test.launch.py)).
- Extended `FleetCoordinator` with live mid-route obstacle re-routing, directed wait-for cycle detection (`wait_for_cycle`), and siding yield resolution (`yield_to_siding` / `break_cycle_yield`), verified across 4 offline stress phases in [tools/deadlock_stress_scenario.py](tools/deadlock_stress_scenario.py) and a live headless Gazebo Harmonic + 3× Nav2 + ROS fleet bridge check script, [tools/run_3robot_gazebo_check.py](tools/run_3robot_gazebo_check.py), run by the Simulation workflow ([.github/workflows/simulation.yml](.github/workflows/simulation.yml)). This is simulation evidence only: no physical hardware was tested, and the pass/fail result of that workflow's run is the record of whether the live run succeeded.

![3-Robot High-Density Congestion Simulation](docs/images/congestion-3robot-sim.gif)

### 5. Interactive VDA 5050 v3 / MQTT Telemetry Bridge
- Added an embedded stdlib MQTT 3.1.1 local broker (`mqtt_broker.py`), VDA 5050 v3 instant action handlers (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`) in `vda_mqtt.py`, and an interactive bridge runner ([tools/run_vda_bridge.py](tools/run_vda_bridge.py)) verified against loopback TCP `paho-mqtt` tests.

### 6. Historical Shift Replay & CSV/JSON Telemetry Export (`/wms`)
- Added stdlib SQLite telemetry recording in [telemetry_store.py](src/valtoryn_facility/valtoryn_facility/telemetry_store.py) (`ShiftRecorder`, `--history-db` in [tools/serve_fleet_api.py](tools/serve_fleet_api.py)) capturing per-tick/state-transition poses (`x`, `y`, `yaw`), battery levels, robot states (`ACTIVE`, `IDLE`, `CHARGING`, `YIELDING`), lane/node reservations, and deadlock events (`wait_for_cycle`, `yield_to_siding`).
- Exposed `GET /api/v1/telemetry/history` (`limit`, `from_t`, `to_t`) and `GET /api/v1/telemetry/export?format=csv|json` (with `/api/v1/history/frames` & `/api/v1/history/export` aliases) plus a Live/Replay mode toggle, `0%–100%` timeline scrubber, `1x` / `2x` / `5x` playback speed controls, clickable event pills, and one-click **Export Shift CSV** / JSON buttons on [tools/wms_dashboard.html](tools/wms_dashboard.html).

## Verification

Automated checks run on GitHub Actions in four workflows under [.github/workflows](.github/workflows):

- **CI** ([ci.yml](.github/workflows/ci.yml)) runs on every pull request and every push to `main`. It is the merge gate and contains only checks whose result depends on the code, not on simulator timing or on advisories published later:
  - *Python checks and unit tests* ([python-checks.sh](.github/scripts/python-checks.sh)): `ruff` lint, `mypy` type check, documentation/config/threshold/interface/facility checks, fleet coordination simulation, API and benchmark smoke tests, generators, kinematics, the synthetic-log validation pipeline, coverage-gated unit tests, wheel build and SBOM generation, the offline dependency license check, and the simulated CiA 402 bench self-test.
  - *ROS 2 Jazzy build and tests*: `cppcheck`, workspace build, integration spike, `colcon test` for `valtoryn_diff_drive` and `valtoryn_safety`, and the safety-gate consumer check with a synthetic status.
  - *Fleet API container build smoke test* and *VDA 5050 Mosquitto broker integration test* (a digest-pinned Mosquitto container and the live VDA 5050 tests).
  - *CI result*: fails unless every job above succeeded.
- **Simulation** ([simulation.yml](.github/workflows/simulation.yml)) runs weekly and on demand, never on pull requests, and cannot block a merge. It runs the live headless Gazebo Harmonic + Nav2 checks, each on its own runner: the scenario suite with and without the simulated-status safety gate, the two-robot fleet bring-up, and the three-robot congestion check ([run_3robot_gazebo_check.py](tools/run_3robot_gazebo_check.py)). Physics and navigation timing vary between runs, so a red run is informational: read the uploaded logs before drawing a conclusion about a commit.
- **Dependency audit** ([audit.yml](.github/workflows/audit.yml)) runs `pip-audit` against the pinned requirements weekly and on demand. The result depends on advisories published after a commit and on the network, so it never gates a merge.
- **Release** ([release.yml](.github/workflows/release.yml)) runs on `v*.*.*` tags and on manual dispatch: re-verification, the vulnerability audit, wheels, SBOM and containers. See [IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md) for what it covers and what has actually been exercised.

Run the Python checks locally with `bash .github/scripts/python-checks.sh` after the installs in [CONTRIBUTING.md](CONTRIBUTING.md).

CI results apply to the tested software revision and environment. They are not evidence of physical robot performance or safety.

## Important hardware and safety limitations

**Do not use this repository as a production or safety-rated robot controller.**

The drive daemon hosts virtual CiA 402 drives on its virtual CAN bus. The repository also contains a software CiA 402 master and a python-can SocketCAN transport; they are exercised only against the virtual bus (simulated, E1) and have **never been run against a physical drive** or CAN adapter, the per-drive EDS mapping is a placeholder, and there is no physical safety channel. The daemon therefore refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is given, and doing so (which also needs a real drive EDS model, or `--allow-placeholder-eds`) is for supervised bench bring-up only (see `docs/engineering/CAN_BENCH_VALIDATION.md`). The C++ ROS hardware plugin's daemon client does not change that limitation.

The safety-gate code is software-side groundwork only. It does not replace an independent safety controller, protective scanner, emergency-stop circuit, STO, risk assessment, or qualified conformity assessment. The behavior-tree docking and payload pick/drop nodes intentionally fail closed because the corresponding physical mechanisms have not been implemented and validated.

Robot geometry, drivetrain parameters, and component choices include estimates and recommendations. They must not be treated as measured specifications.

## Repository guide

| Document | Purpose |
|---|---|
| [Implementation status](docs/engineering/IMPLEMENTATION_STATUS.md) | Authoritative current implementation and evidence summary |
| [Development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md) | Phases, dependencies, acceptance criteria, and remaining work |
| [Validation strategy](docs/engineering/VALIDATION_STRATEGY.md) | E0–E4 engineering evidence and separate L0–L4 safety evidence |
| [Fault-reaction matrix](docs/engineering/FAULT_REACTION_MATRIX.md) | What software does on each fault today, and the hardware reactions still undefined |
| [Site pilot protocol](docs/engineering/SITE_PILOT.md) | Requirements and evidence gate for a future E4 site pilot |
| [E3 threshold protocol (VS-1)](docs/engineering/E3_THRESHOLD_PROTOCOL.md) | Proposed acceptance thresholds and measurement procedure for E3 and the site pilot |
| [System architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) | Platform layers and subsystem boundaries |
| [Hardware abstraction](docs/architecture/HARDWARE_ABSTRACTION.md) | ROS 2 hardware boundary and backend status |
| [Facility and fleet layer](docs/architecture/FACILITY_AND_FLEET_LAYER.md) | Facility model, dispatch, reservations, API, MQTT and simulation |
| [Work progress](docs/WORK_PROGRESS.md) | Chronological engineering log; older entries are historical snapshots |
| [Contributing](CONTRIBUTING.md) | Development workflow and evidence standards |
| [Copyright](COPYRIGHT.md) | Copyright holders, scope, third-party exclusions and license summary |
| [Relicensing record](RELICENSING.md) | Apache-2.0 historical permissions and current AGPL-3.0-only policy |
| [Security policy](SECURITY.md) | Vulnerability reporting and safety disclaimer |
| [License](LICENSE) | GNU Affero General Public License v3.0 (AGPL-3.0-only) |

## Local checks

**Requirements.** Python 3.10 or newer for the offline tools and tests (CI uses 3.12; ROS 2 Jazzy ships 3.12; a static scan with `vermin` put the code's minimum at 3.9, and 3.10 is the supported floor). `pyproject.toml` declares that floor and the dependency ranges; `requirements.txt` pins the runtime versions and `requirements-ci.txt` adds the linter: `pip install -r requirements-ci.txt`. `paho-mqtt` is needed only to run the VDA 5050 gateway against a real broker (the `vda-mqtt` extra), and `python-can` only for a SocketCAN bus.

Install the workspace packages once, so the tools and tests import by package name. No `sys.path` edits are needed:

```bash
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
```

From the repository root:

```bash
python tools/check_docs.py
python tools/check_config.py
python tools/check_interfaces.py
python tools/check_facility.py
python tools/run_fleet_sim.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The ROS 2 Jazzy and Gazebo Harmonic integration suites require a compatible Linux environment with the project dependencies installed. The canonical automated path is the repository's GitHub Actions workflow.

## License

GNU Affero General Public License v3.0 only (SPDX: `AGPL-3.0-only`). See [LICENSE](LICENSE), [NOTICE](NOTICE), [COPYRIGHT.md](COPYRIGHT.md), and [RELICENSING.md](RELICENSING.md). This is a strong copyleft open-source license: distributed modified versions and modified network-accessible versions must provide the corresponding source under the license's terms. Commercial use is permitted; AGPL does not prohibit it. Third-party dependencies and incorporated materials retain their respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Safety and hardware liability: see [SAFETY_DISCLAIMER.md](SAFETY_DISCLAIMER.md).
