# Autonomous Order Fulfillment Operations

> Status: **implemented and software-simulated only**. Not physically validated, not safety-rated, and not deployed against a production WMS or hardware fleet. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) and [ORDER_ORCHESTRATION_PHASE7.md](ORDER_ORCHESTRATION_PHASE7.md) for Phase 7 prioritization, DAG task decomposition, and orchestration benchmarking.

## Architecture

The fulfillment layer extends the existing `OrderService`, `TwinEngine`, `FleetCoordinator`, `OrderManagementSystem`, and `InventoryManager` without replacing them:

| Module | Responsibility |
|---|---|
| `src/valtoryn_facility/valtoryn_facility/warehouse_events.py` | Thread-safe domain event bus with bounded history, `event_id` deduplication, isolated handler retries, dead-letter tracking, and `VALID_ORDER_TRANSITIONS`. |
| `src/valtoryn_facility/valtoryn_facility/inventory_ops.py` | `ReservationLedger` providing atomic all-or-nothing stock reservations (`BEGIN IMMEDIATE` when SQLite is attached), idempotent pick commits, cancellation release, consistency checks, and per-node inventory heatmaps. |
| `src/valtoryn_facility/valtoryn_facility/orders_oms.py` | Extended `OrderManagementSystem` with validated status transitions (`CREATED`, `QUEUED`, `VALIDATED`, `PICKING`, `IN_TRANSIT`, `PACKING`, `FULFILLED`, `COMPLETED`, `PARTIAL`, `FAILED`, `CANCELLED`), idempotency keys, fulfillment timing, and multi-criteria filters. |
| `src/valtoryn_facility/valtoryn_facility/packing_stations.py` | Simulated packing stations derived from facility `drop_station` assets with concurrent capacity, priority queues, barcode verification, availability toggling, automatic failover, and utilization metrics. |
| `src/valtoryn_facility/valtoryn_facility/fulfillment_optimizer.py` | Deterministic multi-factor robot scoring (distance, workload, battery headroom, priority, congestion), duplicate-free batch picking, nearest-neighbor + 2-opt stop sequencing, task dependency tracking, and dynamic reassignment selection. |
| `src/valtoryn_facility/valtoryn_facility/slotting.py` | Deterministic ABC velocity classification, configurable storage zone weight/capacity policies, greedy re-slotting minimizing weighted shortest-path distance to outbound packing stations, and an optional custom-scorer hook. |
| `src/valtoryn_facility/valtoryn_facility/fulfillment_pipeline.py` | End-to-end orchestrator attached to `TwinEngine` as `self.fulfillment`, connecting intake, atomic reservation, dispatch, pick commit, packing, failover/reassignment recovery, zone occupancy, and KPI aggregation. |
| `src/valtoryn_facility/valtoryn_facility/fulfillment_scenarios.py` | Eight reproducible software-simulation scenarios covering single/multi-robot fulfillment, high volume, scarce inventory, aisle congestion, robot failure recovery, packing failover, and priority arrival. |

## End-to-End Workflow

1. Order intake validates schema, priority, SKUs, quantities, and facility nodes (`POST /api/v1/v2/fulfillment/orders`).
2. `OrderCreated` and `OrderValidated` events are emitted idempotently.
3. `ReservationLedger.reserve_order` reserves all line SKUs atomically. Insufficient stock returns HTTP `409 INSUFFICIENT_STOCK`, marks the order `FAILED`, and emits `InventoryReservationFailed` and `OrderFailed`.
4. Multi-stop pick order is sequenced with nearest-neighbor + 2-opt when optimization is enabled.
5. Child robot tasks are created with task dependencies and assigned via multi-factor robot scoring over eligible, available, unblocked robots.
6. On robot arrival at pickup, `commit_pick` deducts reserved and physical stock once and emits `PickingCompleted`.
7. On robot delivery completion, the item enters the target `PackingStation` queue (failing over to the least-loaded healthy station if offline).
8. When all line items pass barcode verification and complete packing, the order transitions to `FULFILLED` and emits `OrderFulfilled`.

## Failure Recovery Semantics

- **Insufficient stock:** All-or-nothing reservation rollback; physical stock never goes negative.
- **Robot unavailable / task timeout:** Pending targeted tasks are dynamically reassigned to the highest-scoring eligible robot (`TaskReassigned`).
- **Packing station offline:** Queued deliveries are rerouted to the lowest-load, nearest healthy station (`StationUnavailable`).
- **Order cancellation:** Pending child tasks are cancelled, unpicked stock reservations are released (`InventoryReleased`), and cancelled orders remain cancelled.
- **Barcode mismatch at packing:** Packing job fails verification and transitions the order to `FAILED` (`OrderFailed`).

## HTTP API Routes (under `/api/v1/v2/fulfillment`)

| Method | Path | Scope | Purpose |
|---|---|---|---|
| `GET` | `/fulfillment/metrics` | any authenticated | Live fulfillment KPIs, packing summary, event stats, consistency flag |
| `GET` | `/fulfillment/orders` | any authenticated | Filterable customer orders (`status`, `priority`, `sku`, `zone`, `min_time`, `max_time`) |
| `POST` | `/fulfillment/orders` | `wms`, `operator` | Create, validate, atomically reserve stock, and dispatch an order |
| `POST` | `/fulfillment/orders/{coid}/cancel` | `wms`, `operator` | Cancel order and release unpicked reservations |
| `POST` | `/fulfillment/orders/{coid}/retry` | `wms`, `operator` | Re-reserve stock and retry failed/cancelled line items |
| `GET` | `/fulfillment/reservations` | any authenticated | List stock reservations (`status`, `sku`) |
| `GET` | `/fulfillment/consistency` | any authenticated | Run inventory consistency check |
| `GET` | `/fulfillment/slotting` | any authenticated | Deterministic ABC slotting report |
| `GET` | `/fulfillment/batches` | any authenticated | Pending pick-batching plan |
| `GET` | `/fulfillment/packing` | any authenticated | Packing station queues and utilization |
| `POST` | `/fulfillment/packing/{station_id}/availability` | `operator` | Toggle station online/offline and trigger failover |
| `GET` | `/fulfillment/events` | any authenticated | Recent domain events and retry/dead-letter counters |
| `GET` | `/fulfillment/scenarios` | any authenticated | List reproducible fulfillment scenarios |
| `POST` | `/fulfillment/scenarios/run` | `operator` | Run one fulfillment scenario |
| `GET` | `/fulfillment/zones` | any authenticated | Live robot zone occupancy and inventory heatmap |

## Commands

```bash
# Run fulfillment unit, transaction, recovery, and HTTP API tests
python -m unittest tests.test_fulfillment_ops -v

# List or run all 8 reproducible fulfillment scenarios
python tools/run_fulfillment_scenarios.py --list
python tools/run_fulfillment_scenarios.py --all

# Run the reproducible baseline vs optimized fulfillment benchmark
python tools/benchmark_fulfillment.py --robots 6 --max-ticks 600
```

All benchmark outputs are software-simulation measurements written to `generated/fulfillment_benchmark_report.json` (untracked). They do not describe physical robot, ROS 2, Gazebo, Wi-Fi, or WMS performance.
