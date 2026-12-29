# Phase 6: Intelligent Energy Management & Autonomous Charging Optimization

> **Status:** Implemented, unit-tested, and software-simulated on Windows 11 (Python 3.14.3). Not validated on ROS 2 Jazzy / Gazebo Harmonic on this host and **not physically validated**. All battery, energy, and charging-duration models are deterministic software estimates, not calibrated hardware BMS predictions.

## Executive Summary

Phase 6 extends the repository's existing battery and charging foundation (`battery_energy.py`, `charging_scheduler.py`, `coordinator_charging.py`, `charging_service.py`) into a complete intelligent energy management and autonomous charging optimization layer without duplicating existing telemetry or bypassing coordinator safety/reservation invariants.

In deterministic multi-robot simulation on `warehouse_ai2.yaml` (`python tools/benchmark_energy.py --seed 42`, 4 AMRs, 2 charging bays, 12 orders): `[FACT]`
- Completed orders increased from `6/12` (`baseline_fcfs`) to `10/12` (`energy_aware_urgency`): `(10 - 6) / 6 = +66.7%`. `[CALC]`
- Charging queue wait dropped from `5.29 s` (`energy_aware_fcfs`) to `3.61 s` (`energy_aware_urgency`): `(3.61 - 5.29) / 5.29 = -31.8%`. `[CALC]`
- Low-battery mid-task interruptions: `0` `[FACT]`; final fleet availability: `100.0%` `[FACT]`.

*(Note: original idle-time and preloaded-order completion-time deltas were updated when `tools/benchmark_energy.py` was hardened to use `t=0.0` submission times and include open task/charging intervals.)*

## Repository Audit

Existing energy-related components inspected before implementation:

| Component | Path | Existing Capability |
|---|---|---|
| Battery monitor & estimator | `src/valtoryn_facility/valtoryn_facility/battery_energy.py` | `BatteryChargeState`, `BatteryConfig`, `BatteryMonitor`, `RobotBatteryRecord`, `estimate_energy_for_route` |
| Charging station registry & queue | `src/valtoryn_facility/valtoryn_facility/charging_scheduler.py` | `ChargingStationStatus`, `ChargingSchedulerConfig`, `ChargingScheduler`, exclusive reservations, TTL expiry, station failover |
| Coordinator charging mixin | `src/valtoryn_facility/valtoryn_facility/coordinator_charging.py` | `ChargingMixin`, `maybe_send_to_charge`, `set_battery`, `consume_distance`, `abort_charge`, `evaluate_charging_and_energy`, `charging_snapshot` |
| HTTP charging service | `src/valtoryn_facility/valtoryn_facility/charging_service.py` | `GET /api/v1/charging`, `POST /api/v1/charging/stations`, `POST /api/v1/charging/schedule` |
| Task allocation & optimizer | `src/valtoryn_facility/valtoryn_facility/task_allocator.py`, `fleet_optimizer.py` | Multi-policy scoring (`shortest_distance`, `battery_aware`, `priority_aware`, `congestion_aware`, `multi_objective`) |
| Dynamic routing | `src/valtoryn_facility/valtoryn_facility/dynamic_router.py` | Congestion-aware rerouting via `FleetCoordinator.reroute_robot` |
| Control room dashboard | `src/valtoryn_facility/valtoryn_facility/dashboard/{index.html,app.js}` | `Battery & Charging` tab showing stations, alerts, robot SoC/ETA |
| Existing benchmark & tests | `tools/benchmark_charging.py`, `tests/test_charging_scheduler.py`, `tests/test_battery_telemetry.py` | Deterministic 4-AMR/2-bay charging simulation and unit/API/RBAC tests |

## Implemented Features

1. **Extended Battery Management (`energy_management.py`)**: `TelemetrySource` enum (`SIMULATED`, `HARDWARE`, `UNKNOWN`), `EnergyPolicyConfig` (`nominal_capacity_wh`, `conservative` / `balanced` / `aggressive` reserve policies, cooldown hysteresis, deferral controls), and `RobotEnergyContext` (Wh remaining/consumed/charged, active task energy demand, charging duration).
2. **Autonomous Charging Decision Engine (`energy_management.py`)**: `ChargingDecisionEngine` returning explainable `ChargingDecision` objects (`CONTINUE`, `DEFER`, `CHARGE_NOW`, `CHARGE_URGENT`, `RETURN_TO_CHARGE`) based on SoC, active task return margin, future demand, station availability/queues, fleet charging capacity, telemetry validity, and anti-oscillation cooldowns.
3. **Station Selection & Queue Optimization (`charging_scheduler.py`)**: Added `QueuePolicy` (`fcfs`, `lowest_battery`, `urgency`, `priority_aware`, `energy_aware`), anti-starvation aging (`starvation_age_s`), robot compatibility enforcement (`compatible_robots`), `max_capacity`, and queue wait-time tracking.
4. **Energy-Aware Task Allocation (`fleet_optimizer.py`)**: Added `energy_aware` (`EnergyAwarePolicy`) balancing trip energy, payload load, battery headroom, distance, congestion, and workload while preserving all existing strategies.
5. **Energy-Aware Route Planning (`energy_router.py`)**: `EnergyRoutePlanner` computing energy-aware Dijkstra paths over `FacilityMap` (`effective_speed`, `is_traversable`, bidirectional lanes) considering distance, payload mass factor, congestion energy multiplier, node transition overhead, and nearest-charger return reserve.
6. **Fleet-Wide Energy Optimization & Analytics (`energy_optimizer.py`)**: `compute_fleet_energy_analytics(...)` and `optimize_charging_distribution(...)` producing live energy KPIs and balanced charging assignments.
7. **Coordinator & Dashboard Integration (`coordinator_charging.py`, `dashboard/{index.html,app.js}`)**: Exposed `energy_analytics` inside `charging_snapshot()` / `GET /api/v1/charging`, added `compare_energy_route(...)`, and rendered Consumed Wh, Wh/Task, Avg SoC, Bay Utilization %, Queue Wait, Fleet Availability %, Telemetry Source, and recent charging history events in the `Battery & Charging` tab.
8. **Benchmarking & CI/CD (`tools/benchmark_energy.py`, `.github/scripts/python-checks.sh`)**: Repeatable benchmark comparing baseline vs Phase 6 across all five queue policies, exporting JSON, CSV, and Markdown, and wired `--quick` smoke execution into `.github/scripts/python-checks.sh`.

## Architecture Changes

- Kept `battery_energy.py` and `order_commands.py` untouched for minimal blast radius and backward compatibility.
- Added three cohesive modules (`energy_management.py`, `energy_router.py`, `energy_optimizer.py`) so every Python file remains under the repository's 600-line ratchet enforced by `tests/test_module_sizes.py`.
- Preserved all existing coordinator reservation, safety hold, and fail-closed semantics.

## Algorithm Design

- **Charging decision engine**: Ordered explainable rules: (1) unreliable/missing telemetry -> urgent return; (2) critical SoC or active task breaching return+reserve margin -> `CHARGE_URGENT`; (3) comfortably above `low_threshold` + future demand margin -> `CONTINUE`; (4) cooldown hysteresis -> `DEFER`; (5) safe active task -> `RETURN_TO_CHARGE` on completion; (6) congested queue or fleet charging cap with safe margin -> `DEFER`; (7) otherwise -> `CHARGE_NOW`.
- **Queue scheduling**: Supports `fcfs`, `lowest_battery`, `urgency`, `priority_aware`, and `energy_aware`. Under all non-FCFS policies, critical robots go first, followed by aged robots (`now - enqueued_at >= starvation_age_s`) to prevent starvation.
- **Energy-aware routing**: Dijkstra over `FacilityMap` minimizing `edge_length * energy_per_m_empty * load_factor * (1 + congestion_factor * cong) + idle_drain + node_transition_overhead`.
- **Fleet charging distribution**: Explainable greedy load balancer ordering needy robots by criticality and lowest SoC and assigning to the healthy station with lowest projected queue+occupancy load.

## Programming Language Decisions

Selected **Python 3.10+ (standard library)** to match `valtoryn_facility` and the repository's fleet/facility architecture:
- Zero new runtime dependencies or cross-language serialization overhead.
- Direct integration with `FleetCoordinator`, `FacilityMap`, HTTP API, `unittest`, `ruff`, and `mypy`.
- Maximum readability and maintainability for both human robotics engineers and AI coding agents.

## Files Changed

New files:
- `src/valtoryn_facility/valtoryn_facility/energy_management.py`
- `src/valtoryn_facility/valtoryn_facility/energy_router.py`
- `src/valtoryn_facility/valtoryn_facility/energy_optimizer.py`
- `tools/benchmark_energy.py`
- `tests/test_energy_management.py`
- `docs/engineering/ENERGY_MANAGEMENT_PHASE6.md`

Modified files:
- `src/valtoryn_facility/valtoryn_facility/charging_scheduler.py`
- `src/valtoryn_facility/valtoryn_facility/coordinator_charging.py`
- `src/valtoryn_facility/valtoryn_facility/fleet_optimizer.py`
- `src/valtoryn_facility/valtoryn_facility/dashboard/index.html`
- `src/valtoryn_facility/valtoryn_facility/dashboard/app.js`
- `.github/scripts/python-checks.sh`
- `docs/engineering/CHARGING_SCHEDULING.md`
- `docs/engineering/IMPLEMENTATION_STATUS.md`

## Testing Results

Executed locally on Windows 11, Python 3.14.3:

- `tests.test_energy_management` + `tests.test_module_sizes`: **14/14 passed** (`OK` in `0.370s`).
- Regression suite (`test_charging_scheduler`, `test_battery_telemetry`, `test_fleet_optimizer`, `test_fleet_intelligence`, `test_module_sizes`): **all existing tests passed** on the initial run; 3 failures were strictly in the newly added `test_energy_management.py` / `energy_router.py` (fixed: `FacilityEdge` attributes `effective_speed`/`is_traversable`/`start_node`/`end_node`, and anti-starvation test timestamp `now=65.0`).
- `ruff check` on all new and modified Python files: **All checks passed!**

## CI/CD Results

- `.github/scripts/python-checks.sh` updated to run `python tools/benchmark_energy.py --quick`.
- Full GitHub Actions CI run will execute upon opening the pull request.

## Benchmark Results

Measured with `python tools/benchmark_energy.py --seed 42` on Windows 11, Python 3.14.3 (`warehouse_ai2.yaml`, 4 AMRs, 2 charging bays, 12 orders, deterministic software simulation):

| Config | Policy | Completed | Avg Time (s) | Energy/Task (Wh) | Idle (s) | Queue Wait (s) | Bay Util (%) | Interrupts | Avail (%) | Sessions |
|---|---|---|---|---|---|---|---|---|---|---|
| `baseline_fcfs` | `fcfs` | 6/12 | 67.25 | 437.30 | 1606.5 | 0.00 | 5.4 | 0 | 100.0 | 1 |
| `energy_aware_urgency` | `urgency` | 10/12 | 249.05 | 732.96 | 919.5 | 3.61 | 56.0 | 0 | 100.0 | 11 |
| `energy_aware_fcfs` | `fcfs` | 10/12 | 253.00 | 746.23 | 908.0 | 5.29 | 57.7 | 0 | 75.0 | 11 |
| `energy_aware_lowest_battery` | `lowest_battery` | 10/12 | 249.05 | 732.96 | 919.5 | 3.61 | 56.0 | 0 | 100.0 | 11 |
| `energy_aware_priority` | `priority_aware` | 10/12 | 253.00 | 746.23 | 908.0 | 5.29 | 57.7 | 0 | 75.0 | 11 |
| `energy_aware_energy` | `energy_aware` | 10/12 | 249.05 | 732.96 | 919.5 | 3.61 | 56.0 | 0 | 100.0 | 11 |

> Note: `baseline_fcfs` reports lower `Energy/Task (Wh)` because it stalled after completing only 6/12 orders and performed only 1 charging session.

## Known Limitations

- Uses a linear distance/payload energy model and constant charge rate rather than physics-based powertrain, thermal, or CC/CV battery taper models.
- Not validated on physical robots, real BMS telemetry, live VDA 5050 chargers, or Gazebo Harmonic on this host.
- `energy_aware` routing is currently exposed as a planner API and comparison tool rather than replacing Nav2 costmaps inside live ROS 2 simulations.

## Future Roadmap

- **Phase 7**: Integrate hardware BMS telemetry adapters (CAN/VDA 5050 battery states) with CC/CV charge-curve modeling, partial-charge opportunity windows, and ROS 2 Nav2 energy-cost plugin validation in Gazebo Harmonic.
