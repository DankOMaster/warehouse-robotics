# Fleet-scale and multi-site readiness

> **Status:** Software-simulated multi-site config model, deterministic fleet-scale checks (`E1`, tested up to **12 robots** in Python simulation), and interoperability matrix (`E0`/`E1`/`L0`/`NONE`). Gazebo physics simulation stays at **2–3 robots** in the weekly Simulation workflow (not per-PR). **No physical multi-site deployment, no physical fleet validation, no live third-party VDA 5050 master test, and no safety certification exist.**
> **Related:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [VDA5050_LIVE_INTEROP.md](VDA5050_LIVE_INTEROP.md), [FACILITY_AND_FLEET_LAYER.md](../architecture/FACILITY_AND_FLEET_LAYER.md), [PRODUCTION_HARDENING.md](PRODUCTION_HARDENING.md), [SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md), [ADR-017](../architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-017--consolidated-operator-ui-shell-python-312-floor-and-language-boundary).

## 1. Fleet scale: measured software-simulation envelope (`E1`)

Target fleet-size boundary strictly reflects what was actually simulated and measured — **never** extrapolate beyond tested sizes:

| Tier | Fleet size | Environment | Status |
|---|---|---|---|
| Python software coordinator sim (`tools/run_fleet_scale_check.py`) | **6 and 12 robots** (`warehouse_ai2.yaml`) | Deterministic `FleetCoordinator` / `FleetSimulator` (`E1`, no physics) | **Passed** (0 hard violations, 100% completion) |
| Gazebo Harmonic physics sim (`tools/run_multi_robot_check.py`, `tools/run_3robot_gazebo_check.py`) | **2–3 robots** | Weekly Simulation workflow (`.github/workflows/simulation.yml`, not per-PR) | **Simulated** (3-robot check passed 5/7 live runs on 2-wheel base) |
| Physical fleet (`E3`/`E4`) | **0 robots** | Hardware / site pilot | **Untested** (blocked on `#18`–`#23`) |

Measured baseline from `python tools/run_fleet_scale_check.py --fleet-sizes 6,12 --orders-per-robot 2` on Windows / Python 3.14.3 (commit based on `ac1e284`, after snapshotting `FacilityMap._zone_state()` once per `search_route()` call and excluding paused robots from new dispatch `#278`):

| Scenario | Facility | Robots | Orders | Peak active | Sim time | Wall time | Tick p50 / p95 / p99 | `SLO-FC-01` (20 ms `[REC]`) | Yield egress ticks | Hard violations | Result |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| `fleet_scale` (`dt=0.5s`, dl every tick) | `warehouse_ai2.yaml` | 6 | 12 | 4 | 345.5 s | 7.13 s | 8.12 / 25.92 / 35.69 ms | **Over target** | 22 | 0 | **Pass** |
| `fleet_scale` (`dt=0.5s`, dl every 4 ticks) | `warehouse_ai2.yaml` | 12 | 24 | 6 | 620.5 s | 40.09 s | 32.25 / 63.26 / 105.66 ms | **Over target** | 78 | 0 | **Pass** |
| `reservation_contention` (`dt=0.25s`) | `warehouse_ref.yaml` | 4 | 4 | 2 | 38.0 s | — | — | n/a | 0 | 0 | **Pass** (queuing observed) |
| `charging_at_scale` (`dt=0.5s`, 4 bays) | `warehouse_ai2.yaml` | 8 | 6 | — | 199.0 s | — | — | n/a | 39 | 0 | **Pass** (6 charge cycles, peak 3 charging, 0 bay conflicts, 0 low-battery dispatches) |
| `degraded_coordinator` | `warehouse_ref.yaml` | 2 | 2 | — | — | — | — | n/a | 0 | 0 | **Pass** (7/7 checks) |

### Key findings and limits

- **`SLO-FC-01` latency trigger already crossed:** even after a ~5× speedup from snapshotting `_zone_state()` inside `search_route()`, `tick_p99_ms` reaches 35.7 ms at 6 robots and 105.7 ms at 12 robots on the measured dev host. That exceeds the `[REC]` `20.0 ms` `SLO-FC-01` threshold before reaching ADR-017's 30-AMR benchmark target (`#260`). The primary remaining hotspot is repeated `shortest_path()` calls across `assign_pending()`, `_record_order_blockers()`, and `resolve_deadlocks()`.
- **18+ and 30-AMR runs:** not yet run to completion in CI; do not claim fleet-scale capability beyond **12 robots** in software simulation.
- **Transient yield-egress overlap:** `FleetCoordinator._try_reserve_yield()` intentionally allows a yielding robot to keep its starting node `node_ids[0]` while vacating an incoming reservation owned by another robot (`node_owner` stays single-owner and `edge_owner` stays strictly disjoint). `run_fleet_scale_check.py` reports these ticks explicitly as `yield_egress_overlap_ticks` rather than hiding them.
- **Whole-route reservations:** intentionally conservative baseline (`#331`/`#332`/`#333`/`#348` track windowed reservations). On `warehouse_ai2.yaml`, 12 robots peak at 6 concurrent active routes.
- **Paused robots (`#278`):** `select_robot()` now accepts `paused` (passed by `FleetCoordinator.assign_pending()`), excluding paused robots from new dispatch with a retryable `PAUSED` denial.
- **Degraded-coordinator behavior:** verified at software level for paused exclusion, offline store-and-forward completion waiting for reconnect, clean reconnect reconciliation, ambiguous-outcome hold retaining robot/corridor reservation, and honest `unreported_robots` reporting in `queue_wait_estimate()`. Multi-host coordinator failover/replication is **not** implemented.
- **Weekly Gazebo boundary:** `.github/workflows/simulation.yml` remains weekly and on-demand only; live Gazebo multi-robot runs never block PR merges.

Known scaling gaps still open: `#260` (coordinator step cost with queued orders), `#330` (queue policy when fleet busy), `#331`/`#332`/`#333`/`#348` (moving reservation window design and comparison), and `ADR-017` revisit at 30 AMRs (`python tools/benchmark_fleet.py --report generated/bench.json`).

## 2. Multi-site configuration and deployment model (`E0`)

Machine-readable schema: [`schemas/multi-site.schema.json`](../../schemas/multi-site.schema.json). Demo two-site fixture: [`config/sites/multi-site-demo.yaml`](../../config/sites/multi-site-demo.yaml) (`site_alpha` with Config A on `warehouse_ref.yaml`, `site_beta` with Config B on `warehouse_ai2.yaml`, 6 robots total). Generator and isolation validator: `tools/gen_multi_site.py`.

```bash
python tools/gen_multi_site.py config/sites/multi-site-demo.yaml --validate-only
python tools/gen_multi_site.py config/sites/multi-site-demo.yaml --out-dir generated/sites
```

Enforced cross-site isolation invariants (fail closed on violation):

| Concern | Isolation / ownership rule | Validation |
|---|---|---|
| Site identity & data ownership | Unique `site_id` and per-site `data_owner` | Schema + `gen_multi_site.py` |
| Facility graph & layout | Per-site `facility_ref` passing `FacilityMap.validate()`, optional pinned `facility_map_version` | `gen_multi_site.py` |
| Charging bays | Unique `charging_bays` per site, each present with `node_type == "charging"` | Schema + `gen_multi_site.py` |
| Network & VDA 5050 namespaces | Unique `mqtt_namespace` (`vda5050/v3/{manufacturer}/{site}`), unique `api_bind`, unique `coordinator.port`, disjoint API/coordinator ports | `gen_multi_site.py` |
| TLS & WMS endpoints | Unique `wms_endpoint`; `tls_enabled: true` requires `mqtts://` and `https://` | `gen_multi_site.py` |
| Credentials & secrets | `shared_credentials_allowed: false`; per-site `token_env_var` emitted (no secret values) | Generated `site_manifest.json` / `gateway_config.json` |
| Fleets & spawn positions | Globally unique `robot_id` across sites, unique `start_node` per site, each `config_ref` passes `check_config.py` (C1/C2) | `gen_multi_site.py` |
| Battery thresholds | `0.0 <= min_battery <= charge_threshold < charge_resume <= 1.0` | `gen_multi_site.py` |
| Storage & coordinator partitions | Per-site `coordinator_id`, `gateway_id`, `state_file`, `audit_log_file`, `telemetry_db` | Generated `site_manifest.json` |

Generated bundles are static configuration artifacts (**`E0`**) with `production_approved: false`, `safety_certified: false`, and `live_master_validated: false`. **No multi-site physical deployment exists.**

## 3. VDA 5050 gateway interoperability

- Automated CI evidence: unit tests (`E0`) plus a digest-pinned Eclipse Mosquitto 2 broker round-trip (`E1`, `tools/mosquitto_smoke_check.py`, `tests.test_vda_mqtt_live`).
- **Live third-party fleet master:** **`BLOCKED-HW/LIVE` — Untested.** No independent master is available in CI or in the current environment. See [VDA5050_LIVE_INTEROP.md](VDA5050_LIVE_INTEROP.md) for the repeatable live-test procedure and open conformance gaps (`#256`, `#259`, `#322`, `#323`, `#329`, `#347`, `#363`).
- Treat VDA 5050 as an optional external gateway — never as the internal architecture (`FR-F2`).

## 4. Interoperability matrix

Machine-readable source of truth: [`config/interop/interoperability-matrix.yaml`](../../config/interop/interoperability-matrix.yaml) (schema: [`schemas/interoperability-matrix.schema.json`](../../schemas/interoperability-matrix.schema.json)), checked by `tests/test_multi_site_and_fleet_scale.py` (verifies every `artifact` path exists and no cell claims `E2`–`E4` or `L1`–`L4`).

| Subject | C1/C2 config | URDF gen | Launch/Nav2 gen | Gazebo 1-robot | Gazebo multi-robot | Multi-site cfg | Multi-site phys | Fleet-scale sim | Mosquitto (`E1`) | Live VDA master | CiA 402 bench | Physical E3/E4 | Safety |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `config_a:ref-amr-diff-v1` | tested (`E0`) | tested (`E0`) | tested (`E0`) | sim (`E1`) | sim (`E1`) | tested (`E0`) | untested (`NONE`) | sim (`E1`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | sim (`L0`) |
| `config_b:ref-amr-diff-v2-dual-lidar` | tested (`E0`) | tested (`E0`) | partial (`E0`) | untested (`NONE`) | untested (`NONE`) | tested (`E0`) | untested (`NONE`) | sim (`E1`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | sim (`L0`) |
| `config_c:ref-amr-diff-v3-heavy-deck` | tested (`E0`) | tested (`E0`) | partial (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | sim (`E1`, kinematics only) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `module:com.valtoryn.payload.deck_adapter` | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `module:com.valtoryn.payload.tote_carrier_ref` | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `module:com.valtoryn.chassis.differential` | tested (`E0`) | tested (`E0`) | tested (`E0`) | sim (`E1`) | sim (`E1`) | tested (`E0`) | untested (`NONE`) | sim (`E1`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `module:com.valtoryn.compute.jetson_orin` | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `module:com.valtoryn.sensor.lidar_2d` | tested (`E0`) | tested (`E0`) | partial (`E0`) | sim (`E1`) | sim (`E1`) | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `plugin:valtoryn_diff_drive/DiffDriveHardware` | untested (`NONE`) | tested (`E0`) | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `plugin:valtoryn_task_bt/DockRobotStub+PayloadStubs` | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |
| `gateway:vda5050_mqtt` | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | tested (`E0`) | untested (`NONE`) | untested (`NONE`) | tested (`E1`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) | untested (`NONE`) |

Notes:

- `config_b` and `module:com.valtoryn.sensor.lidar_2d` launch/Nav2 generation is `partial` (`E0`) because `gen_launch.py` does not yet wire `/scan_rear` into the Nav2 costmap.
- `mosquitto_smoke_check.py` exercises logical fleet robots (`amr_01`), so `vda5050_mosquitto_broker` is marked `tested` (`E1`) on `gateway:vda5050_mqtt` and `untested` (`NONE`) on the hardware robot configs.
- `plugin:valtoryn_diff_drive/DiffDriveHardware` is build-tested in Jazzy CI with mock/virtual daemon tests; Gazebo uses `gz_ros2_control/GazeboSimSystem`.
- `plugin:valtoryn_task_bt/DockRobotStub+PayloadStubs` stay intentionally fail-closed (`NONE`).

## 5. Remaining hardware-only, live-external, and certification-only items

- Physical CAN bench validation of `PhysicalCiA402Drive` / `SocketCanBus` (`#18`), real IMU / Allan variance (`#19`), and independent physical safety channel (`#20`).
- Physical E3 vehicle validation (`#21`), E4 operating-site pilot (`#22`), and measured F-dimension thresholds (`#23`).
- Live third-party VDA 5050 fleet-master interoperability (`#259` / `#347`) and conformance gaps (`#256`, `#322`, `#323`, `#329`, `#363`).
- Multi-host coordinator HA/failover, database persistence, secret rotation, and live multi-site physical deployment.
- Certified safety hardware (`L1`–`L4`), formal risk assessment (`ISO 12100` / `ISO 3691-4` / `ISO 13849-1`), and external qualified conformity assessment (`SAFETY_CERTIFICATION_TRACK.md`).
