# Valtoryn Warehouse Robotics — AI 2.0 Digital Twin

[![CI](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/valtoryn/warehouse-robotics/actions/workflows/ci.yml)

**Warehouse Robotics AI 2.0** extends the modular [Valtoryn Warehouse Robotics](https://github.com/valtoryn/warehouse-robotics) platform with an interactive **3D Smart Warehouse Digital Twin**, multi-algorithm pathfinding comparison, smart inventory management with barcode verification, 20+ robot fleet scaling, predefined operational scenarios, battery & energy analytics, and a local rule-based warehouse command assistant — while preserving 100% of the existing ROS 2, Gazebo, CiA 402 drive, VDA 5050, WMS, and fleet coordination baseline.

> **Honesty & Safety Disclaimer:** All Warehouse Robotics AI 2.0 features run as a **deterministic software simulation**. Path planning algorithms (`A*`, `Dijkstra`, `Congestion-Aware A*`) are classical graph-search algorithms (not ML/AI-trained models). The warehouse assistant uses a deterministic local rule-based command parser when no external LLM API is configured. This project has **no physical robot validation**, **no safety certification**, and **no production deployment claim**.

## Project ownership and maintainership

- **Project owner and steward:** Valtoryn
- **Project maintainers:** Ram Bhogesara and Pandit Bhavik

Valtoryn is the project owner and steward. **Copyright holders:** Valtoryn, Ram Bhogesara, and Pandit Bhavik. **Project maintainers:** Ram Bhogesara and Pandit Bhavik. The maintainers coordinate development, review contributions, maintain project documentation, and uphold the project's engineering, security, validation, and safety standards.

The project-authored work in this repository is licensed under the **GNU Affero General Public License, version 3 only (AGPL-3.0-only)**. The license permits use, study, modification, and redistribution, including commercial use, subject to its copyleft and network-source obligations. Third-party components remain under their own licenses. See [COPYRIGHT.md](COPYRIGHT.md), [RELICENSING.md](RELICENSING.md), and [MAINTAINERS.md](MAINTAINERS.md) for ownership, transition, and governance details.

> **Project status — 12 December 2026:** substantial ROS 2 and fleet software is implemented, and the reference warehouse has a passing Gazebo Harmonic/Nav2 two-robot simulation in CI. The repository is still a research and engineering prototype. It has no demonstrated physical robot validation, no safety certification, and no production deployment claim.

## What's New in Warehouse Robotics AI 2.0

| Subsystem | Location | Capabilities |
|---|---|---|
| **3D Digital Twin Web App** (`/twin`) | `frontend/` → built to `src/valtoryn_facility/valtoryn_facility/digital_twin/` | React 18, TypeScript, Three.js, Tailwind CSS, Zustand. Interactive 3D aisles, multi-tier steel storage racks, pickup/delivery docks, charging bays, smooth 60 FPS AMR interpolation, dynamic obstacle barriers, route ribbons, trails, congestion heat overlay, collision rings, floating labels, Orbit / Top-Down / Follow-Robot cameras. |
| **Expanded Warehouse Map** | [facilities/warehouse_ai2.yaml](facilities/warehouse_ai2.yaml) | Schema-valid 32-node smart warehouse grid with 4 parallel rack aisles (A–D), 5 vertical cross-aisles, 4 pickup stations, 2 mid-aisle shelf bays, 4 outbound docks, 4 charging bays, central speed-limit zone, keep-out zone, and toggleable maintenance zone. |
| **Multi-Algorithm Pathfinding Engine** | [pathfinding.py](src/valtoryn_facility/valtoryn_facility/pathfinding.py) | `A*`, `Dijkstra`, and `Congestion-Aware A*` with live side-by-side comparison (`distance`, `duration`, `nodes_expanded`, `compute_time_ms`, `efficiency_pct`), dynamic obstacle manager, and wait-for deadlock cycle detection. |
| **Smart Inventory Management** | [inventory.py](src/valtoryn_facility/valtoryn_facility/inventory.py) | 12-SKU seeded catalog (including `SKU-102`), rack/shelf locations, barcode IDs, search & low-stock alerts, replenishment, idempotent pickup & delivery barcode verification tied to robot orders, stock movement ledger, and optional SQLite persistence. |
| **20+ Robot Fleet Scaling & Energy** | [twin_engine.py](src/valtoryn_facility/valtoryn_facility/twin_engine.py) | Dynamic add/remove robots (1–30 AMRs), 12-state AMR lifecycle (`IDLE`, `ASSIGNED`, `NAVIGATING`, `PICKING`, `TRANSPORTING`, `DELIVERING`, `COMPLETED`, `CHARGING`, `WAITING`, `EMERGENCY_STOP`, `OBSTACLE_AVOIDANCE`, `ERROR`), loaded vs. empty Wh energy draw, auto-charging dispatch, per-robot task history, global & per-robot E-Stop. |
| **7 Predefined Scenarios** | [scenarios.py](src/valtoryn_facility/valtoryn_facility/scenarios.py) | `normal`, `high_demand`, `low_battery`, `congested`, `dynamic_obstacle`, `emergency_stop`, and `multi_robot_coordination` (20 AMRs). |
| **Rule-Based Warehouse Assistant** | [assistant.py](src/valtoryn_facility/valtoryn_facility/assistant.py) | Safe natural-language intent detection & live execution (`"Which robot is currently idle?"`, `"Show all robots with low battery"`, `"Assign the nearest robot to Shelf A"`, `"Create a delivery task for Package 102"`, `"Optimize the warehouse routes"`, `"Which aisle has the highest congestion?"`, `"Show completed tasks"`, `"Show low stock alerts"`). |
| **Digital Twin Snapshots & Replay (Phase 6)** | [snapshots.py](src/valtoryn_facility/valtoryn_facility/snapshots.py) | Live rolling historical replay buffer (`Play/Pause` + timeline scrubber driving 3D robot poses) and named save/restore simulation snapshots. |
| **Advanced Multi-Robot Coordination (Phase 7)** | [coordination.py](src/valtoryn_facility/valtoryn_facility/coordination.py) | 3-step horizon congestion prediction, intersection priority tokens, simulated robot-to-robot V2X comms log, shared map version, and dynamic task reassignment. |
| **Predictive Maintenance (Phase 8)** | [maintenance.py](src/valtoryn_facility/valtoryn_facility/maintenance.py) | *Simulated* battery SoH degradation, motor wear/thermal curves, RUL estimates, fault injection, service scheduling, maintenance bay workflow, downtime analytics & alerts. |
| **Warehouse Optimization (Phase 9)** | [optimization.py](src/valtoryn_facility/valtoryn_facility/optimization.py) | Data-driven shelf placement recommendations for high-demand SKUs, order batching candidates, congestion reduction hints, priority optimizer & composite efficiency score. |
| **Customer OMS (Phase 10)** | [orders_oms.py](src/valtoryn_facility/valtoryn_facility/orders_oms.py) | Multi-item customer orders, priority levels, child robot task spawning, live fulfillment sync, order cancellation & failed-order recovery. |
| **Advanced Analytics & CSV (Phase 11)** | `twin_engine.py` / `api.py` | Uptime %, delivery success rate %, order fulfillment efficiency %, per-robot comparison table, historical trends, time-window filters & `GET /api/v1/v2/analytics/export` CSV download. |
| **Custom Scenario Builder (Phase 12)** | [scenario_builder.py](src/valtoryn_facility/valtoryn_facility/scenario_builder.py) | Interactive custom scenarios (robots, battery %, dimensions, custom 3D shelves, obstacles, custom tasks) with Save, Load/Run, Delete & JSON Export. |
| **System Reliability (Phase 13)** | `ErrorBoundary.tsx` / API | React Error Boundary, strict request validation, graceful empty/loading states, idempotent verification, and comprehensive regression tests. |

## Architecture Diagram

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

## Technologies Used

- **Backend:** Python 3.10+, standard-library `ThreadingHTTPServer`, `sqlite3`, `PyYAML`, `jsonschema`
- **Frontend (3D Digital Twin):** React 18, TypeScript, Vite, Three.js (`OrbitControls` + WebGL shadows), Tailwind CSS, Zustand, Lucide Icons
- **Existing Robotics Stack (preserved):** ROS 2 Jazzy interfaces & bring-up, Gazebo Harmonic worlds, Nav2 configs, `ros2_control` diff-drive, CiA 402 virtual drive daemon, VDA 5050 v3 / MQTT prototype

## Project Structure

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
│   └── test_warehouse_ai2.py            # Automated unit & live HTTP tests for AI 2.0
└── tools/
    └── serve_fleet_api.py               # Entry point (--sim, --facility, --robots 1..30)
```

## Quick Start (Local Run)

### 1. Install Python packages (editable)

**Requirements:** Python 3.10 or newer for the offline tools and tests (CI uses 3.12; ROS 2 Jazzy ships 3.12). `pyproject.toml` declares that floor and dependency ranges; `requirements.txt` and `requirements-ci.txt` pin exact versions.

```bash
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
```

### 2. (Optional) Rebuild the 3D Digital Twin frontend

A compiled production bundle is already included in `src/valtoryn_facility/valtoryn_facility/digital_twin/`. To modify or rebuild it:

```bash
cd frontend
npm install
npm run build
cd ..
```

### 3. Run the Warehouse Robotics AI 2.0 Server

```bash
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6
```

Open in your browser:
- **3D Digital Twin & AI 2.0 Dashboard:** `http://127.0.0.1:8080/twin`
- **2D Facility Graph Control Room:** `http://127.0.0.1:8080/`
- **WMS Order Dispatcher & Replay:** `http://127.0.0.1:8080/wms`

## Running Automated Tests

```bash
python tools/check_facility.py
python tools/run_fleet_sim.py
python -m unittest tests.test_advanced_warehouse_ai tests.test_warehouse_ai2 -v
python -m unittest tests.test_facility tests.test_api_scopes tests.test_fleet_dashboard_api tests.test_deadlock_stress -v
```

## Warehouse Robotics AI 2.0 API Endpoints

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
| `GET/POST` | `/api/v1/v2/coordination` (`/reassign`) | Intersection tokens, predicted conflicts, V2X comms & reassignment |
| `GET/POST` | `/api/v1/v2/maintenance` (`/fault`, `/schedule`, `/{id}/start`, `/{id}/complete`) | Simulated health monitoring, fault injection & service workflow |
| `GET/POST` | `/api/v1/v2/optimization` (`/apply-priority`) | Efficiency breakdown, shelf placement, batching & priority optimizer |
| `GET/POST` | `/api/v1/v2/oms/orders` (`/{id}/cancel`, `/{id}/retry`) | Multi-item customer order lifecycle & failed-order recovery |
| `GET/POST/DELETE` | `/api/v1/v2/builder/scenarios` (`/run`, `/{id}`) | Save, load, delete, and run custom scenarios |

Existing `/api/v1/*` endpoints, bearer-token authentication scopes, audit logging, VDA 5050 MQTT bridge, and SQLite shift replay remain unchanged.

## Existing Repository Documentation

- [Implementation status](docs/engineering/IMPLEMENTATION_STATUS.md)
- [Development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md)
- [System architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Facility and fleet layer](docs/architecture/FACILITY_AND_FLEET_LAYER.md)
- [Validation strategy](docs/engineering/VALIDATION_STRATEGY.md)
- [Copyright](COPYRIGHT.md)
- [Relicensing record](RELICENSING.md)
- [Maintainers](MAINTAINERS.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Safety disclaimer](SAFETY_DISCLAIMER.md)

## Future Roadmap

- WebSocket push transport (replacing 350 ms HTTP polling) for ultra-low-latency 3D telemetry.
- Time-expanded Multi-Agent Path Finding (CBS / SIPP) for tighter corridor concurrency at 25+ AMRs.
- Optional pluggable external LLM adapter behind `assistant.py` with strict tool-call validation.
- Live Gazebo Harmonic / ROS 2 bridge pose streaming directly into the `/twin` Three.js viewport.

## License

GNU Affero General Public License v3.0 only (SPDX: `AGPL-3.0-only`). See [LICENSE](LICENSE), [NOTICE](NOTICE), [COPYRIGHT.md](COPYRIGHT.md), and [RELICENSING.md](RELICENSING.md). This is a strong copyleft open-source license: distributed modified versions and modified network-accessible versions must provide the corresponding source under the license's terms. Commercial use is permitted; AGPL does not prohibit it. Third-party dependencies and incorporated materials retain their respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Safety and hardware liability: see [SAFETY_DISCLAIMER.md](SAFETY_DISCLAIMER.md).
