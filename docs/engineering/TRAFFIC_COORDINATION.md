# Deadlock prevention and intelligent traffic recovery

> **Status:** *implemented* and *simulated* (software coordinator, time-aware reservations, wait-for deadlock detector, starvation-escalated recovery engine, HTTP API, Fleet Control Room panel, authored Gazebo Harmonic world asset, unit/integration/simulation tests, and deterministic benchmark). **Not physically validated**, not safety-rated, and the new Gazebo world has **not** been executed under Gazebo Harmonic on this host (no ROS 2 Jazzy / Gazebo Harmonic installation on Windows).

## 1. Architecture and module map

| Component | Location | Responsibility |
|---|---|---|
| Wait-for graph and detector | `src/valtoryn_facility/valtoryn_facility/traffic_deadlock.py` | Builds explicit `WaitForGraph` (robot nodes, resource edges) reusing `pathfinding.detect_deadlock_cycles`; classifies `TWO_ROBOT_DEADLOCK`, `MULTI_ROBOT_CYCLE`, `INTERSECTION_BLOCKING`, `NARROW_AISLE_DEADLOCK`, and `SHARED_RESOURCE_CONFLICT`. Filters queued pending orders whose blockers are not stationary to avoid false positives. |
| Time-aware reservations | `src/valtoryn_facility/valtoryn_facility/traffic_reservations.py` | `TrafficReservationManager` layers thread-safe time-windowed reservations (nodes, edges, degree >= 3 intersections, narrow bidirectional aisles) with `idempotency_key` replay protection, monotonic per-resource `generation` numbers, `safe_release`, priority-ordered reservation queues, conflict checks, earliest-free-window lookup, cancellation, safe expiration (never expires resources held/owned in the coordinator), and reconciliation. |
| Right-of-way policies, incidents & backtrack safety | `src/valtoryn_facility/valtoryn_facility/traffic_policies.py` | `RightOfWayPolicy` (`FCFS`, `TASK_PRIORITY`, `EMERGENCY_SAFETY`, `DEADLINE`, `CAPABILITY`, `AGING`) with safety-first tie-breaking, `TrafficIncidentRegistry`, `validate_safe_backtrack`, and `recommend_deadlock_recovery`. |
| Traffic API service facade | `src/valtoryn_facility/valtoryn_facility/traffic_service.py` | Exposes `POST /api/v1/traffic/reservations`, `POST /api/v1/traffic/reservations/release`, `GET/POST /api/v1/traffic/incidents`, and `POST /api/v1/traffic/policy` (operator scope for mutations). |
| Reproducible traffic scenarios | `src/valtoryn_facility/valtoryn_facility/traffic_scenarios.py` | 10 seeded deterministic scenarios (`shared_corridor`, `opposing_narrow_aisle`, `four_way_intersection`, `congested_loading_station`, `simultaneous_reservations`, `robot_failure_with_reservation`, `comms_loss_with_reservation`, `temporary_obstacle_blockage`, `deadlock_detect_and_recover`, `high_density_traffic`). |
| Recovery and traffic manager | `src/valtoryn_facility/valtoryn_facility/traffic_recovery.py` | `TrafficPolicyConfig`, `compute_effective_priority` (starvation escalation), `score_yield_candidates`, `TrafficManager.resolve` (idempotent, cooldown- and attempt-bounded), `dispatch_congestion_aware`, intersection queues, adaptive waiting backoff, and live congestion maps. |
| Coordinator integration | `coordinator_core.py`, `coordinator_traffic.py`, `coordinator_orders.py`, `coordinator_execution.py`, `coordinator_reassignment.py`, `state_io.py` | Mirrors route reservations and releases into `traffic_manager.reservations`, adds optional `congestion_aware=True` to `reroute_robot`, exposes `detect_traffic_deadlocks` / `resolve_traffic_deadlocks` / `traffic_snapshot`, and persists `traffic` inside the existing checksummed v1 JSON state file. |
| API and dashboard | `api_auth.py`, `api_http.py`, `api_routes_v1.py`, `order_commands.py`, `order_views.py`, `dashboard/index.html`, `dashboard/app.js` | Exposes `GET /api/v1/traffic`, operator-scoped `POST /api/v1/traffic/resolve`, includes `traffic` in `GET /api/v1/dashboard/state`, and renders deadlock alerts, congested zones, wait durations, starvation flags, active time-window reservations, alternative routes, and resolution history in the Fleet Control Room. |
| Simulation assets | `facilities/warehouse_intersection_4way.yaml`, `worlds/warehouse_intersection_4way.sdf`, `src/valtoryn_bringup/worlds/warehouse_intersection_4way.sdf` | 4-way central intersection, narrow bidirectional approaches, parallel bypass loops, and two charging bays (authored Gazebo Harmonic SDF 1.9; schema/XML-verified only). |
| Benchmark | `tools/benchmark_traffic.py` | Deterministic comparison of baseline dispatch vs intelligent traffic recovery. |

## 2. Resolution flow and reliability guardrails

1. Reconcile time-window reservations against coordinator ownership and holds.
2. Build the wait-for graph and classify active conflicts (reusing `pathfinding.detect_deadlock_cycles`).
3. Respect `recovery_cooldown_s` (idempotency) and `max_recovery_attempts` (no infinite recovery loops; emits `WAIT_BACKOFF`).
4. Score movable involved robots (`UNAVAILABLE`, `RECOVERING`, `PAUSED`, `OFFLINE`, and held robots are never selected as moving yield victims) by task priority, wait duration with starvation escalation (`starvation_threshold_s` + `starvation_escalation_per_s`), remaining distance, robot state, and siding feasibility.
5. Attempt `reroute_robot(..., congestion_aware=True)` first to preserve active order execution via bypass loops.
6. Otherwise fall back to `yield_to_siding` while skipping robots already in `yield_tasks`.
7. If no conflict-free bypass or siding exists, keep existing reservations safely intact (`NO_ALTERNATIVE_ROUTE`).
8. If a robot fails during recovery, `mark_robot_unavailable` transfers its eligible task and cancels its stale reservations; subsequent `resolve_traffic_deadlocks` passes recover the remaining healthy robots.

## 3. Simulation setup and test instructions

Run offline software tests and checks (no ROS 2 or Gazebo required):

```bash
python -m unittest tests.test_traffic_recovery tests.test_deadlock_cycles tests.test_deadlock_stress tests.test_task_reassignment -v
python tools/benchmark_traffic.py --orders 16 --robots 4 --seed 42 --report generated/traffic_benchmark.json
python tools/check_facility.py
python tools/check_docs.py
```

The authored Gazebo Harmonic world (`worlds/warehouse_intersection_4way.sdf`) matches `facilities/warehouse_intersection_4way.yaml` and `src/valtoryn_bringup/worlds/warehouse_intersection_4way.sdf` (byte-identical). Launching it under Gazebo requires Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic; it was **not** runtime-executed on Windows.

## 4. Benchmark report (baseline vs intelligent)

Run on `Windows-11-10.0.26300-SP0` / Python `3.14.3` / 12 CPUs (`facility=warehouse-intersection-4way`, `orders=16`, `robots=4`, `seed=42`, `starvation_threshold_s=30.0`) **[FACT]**:

| Metric | Baseline | Intelligent |
|---|---|---|
| Tasks completed | `16/16` | `16/16` |
| Deadlocks detected / resolved | `0 / 0` | `0 / 0` |
| Average waiting time | `153.06 s` | `140.75 s` |
| Average task completion time | `27.0 s` | `25.75 s` |
| Fleet throughput | `182.57 orders/sim-hour` | `194.92 orders/sim-hour` |
| Route efficiency | `73.91 %` | `79.07 %` |
| Starvation rate | `81.25 %` | `81.25 %` |
| Active reservation conflicts | `0` | `0` |
| Simulator violations | `0` | `0` |

Note: starvation rate stays identical in this saturated 16-order / 4-robot simultaneous-release burst because every order arrives at `t=0` and must wait behind earlier trips for more than 30 s; `starvation_escalation_per_s` still prevents indefinite postponement of low-priority orders (verified by `test_scenario_7_starvation_escalation_protects_waiting_robot`). All numbers are single-process software simulations, not Gazebo physics or physical robot measurements.
