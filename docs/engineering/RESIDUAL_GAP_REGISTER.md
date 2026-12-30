# Residual gap register (pre-`v1.0` scope boundary)

> **Status:** Authoritative register of every deferred, open, or blocked item remaining outside `v1.0` software-only scope. No item below may be claimed complete until its blocking dependency resolves with traceable evidence.
> **Related:** [ROADMAP.md](../../ROADMAP.md), [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md#groundwork-for-later-phases) (which step closes which gap), [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [V1_RELEASE_CRITERIA.md](V1_RELEASE_CRITERIA.md).

## 1. Gap register

| ID | Item | Issue / ref | Blocking class | Outside `v1.0` SW scope? | Exact missing dependency |
|---|---|---|---|---|---|
| `GAP-01` | Physical CAN bench validation of `PhysicalCiA402Drive` / `SocketCanBus` | `#18` | `hardware` | Yes | Real CiA 402 drive, EDS, SocketCAN adapter, bench power, `E2` run |
| `GAP-02` | Physical IMU driver integration & Allan-variance measurement | `#19` | `hardware` | Yes | Real IMU sensor, rigid mount, logged `E2` calibration run |
| `GAP-03` | Independent physical safety domain, scanner, E-stop, STO, brake, HA-6 | `#20` | `hardware` | Yes | Certified safety controller, IEC 61496-3 scanner, hardwired E-stop, brake |
| `GAP-04` | Physical E3 vehicle validation (ground truth, payload, floor series) | `#21` | `hardware` | Yes | Built physical vehicle, ground-truth rig, ≥5 repeats per condition |
| `GAP-05` | Physical E4 operating-site pilot | `#22` | `hardware` | Yes | Passing E3 report, site agreement, safety case, resolved `FRM-1` rows |
| `GAP-06` | Measured F-dimension thresholds (`0 MEASURED`, `15 PROPOSED`, `14 UNRESOLVED`) | `#23` | `hardware` | Yes | Physical E2/E3 measurement series |
| `GAP-07` | Live third-party VDA 5050 v3 fleet-master interoperability | `#259`, `#347` | `live_system` | Yes | Access to independent VDA 5050 master + checksummed transcript |
| `GAP-08` | VDA 5050 conformance gaps (route follow, horizon/updates, actions, last will, 3.0.1 schema) | `#256`, `#322`, `#323`, `#329`, `#363` | `future_work` | Deferred | Protocol implementation + vendored 3.0.1 schema CI validation |
| `GAP-09` | Coordinator tick latency (`tick_p99_ms` > 20 ms at 6 & 12 robots) & busy queue policy | `#260`, `#330` | `future_work` | Deferred | Reduce repeated `shortest_path()` calls / queue ADR |
| `GAP-10` | Windowed / moving reservations (vs whole-route baseline) | `#331`–`#333`, `#348` | `future_work` | Deferred | Design ADR + seeded comparison against whole-route baseline |
| `GAP-11` | `lifecycle_supervisor.py` live state polling & monotonic clock | `#281` | `future_work` | Deferred | Wire `query_actual_states()` into `_on_timer()`, replace `time.time()` |
| `GAP-12` | Collision monitor active reaction test in Gazebo | `#282` | `future_work` | Deferred | Scenario run with before/after Gazebo evidence |
| `GAP-13` | Dead-master heartbeat stop & bus-off / controlled-stop fault tests | `#266`–`#268`, `#334`, `#335`, `#338` | `future_work` | Deferred | Virtual-bus fault injection + ADR comparing against `ros2_canopen` |
| `GAP-14` | Config B / Config C `/scan_rear` Nav2 costmap wiring & Gazebo runs | `HARDWARE_ABSTRACTION.md` | `future_work` | Deferred | Extend `gen_launch.py` + run weekly Gazebo for dual-LiDAR configs |
| `GAP-15` | Non-differential chassis (mecanum/omni/Ackermann/swerve) & active payload actuators | `DEVELOPMENT_ROADMAP.md` phase 8 | `future_work` | Yes | New controllers, kinematics adapters, actuators, fail-closed replacement |
| `GAP-16` | Unified operator web UI, 320 px layout, auth on `/twin`, HTTP `/v2` validation | `#270`–`#272`, `#317`, `#318`, `#321`, `#350`, `#352` | `future_work` | Deferred | Maintainer-led UI consolidation & OpenAPI schema |
| `GAP-17` | Upstream RMF/LIF import checks & real WMS contract validation | `IMPLEMENTATION_STATUS.md` | `live_system` | Yes | Run upstream traffic-editor/RMF tools and real WMS integration |
| `GAP-18` | Multi-host coordinator HA, database persistence, secret rotation, physical multi-site deploy | `FLEET_SCALE_AND_MULTI_SITE.md` | `future_work` | Yes | Distributed architecture ADR & staging environment |
| `GAP-19` | Formal ISO 12100/3691-4/13849-1 risk assessment, licensed standards & `L4` notified-body review | `SAF-PROC-01` | `external_assessment` | Yes | Licensed standards, completed hazard log, accredited lab / notified body |
| `GAP-20` | Certified traction battery/BMS pack (`IEC 62619`, `UN 38.3`) & charging interlock | `SAF-HW-05` | `hardware` | Yes | Vendor pack certificates, hardware BMS integration |
| `GAP-21` | Physical docking and payload pick/drop mechanisms (currently fail-closed stubs; tracked by `check_ecosystem_cert.py --check-closure-gate`) | `SAF-BT-01`, `SAF-BT-02` | `hardware` | Yes | Actuator, retention sensors, charger interlock, HW fault reactions, E3 report, `L1`–`L3` validation |
| `GAP-22` | Independent review and certification of ecosystem modules (first candidate `com.valtoryn.payload.tote_carrier_ref` stays `granted_level: none`) | `ECOSYSTEM_CERTIFICATION_PROGRAM.md` | `external_assessment` | Yes | Independent reviewer distinct from author + checksummed `E1`–`E3` artifacts |

## 2. Explicit out-of-scope statement for `v1.0` software baseline

Outside `v1.0` software scope until the blocking dependencies above close with traceable evidence: physical robot operation near people, certified safety functions, production multi-site SLA guarantees, live third-party VDA 5050 master conformance, non-differential locomotion claims, and autonomous docking/payload handling.
