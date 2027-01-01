# Phase 7: Autonomous Warehouse Orchestration & Intelligent Order Fulfillment

> **Status:** Implemented, unit-tested, and software-simulated on Windows 11 (Python 3.14.3). Not validated on ROS 2 Jazzy / Gazebo Harmonic on this host, not connected to a production WMS, and **not physically validated**.

## Executive Summary

Phase 7 audits and extends the repository's existing fulfillment stack (`orders_oms.py`, `inventory_ops.py`, `warehouse_events.py`, `packing_stations.py`, `fulfillment_optimizer.py`, `slotting.py`, `fulfillment_pipeline.py`) without duplicating existing components. It adds configurable deadline-aware and starvation-resistant order prioritization (`OrderPriorityEngine`), explicit cycle-checked multi-stage task decomposition (`PICK` -> `TRANSPORT` -> `DELIVER` -> `CONSOLIDATE`), partial-fulfillment and deadline-violation tracking (`OrderOrchestrator`), and a repeatable 4-policy orchestration benchmark (`tools/benchmark_orchestration.py`).

## Repository Audit

Existing fulfillment, inventory, and event components inspected before implementation:

| Component | Path | Existing Capability |
|---|---|---|
| OMS | `src/valtoryn_facility/valtoryn_facility/orders_oms.py` | Multi-item `CustomerOrder`, `PRIORITY_MAP`, validated transitions, idempotency keys, filters |
| Inventory Reservations | `src/valtoryn_facility/valtoryn_facility/inventory_ops.py` | `ReservationLedger`, atomic all-or-nothing stock reservation, commit/release, consistency checks |
| Domain Event Bus | `src/valtoryn_facility/valtoryn_facility/warehouse_events.py` | Thread-safe bounded event bus, deduplication, retries, dead-letter tracking, `VALID_ORDER_TRANSITIONS` |
| Packing Stations | `src/valtoryn_facility/valtoryn_facility/packing_stations.py` | Simulated packing stations with capacity, priority queues, barcode check, failover |
| Fulfillment Optimizer | `src/valtoryn_facility/valtoryn_facility/fulfillment_optimizer.py` | Multi-factor robot scoring, batch picking, NN + 2-opt sequencing, `TaskDependencyTracker` |
| Slotting | `src/valtoryn_facility/valtoryn_facility/slotting.py` | Deterministic ABC velocity classification and greedy re-slotting |
| Pipeline Orchestrator | `src/valtoryn_facility/valtoryn_facility/fulfillment_pipeline.py` | End-to-end intake -> reserve -> dispatch -> pick -> pack -> failover recovery |
| Existing Benchmark & Tests | `tools/benchmark_fulfillment.py`, `tests/test_fulfillment_ops.py` | JSON baseline vs optimized benchmark and unit/API/recovery tests |

**Gaps addressed by Phase 7:** configurable deadline-aware/weighted priority engine with anti-starvation aging, explicit multi-stage DAG task decomposition with cycle validation, partial-fulfillment and deadline-violation tracking, structured order execution timelines, and multi-policy CSV/JSON/Markdown benchmarking.

## Implemented Features

1. **Intelligent Order Prioritization (`order_orchestrator.py`)**: `OrderPriorityEngine` and `PriorityConfig` supporting `fifo`, `priority`, `deadline_aware`, and `weighted` scheduling policies with explainable `PriorityDecision` breakdowns and anti-starvation aging (`starvation_age_s`).
2. **Task Decomposition & DAG Validation (`order_orchestrator.py`)**: `decompose_order(...)` produces explicit `PICK -> TRANSPORT -> DELIVER -> CONSOLIDATE` tasks per order line; `validate_task_dag(...)` rejects missing prerequisite IDs and dependency cycles.
3. **Order Orchestrator (`order_orchestrator.py`)**: Thread-safe `OrderOrchestrator` enforcing idempotent order registration, validated state transitions (`validate_order_transition`), prerequisite enforcement before task assignment, duplicate-assignment prevention, partial fulfillment (`PARTIAL` when shortages exist), deadline-violation detection, cancellation cascading to child tasks, and execution timeline events.
4. **Pipeline Integration (`fulfillment_pipeline.py`)**: Attached `self.orchestrator = OrderOrchestrator()` and `orchestrator_snapshot()` to `FulfillmentPipeline` without duplicating existing reservation or packing logic (keeping the file under the 600-line ratchet).
5. **Benchmarking & CI/CD (`tools/benchmark_orchestration.py`, `.github/scripts/python-checks.sh`)**: Repeatable 4-policy benchmark exporting JSON, CSV, and Markdown, with `--quick` smoke check wired into `.github/scripts/python-checks.sh`.

## Architecture Changes

- Kept `orders_oms.py`, `inventory_ops.py`, `warehouse_events.py`, and `packing_stations.py` unchanged.
- Added `order_orchestrator.py` as a cohesive, pure-Python module integrated into `FulfillmentPipeline`.
- Every Python file in `src/` and `tools/` remains at or under the 600-line limit checked by `tests/test_module_sizes.py`.

## Algorithms

- **Priority Scoring**:
  - `fifo`: ranks strictly by `age_s`.
  - `priority`: ranks by `starvation_boost + priority * 10 + age_tiebreak`.
  - `deadline_aware`: combines deadline slack urgency (`1.5` when overdue, scaled `[0, 1]` inside `deadline_window_s`), priority, age, and starvation boost.
  - `weighted`: weighted blend of urgency, deadline pressure, age, order size, and workload adjusted by blocked-dependency count, with anti-starvation boost once `age_s >= starvation_age_s`.
- **DAG Validation**: DFS three-color cycle detection plus missing-reference checks.
- **Task Dispatch & Duplicate Guard**: Blocks `assign_task` until all `depends_on` tasks are `COMPLETED`, and rejects reassigning an active task ID to a second robot.

## Programming Language Decisions

Selected **Python 3.10+ (standard library)** to match `valtoryn_facility` and integrate directly with `FulfillmentPipeline`, `OrderManagementSystem`, `ReservationLedger`, `unittest`, `ruff`, and `mypy` with zero new runtime dependencies.

## Files Changed

New files:
- `src/valtoryn_facility/valtoryn_facility/order_orchestrator.py`
- `tools/benchmark_orchestration.py`
- `tests/test_order_orchestration.py`
- `docs/engineering/ORDER_ORCHESTRATION_PHASE7.md`

Modified files:
- `src/valtoryn_facility/valtoryn_facility/fulfillment_pipeline.py`
- `.github/scripts/python-checks.sh`
- `docs/engineering/ORDER_FULFILLMENT.md`
- `docs/engineering/IMPLEMENTATION_STATUS.md`

## Testing Results

Executed locally on Windows 11, Python 3.14.3:
- `tests.test_order_orchestration`, `tests.test_fulfillment_ops`, `tests.test_module_sizes`: **20/20 passed** (`OK` in `3.263s`).
- `ruff check` on all Phase 7 new/modified Python files: **All checks passed!**

## CI/CD Status

- Added `python tools/benchmark_orchestration.py --quick` to `.github/scripts/python-checks.sh`.
- Full GitHub Actions CI runs when a PR is opened.

## Benchmark Results

Measured with `python tools/benchmark_orchestration.py --seed 42` on Linux, Python 3.13, on 30 December 2026 (`warehouse_ai2.yaml`, 6 AMRs, 10 orders, `max_ticks=450`, deterministic software simulation):

| Policy | Completed | Avg Time (s) | Throughput (ord/hr) | Avg Delay (s) | Task Rate (%) | Util (%) | Dist (m) | Inv Conflicts | Failed | Deadline Viol |
|---|---|---|---|---|---|---|---|---|---|---|
| `fifo` | 2/10 | 57.00 | 64.00 | 0.00 | 28.6 | 33.3 | 263.2 | 0 | 0 | 0 |
| `priority` | 2/10 | 57.00 | 64.00 | 0.00 | 28.6 | 33.3 | 263.2 | 0 | 0 | 0 |
| `deadline_aware` | 2/10 | 57.00 | 64.00 | 0.00 | 28.6 | 33.3 | 263.2 | 0 | 0 | 0 |
| `weighted` | 2/10 | 57.00 | 64.00 | 0.00 | 28.6 | 33.3 | 263.2 | 0 | 0 | 0 |

> Note: All 4 policies exited with `consistency_ok=true`, `0` failed orders, `0` inventory conflicts, `0` deadline violations, and `0` simulation violations. The four policies give the same result on this 450-tick window. An earlier version of this table showed a difference for `fifo`; it came from unequal starting conditions, which [#562](https://github.com/valtoryn/warehouse-robotics/pull/562) corrected. Larger workloads and longer runs are needed to compare the policies.

## Known Limitations

- Picking and packing steps are simulated abstractions; no physical manipulation, barcode scanner hardware, or production WMS integration is validated.
- Live ROS 2 / Gazebo Harmonic multi-robot fulfillment execution was not run on this Windows host.
- The benchmark's `450`-tick cap stops before all 10 orders finish in this scenario.

## Future Roadmap

- **Phase 8**: Unified live REST/WebSocket control-room view combining Phase 6 energy analytics and Phase 7 DAG orchestration timelines, plus ROS 2 / Gazebo end-to-end validation with physical WMS adapters.
