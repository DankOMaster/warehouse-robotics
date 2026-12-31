# Valtoryn Warehouse Robotics

[![CI](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml)
[![License: AGPL-3.0-only](https://img.shields.io/badge/license-AGPL--3.0--only-blue)](LICENSE)
[![ROS 2 Jazzy](https://img.shields.io/badge/ROS%202-Jazzy-22314E)](docs/architecture/TECHNOLOGY_DECISIONS.md)
[![Status: prototype](https://img.shields.io/badge/status-research%20prototype-orange)](docs/engineering/IMPLEMENTATION_STATUS.md)

An open-source platform for autonomous warehouse robots: a modular robot configuration system, ROS 2 packages, fleet coordination and order software, and a simulator-driven workflow. The long-term aim is one reusable software platform for different chassis, locomotion systems, sensors and payloads. The first reference implementation is a differential-drive mobile robot.

![The 3D fleet view while six generated orders run in the software simulator](docs/images/fleet-view-3d.gif)

_The 3D fleet view in the software simulator: six generated orders, six simulated robots, 10x speed. Simulation only; see [docs/images](docs/images/README.md) for provenance._

> **Status, 22 December 2026:** substantial ROS 2 and fleet software is implemented, and the reference warehouse passes two- and three-robot Gazebo Harmonic/Nav2 simulation checks in the weekly Simulation workflow (last scheduled run 21 December 2026). The repository is a research and engineering prototype. It has no demonstrated physical robot validation, no safety certification, and no production deployment claim.

## What it looks like

![The 3D fleet view at 1440x900 with four orders completed](docs/images/fleet-view-3d.png)

_3D fleet view (`/twin`). Software simulator, facility `warehouse_ai2` (32 nodes), 6 simulated robots, generated orders, 5x speed. The figures are simulation output. Captured 2026-12-22 at `2af398f`._

![The 2D control room with three active routes and the order queue](docs/images/control-room-2d.png)

_2D control room (`/`). Same setup at 4x speed; the "SIMULATION" badge shows that the data comes from the simulator. Captured 2026-12-22 at `2af398f`. Some map labels are small and will be reworked._

## What is in the repository

- **Configuration and modularity:** versioned robot configurations, module manifests, JSON schemas, and generators for URDF, launch files and parameters.
- **ROS 2 platform:** interface packages, a differential-drive `ros2_control` component, lifecycle-supervision logic, behavior-tree task execution and bring-up packages.
- **Autonomy simulation:** a warehouse world in Gazebo Harmonic, Nav2 navigation, localization and SLAM configuration, obstacle scenarios, and two- and three-robot fleet checks.
- **Fleet software:** a versioned facility graph, route planning, capability-based dispatch, lane and node reservations, failure-aware dynamic task reassignment, wait-for deadlock detection with time-aware traffic reservations and congestion-aware recovery, predictive fleet health scoring and maintenance recommendations, intelligent battery monitoring and charging station scheduling, order lifecycle, and a deterministic software fleet simulator.
- **Order API and web pages:** a standard-library HTTP API with idempotency, bearer-token scopes (`wms`, `operator`, `gateway:<robot_id>`, `admin`), TLS, rate limiting and audit logging; a control room, a WMS dispatcher and a 3D fleet view. See [Web interfaces and API](docs/architecture/WEB_INTERFACES_AND_API.md).
- **External fleet integration:** VDA 5050 v3 exporters and an MQTT gateway with inbound orders and instant actions, tested against an embedded broker and a Mosquitto container. No live fleet master has been tested.
- **Drive development:** a CiA 402 codec, virtual CAN bus and drive model, a TCP drive daemon, a C++ ROS hardware client, a bounded connection manager, a TCP `DriveDaemonTcpDriver`, capability discovery, robot hardware profiles, and a tiered HIL test runner (`tools/run_hil_suite.py`), exercised only against the virtual bus.
- **Predictive warehouse intelligence:** warehouse-scoped SQLite data pipeline, multi-horizon statistical demand forecasting with chronological holdout evaluation and confidence intervals, advisory fleet capacity planning, 8-category bottleneck risk scoring, 9-signal robust anomaly detection, 9-category recommendation lifecycle, multi-warehouse comparison, `/api/v1/v2/predictive/*` APIs, and an **AI Intelligence** dashboard tab (software simulation baselines only; no physical dataset validation).

## Quick start

Python 3.10 or newer. This runs the fleet software and the web pages against the software simulator; it needs no ROS.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6
```

Open `http://127.0.0.1:8080/` for the control room, `/twin` for the 3D fleet view and `/wms` for the WMS dispatcher. Press "+5 Tasks" in the 3D view, or "Seed Demo" in the control room, to start some orders. Without a credentials file the server is open: use it on a trusted network only.

To run the checks that CI runs: `pip install -r requirements-ci.txt`, then `bash .github/scripts/python-checks.sh`. The ROS 2 and Gazebo parts need ROS 2 Jazzy and Gazebo Harmonic on Ubuntu 24.04; [CONTRIBUTING.md](CONTRIBUTING.md) lists the integration tools (`tools/run_scenarios.py`, `tools/run_multi_robot_check.py`).

## How it fits together

```mermaid
flowchart LR
  WEB["Web pages<br/>/ , /wms , /twin"] --> API["HTTP order API"]
  WMS["External WMS"] --> API
  API --> COORD["Fleet coordinator<br/>dispatch, reservations"]
  SIM["Software simulator"] <--> COORD
  COORD <--> BRIDGE["ROS 2 fleet bridge"]
  BRIDGE --> NAV["Nav2 and Gazebo"]
  COORD <--> VDA["VDA 5050 MQTT gateway"]
```

The [system architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) and the [facility and fleet layer](docs/architecture/FACILITY_AND_FLEET_LAYER.md) describe the parts in detail.

## Status at a glance

| Area | State | Boundary |
|---|---|---|
| Configuration, generators, fleet software, order API | Implemented, unit-tested in the CI gate | Software only |
| ROS 2 packages | Build-tested in CI | Some lifecycle and safety integrations are incomplete |
| Gazebo and Nav2 scenarios, multi-robot checks | Simulated, weekly workflow | Not run on every pull request |
| VDA 5050 gateway | Implemented, tested against an embedded broker and Mosquitto | No live fleet master |
| CiA 402 drive path | Implemented in software | Virtual bus only; never run on a physical drive |
| Safety software | Groundwork only | No certified safety function |
| Physical validation | None | See issues #18 to #23 |

Evidence per component is in [IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md); the status of each requirement is in [PRODUCT_REQUIREMENTS.md](docs/architecture/PRODUCT_REQUIREMENTS.md).

## Verification

Four GitHub Actions workflows run under [.github/workflows](.github/workflows):

- **CI** ([ci.yml](.github/workflows/ci.yml)) gates every pull request and push to `main` with checks that depend on the code only: lint, type check, unit tests with a coverage gate, wheel and SBOM build, the ROS 2 Jazzy build and `colcon test`, a container build and a live Mosquitto broker test.
- **Simulation** ([simulation.yml](.github/workflows/simulation.yml)) runs the live Gazebo and Nav2 checks weekly and on demand, one runner per check. Timing varies between runs, so it never blocks a merge.
- **Dependency audit** ([audit.yml](.github/workflows/audit.yml)) runs `pip-audit` weekly; its answer depends on advisories published later.
- **Release** ([release.yml](.github/workflows/release.yml)) runs on version tags and on demand.

CI results apply to the tested revision and environment. They are not evidence of physical robot performance or safety.

## Important hardware and safety limitations

**Do not use this repository as a production or safety-rated robot controller.**

The drive daemon hosts virtual CiA 402 drives on its virtual CAN bus. The repository also contains a software CiA 402 master and a python-can SocketCAN transport; they are exercised only against the virtual bus (simulated, E1) and have **never been run against a physical drive** or CAN adapter, the per-drive EDS mapping is a placeholder, and there is no physical safety channel. The daemon therefore refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is given, and doing so (which also needs a real drive EDS model, or `--allow-placeholder-eds`) is for supervised bench bring-up only (see `docs/engineering/CAN_BENCH_VALIDATION.md`). The C++ ROS hardware plugin's daemon client does not change that limitation.

The safety-gate code is software-side groundwork only. It does not replace an independent safety controller, protective scanner, emergency-stop circuit, STO, risk assessment, or qualified conformity assessment. The behavior-tree docking and payload pick/drop nodes intentionally fail closed because the corresponding physical mechanisms have not been implemented and validated.

Robot geometry, drivetrain parameters, and component choices include estimates and recommendations. They must not be treated as measured specifications.

## Documentation

| Document | Purpose |
|---|---|
| [Implementation status](docs/engineering/IMPLEMENTATION_STATUS.md) | Authoritative current implementation and evidence summary |
| [Roadmap](ROADMAP.md) | The ten phases of the project, where it is now, and tasks sorted by what you know |
| [Development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md) | Every step of the ten phases, and when it is done |
| [Research tools](ROADMAP.md#research-tools) | How we plan to use [Exa](https://exa.ai) to find standards, papers and data sheets, and to notice changes in them |
| [Product requirements](docs/architecture/PRODUCT_REQUIREMENTS.md) | Requirements with their current status |
| [System architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) | Platform layers and subsystem boundaries |
| [Facility and fleet layer](docs/architecture/FACILITY_AND_FLEET_LAYER.md) | Facility model, dispatch, reservations, API, MQTT and simulation |
| [Task reassignment](docs/engineering/TASK_REASSIGNMENT.md) | Failure-aware dynamic task reassignment, lifecycle states, recovery, and benchmark |
| [Enterprise operations & SLA](docs/engineering/ENTERPRISE_OPERATIONS_AND_SLA.md) | Configurable SLA policies, incident detection/lifecycle, bounded recovery, notifications, and control-room UI |
| [Predictive warehouse intelligence](docs/engineering/PREDICTIVE_WAREHOUSE_INTELLIGENCE.md) | Data pipeline, multi-horizon demand forecasting, capacity/bottleneck/anomaly engines, recommendations, and APIs |
| [Traffic coordination](docs/engineering/TRAFFIC_COORDINATION.md) | Wait-for deadlock detection, time-aware reservations, starvation prevention, and benchmark |
| [Predictive fleet health](docs/engineering/PREDICTIVE_HEALTH.md) | Health telemetry normalization, scoring, anomaly detection, maintenance workflow, and benchmark |
| [Charging scheduling](docs/engineering/CHARGING_SCHEDULING.md) | Battery monitoring, energy estimation, station/queue scheduling, and simulation |
| [Digital Twin analytics & benchmarking](docs/engineering/DIGITAL_TWIN_ANALYTICS.md) | Digital twin telemetry collector, KPIs, bottleneck detection, and CSV/JSON benchmarking |
| [Web interfaces and API](docs/architecture/WEB_INTERFACES_AND_API.md) | The three web pages and the `/api/v1/v2` endpoints |
| [Language and runtime strategy](docs/architecture/LANGUAGE_AND_RUNTIME_STRATEGY.md) | Languages, runtimes and migrations under consideration (proposed, ADR-017) |
| [Hardware abstraction](docs/architecture/HARDWARE_ABSTRACTION.md) | ROS 2 hardware boundary and backend status |
| [Hardware integration and HIL](docs/engineering/HARDWARE_INTEGRATION_AND_HIL.md) | Supported interfaces, robot profiles, HIL test tiers, and troubleshooting |
| [Validation strategy](docs/engineering/VALIDATION_STRATEGY.md) | E0 to E4 engineering evidence and separate L0 to L4 safety evidence |
| [Fault-reaction matrix](docs/engineering/FAULT_REACTION_MATRIX.md) | What software does on each fault today, and the hardware reactions still undefined |
| [Site pilot protocol](docs/engineering/SITE_PILOT.md) | Requirements and evidence gate for a future E4 site pilot |
| [Changelog](CHANGELOG.md) | Changes that users will notice |
| [Work progress](docs/WORK_PROGRESS.md) | Dated log of changes, newest first |
| [Contributing](CONTRIBUTING.md) | Development workflow and evidence standards |
| [Security policy](SECURITY.md) | Vulnerability reporting and safety disclaimer |

## Contributing

Contributions are welcome: bug fixes, tests, measurements and hardware validation. You do not need a robot: most open work needs only Python and a laptop. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md), which says where help is most useful. AI-assisted pull requests are welcome but must disclose the assistance; point your tool at [AGENTS.md](AGENTS.md). Questions go to [Discussions](https://github.com/valtoryn/warehouse-robotics/discussions) and are covered in [SUPPORT.md](SUPPORT.md).

**New here?** Take a [good first issue](https://github.com/valtoryn/warehouse-robotics/labels/good%20first%20issue). We normally review a pull request within 12 hours, and within 24 hours when we are busy ([details](CONTRIBUTING.md#review-times)).

<sub>In rare cases a first review can take up to 7 days.</sub>

## Ownership and license

**Project owner and steward:** Valtoryn. **Copyright holders:** Valtoryn, Ram Bhogesara, and Pandit Bhavik. **Project maintainers:** Ram Bhogesara and Pandit Bhavik, who coordinate development, review contributions, maintain the documentation, and uphold the project's engineering, security, validation and safety standards.

The project-authored work is licensed under the **GNU Affero General Public License, version 3 only (AGPL-3.0-only)**. The license permits use, study, modification and redistribution, including commercial use, subject to its copyleft and network-source obligations: distributed or network-accessible modified versions must provide the corresponding source. Third-party components keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). See also [COPYRIGHT.md](COPYRIGHT.md), [RELICENSING.md](RELICENSING.md), [MAINTAINERS.md](MAINTAINERS.md), [NOTICE](NOTICE), and [SAFETY_DISCLAIMER.md](SAFETY_DISCLAIMER.md).
