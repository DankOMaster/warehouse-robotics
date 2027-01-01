# Autonomous Fault Recovery & Self-Healing Fleet

> Status: **implemented and software-simulated only (`E1`)**. Not physically validated and not a certified safety function. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

## Executive Summary

This phase adds a modular fault detection subsystem, an explicit bounded-retry recovery state machine with escalation, and a deterministic 7-scenario fault-injection harness on top of the existing `FleetCoordinator`, `robot_lifecycle.py`, `health_engine.py`, `coordinator_reassignment.py`, and `coordinator_recovery.py` layers.

## Repository Audit

Before adding code, existing subsystems were audited to avoid duplication:
- `robot_lifecycle.py`: `RobotLifecycleState`, `FailureKind`, `VALID_LIFECYCLE_TRANSITIONS`, `ReassignmentEvent`, `FailureRecord`.
- `health_engine.py`, `health_scoring.py`, `health_anomaly.py`, `coordinator_health.py`: health telemetry normalization, ROS 2 `DiagnosticStatusReport` adapter, maintenance lifecycle, and dispatch restrictions.
- `coordinator_reassignment.py` & `coordinator_recovery.py`: heartbeat timeouts, nav failures, stuck detection, stale reservation cleanup, failure-aware task reassignment, and staged recovery hooks.

## Architecture Changes

| File | Responsibility |
|---|---|
| `src/valtoryn_facility/valtoryn_facility/fault_detector.py` | `FaultDetector`, `FaultCategory` (9 categories), `FaultSeverity`, `FaultThresholds` with anti-false-positive debounce, structured `DetectedFault` records, and event-derived MTTD/MTTR/availability metrics. |
| `src/valtoryn_facility/valtoryn_facility/fault_recovery_engine.py` | `AutonomousRecoveryEngine`, explicit `RecoveryState` transition table (`NORMAL -> FAULT_DETECTED -> DEGRADED -> RECOVERY_PENDING -> RECOVERING -> HEALTH_VERIFICATION -> RECOVERED`, plus `RECOVERY_FAILED -> ESCALATION_REQUIRED`), bounded retries with exponential backoff, duplicate-event suppression, delayed-heartbeat rejection, recovery timeout escalation, and checkpoint integration. |
| `src/valtoryn_facility/valtoryn_facility/mission_checkpoint.py` | `MissionStage`, `TaskCheckpoint`, and thread-safe `CheckpointStore` enforcing monotonic versions, preserving pickup/delivery state, requiring explicit reconciliation when a timeout or failure leaves payload state uncertain, and performing atomic ownership handover. |
| `src/valtoryn_facility/valtoryn_facility/recovery_policies.py` | `RecoveryStrategy` (`IMMEDIATE_REASSIGN`, `DELAYED_REASSIGN`, `RETRY_BEFORE_REASSIGN`, `PRIORITY_BASED_REASSIGN`, `LEAST_COST_ELIGIBLE`), `RecoveryPolicyConfig`, `FailureEventDeduplicator`, `DelayedHeartbeatGuard`, and `evaluate_recovery_action`. |
| `src/valtoryn_facility/valtoryn_facility/recovery_service.py` | Service-level facade wired to `GET /api/v1/recovery/status`, `GET /api/v1/recovery/history`, `POST /api/v1/recovery/policy`, and `POST /api/v1/recovery/trigger` (operator scope for writes). |
| `src/valtoryn_facility/valtoryn_facility/robot_lifecycle.py` | Extended with `CHARGING` and `MAINTENANCE` states, `TASK_EXECUTION_TIMEOUT` / `REPEATED_RECOVERY_FAILURE` failure kinds, and `VersionedLifecycleTracker` to reject stale out-of-order state updates. |
| `src/valtoryn_facility/valtoryn_facility/fault_injection.py` | Deterministic 7 base scenarios (`FAULT_SCENARIOS`) plus 10 extended scenarios (`EXTENDED_FAULT_SCENARIOS`) covering disconnect during navigation, delivery failure, stuck corridor, post-pickup timeout reconciliation, chained replacement failure, all candidates unavailable, recovery timeout, delayed heartbeat after failure, simultaneous dual-robot failure, and duplicate failure events. |
| `tests/test_fault_recovery.py` | Unit and fault-injection tests covering debounce suppression, planning failure threshold, invalid transition rejection, bounded retries/backoff/escalation, and all 7 base recovery scenarios. |
| `tests/test_fleet_recovery_system.py` | Unit, integration, concurrency, extended simulation (10 scenarios), and REST API RBAC tests for checkpoints, policies, stale heartbeat guards, duplicate event deduplication, recovery timeouts, and lifecycle extensions. |

## API Endpoints

- `GET /api/v1/recovery/status` — live detector metrics, active workflows, checkpoint summary, reassignment snapshot, and active policy configuration.
- `GET /api/v1/recovery/history?limit=N` — bounded task reassignment history, reassignment events, fault history, workflow history, and ownership consistency issues.
- `POST /api/v1/recovery/policy` (operator scope) — validate and update `RecoveryPolicyConfig` (strategy, heartbeat interval/timeout, comms loss timeout, task timeout, stuck duration, max retries, retry delay, backoff multiplier, reassignment delay, recovery timeout, priority threshold, duplicate event window).
- `POST /api/v1/recovery/trigger` (operator scope) — manually trigger robot recovery (`action="recover_robot"`) or reconcile an uncertain task checkpoint (`action="reconcile_checkpoint"` with `task_id`, `confirmed_node`, `pickup_confirmed`, `dropoff_confirmed`).

## Fault Injection Results (Simulated)

All 7 deterministic scenarios executed via `run_all_fault_scenarios()`:

| Scenario | Outcome | MTTD (s) | MTTR (s) | Post-Recovery Availability |
|---|---|---:|---:|---:|
| `comms_interruption` | recovered | — | 6.0 | 100.0% |
| `navigation_failure` | recovered | 1.0 | 6.0 | 100.0% |
| `unavailable_during_active_task` | recovered | 1.0 | 6.0 | 100.0% |
| `battery_depletion` | recovered | — | 6.0 | 100.0% |
| `robot_stuck` | recovered | 1.0 | 6.0 | 100.0% |
| `coordinator_interruption` | recovered | — | 5.0 | 100.0% |
| `multi_robot_failure` | recovered (both) | 1.0 | 6.0 | 100.0% |

## Testing

```powershell
$env:PYTHONPATH = "$PWD\src\valtoryn_facility;$PWD\src\valtoryn_drive;$PWD\src\valtoryn_lifecycle;$PWD\src\valtoryn_safety"
py -m unittest tests.test_fault_recovery -v
```

Result: **5/5 passed** in `0.294s`.

## Known Limitations

- Simulation-only evidence (`E1`); no physical robot, CAN drive, or ROS 2/Gazebo live recovery run was executed on Windows.
- `comms_interruption`, `battery_depletion`, and `coordinator_interruption` scan-detected faults report `mttd_s: None` because `scan_coordinator` does not carry an explicit fault injection timestamp unless stamped directly.
- Recommended next phase: wire `FaultDetector` and `AutonomousRecoveryEngine` into a `/api/v1/v2/resilience` REST endpoint and the 2D Control Room dashboard, and validate Nav2 abort recovery inside the weekly Gazebo workflow.

See also [ENTERPRISE_OPERATIONS_AND_SLA.md](ENTERPRISE_OPERATIONS_AND_SLA.md) for the unified SLA, incident lifecycle, bounded recovery, notification, and `/api/v1/v2/ops/*` control-room layer built on top of this engine.
