# Intelligent battery and charging scheduling

> **Status:** Implemented, unit-tested, and simulated in software on Windows 11 (Python 3.14.3) and Linux (Python 3.13). Not validated on ROS 2 Jazzy / Gazebo Harmonic runtime on this host and **not physically validated**. Energy and charge-ETA calculations are deterministic software models, not calibrated hardware BMS predictions.

## 1. Architecture and components

The charging scheduling subsystem extends the existing coordinator charging mixin, facility map `charging_station` assets, and software simulator without creating a duplicate telemetry service:

- **`battery_energy.py`**:
  - `BatteryChargeState`: `IDLE`, `CHARGING`, `DISCHARGING`, `LOW_BATTERY`, `CRITICAL_BATTERY`, `FULLY_CHARGED`, `UNKNOWN`.
  - `BatteryConfig`: configurable thresholds (`critical_threshold`, `low_threshold`, `charge_resume`, `full_threshold`, `emergency_reserve`), `battery_range_m`, `loaded_factor`, `idle_drain_per_s`, `task_overhead_soc`, `stale_after_s`, `avoid_cycle_margin`, `enforce_energy_checks`, and `allow_emergency_reassignment`.
  - `BatteryMonitor` & `RobotBatteryRecord`: tracks SoC, optional state of health (empty unless a source reports it), cumulative energy consumed/charged, staleness, validity, and `eta_full_s`. Missing, stale, or invalid readings become `UNKNOWN`/`valid=False` without fabricating healthy values.
  - `estimate_energy_for_route(...)`: deterministic check summing empty transit energy, loaded task energy, task overhead, idle drain during route duration, nearest healthy charging-station return energy, and `emergency_reserve`.
- **`charging_scheduler.py`**:
  - `ChargingStationStatus`: `AVAILABLE`, `RESERVED`, `OCCUPIED`, `FAULTED`, `OFFLINE`.
  - `ChargingSchedulerConfig`: configurable `max_stations`, `reservation_ttl_s`, `default_charge_rate`, scoring weights (`distance_weight`, `battery_weight`, `queue_weight`, `priority_weight`), and `max_queue_per_station`.
  - `ChargingScheduler`: auto-discovers `charging_station` assets from `FacilityMap`, enforces exclusive single-robot reservations per station, expires reservations that no charge task backs, manages priority-aware queues (`critical` jumps ahead, then priority, lowest SoC, FIFO), handles station failure/failover and recovery, and persists via `to_dict()` / `load_dict()`.
- **`battery_profiles.py`**: per-model `RobotBatteryProfile`, `BatteryProfileRegistry` (`standard_amr`, `heavy_deck_amr`, `compact_runner`), deterministic CC/CV taper charge curve (`compute_cc_cv_charge_step`, `estimate_charge_time_s`), remaining runtime estimator, and opportunity partial-charge target helper (`evaluate_partial_charge_target`).
- **`energy_scenarios.py`**: 11 reproducible seeded simulation scenarios covering low battery during mission, energy-infeasible mission rejection, charger contention, station failure/recovery, queueing, interrupted charging, return from charging, congestion partial charge, high workload, mixed robot battery profiles, and energy-aware task reassignment.
- **`coordinator_charging.py` (`ChargingMixin`) & `charging_service.py`**: integrates `BatteryMonitor` and `ChargingScheduler` into `FleetCoordinator`, `state_io.py`, `sim.py`, and the HTTP API (keeping `order_commands.py` unchanged), including `GET /api/v1/charging/profiles`, `POST /api/v1/charging/estimate`, and operator-scoped `POST /api/v1/charging/policy`.

## 2. Battery workflow and scheduling algorithm

1. **Monitoring:** `consume_distance(..., carrying=...)`, `set_battery(...)`, and `tick(...)` update `BatteryMonitor` while preserving strict `[0, 1]` finite validation.
2. **Station selection:** when a robot needs charging, `select_station(...)` scores healthy reachable stations by:
   `distance_weight * min(4, duration / distance_scale_s) + queue_weight * queue_cost - battery_weight * (1 - soc) - priority_weight * clamped_prio_bonus`.
3. **Reservation & queueing:** free stations are reserved atomically; if all healthy stations are busy, the robot is queued behind the best busy station without duplicating queue events, and `critical` robots jump ahead.
4. **Task-aware energy gating:** when `enforce_energy_checks=True`:
   - `assign_pending(...)` skips robots lacking energy for transit + loaded task + nearest charger return + `emergency_reserve`.
   - Robots sitting idle above `low_threshold` that were blocked from a pending order due to energy are tracked in `_energy_blocked_robots` and proactively scheduled to charge so the fleet does not deadlock in `[low_threshold, required_soc)`.
   - Active robots with sufficient energy are allowed to finish safely; if a robot drops to `critical_threshold` with insufficient remaining energy and `allow_emergency_reassignment=True`, its order is safely reassigned via `mark_robot_unavailable(..., "LOW_BATTERY_EMERGENCY")`. The robot keeps the lane it stands on until its position is confirmed.
5. **Failure & recovery:** a robot that is driving to a station keeps the station and its lanes for the whole drive. If the station fails meanwhile, the robot finishes the drive, does not dock, and is sent to another station. `fail_charging_station(...)` moves docked robots to another station and queued robots to `waiting_queue`; `recover_charging_station(...)` restores a faulted station and dispatches waiting robots, and changes nothing for a working one. `expire_reservations(t)` releases only reservations without a charge task.

## 3. Configuration options

Key `FleetCoordinator` constructor options (energy checks are off by default; simulated robots now use 1.35 times more energy per metre while carrying a load):

| Option | Default | Purpose |
|---|---|---|
| `battery_config` | Derived from `charge_threshold` / `charge_resume` / `battery_range_m` | When given, it replaces those three arguments. Thresholds, loaded factor, emergency reserve, staleness, energy enforcement |
| `charging_config` | `ChargingSchedulerConfig()` | `max_stations`, `reservation_ttl_s`, station scoring weights, queue cap |
| `enforce_energy_checks` | `False` | Enables pre-dispatch energy checks, proactive opportunity charging, and emergency reassignment |
| `allow_emergency_reassignment` | `True` | Reassigns active order when a robot drops below `critical_threshold` without enough energy to finish |

## 4. API endpoints and dashboard

- `GET /api/v1/charging`: fleet battery states, station occupancy, queues, low/critical alerts, and ETA to full.
- `POST /api/v1/charging/stations` (`operator` / `admin`): `register`, `fail`, or `recover` a charging station.
- `POST /api/v1/charging/schedule` (`operator` / `admin`): runs `evaluate_charging_and_energy(t)` immediately.
- **Fleet Control Room (`/dashboard`, `Battery & Charging` tab):** displays free/occupied/reserved/faulted station KPIs, low/critical alerts, per-robot SoC/SoH/state/ETA cards, and station occupancy cards with queue lists and operator fault/recover controls.

## 5. Simulation and testing instructions

Run without ROS 2 on Python 3.10+ (use `py` on Windows):

```bash
python -m unittest tests.test_charging_scheduler tests.test_battery_telemetry
python tools/benchmark_charging.py
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6
```

`tests/test_charging_scheduler.py` covers battery state classification and totals, missing/stale/invalid data handling, predictive energy estimation, station selection/conflict prevention/expiry/priority queueing, station failure and recovery, low-battery task exclusion and emergency reassignment, multi-robot simulation on `warehouse_ai2.yaml` with 2 stations and 4 robots, persistence round-trip, and API/RBAC enforcement.

## 6. Simulation benchmark result

Measured with `python tools/benchmark_charging.py` on Linux, Python 3.13 (2026-12-28), `warehouse_ai2.yaml`, `battery_range_m=160.0`, initial SoC `0.34`/`0.44`: `[FACT]`

| Metric | Value | Tag |
|---|---|---|
| Robots / configured stations | `4` / `2` | `[FACT]` |
| Orders submitted / completed | `8` / `8` (`converged=true`, `violations=[]`) | `[FACT]` |
| Simulated time | `377.0 s` | `[FACT]` |
| Charging sessions completed | `11` | `[FACT]` |
| Final robot SoCs | `amr_01: 47.7%`, `amr_02: 82.6%`, `amr_03: 82.7%`, `amr_04: 82.0%` | `[FACT]` |

## 7. Limitations and future work

- See [ENERGY_MANAGEMENT_PHASE6.md](ENERGY_MANAGEMENT_PHASE6.md) for Phase 6 extensions (autonomous charging decision engine, `QueuePolicy` + anti-starvation aging, energy-aware Dijkstra routing, fleet energy analytics, dashboard KPIs, and repeatable multi-policy benchmarking).
- Uses a linear distance/load energy model rather than a physics-based powertrain, thermal, or battery cell impedance (BMS) model; not validated on physical hardware or Gazebo battery plugins.
- Does not model partial-charge opportunity windows against multi-order horizons (for example, charging only to the exact SoC needed for an urgent order when `required_soc > charge_resume`).
- Station charge rate is modeled as constant rather than CC/CV taper above ~80% SoC.
- Live VDA 5050 charging action negotiation with external chargers and hardware fault relays is not implemented.
