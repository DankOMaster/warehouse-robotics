# Valtoryn Warehouse Robotics

[![CI](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml)

Valtoryn Warehouse Robotics is an open engineering project for a modular autonomous warehouse robotics platform. The long-term objective is one reusable software platform that can support different chassis, locomotion systems, sensor configurations, and payload modules.

## Project ownership and maintainership

- **Project owner and steward:** Valtoryn
- **Project maintainers:** Ram Bhogesara and Pandit Bhavik

Valtoryn is the project owner and steward. **Copyright holders:** Valtoryn, Ram Bhogesara, and Pandit Bhavik. **Project maintainers:** Ram Bhogesara and Pandit Bhavik. The maintainers coordinate development, review contributions, maintain project documentation, and uphold the project's engineering, security, validation, and safety standards.

The project-authored work in this repository is licensed under the **GNU Affero General Public License, version 3 only (AGPL-3.0-only)**. The license permits use, study, modification, and redistribution, including commercial use, subject to its copyleft and network-source obligations. Third-party components remain under their own licenses. See [COPYRIGHT.md](COPYRIGHT.md), [RELICENSING.md](RELICENSING.md), and [MAINTAINERS.md](MAINTAINERS.md) for ownership, transition, and governance details.

> **Project status — 22 December 2026:** substantial ROS 2 and fleet software is implemented, and the reference warehouse passes two- and three-robot Gazebo Harmonic/Nav2 simulation checks in the weekly Simulation workflow (last scheduled run 21 December 2026). The repository is still a research and engineering prototype. It has no demonstrated physical robot validation, no safety certification, and no production deployment claim.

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

### 1. Standalone WMS Order Dispatcher & KPI Dashboard (`/wms`)
- Self-contained frontend at [tools/wms_dashboard.html](tools/wms_dashboard.html) served by [tools/serve_fleet_api.py](tools/serve_fleet_api.py) at `/wms` (alongside the full control room at `/`):
  - **Order Builder (`wms` scope)**: Pickup/Drop-off/Priority dropdowns populated from `GET /api/v1/facility/map`, auto-generated `crypto.randomUUID()` `Idempotency-Key` headers (with replay testing), and an inline Bearer Token switcher (`wms` / `operator` / `admin`) verified via `GET /api/v1/auth/whoami`.
  - **Utilization & Bottleneck KPIs (1,000 ms poll)**: Tracks Active vs. Idle vs. Charging percentages, end-to-end Average Order Cycle Time, orders/hour throughput, and a 2D Node Congestion Heatmap.
  - **VDA 5050 Instant Actions (`operator` / `admin`)**: One-click `startPause`, `stopPause`, and `cancelOrder` controls on every robot card.

![WMS order dispatcher page (simulator, demo data)](docs/images/wms-dispatcher-dashboard.png)

_Software simulator with seeded demo orders (`Seed Demo`): facility `warehouse_3robot_congestion` (21 nodes, 28 lanes), 3 simulated robots, synthetic data. Committed 2026-12-15. The "LIVE" badge in the image refers to the page polling the simulator, not to a real fleet. Not hardware evidence. This is the `/wms` page; some map labels overlap in this capture.

### 2. Multi-Stop Graph Control Room & Queue Manager (`/`)
- Pure stdlib/vanilla HTML-CSS-SVG frontend served directly at `/` (`--sim` enables the live background simulator; `--robots 3` or dual-charger facilities spawn 3 AMRs).
- **Interactive Multi-Stop Graph Builder & Queue Manager**: Toggle **Pick Stops on Map** to select pickup/intermediate/drop-off nodes directly on the 2D facility graph, preview numbered dashed stop chains live, assign priority levels (`P<n>`), manage the `PENDING` queue, and dispatch chained legs via `POST /api/v1/orders` and `POST /api/v1/dispatch`.

![Control room at `/`: order builder and facility graph (simulator, demo data)](docs/images/wms-order-builder.png)

_Software simulator with seeded demo orders (`Seed Demo`): facility `warehouse_3robot_congestion` (21 nodes, 28 lanes), 3 simulated robots, synthetic data. Committed 2026-12-15. The "LIVE" badge in the image refers to the page polling the simulator, not to a real fleet. Not hardware evidence. This is the control room at `/`; some map labels overlap in this capture.

### 3. Fleet KPI & Bottleneck Analytics Panel
- New `GET /api/v1/analytics` endpoint and **KPIs & Bottlenecks** dashboard tab streaming real-time order cycle time, queue wait time, per-robot utilization %, active/idle/charging counts, battery charge cycles, lane/node reservation durations, and contention wait hotspots with an optional **Bottleneck Heatmap** overlay on the 2D facility map.

![Control room at `/`: KPI and bottleneck tab (simulator, demo data)](docs/images/kpi-bottleneck-analytics.png)

_Software simulator with seeded demo orders (`Seed Demo`): facility `warehouse_3robot_congestion` (21 nodes, 28 lanes), 3 simulated robots, synthetic data. Committed 2026-12-15. The "LIVE" badge in the image refers to the page polling the simulator, not to a real fleet. Not hardware evidence. The KPI values, for example the contention wait, come from the seeded run and are not measurements of anything physical.

### 4. 3-Robot High-Density Congestion, Deadlock Resolution & Dual Charging Bays
- Added a third namespaced AMR (`amr03` configs in [src/valtoryn_bringup/config/controllers_amr03.yaml](src/valtoryn_bringup/config/controllers_amr03.yaml) and [src/valtoryn_bringup/config/nav2_params_amr03.yaml](src/valtoryn_bringup/config/nav2_params_amr03.yaml)), dynamic bypass obstacles in [worlds/warehouse.sdf](worlds/warehouse.sdf), and a duplicated high-density dual-charger facility/world configuration ([facilities/warehouse_3robot_congestion.yaml](facilities/warehouse_3robot_congestion.yaml), [worlds/warehouse_3robot_congestion.sdf](worlds/warehouse_3robot_congestion.sdf), [src/valtoryn_bringup/launch/congestion_3robot.launch.py](src/valtoryn_bringup/launch/congestion_3robot.launch.py), [src/valtoryn_bringup/launch/deadlock_stress_test.launch.py](src/valtoryn_bringup/launch/deadlock_stress_test.launch.py)).
- Extended `FleetCoordinator` with live mid-route obstacle re-routing, directed wait-for cycle detection (`wait_for_cycle`), and siding yield resolution (`yield_to_siding` / `break_cycle_yield`), verified across 4 offline stress phases in [tools/deadlock_stress_scenario.py](tools/deadlock_stress_scenario.py) and a live headless Gazebo Harmonic + 3× Nav2 + ROS fleet bridge check script, [tools/run_3robot_gazebo_check.py](tools/run_3robot_gazebo_check.py), run by the Simulation workflow ([.github/workflows/simulation.yml](.github/workflows/simulation.yml)). This is simulation evidence only: no physical hardware was tested, and the pass/fail result of that workflow's run is the record of whether the live run succeeded.

### 5. Interactive VDA 5050 v3 / MQTT Telemetry Bridge
- Added an embedded stdlib MQTT 3.1.1 local broker (`mqtt_broker.py`), VDA 5050 v3 instant action handlers (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`) in `vda_mqtt.py`, and an interactive bridge runner ([tools/run_vda_bridge.py](tools/run_vda_bridge.py)) verified against loopback TCP `paho-mqtt` tests.

### 6. Historical Shift Replay & CSV/JSON Telemetry Export (`/wms`)
- Added stdlib SQLite telemetry recording in [telemetry_store.py](src/valtoryn_facility/valtoryn_facility/telemetry_store.py) (`ShiftRecorder`, `--history-db` in [tools/serve_fleet_api.py](tools/serve_fleet_api.py)) capturing per-tick/state-transition poses (`x`, `y`, `yaw`), battery levels, robot states (`ACTIVE`, `IDLE`, `CHARGING`, `YIELDING`), lane/node reservations, and deadlock events (`wait_for_cycle`, `yield_to_siding`).
- Exposed `GET /api/v1/telemetry/history` (`limit`, `from_t`, `to_t`) and `GET /api/v1/telemetry/export?format=csv|json` (with `/api/v1/history/frames` & `/api/v1/history/export` aliases) plus a Live/Replay mode toggle, `0%–100%` timeline scrubber, `1x` / `2x` / `5x` playback speed controls, clickable event pills, and one-click **Export Shift CSV** / JSON buttons on [tools/wms_dashboard.html](tools/wms_dashboard.html).

## 3D fleet view and simulated fleet modules

**Status: implemented in software and unit-tested; simulation only; not physically validated.** Everything in this section runs as a deterministic software simulation on top of the fleet coordinator. It adds no physical robot validation, no safety function and no production-deployment claim, and it does not change the limitations below.

> **Honesty and safety:** Path planning (`A*`, `Dijkstra`, `Congestion-Aware A*`) uses classical graph-search algorithms, not trained models. The warehouse assistant is a deterministic local rule-based command parser; no external LLM is configured. The e-stop, battery, maintenance and robot-to-robot message features are **simulated**: the "e-stop" is a software state in the simulator, not a safety function.

### What is in the 3D fleet view

| Subsystem | Location | Capabilities |
|---|---|---|
| **3D Digital Twin Web App** (`/twin`) | `frontend/` → built to `src/valtoryn_facility/valtoryn_facility/digital_twin/` | React 18, TypeScript, Three.js, Tailwind CSS, Zustand. Interactive 3D aisles, multi-tier steel storage racks, pickup/delivery docks, charging bays, per-frame AMR pose interpolation, dynamic obstacle barriers, route ribbons, trails, congestion heat overlay, collision rings, floating labels, Orbit / Top-Down / Follow-Robot cameras. |
| **Expanded Warehouse Map** | [facilities/warehouse_ai2.yaml](facilities/warehouse_ai2.yaml) | Schema-valid 32-node smart warehouse grid with 4 parallel rack aisles (A–D), 5 vertical cross-aisles, 4 pickup stations, 2 mid-aisle shelf bays, 4 outbound docks, 4 charging bays, central speed-limit zone, keep-out zone, and toggleable maintenance zone. |
| **Multi-Algorithm Pathfinding Engine** | [pathfinding.py](src/valtoryn_facility/valtoryn_facility/pathfinding.py) | `A*`, `Dijkstra`, and `Congestion-Aware A*` with live side-by-side comparison (`distance`, `duration`, `nodes_expanded`, `compute_time_ms`, `efficiency_pct`), dynamic obstacle manager, and wait-for deadlock cycle detection. |
| **Smart Inventory Management** | [inventory.py](src/valtoryn_facility/valtoryn_facility/inventory.py) | 12-SKU seeded catalog (including `SKU-102`), rack/shelf locations, barcode IDs, search & low-stock alerts, replenishment, idempotent pickup & delivery barcode verification tied to robot orders, stock movement ledger, and optional SQLite persistence. |
| **20+ Robot Fleet Scaling & Energy** | [twin_engine.py](src/valtoryn_facility/valtoryn_facility/twin_engine.py) | Dynamic add/remove robots (1–30 AMRs), 12-state AMR lifecycle (`IDLE`, `ASSIGNED`, `NAVIGATING`, `PICKING`, `TRANSPORTING`, `DELIVERING`, `COMPLETED`, `CHARGING`, `WAITING`, `EMERGENCY_STOP`, `OBSTACLE_AVOIDANCE`, `ERROR`), loaded vs. empty Wh energy draw, auto-charging dispatch, per-robot task history, global & per-robot E-Stop. |
| **7 Predefined Scenarios** | [scenarios.py](src/valtoryn_facility/valtoryn_facility/scenarios.py) | `normal`, `high_demand`, `low_battery`, `congested`, `dynamic_obstacle`, `emergency_stop`, and `multi_robot_coordination` (20 AMRs). |
| **Rule-Based Warehouse Assistant** | [assistant.py](src/valtoryn_facility/valtoryn_facility/assistant.py) | Safe natural-language intent detection & live execution (`"Which robot is currently idle?"`, `"Show all robots with low battery"`, `"Assign the nearest robot to Shelf A"`, `"Create a delivery task for Package 102"`, `"Optimize the warehouse routes"`, `"Which aisle has the highest congestion?"`, `"Show completed tasks"`, `"Show low stock alerts"`). |
| **Digital Twin Snapshots & Replay (Phase 6)** | [snapshots.py](src/valtoryn_facility/valtoryn_facility/snapshots.py) | Live rolling historical replay buffer (`Play/Pause` + timeline scrubber driving 3D robot poses) and named save/restore simulation snapshots. |
| **Horizon conflict monitor** | [coordination.py](src/valtoryn_facility/valtoryn_facility/coordination.py) | 3-step horizon congestion prediction, intersection priority tokens, simulated robot-to-robot message log, shared map version, and dynamic task reassignment. |
| **Simulated health model** | [maintenance.py](src/valtoryn_facility/valtoryn_facility/maintenance.py) | *Simulated* battery SoH degradation, motor wear/thermal curves, RUL estimates, fault injection, service scheduling, maintenance bay workflow, downtime analytics & alerts. |
| **Warehouse Optimization (Phase 9)** | [optimization.py](src/valtoryn_facility/valtoryn_facility/optimization.py) | Data-driven shelf placement recommendations for high-demand SKUs, order batching candidates, congestion reduction hints, priority optimizer & composite efficiency score. |
| **Customer OMS (Phase 10)** | [orders_oms.py](src/valtoryn_facility/valtoryn_facility/orders_oms.py) | Multi-item customer orders, priority levels, child robot task spawning, live fulfillment sync, order cancellation & failed-order recovery. |
| **Advanced Analytics & CSV (Phase 11)** | `twin_engine.py` / `api.py` | Uptime %, delivery success rate %, order fulfillment efficiency %, per-robot comparison table, historical trends, time-window filters & `GET /api/v1/v2/analytics/export` CSV download. |
| **Custom Scenario Builder (Phase 12)** | [scenario_builder.py](src/valtoryn_facility/valtoryn_facility/scenario_builder.py) | Interactive custom scenarios (robots, battery %, dimensions, custom 3D shelves, obstacles, custom tasks) with Save, Load/Run, Delete & JSON Export. |
| **System Reliability (Phase 13)** | `ErrorBoundary.tsx` / API | React Error Boundary, strict request validation, graceful empty/loading states, idempotent verification, and comprehensive regression tests. |

### Architecture Diagram

```mermaid
flowchart LR
  subgraph UI["Frontend Surfaces"]
    TWIN["3D Digital Twin (/twin)\nReact + TypeScript + Three.js + Zustand + Tailwind"]
    CTRL["2D Control Room (/)\nExisting Facility Graph & Queue Manager"]
    WMS["WMS Dispatcher (/wms)\nOrder Builder & Shift Replay"]
  end

  subgraph API["HTTP Server (tools/serve_fleet_api.py)"]
    REST["OrderService & REST API\n/api/v1/* & /api/v1/v2/*"]
  end

  subgraph CORE["Modular Python Backend (valtoryn_facility)"]
    SIM["LiveSimController / FleetSimulator"]
    COORD["FleetCoordinator\nReservations & Deadlock Recovery"]
    TE["TwinEngine"]
    PF["Pathfinding Engine\nA* / Dijkstra / Congestion A*"]
    INV["Inventory Manager\nSKUs, Barcodes, SQLite Ledger"]
    SCEN["Scenario Engine\n7 Predefined Scenarios"]
    ASST["Warehouse Assistant\nLocal Rule-Based Parser"]
  end

  TWIN --> REST
  CTRL --> REST
  WMS --> REST
  REST --> SIM
  REST --> COORD
  REST --> TE
  TE --> PF
  TE --> INV
  TE --> SCEN
  TE --> ASST
  SIM --> COORD
  SIM --> TE
```

### Technologies Used

- **Backend:** Python 3.10+, standard-library `ThreadingHTTPServer`, `sqlite3`, `PyYAML`, `jsonschema`
- **Frontend (3D Digital Twin):** React 18, TypeScript, Vite, Three.js (`OrbitControls` + WebGL shadows), Tailwind CSS, Zustand, Lucide Icons
- **Existing robotics stack (unchanged by the 3D fleet view):** ROS 2 Jazzy interfaces & bring-up, Gazebo Harmonic worlds, Nav2 configs, `ros2_control` diff-drive, CiA 402 virtual drive daemon, VDA 5050 v3 / MQTT prototype

### Project Structure

```text
warehouse-robotics/
├── facilities/
│   ├── warehouse_ai2.yaml               # Expanded 32-node multi-aisle digital twin facility
│   ├── warehouse_3robot_congestion.yaml # Existing 3-robot congestion map
│   └── warehouse_ref.yaml               # Existing reference facility
├── frontend/                            # React + TypeScript + Three.js 3D Digital Twin source
│   └── src/
│       ├── api.ts                       # Typed /api/v1/v2 client
│       ├── store.ts                     # Zustand state store
│       ├── types.ts                     # Shared TypeScript interfaces
│       └── components/                  # 3D Scene, TopBar, and 8 drawer panels
├── src/valtoryn_facility/valtoryn_facility/
│   ├── api.py                           # HTTP API (/api/v1/*, /api/v1/v2/*, /twin, /, /wms)
│   ├── assistant.py                     # Local rule-based warehouse command assistant
│   ├── coordinator.py                   # Existing reservation & deadlock coordinator
│   ├── digital_twin/                    # Production Vite build served at /twin
│   ├── inventory.py                     # Smart SKU catalog, alerts & barcode verification
│   ├── pathfinding.py                   # A*, Dijkstra, Congestion A*, obstacles, cycles
│   ├── scenarios.py                     # 7 predefined warehouse scenarios
│   ├── sim.py                           # LiveSimController + TwinEngine tick integration
│   └── twin_engine.py                   # Unified Digital Twin 2.0 runtime engine
├── tests/
│   └── test_warehouse_ai2.py            # Automated unit & live HTTP tests for the 3D fleet view
└── tools/
    └── serve_fleet_api.py               # Entry point (--sim, --facility, --robots 1..30)
```

### Quick Start (Local Run)

#### 1. Install Python packages (editable)

**Requirements:** Python 3.10 or newer for the offline tools and tests (CI uses 3.12; ROS 2 Jazzy ships 3.12). `pyproject.toml` declares that floor and dependency ranges; `requirements.txt` and `requirements-ci.txt` pin exact versions.

```bash
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
```

#### 2. (Optional) Rebuild the 3D Digital Twin frontend

A compiled production build is committed in `src/valtoryn_facility/valtoryn_facility/digital_twin/` so that the server and the Python wheel work without Node. It is generated from `frontend/` and `frontend/package-lock.json`: with Node 22, `npm ci` followed by `npm run build` reproduced the committed files byte for byte on 21 December 2026. Rebuild it after any change under `frontend/` and commit the whole output directory together (the asset file names carry a content hash).

```bash
cd frontend
npm ci
npm run build
cd ..
```

#### 3. Run the server with the 3D fleet view

```bash
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6
```

Open in your browser:
- **3D fleet view:** `http://127.0.0.1:8080/twin`
- **2D Facility Graph Control Room:** `http://127.0.0.1:8080/`
- **WMS Order Dispatcher & Replay:** `http://127.0.0.1:8080/wms`

### Running Automated Tests

```bash
bash .github/scripts/python-checks.sh
python -m unittest tests.test_advanced_warehouse_ai tests.test_warehouse_ai2 tests.test_twin_review_fixes tests.test_v2_authorization -v
```

The first command is the CI gate (see [Verification](#verification)). The unit tests exercise the twin in software only.

### 3D fleet view API endpoints

All endpoints are served under `/api/v1/v2`:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/v2/state` | Unified live snapshot (robots, 12-state status, trails, routes, orders, obstacles, analytics, overview, scenarios) |
| `GET` | `/api/v1/v2/analytics` | Throughput/hr, avg delivery time, utilization, distance, energy (Wh), route efficiency, aisle congestion |
| `POST` | `/api/v1/v2/sim/reset` | Reset simulation state with configurable `robot_count` (1–24) |
| `POST` | `/api/v1/v2/auto-assign` | Toggle automatic task assignment (`{"enabled": true|false}`) |
| `POST` | `/api/v1/v2/robots/add` | Add an autonomous robot (up to 30 AMRs) |
| `POST` | `/api/v1/v2/robots/remove` | Remove an idle or specified robot |
| `POST` | `/api/v1/v2/robots/{id}/estop` | Engage or clear per-robot emergency stop |
| `POST` | `/api/v1/v2/estop` / `/estop/release` | Global fleet emergency stop and safe resume |
| `POST` | `/api/v1/v2/tasks` | Create a SKU-linked task with priority and optional manual robot assignment |
| `POST` | `/api/v1/v2/tasks/generate` | Generate a batch of mixed-priority SKU tasks |
| `POST` | `/api/v1/v2/tasks/clear` | Cancel all pending tasks |
| `POST` | `/api/v1/v2/routing/algorithm` | Switch active planner (`astar`, `dijkstra`, `congestion_astar`) |
| `POST` | `/api/v1/v2/routing/compare` | Benchmark all 3 pathfinding algorithms on any `(start, goal)` pair |
| `GET/POST/DELETE` | `/api/v1/v2/obstacles` (`/{id}`) | List, inject, or remove runtime dynamic obstacles |
| `GET` | `/api/v1/v2/inventory` | Query SKU catalog, search/low-stock filter, alerts, and movements |
| `POST` | `/api/v1/v2/inventory/items` | Register a new SKU |
| `POST` | `/api/v1/v2/inventory/replenish` | Replenish SKU stock and record ledger entry |
| `POST` | `/api/v1/v2/assistant` | Execute natural-language command via local rule-based parser |
| `GET/POST` | `/api/v1/v2/scenarios` (`/run`) | List or launch any of the 7 predefined warehouse scenarios |
| `GET` | `/api/v1/v2/analytics/export` | Download RFC-4180 CSV analytics report |
| `GET` | `/api/v1/v2/replay/frames` | Historical replay frames for timeline scrubbing |
| `GET/POST/DELETE` | `/api/v1/v2/snapshots` (`/{id}`, `/{id}/restore`) | Save, list, restore, and delete full simulation snapshots |
| `GET/POST` | `/api/v1/v2/coordination` (`/reassign`) | Intersection tokens, predicted conflicts, simulated message log & reassignment |
| `GET/POST` | `/api/v1/v2/maintenance` (`/fault`, `/schedule`, `/{id}/start`, `/{id}/complete`) | Simulated health monitoring, fault injection & service workflow |
| `GET/POST` | `/api/v1/v2/optimization` (`/apply-priority`) | Efficiency breakdown, shelf placement, batching & priority optimizer |
| `GET/POST` | `/api/v1/v2/oms/orders` (`/{id}/cancel`, `/{id}/retry`) | Multi-item customer order lifecycle & failed-order recovery |
| `GET/POST/DELETE` | `/api/v1/v2/builder/scenarios` (`/run`, `/{id}`) | Save, load, delete, and run custom scenarios |

**Authorization.** When the server runs with `--credentials-file`, reads and `POST /v2/routing/compare` (pure computation) are open to every credential. Control-plane routes need the `operator` scope: e-stop and release, per-robot e-stop, simulation reset, adding and removing robots, clearing tasks, the routing algorithm, obstacles, scenario and builder runs, snapshots, coordination reassignment, maintenance, optimization, and the assistant (which can issue all of those). Order and inventory routes (`auto-assign`, tasks, task generation, inventory items and replenishment, customer orders and their cancel/retry) need `wms` or `operator`. A robot-gateway credential (`gateway:<robot_id>`) reaches none of them. `tests/test_v2_authorization.py` fails if a state-changing route is added without a scope decision. Without `--credentials-file` and without a bearer token the server stays open, as before: use it on a trusted network only.

Existing `/api/v1/*` endpoints keep their behavior; VDA 5050 `startPause` / `stopPause` pauses and operator pauses persist across simulation ticks (`tests/test_twin_review_fixes.py`).

### Future Roadmap

- WebSocket push transport (replacing 350 ms HTTP polling) for lower-latency 3D telemetry.
- Time-expanded Multi-Agent Path Finding (CBS / SIPP) for tighter corridor concurrency at 25+ AMRs.
- Optional pluggable external LLM adapter behind `assistant.py` with strict tool-call validation.
- Live Gazebo Harmonic / ROS 2 bridge pose streaming directly into the `/twin` Three.js viewport.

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
| [Quality roadmap](docs/engineering/QUALITY_ROADMAP.md) | Current priority: sequenced quality-debt remediation, targets, and exit criteria |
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
