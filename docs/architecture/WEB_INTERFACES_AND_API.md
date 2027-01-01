# Web interfaces and API reference

> **Status:** reference for the three web pages served by `tools/serve_fleet_api.py` and for the `/api/v1/v2` endpoints. It was moved out of the README on 22 December 2026 and describes software that runs against the software simulator; none of it is hardware evidence. Evidence levels are in [IMPLEMENTATION_STATUS.md](../engineering/IMPLEMENTATION_STATUS.md), and the fleet and order model is in [FACILITY_AND_FLEET_LAYER.md](FACILITY_AND_FLEET_LAYER.md).

The server offers three pages: the control room at `/`, the WMS dispatcher at `/wms`, and the 3D fleet view at `/twin`. Screenshots with their provenance are in the [README](../../README.md#what-it-looks-like) and in [docs/images](../images/README.md).

## WMS Dashboard, Analytics and Multi-Robot Congestion Features

This section covers an interactive WMS order builder, live KPI & bottleneck analytics, VDA 5050 v3 instant actions over HTTP and MQTT, and a 3-robot high-density congestion & deadlock stress suite:

### 1. Standalone WMS Order Dispatcher & KPI Dashboard (`/wms`)
- Self-contained frontend at [tools/wms_dashboard.html](../../tools/wms_dashboard.html) served by [tools/serve_fleet_api.py](../../tools/serve_fleet_api.py) at `/wms` (alongside the full control room at `/`):
  - **Order Builder (`wms` scope)**: Pickup/Drop-off/Priority dropdowns populated from `GET /api/v1/facility/map`, auto-generated `crypto.randomUUID()` `Idempotency-Key` headers (with replay testing), and an inline Bearer Token switcher (`wms` / `operator` / `admin`) verified via `GET /api/v1/auth/whoami`.
  - **Utilization & Bottleneck KPIs (1,000 ms poll)**: Tracks Active vs. Idle vs. Charging percentages, end-to-end Average Order Cycle Time, orders/hour throughput, and a 2D Node Congestion Heatmap.
  - **VDA 5050 Instant Actions (`operator` / `admin`)**: One-click `startPause`, `stopPause`, and `cancelOrder` controls on every robot card.

### 2. Multi-Stop Graph Control Room & Queue Manager (`/`)
- Pure stdlib/vanilla HTML-CSS-SVG frontend served directly at `/` (`--sim` enables the live background simulator; `--robots 3` or dual-charger facilities spawn 3 AMRs).
- **Interactive Multi-Stop Graph Builder & Queue Manager**: Toggle **Pick Stops on Map** to select pickup/intermediate/drop-off nodes directly on the 2D facility graph, preview numbered dashed stop chains live, assign priority levels (`P<n>`), manage the `PENDING` queue, and dispatch chained legs via `POST /api/v1/orders` and `POST /api/v1/dispatch`.

### 3. Fleet KPI & Bottleneck Analytics Panel
- New `GET /api/v1/analytics` endpoint and **KPIs & Bottlenecks** dashboard tab streaming real-time order cycle time, queue wait time, per-robot utilization %, active/idle/charging counts, battery charge cycles, lane/node reservation durations, and contention wait hotspots with an optional **Bottleneck Heatmap** overlay on the 2D facility map.

### 4. 3-Robot High-Density Congestion, Deadlock Resolution & Dual Charging Bays
- Added a third namespaced AMR (`amr03` configs in [src/valtoryn_bringup/config/controllers_amr03.yaml](../../src/valtoryn_bringup/config/controllers_amr03.yaml) and [src/valtoryn_bringup/config/nav2_params_amr03.yaml](../../src/valtoryn_bringup/config/nav2_params_amr03.yaml)), dynamic bypass obstacles in [worlds/warehouse.sdf](../../worlds/warehouse.sdf), and a duplicated high-density dual-charger facility/world configuration ([facilities/warehouse_3robot_congestion.yaml](../../facilities/warehouse_3robot_congestion.yaml), [worlds/warehouse_3robot_congestion.sdf](../../worlds/warehouse_3robot_congestion.sdf), [src/valtoryn_bringup/launch/congestion_3robot.launch.py](../../src/valtoryn_bringup/launch/congestion_3robot.launch.py), [src/valtoryn_bringup/launch/deadlock_stress_test.launch.py](../../src/valtoryn_bringup/launch/deadlock_stress_test.launch.py)).
- Extended `FleetCoordinator` with live mid-route obstacle re-routing, directed wait-for cycle detection (`wait_for_cycle`), and siding yield resolution (`yield_to_siding` / `break_cycle_yield`), verified across 4 offline stress phases in [tools/deadlock_stress_scenario.py](../../tools/deadlock_stress_scenario.py) and a live headless Gazebo Harmonic + 3× Nav2 + ROS fleet bridge check script, [tools/run_3robot_gazebo_check.py](../../tools/run_3robot_gazebo_check.py), run by the Simulation workflow ([.github/workflows/simulation.yml](../../.github/workflows/simulation.yml)). This is simulation evidence only: no physical hardware was tested, and the pass/fail result of that workflow's run is the record of whether the live run succeeded.

### 5. Interactive VDA 5050 v3 / MQTT Telemetry Bridge
- Added an embedded stdlib MQTT 3.1.1 local broker (`mqtt_broker.py`), VDA 5050 v3 instant action handlers (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`) in `vda_mqtt.py`, and an interactive bridge runner ([tools/run_vda_bridge.py](../../tools/run_vda_bridge.py)) verified against loopback TCP `paho-mqtt` tests.

### 6. Historical Shift Replay & CSV/JSON Telemetry Export (`/wms`)
- Added stdlib SQLite telemetry recording in [telemetry_store.py](../../src/valtoryn_facility/valtoryn_facility/telemetry_store.py) (`ShiftRecorder`, `--history-db` in [tools/serve_fleet_api.py](../../tools/serve_fleet_api.py)) capturing per-tick/state-transition poses (`x`, `y`, `yaw`), battery levels, robot states (`ACTIVE`, `IDLE`, `CHARGING`, `YIELDING`), lane/node reservations, and deadlock events (`wait_for_cycle`, `yield_to_siding`).
- Exposed `GET /api/v1/telemetry/history` (`limit`, `from_t`, `to_t`) and `GET /api/v1/telemetry/export?format=csv|json` (with `/api/v1/history/frames` & `/api/v1/history/export` aliases) plus a Live/Replay mode toggle, `0%–100%` timeline scrubber, `1x` / `2x` / `5x` playback speed controls, clickable event pills, and one-click **Export Shift CSV** / JSON buttons on [tools/wms_dashboard.html](../../tools/wms_dashboard.html).

## 3D fleet view and simulated fleet modules

**Status: implemented in software and unit-tested; simulation only; not physically validated.** Everything in this section runs as a deterministic software simulation on top of the fleet coordinator. It adds no physical robot validation, no safety function and no production-deployment claim, and it does not change the limitations below.

> **Honesty and safety:** Path planning (`A*`, `Dijkstra`, `Congestion-Aware A*`) uses classical graph-search algorithms, not trained models. The warehouse assistant is a deterministic local rule-based command parser; no external LLM is configured. The e-stop, battery, maintenance and robot-to-robot message features are **simulated**: the "e-stop" is a software state in the simulator, not a safety function.

### What is in the 3D fleet view

| Subsystem | Location | Capabilities |
|---|---|---|
| **3D Digital Twin Web App** (`/twin`) | `frontend/` → built to `src/valtoryn_facility/valtoryn_facility/digital_twin/` | React 18, TypeScript, Three.js, Tailwind CSS, Zustand. Interactive 3D aisles, multi-tier steel storage racks, pickup/delivery docks, charging bays, per-frame AMR pose interpolation, dynamic obstacle barriers, route ribbons, trails, congestion heat overlay, collision rings, floating labels, Orbit / Top-Down / Follow-Robot cameras. |
| **Expanded Warehouse Map** | [facilities/warehouse_ai2.yaml](../../facilities/warehouse_ai2.yaml) | Schema-valid 32-node smart warehouse grid with 4 parallel rack aisles (A–D), 5 vertical cross-aisles, 4 pickup stations, 2 mid-aisle shelf bays, 4 outbound docks, 4 charging bays, central speed-limit zone, keep-out zone, and toggleable maintenance zone. |
| **Multi-Algorithm Pathfinding Engine** | [pathfinding.py](../../src/valtoryn_facility/valtoryn_facility/pathfinding.py) | `A*`, `Dijkstra`, and `Congestion-Aware A*` with live side-by-side comparison (`distance`, `duration`, `nodes_expanded`, `compute_time_ms`, `efficiency_pct`), dynamic obstacle manager, and wait-for deadlock cycle detection. |
| **Smart Inventory Management** | [inventory.py](../../src/valtoryn_facility/valtoryn_facility/inventory.py) | 12-SKU seeded catalog (including `SKU-102`), rack/shelf locations, barcode IDs, search & low-stock alerts, replenishment, idempotent pickup & delivery barcode verification tied to robot orders, stock movement ledger, and optional SQLite persistence. |
| **20+ Robot Fleet Scaling & Energy** | [twin_fleet.py](../../src/valtoryn_facility/valtoryn_facility/twin_fleet.py), [twin_tick.py](../../src/valtoryn_facility/valtoryn_facility/twin_tick.py) | Dynamic add/remove robots (1–30 AMRs), 12-state AMR lifecycle (`IDLE`, `ASSIGNED`, `NAVIGATING`, `PICKING`, `TRANSPORTING`, `DELIVERING`, `COMPLETED`, `CHARGING`, `WAITING`, `EMERGENCY_STOP`, `OBSTACLE_AVOIDANCE`, `ERROR`), loaded vs. empty Wh energy draw, auto-charging dispatch, per-robot task history, global & per-robot E-Stop. |
| **7 Predefined Scenarios** | [scenarios.py](../../src/valtoryn_facility/valtoryn_facility/scenarios.py) | `normal`, `high_demand`, `low_battery`, `congested`, `dynamic_obstacle`, `emergency_stop`, and `multi_robot_coordination` (20 AMRs). |
| **Rule-Based Warehouse Assistant** | [assistant.py](../../src/valtoryn_facility/valtoryn_facility/assistant.py) | Safe natural-language intent detection & live execution (`"Which robot is currently idle?"`, `"Show all robots with low battery"`, `"Assign the nearest robot to Shelf A"`, `"Create a delivery task for Package 102"`, `"Optimize the warehouse routes"`, `"Which aisle has the highest congestion?"`, `"Show completed tasks"`, `"Show low stock alerts"`). |
| **Digital Twin Snapshots & Replay** | [snapshots.py](../../src/valtoryn_facility/valtoryn_facility/snapshots.py) | Live rolling historical replay buffer (`Play/Pause` + timeline scrubber driving 3D robot poses) and named save/restore simulation snapshots. |
| **Horizon conflict monitor** | [coordination.py](../../src/valtoryn_facility/valtoryn_facility/coordination.py) | 3-step horizon congestion prediction, intersection priority tokens, simulated robot-to-robot message log, shared map version, and dynamic task reassignment. |
| **Simulated health model** | [maintenance.py](../../src/valtoryn_facility/valtoryn_facility/maintenance.py) | *Simulated* battery SoH degradation, motor wear/thermal curves, RUL estimates, fault injection, service scheduling, maintenance bay workflow, downtime analytics & alerts. |
| **Warehouse Optimization** | [optimization.py](../../src/valtoryn_facility/valtoryn_facility/optimization.py) | Data-driven shelf placement recommendations for high-demand SKUs, order batching candidates, congestion reduction hints, priority optimizer & composite efficiency score. |
| **Customer OMS** | [orders_oms.py](../../src/valtoryn_facility/valtoryn_facility/orders_oms.py) | Multi-item customer orders, priority levels, child robot task spawning, live fulfillment sync, order cancellation & failed-order recovery. |
| **Advanced Analytics & CSV** | `twin_state.py` / `api_routes_v2.py` | Uptime %, delivery success rate %, order fulfillment efficiency %, per-robot comparison table, historical trends, time-window filters & `GET /api/v1/v2/analytics/export` CSV download. |
| **Custom Scenario Builder** | [scenario_builder.py](../../src/valtoryn_facility/valtoryn_facility/scenario_builder.py) | Interactive custom scenarios (robots, battery %, dimensions, custom 3D shelves, obstacles, custom tasks) with Save, Load/Run, Delete & JSON Export. |
| **System Reliability** | `ErrorBoundary.tsx` / API | React Error Boundary, strict request validation, graceful empty/loading states, idempotent verification, and comprehensive regression tests. |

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
│   ├── api.py                           # Facade: re-exports the HTTP API below
│   ├── api_common.py, api_auth.py       # Errors and value coercion; credentials, scopes
│   ├── api_handler_base.py              # HTTP plumbing: auth, rate limit, audit, send/read
│   ├── api_routes_v1.py, api_routes_v2.py  # Endpoint methods (/api/v1/*, /api/v1/v2/*)
│   ├── api_http.py, api_server.py       # FleetApiHandler (route table, /twin, /, /wms); server
│   ├── order_service.py                 # OrderService core; order_queries.py, order_commands.py
│   ├── assistant.py                     # Local rule-based warehouse command assistant
│   ├── coordinator.py                   # Facade: FleetCoordinator = core + six mixins
│   ├── coordinator_models.py, coordinator_core.py  # Order/hold records; state and accessors
│   ├── coordinator_orders.py, coordinator_execution.py  # Intake and dispatch; route execution
│   ├── coordinator_charging.py, coordinator_traffic.py  # Battery; obstacles and rerouting
│   ├── coordinator_deadlocks.py, fleet_analytics.py     # Deadlock resolution; KPI analytics
│   ├── digital_twin/                    # Production Vite build served at /twin
│   ├── inventory.py                     # Smart SKU catalog, alerts & barcode verification
│   ├── pathfinding.py                   # A*, Dijkstra, Congestion A*, obstacles, cycles
│   ├── scenarios.py                     # 7 predefined warehouse scenarios
│   ├── sim.py                           # LiveSimController + TwinEngine tick integration
│   ├── twin_engine.py                   # Facade: TwinEngine = twin_core + eight mixins
│   └── twin_*.py                        # twin_core, _tick, _routing, _fleet, _tasks, _orders, _scenarios, _state, _operations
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

### Supported ways to run the server

The server needs the repository layout: `schemas/`, `facilities/`, `config/` and `tools/` next to the Python packages. Two ways to run it are supported and tested:

- **A source checkout with editable installs**, as in the quick start above.
- **The container image.** The `Dockerfile` copies that layout into `/app` and installs the packages editable. CI builds it and runs `serve_fleet_api.py --self-check`, which requests `/api/v1/health` and the three pages `/`, `/wms` and `/twin`.

**Installing the `valtoryn_facility` wheel on its own and running it is not supported.** The wheel holds the Python package and the two bundled web interfaces (`dashboard/` and `digital_twin/`), but not the schemas, the facility files or `tools/wms_dashboard.html`; `load_facility()` fails there, and `/wms` would return 404. This was checked on 23 December 2026 by building the wheel and installing it into a clean virtual environment. The wheels are built so that the packages can be released as libraries, not as a standalone application.

### Running Automated Tests

```bash
bash .github/scripts/python-checks.sh
python -m unittest tests.test_advanced_warehouse_ai tests.test_warehouse_ai2 tests.test_twin_review_fixes tests.test_v2_authorization -v
```

The first command is the CI gate (see [Verification](../../README.md#verification)). The unit tests exercise the twin in software only.

### 3D fleet view API endpoints

All endpoints are served under `/api/v1/v2`:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/v2/state` | Unified live snapshot (robots, 12-state status, trails, routes, orders, obstacles, analytics, overview, scenarios) |
| `GET` | `/api/v1/v2/analytics` | Throughput/hr, avg delivery time, utilization, distance, energy (Wh), route efficiency, aisle congestion |
| `POST` | `/api/v1/v2/sim/reset` | Reset simulation state with configurable `robot_count` (1–24) |
| `POST` | `/api/v1/v2/auto-assign` | Toggle automatic task assignment (`{"enabled": true|false}`) |
| `POST` | `/api/v1/v2/robots/add` | Add a robot (up to 30). Optional `robot_id`: 1 to 64 letters, digits or `. _ : -`, starting with a letter or digit |
| `POST` | `/api/v1/v2/robots/remove` | Remove an idle or specified robot |
| `POST` | `/api/v1/v2/robots/{id}/estop` | Engage or clear per-robot emergency stop. Only `"active": false` clears it; values that are not `true` or `false` get 400 |
| `POST` | `/api/v1/v2/estop` / `/estop/release` | Global fleet emergency stop and safe resume |
| `POST` | `/api/v1/v2/tasks` | Create a SKU-linked task with priority and optional manual robot assignment |
| `POST` | `/api/v1/v2/tasks/generate` | Generate a batch of mixed-priority SKU tasks |
| `POST` | `/api/v1/v2/tasks/clear` | Cancel all pending tasks |
| `POST` | `/api/v1/v2/routing/algorithm` | Switch active planner (`astar`, `dijkstra`, `congestion_astar`) |
| `POST` | `/api/v1/v2/routing/compare` | Benchmark all 3 pathfinding algorithms on any `(start, goal)` pair |
| `GET/POST/DELETE` | `/api/v1/v2/obstacles` (`/{id}`) | List, inject, or remove runtime dynamic obstacles. 400 if `active` is not `true` or `false`, or `radius` is not a number above 0 |
| `GET` | `/api/v1/v2/inventory` | Query SKU catalog, search/low-stock filter, alerts, and movements. `low_stock` is `true`, `false`, `1` or `0`; other values get 400 |
| `POST` | `/api/v1/v2/inventory/items` | Register a new SKU. `sku` is required text, and `location_node` must be a node of the facility. `quantity` must not exceed `max_capacity`, `min_threshold` must be below it, the weight must be above 0, and the barcode must not belong to another item. An existing SKU returns 409 (`SKU_ALREADY_EXISTS`) and stays unchanged; use `replenish` to add stock |
| `POST` | `/api/v1/v2/inventory/replenish` | Replenish SKU stock and record ledger entry. 400 for a missing `sku`, 404 for an unknown one |
| `POST` | `/api/v1/v2/assistant` | Execute natural-language command via local rule-based parser |
| `GET/POST` | `/api/v1/v2/scenarios` (`/run`) | List or launch any of the 7 predefined warehouse scenarios |
| `GET` | `/api/v1/v2/analytics/export` | Download RFC-4180 CSV analytics report |
| `GET` | `/api/v1/v2/benchmark/analytics` | Key figures and bottlenecks of the running fleet |
| `GET` | `/api/v1/v2/benchmark/reports` | The newest 25 benchmark reports |
| `GET` | `/api/v1/v2/benchmark/export` | Benchmark reports as JSON or CSV (`?format=csv`) |
| `POST` | `/api/v1/v2/benchmark/run` | Run one simulated configuration (`operator` scope); [limits](../engineering/DIGITAL_TWIN_ANALYTICS.md#http-routes) |
| `POST` | `/api/v1/v2/benchmark/compare` | Compare configurations on the same workload (`operator` scope) |
| `GET` | `/api/v1/v2/replay/frames` | Historical replay frames for timeline scrubbing. `limit` is 1 to 360 (default 180); other values get 400 |
| `GET/POST/DELETE` | `/api/v1/v2/snapshots` (`/{id}`, `/{id}/restore`) | Save, list, restore, and delete full simulation snapshots |
| `GET/POST` | `/api/v1/v2/coordination` (`/reassign`) | Intersection tokens, predicted conflicts, simulated message log & reassignment |
| `GET/POST` | `/api/v1/v2/maintenance` (`/fault`, `/schedule`, `/{id}/start`, `/{id}/complete`) | Simulated health monitoring, fault injection & service workflow. 400 for a missing `robot_id`, 404 for an unknown robot, 409 for `complete` without a started maintenance or a second `start` |
| `GET/POST` | `/api/v1/v2/optimization` (`/apply-priority`) | Efficiency breakdown, shelf placement, batching & priority optimizer |
| `GET/POST` | `/api/v1/v2/oms/orders` (`/{id}/cancel`, `/{id}/retry`) | Multi-item customer order lifecycle & failed-order recovery. `priority` is `LOW`, `NORMAL` (default), `HIGH` or `URGENT`. An unknown `status` filter gets 400 |
| `GET/POST/DELETE` | `/api/v1/v2/builder/scenarios` (`/run`, `/{id}`) | Save, load, delete, and run custom scenarios. 400 names the field with a wrong type or a refused or repeated robot id. `/run` also refuses nodes and edges that the facility does not have, before it resets the simulation; saving does not check them |

**Authorization.** When the server runs with `--credentials-file`, reads and `POST /v2/routing/compare` (pure computation) are open to every credential. Control-plane routes need the `operator` scope: e-stop and release, per-robot e-stop, simulation reset, adding and removing robots, clearing tasks, the routing algorithm, obstacles, scenario and builder runs, snapshots, coordination reassignment, maintenance, optimization, and the assistant (which can issue all of those). Order and inventory routes (`auto-assign`, tasks, task generation, inventory items and replenishment, customer orders and their cancel/retry) need `wms` or `operator`. A robot-gateway credential (`gateway:<robot_id>`) reaches none of them. `tests/test_v2_authorization.py` fails if a state-changing route is added without a scope decision. Without `--credentials-file` and without a bearer token the server stays open, as before: use it on a trusted network only.

Existing `/api/v1/*` endpoints keep their behavior; VDA 5050 `startPause` / `stopPause` pauses and operator pauses persist across simulation ticks (`tests/test_twin_review_fixes.py`).

### Future Roadmap

- WebSocket push transport (replacing 350 ms HTTP polling) for lower-latency 3D telemetry.
- Time-expanded Multi-Agent Path Finding (CBS / SIPP) for tighter corridor concurrency at 25+ AMRs.
- Optional pluggable external LLM adapter behind `assistant.py` with strict tool-call validation.
- Live Gazebo Harmonic / ROS 2 bridge pose streaming directly into the `/twin` Three.js viewport.
