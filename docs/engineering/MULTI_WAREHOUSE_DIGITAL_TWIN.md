# Multi-Warehouse Digital Twin Architecture

This document describes the digital-twin synchronization engine, persistent
session replay store, multi-warehouse registry, layout validator, seeded
scenario builder extensions, HTTP API endpoints, and known limitations.

> **Evidence boundary:** All built-in runs in this workspace execute in
> simulation (`data_origin: "simulated"`) or historical playback
> (`data_origin: "replayed"`, `is_live: false`). Physical robot hardware and
> live ROS 2 / Gazebo bridges are **not** claimed as verified by this module.

## Architecture Overview

`TwinEngine` attaches a single `TwinPlatformHub` instance (`self.platform`,
implemented in `src/valtoryn_facility/valtoryn_facility/twin_platform.py`) to
preserve the existing engine mixin MRO and method surface.

| Component | Module | Responsibility |
|---|---|---|
| Synchronization Engine | `twin_sync.py` | Ingests state snapshots, computes canonical SHA-256 checksums, tracks ingest latency (avg/p95), drops regressed non-replay timestamps, detects `SYNCED`, `STALE`, `DISCONNECTED`, `REPLAY`, `WAITING`, and checks consistency invariants (duplicate IDs, battery range `[0, 1]`, negative total inventory). |
| Persistent Replay Store | `replay_sessions.py` | Warehouse-scoped SQLite (`WAL` on disk, or `:memory:`) storage for `replay_sessions`, `replay_frames`, and `replay_events` with foreign keys, composite indexes, retention pruning, online SQLite `backup_to()`, session comparison, and JSON export. |
| Multi-Warehouse Registry | `warehouse_registry.py` | Registers multiple warehouses backed by disjoint `FacilityMap`, `FleetCoordinator`, `InventoryManager`, `OrderService`, and `TwinEngine` instances. Exposes consistent cross-warehouse comparison metrics and recommendations. |
| Layout Validator & I/O | `layout_editor.py` | Strictly validates candidate JSON/YAML layouts (unique IDs, finite coordinates, positive speeds, self-loop/missing endpoint checks, BFS graph connectivity, zone polygons, asset parent nodes) with zero side effects on active robots. |
| Seeded Scenario Builder | `scenario_builder.py` | Extends `ScenarioBuilderStore` with `random_seed`, `traffic_density` (`low`/`medium`/`high`), `order_count`, `warehouse_id`, `failure_injections`, and deterministic `generate_seeded_workload()`. |
| Deployment Validator | `deployment_config.py` | Validates `VALTORYN_PROFILE` (`dev`, `sim`, `prod`), host/port, sync Hz, stale threshold, and auth/TLS requirements; reports `configured_not_verified_live`. |

## Data Origin & Replay Semantics

- Live simulation ticks call `self.platform.on_tick(elapsed)` at a configurable
  rate (`VALTORYN_SYNC_HZ`, default `4.0` Hz) and mark snapshots as
  `origin="simulated"`.
- Every frame returned by `SessionReplayStore.get_frames()` and
  `export_session()` is stamped `data_origin: "replayed"` and `is_live: false`.
- The top bar badge switches to `REPLAY · REPLAYED` whenever historical replay
  is active, and the replay panel renders an explicit
  `REPLAY MODE — NOT LIVE TELEMETRY` banner.
- Replayed timestamps are permitted to move backwards; non-replay timestamp
  regressions are dropped and counted under `dropped_updates`.

## HTTP API (`/api/v1/v2/platform/*`)

All routes share the existing authentication, authorization, and rate-limiting
middleware in `api_http.py` and `api_auth.py`.

| Method | Path | Scope | Purpose |
|---|---|---|---|
| `GET` | `/v2/platform/sync` | authenticated | Sync health, checksum, latency, active session, warehouse count, deployment check |
| `GET` | `/v2/platform/sessions` | authenticated | List warehouse-scoped recorded sessions (`?warehouse_id=`) |
| `POST` | `/v2/platform/sessions/start` | operator | Start recording a persistent replay session |
| `POST` | `/v2/platform/sessions/{sid}/stop` | operator | Complete a recording session |
| `GET` | `/v2/platform/sessions/{sid}/frames` | authenticated | Paginated frames (`limit`, `offset`, `warehouse_id`) stamped `is_live: false` |
| `GET` | `/v2/platform/sessions/{sid}/export` | authenticated | Export full session JSON including events |
| `POST` | `/v2/platform/sessions/compare` | compute | Compare two recorded sessions and return metric deltas |
| `GET` | `/v2/platform/warehouses` | authenticated | List registered warehouses and summary metrics |
| `POST` | `/v2/platform/warehouses` | operator | Register a new isolated warehouse backed by a facility YAML |
| `GET` | `/v2/platform/warehouses/compare` | authenticated | Cross-warehouse throughput, utilization, energy, and recommendations |
| `GET` | `/v2/platform/warehouses/{wid}/state` | authenticated | Full digital-twin state for one warehouse |
| `POST` | `/v2/platform/layout/validate` | compute | Validate a candidate layout before applying to simulation |
| `GET` | `/v2/platform/layout/export` | authenticated | Download active facility map as JSON or YAML (`?format=json|yaml`) |
| `GET` | `/v2/platform/deployment` | authenticated | Evaluate current environment deployment profile |

## Multi-Warehouse Setup & Isolation

1. The primary warehouse (`site_primary`) wraps the running `OrderService`.
2. Register secondary warehouses via `POST /api/v1/v2/platform/warehouses`:

```json
{
  "warehouse_id": "site_west",
  "name": "West Annex",
  "facility_path": "facilities/warehouse_ref.yaml",
  "robot_count": 4
}
```

3. Robot IDs are namespaced (`site_west-amr-01`, ...), and inventory, orders,
   and coordinators are separate objects so cross-warehouse leakage cannot occur.
4. Replay queries always filter by both `session_id` and `warehouse_id`.

## Database Schema & Backup

When `VALTORYN_REPLAY_DB` is set, `SessionReplayStore` creates a SQLite file in
`WAL` mode with foreign keys enabled:

- `replay_sessions(session_id PK, warehouse_id, name, data_origin, seed, config_json, status, started_at, ended_at, frame_count, event_count)` + index `idx_rs_wh(warehouse_id, started_at)`.
- `replay_frames(id PK, session_id FK, warehouse_id, sim_time, wall_time, robots_json, orders_json, analytics_json)` + index `idx_rf_sess_t(session_id, warehouse_id, sim_time)`.
- `replay_events(id PK, session_id FK, warehouse_id, sim_time, event_type, summary, payload_json)` + index `idx_re_sess_t(session_id, warehouse_id, sim_time)`.

Retention pruning keeps at most `VALTORYN_MAX_SESSIONS` (default `50`) sessions
per warehouse. Online consistent backups use `SessionReplayStore.backup_to(path)`.

## Predictive What-If Simulation & Replay Enhancements

- **Replay Deduplication & Event Capture (`replay_sessions.py`, `twin_platform.py`)**: `SessionReplayStore.record_frame` suppresses duplicate unchanged snapshots, `TwinPlatformHub` automatically records `TASK_ASSIGNED`, `TASK_COMPLETED`, `ROBOT_FAILURE`, and `CONGESTION_ALERT` events, and `SessionReplayStore.seek_frame(session_id, warehouse_id, target_t)` enables timeline seeking.
- **Scenario Duplication (`scenario_builder.py`)**: `ScenarioBuilderStore.duplicate(scenario_id, new_name)` clones saved scenarios with predictive parameters (`scheduling_policy`, `traffic_policy`, `min_battery`, `duration_s`, `task_arrival_rate_per_min`).
- **Predictive What-If Simulator (`predictive_simulator.py`)**: `run_what_if(WhatIfConfig)` and `compare_what_if(configs)` run deterministic, seeded experiments against the real coordinator and simulator, and `recommend_optimizations(result)` emits explainable configuration recommendations.

## Testing & Benchmarking

```powershell
$env:PYTHONPATH = "$PWD\src\valtoryn_facility;$PWD\src\valtoryn_drive;$PWD\src\valtoryn_lifecycle;$PWD\src\valtoryn_safety"
py -m unittest tests.test_digital_twin_platform tests.test_digital_twin_predictive tests.test_digital_twin_analytics
py tools/benchmark_twin_platform.py
```

The benchmark writes host-local microbenchmark timings to
`generated/twin_platform_benchmark.json` (untracked).

## Known Limitations

- Secondary warehouses registered via `WarehouseRegistry` are held in-process
  memory; restarting the server clears dynamically registered sites (replay
  history persists when `VALTORYN_REPLAY_DB` points to disk).
- Layout editor exposes strict validation and JSON/YAML import/export; interactive
  drag-and-drop canvas geometry editing inside the 3D scene is not yet built.
- This branch is based on `origin/main` independently of unmerged order
  fulfillment and fleet optimization branches.
- No live physical robot hardware, MQTT broker (`paho-mqtt`), ROS 2 Jazzy, or
  Gazebo Harmonic runtime was available during verification on Windows.
