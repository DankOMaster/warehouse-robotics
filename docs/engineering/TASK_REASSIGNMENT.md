# Failure-aware dynamic task reassignment

> **Status:** *implemented* and *simulated* (software fleet coordinator, HTTP API, Fleet Control Room dashboard, unit/integration/simulation tests, and deterministic benchmark). **Not physically validated**, not safety-rated, and not tested against live ROS 2 Jazzy or Gazebo Harmonic hardware. Passing software simulation tests is never physical safety certification.

This document describes how `FleetCoordinator` detects robot unavailability, validates robot lifecycle transitions, cleans up stale reservations, reassigns eligible interrupted tasks, and manages staged robot recovery without replacing existing coordinator, hold, pause, VDA 5050/MQTT, or ROS 2 bridge interfaces.

## 1. Module layout

| Module | Responsibility |
|---|---|
| `src/valtoryn_facility/valtoryn_facility/robot_lifecycle.py` | `RobotLifecycleState` enum, validated transition matrix (`VALID_LIFECYCLE_TRANSITIONS`), `FailureKind`, `FailureRecord`, `ReassignmentRecord`, and structured `ReassignmentEvent` records. |
| `src/valtoryn_facility/valtoryn_facility/reassignment_scoring.py` | `ReassignmentWeights` and `rank_replacement_candidates`, evaluating distance (travel duration to pickup), battery headroom, current workload, availability/lifecycle state, capability compatibility (default-deny), and task priority. |
| `src/valtoryn_facility/valtoryn_facility/coordinator_reassignment.py` | `ReassignmentMixin`: `record_heartbeat`, `check_robot_health` (reusing `occupancy.StallDetector`), `handle_navigation_failure`, `mark_robot_degraded`, `mark_robot_unavailable`, stale-reservation cleanup, and `reconcile_reassignments`. |
| `src/valtoryn_facility/valtoryn_facility/coordinator_recovery.py` | `RecoveryMixin`: staged `begin_robot_recovery` / `complete_robot_recovery` / `recover_robot`, `verify_ownership_consistency`, and `reassignment_snapshot`. |
| `src/valtoryn_facility/valtoryn_facility/state_io.py` | Persists lifecycle states, failure records, heartbeat timestamps, offline timestamps, unpinned order IDs, requeue origin tracking, reassignment records/history, and structured reassignment events in the existing checksummed v1 state format. |
| `src/valtoryn_facility/valtoryn_facility/order_commands.py`, `order_views.py`, `api_http.py`, `api_routes_v1.py`, `api_auth.py` | Exposes read-only `GET /api/v1/reassignment`, includes `reassignment` in `GET /api/v1/dashboard/state`, and adds operator-scoped `POST /api/v1/robots/{robot_id}/unavailable`, `POST /api/v1/robots/{robot_id}/recover`, and `POST /api/v1/reassignment/reconcile`. |
| `src/valtoryn_facility/valtoryn_facility/dashboard/index.html`, `app.js` | Extends the Fleet Control Room with robot lifecycle/failure badges, failure/recovery gateway test actions, the Task Reassignment & Recovery panel, and a Reconcile Now trigger. |
| `tools/benchmark_reassignment.py` | Reproducible deterministic simulation benchmark with fault injection. |

## 2. Failure detection and compatibility

Existing health monitoring mechanisms are reused instead of adding a parallel health monitor **[FACT]**:

- Heartbeat timestamps (`last_heartbeat`) update automatically on `advance_to`, `report_progress`, `set_battery`, `go_online`, and explicit `record_heartbeat`.
- Stuck robot detection delegates to `valtoryn_facility.occupancy.StallDetector`.
- Offline/comms-loss detection reuses `coordinator.offline` (tracking `_offline_since`). Existing `go_offline` / `go_online` store-and-forward behavior stays unchanged unless `check_robot_health(..., comms_loss_timeout=...)` is invoked.
- Mid-route `report_outcome(..., False)` / `report_outcome(..., None)` hold semantics (`RobotHold`) remain unchanged so unconfirmed positions keep their safety corridor reserved until cleared.
- ROS 2 Jazzy bridge (`tools/fleet_ros_bridge.py`) and VDA 5050/MQTT gateway (`vda_mqtt.py`) interfaces are preserved without breaking changes.

## 3. Lifecycle state machine

Valid transitions enforced by `transition_lifecycle_state`:

- `AVAILABLE` -> `AVAILABLE`, `BUSY`, `DEGRADED`, `UNAVAILABLE`
- `BUSY` -> `BUSY`, `AVAILABLE`, `DEGRADED`, `UNAVAILABLE`
- `DEGRADED` -> `DEGRADED`, `RECOVERING`, `UNAVAILABLE`
- `UNAVAILABLE` -> `UNAVAILABLE`, `RECOVERING`
- `RECOVERING` -> `RECOVERING`, `AVAILABLE`, `DEGRADED`, `UNAVAILABLE`

`UNAVAILABLE` cannot transition directly to `AVAILABLE` or `BUSY`; it must enter `RECOVERING` and pass health, communication, task-ownership, and reservation checks first.

## 4. Reservation handling and idempotency

`mark_robot_unavailable(..., release_reservations=...)` supports three modes:

- `"stale_only"` (default): keeps the robot's immediate node, active lane, and next node in a `RobotHold`, and releases only trailing downstream nodes and edges owned by the failed robot.
- `"all"`: releases all reservations owned by the failed robot and clears its hold (use when the simulator or operator confirms the robot is cleared).
- `"none"`: preserves all reservations in a `RobotHold`.

Reservations belonging to other robots are never released. Interrupted orders keep `order.request` immutable (recording unpinned IDs separately in `_unpinned_orders`), so WMS idempotent replays with the original request never fail with `IdempotencyConflict`. Tasks in `NEEDS_VERIFICATION` or terminal states are never automatically reassigned.

When a robot recovers, `complete_robot_recovery` never restores an old assignment that was already transferred or finalized. If the robot still holds a safety corridor, recovery stays in `RECOVERING` until `position_confirmed=True` and a valid `node_id` are supplied.

## 5. Structured events

All seven event types are stored in `coordinator.reassignment_events` (bounded ring buffer) and mirrored into `coordinator.events` with timestamps, robot IDs, task IDs, and reason codes:

- `ROBOT_UNAVAILABLE`
- `TASK_INTERRUPTED`
- `TASK_REQUEUED`
- `TASK_REASSIGNED`
- `RESERVATION_RELEASED`
- `ROBOT_RECOVERING`
- `ROBOT_AVAILABLE`

## 6. Reproducible benchmark

Run the deterministic benchmark:

```bash
python tools/benchmark_reassignment.py --quick
python tools/benchmark_reassignment.py --tasks 18 --robots 6 --failures 3 --seed 42 --report generated/reassignment_benchmark.json
```

Sample run on `Windows-11-10.0.26300-SP0` / Python `3.14.3` / 12 CPUs (`tasks=18`, `robots=6`, `failures=3`, `seed=42`, `heartbeat_timeout_s=5.0`, `facility=warehouse-ai-2`) **[FACT]**:

| Metric | Value |
|---|---|
| Failure detection latency (sim) | `0.5 s` |
| Task reassignment latency (sim) | `0.0 s` |
| Task reassignment latency (wall) | `19.9 us` |
| Reservation cleanup time (wall) | `6.8 us` |
| Task completion rate | `100.0 %` (`18/18`) |
| Reassignment success rate | `100.0 %` (`3/3`) |
| Fleet throughput (sim) | `138.76 orders/sim-hour` |
| Fleet throughput (wall) | `1.11 orders/s` |
| Consistency issues / simulator violations | `0` / `0` |

All measurements are single-process software simulations of the coordinator and `FleetSimulator` on `facilities/warehouse_ai2.yaml`; they are not physical robot, Wi-Fi, ROS 2, or Gazebo measurements.
