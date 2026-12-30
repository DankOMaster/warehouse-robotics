# Safety certification track (`L0`–`L4`)

> **Status:** Externally-assessable safety architecture, software audit, hazard-log baseline, and conformity-preparation dossier only. **No certified safety function exists in this repository today.** Every software safety module is groundwork at **`L0` at most**; docking and payload behavior-tree stubs are fail-closed at **`NONE`**. No self-certification is permitted: passing unit tests, Gazebo simulations, or future E4 site-pilot KPIs never constitutes safety certification or conformity evidence.
> **Basis:** [R08 — Safety, Standards and Verification](../research/08-safety-and-verification.md) §2–5, [ADR-010](../architecture/ARCHITECTURE_DECISION_RECORDS.md), [FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md), [SAFETY_DISCLAIMER.md](../../SAFETY_DISCLAIMER.md).
> **Machine-readable records:** [`config/safety/l0-l4-mapping.yaml`](../../config/safety/l0-l4-mapping.yaml) (schema: [`schemas/l0-l4-mapping.schema.json`](../../schemas/l0-l4-mapping.schema.json)) and [`config/safety/hazard-log.yaml`](../../config/safety/hazard-log.yaml) (schema: [`schemas/hazard-log.schema.json`](../../schemas/hazard-log.schema.json)), checked by `tools/check_safety_track.py`.

## 1. L0–L4 evidence ladder definitions

The engineering validation ladder (**`E0`–`E4`**) and the safety evidence ladder (**`L0`–`L4`**, [R08 §5.1](../research/08-safety-and-verification.md#51-evidence-ladder)) are independent axes:

| Level | Name | Evidence required | Claims permitted | Claims NOT permitted |
|---|---|---|---|---|
| **NONE** | No safety evidence | Unimplemented hardware, stub, or unassessed process | "Not implemented / fail-closed stub" | Any safety or functional claim |
| **L0** | Simulated / unit groundwork | Unit tests, software/Gazebo simulation, formula-based sizing | "Software behavior X observed under model M" | Physical safety, real response times, stopping distance, detection |
| **L1** | HIL | Real safety controller/drive electronics with simulated plant and timestamped fault injection | "Controller config C reacts to injected fault F within T on the rig" | Brake performance, real object detection, EMC, thermal |
| **L2** | Bench-tested hardware | Physical subsystem tests: brake torque, single-condition stop, scanner field test pieces, circuit fault injection, pack certificates | Component performance within tested bench conditions | System compliance or PL claim beyond component datasheets |
| **L3** | System tested | Integrated vehicle in representative site: person-detection, stopping across speeds/loads/floors, stability, modes, E-stop, commissioning | "Verified by manufacturer against requirements R1..Rn for that config" | Conformity or third-party certification |
| **L4** | Third-party assessed | Independent notified-body or accredited-lab assessment where regulation/customer requires | Wording strictly within the assessor report scope | Anything outside scope or after a safety-relevant change |

Gating rule: no item may sit above the level its retained evidence supports, and any safety-relevant change (speed limit, field geometry, brake, payload mass, safety controller config/software) resets affected requirements back down the ladder for re-verification.

## 2. Current L0–L4 safety evidence table

| ID | Component | L-level | Target | Classification | Evidence artifact | Gap to next level |
|---|---|---|---:|---|---|---|
| `SAF-SW-01` | `src/valtoryn_safety/valtoryn_safety/safety_gate.py` | **L0** | L0 | groundwork | `tests/test_safety_gate.py` | Non-protective core; certified logic belongs outside ROS (ADR-010) |
| `SAF-SW-02` | `src/valtoryn_safety/valtoryn_safety/safety_gate_consumer_node.py` | **L0** | L0 | groundwork | `tools/run_safety_gate_check.py` | Non-protective; cannot stop motion if event loop hangs without HW watchdog |
| `SAF-SW-03` | `src/valtoryn_safety/valtoryn_safety/sim_safety_status_node.py` | **L0** | L0 | groundwork (sim fixture) | `src/valtoryn_safety/valtoryn_safety/sim_safety_status_node.py` | Never deploy on physical hardware; replace with HA-6 read-only link |
| `SAF-SW-04` | `src/valtoryn_safety/valtoryn_safety/motion_gate.py` | **L0** | L0 | groundwork | `src/valtoryn_safety/test/test_motion_gate.py` | Request limiter only; `on_gate()` lacks monotonic receipt check |
| `SAF-SW-05` | `src/valtoryn_safety/valtoryn_safety/safety_monitor_node.py` | **L0** | L0 | groundwork | `src/valtoryn_safety/test/test_safety_monitor_node.py` | Legacy `Bool` topic collapses `ALLOW_DEGRADED` into `True` |
| `SAF-SW-06` | `src/valtoryn_lifecycle/valtoryn_lifecycle/lifecycle_supervisor.py` | **L0** | L0 | groundwork (defect `#281`) | `tests/test_lifecycle.py` | `_on_timer()` reads cached state; uses `time.time()`; no safety-domain check |
| `SAF-SW-07` | `src/valtoryn_drive/valtoryn_drive/daemon.py` | **L0** | L0 | groundwork | `tests/test_drive_daemon_hardening.py` | Virtual bus only (`E1`); dead-master stop (`#334`) & CAN bench (`#18`) open |
| `SAF-BT-01` | `src/valtoryn_task_bt/include/valtoryn_task_bt/dock_robot_stub.hpp` | **NONE** | L3 | fail-closed stub | `src/valtoryn_task_bt/include/valtoryn_task_bt/dock_robot_stub.hpp` | Physical dock actuator, charger interlock, hazard analysis, L1–L3 |
| `SAF-BT-02` | `src/valtoryn_task_bt/include/valtoryn_task_bt/payload_stubs.hpp` | **NONE** | L3 | fail-closed stub | `src/valtoryn_task_bt/include/valtoryn_task_bt/payload_stubs.hpp` | Physical actuator, retention sensors, hazard analysis, L1–L3 |
| `SAF-HW-01` | Independent safety controller | **NONE** | L4 | not implemented | `docs/engineering/SAFETY_CERTIFICATION_TRACK.md` | Hardware selection, wiring, L1–L4 |
| `SAF-HW-02` | Protective safety scanner (IEC 61496-3) | **NONE** | L4 | not implemented | `docs/engineering/SAFETY_CERTIFICATION_TRACK.md` | Selection, 360-degree mounting, field sizing, L2–L4 |
| `SAF-HW-03` | Hardwired E-stop chain (ISO 13850) | **NONE** | L4 | not implemented | `docs/engineering/SAFETY_CERTIFICATION_TRACK.md` | Dual-channel circuit, manual reset interlock, L1–L4 |
| `SAF-HW-04` | Drive STO/SS1 & holding brake | **NONE** | L4 | not implemented | `docs/engineering/SAFETY_CERTIFICATION_TRACK.md` | Selection, stopping-distance tests across loads/floors, L1–L4 |
| `SAF-HW-05` | BMS & power isolation (IEC 62619 / UN 38.3) | **NONE** | L4 | not implemented | `docs/engineering/SAFETY_CERTIFICATION_TRACK.md` | Pack certs, BMS cut-off, accessible disconnect, charge interlock, L2–L4 |
| `SAF-PROC-01` | Risk assessment & conformity dossier | **NONE** | L4 | not implemented | `config/safety/hazard-log.yaml` | Licensed standards, formal hazard log, accredited lab / notified body |

## 3. Functional safety architecture (target boundary — not yet built)

Per [ADR-010](../architecture/ARCHITECTURE_DECISION_RECORDS.md) and [R08 §3–4](../research/08-safety-and-verification.md#4-safety-architecture-boundary--proposal), the recommended reference pattern is **Option B** (certified safety controller / PLC) or **Option B+C** (plus drive-integrated STO/SS1/SLS/SBC). Options D (custom Valtoryn safety MCU/firmware) and E (ROS 2 as protective function) are rejected for personnel protection.

### Domain separation

- **Non-safety domain (ROS 2, untrusted):** Nav2, perception, localization, fleet coordinator, digital twin, navigation LiDAR, cameras, learned models, and `valtoryn_safety` nodes. Emits velocity/mode *requests* only; never overrides or mutes a protective stop.
- **Independent safety domain (certified hardware, outside ROS):** certified safety controller, protective scanner(s), safe speed encoders, hardwired E-stop chain, mode selector, restart interlock + external device monitoring (EDM), drive STO/SS1/SLS, spring-applied power-off holding brake + monitoring, BMS hardware protection, and external hardware watchdog on autonomy heartbeat.
- **One-way trust (`HA-6`, `#20`):** read-only status flows from safety domain to ROS for logging/UI only. **No ML in the safety domain.**

### Subsystem boundaries

- **Protective scanner boundary (`IEC 61496-3:2025`, `[FACT R08-S17]`):** separately procured and wired Type 3 AOPDDR scanner(s) distinct from navigation LiDAR (`/scan`, `/scan_rear`), feeding dual-channel OSSD or safe network inputs to the safety controller. A single 275° corner scanner cannot cover 360° (`[FACT R08-S34]`); rotational and rear travel require multi-scanner coverage or rotational field sets. Field length follows `SL = SA + TZ + ZR + ZF + ZB` (`[FACT R08-S34]`); illustrative calculation only (`R08 §2.7`), never a design value until braking distance is measured physically on the worst-case floor and load.
- **Emergency stop & STO (`ISO 13850:2015`, `IEC 60204-1:2016+A1:2021`, `IEC 61800-5-2`):** hardwired dual-channel E-stop with manual reset interlock actuating Stop Category 0/1 (SS1 controlled ramp-down into STO, or direct STO). Because STO alone leaves wheels free-rolling on a differential-drive AMR, a **spring-applied, power-off-engaged holding brake with monitoring** is mandatory `[REC]`.
- **Safety-rated speed and zone monitoring:** field-set switching and safely limited speed (SLS) must be computed inside the certified safety controller from safety-rated encoder inputs (`[FACT R08-S34]` requires field-switching logic to match the safety function's integrity level). Facility speed-limit zones and `MotionGateCore` degraded scaling are **non-protective** software hints only.
- **Power & charging:** traction pack with `IEC 62619:2022` and `UN 38.3` test reports, accessible disconnect, BMS hardware cut-off, and digital charge-enable interlock before energizing contacts.

### Risk assessment methodology & hazard-to-safety-function mapping

Method stack (`[REC]`, [R08 §2.4](../research/08-safety-and-verification.md#24-risk-assessment-and-hazard-analysis-methods)): **ISO 12100:2010** umbrella process, **ISO 3691-4 Annex B** completeness checklist (once licensed text is read), **STPA** for autonomy/safety-layer/human control structure, **HAZOP** for operational/interface deviations (docking, charging, hand-off, fleet messages), and **FMEA/FMECA** for safety-layer hardware MTTFd/DC inputs.

Preliminary unassessed baseline in [`config/safety/hazard-log.yaml`](../../config/safety/hazard-log.yaml) (`risk_assessment_complete: false`, `qualified_assessor_reviewed: false`; PLr intentionally omitted pending licensed ISO 3691-4:2023):

| Hazard | Summary | Target SF | HW owner | Fault rows | Status |
|---|---|---|---|---|---|
| `HZ-01` | Collision with person | `SF-01` protective stop | `SAF-HW-01/02/04` | 6, 13, 14, 15 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-02` | Crushing/pinching (turn/rear/dock) | `SF-02` 360° fields + dock interlock | `SAF-HW-01/02` | 13, 21 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-03` | Unintended start | `SF-03` restart interlock + EDM | `SAF-HW-01/03` | 4, 12, 14 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-04` | Failure to stop on E-stop | `SF-04` hardwired E-stop + STO + brake | `SAF-HW-03/04` | 6, 12, 14, 15 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-05` | Excess speed / wrong field set | `SF-05` SLS + safe field switch | `SAF-HW-01/02` | 13, 16, 20 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-06` | Braking loss / runaway / drive fault | `SF-06` STO + holding brake | `SAF-HW-04` | 1, 14, 15, 16, 17 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-07` | Compute hang / comms loss | `SF-07` independent HW watchdog | `SAF-HW-01` | 2, 3, 5, 7, 8, 17, 19 | `GROUNDWORK_ONLY` (`L0`) |
| `HZ-08` | Battery thermal / charge hazard | `SF-08` certified BMS + disconnect | `SAF-HW-05` | 9, 18 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-09` | Payload shift/drop / false pick-drop | `SF-09` retention sensor + interlock | `SAF-BT-02` + HW TBD | 21 | `OPEN_UNMITIGATED` (`NONE`) |
| `HZ-10` | Safety config/state tampering | `SF-05` controlled params + 5-yr log | `SAF-HW-01` + `SAF-PROC-01` | 10, 11 | `GROUNDWORK_ONLY` (`L0`) |

## 4. Software safety groundwork audit

All audited items sit at **groundwork** or **fail-closed stub** — **none is `partially_validated` or `validated` for physical safety**:

| Audited source | Classification | Key findings from source inspection |
|---|---|---|
| `safety_gate.py` | groundwork (`L0`) | Pure decision core; NaN-safe freshness (`not (-t <= age <= t)`); fails closed on `None`/stale/E-stop/blocked/dead domain. Does not inspect `battery_soc` (BMS owns power safety). |
| `motion_gate.py` | groundwork (`L0`) | Rejects missing/stale verdict, `DENY`, non-finite velocity, and missing/stale request (`not abs(now - receipt) <= t` is NaN-safe). `on_gate()` does not reject out-of-order older receipt timestamps. |
| `safety_monitor_node.py` | groundwork (`L0`) | Uses `RELIABLE`/`VOLATILE`/`depth=1` (no latched stale replay) and header-stamp age (`(0,0)` -> `NaN` -> `DENY`). Legacy `std_msgs/Bool` collapses `ALLOW_DEGRADED` into `True`; consumers must use `SafetyGateStatus`. |
| `safety_gate_consumer_node.py` | groundwork (`L0`) | Maps unknown verdict codes to `DENY` and uses `VOLATILE` QoS. Cannot stop motion if the ROS process hangs or crashes without an external hardware watchdog. |
| `sim_safety_status_node.py` | groundwork / sim fixture (`L0`) | Hardcodes `SIMULATED_HEALTHY` / `SIMULATED_EMERGENCY_STOP`; must never run on real hardware. |
| `lifecycle_supervisor.py` | groundwork (`L0`, defect `#281`) | `RosLifecycleSupervisorNode._on_timer()` reads cached `node.state` without calling `query_actual_states()`, never wires `update_heartbeat()` to a ROS subscription, uses wall-clock `time.time()` instead of monotonic clock, and supervises `controller_manager` (not a lifecycle node) with no safety-domain link. |
| `daemon.py` | groundwork (`L0`) | 0.5 s command watchdog, fault latch, sequence lock, and physical-bus guard (`--allow-unvalidated-physical-bus`). Virtual bus only (`E1`); no dead-master drive stop (`#334`). |
| `dock_robot_stub.hpp` | fail-closed stub (`NONE`) | `DockRobotStub::tick()` unconditionally logs `RCLCPP_ERROR` and returns `BT::NodeStatus::FAILURE`. |
| `payload_stubs.hpp` | fail-closed stub (`NONE`) | `PayloadPickStub::tick()` and `PayloadDropStub::tick()` unconditionally log `RCLCPP_ERROR` and return `BT::NodeStatus::FAILURE`. |

**What software can guarantee today:** deterministic denial of motion *requests* inside Python/ROS when inputs are missing, stale, non-finite, or `DENY` (assuming host OS, ROS graph, and controller stay alive); refusal of docking/payload completion claims; checksum verification of persisted coordinator JSON.

**What software cannot guarantee without the independent safety controller:** physical stopping distance, torque removal on compute/daemon hang, E-stop actuation, person detection in real dust/lighting/reflectors, brake engagement on power loss, battery thermal cut-off, or protection against electrical faults.

**Why docking and pick/drop stay fail-closed:** there is no docking actuator, charger electrical interlock, payload lift/clamp, or retention sensor in hardware; returning `SUCCESS` would fabricate physical completion and mask unmitigated `HZ-02` / `HZ-09` hazards. `tools/check_safety_track.py` asserts directly that all three stub `tick()` methods return `BT::NodeStatus::FAILURE` and never `BT::NodeStatus::SUCCESS`.

## 5. Conformity assessment preparation (external review required)

**No certified safety function exists until external qualified assessment completes.** This repository does not provide legal advice or self-certification.

### Applicable standards and inspection status

| Standard / regulation | Scope | Full text inspected? |
|---|---|---|
| `ISO 12100:2010` (`[R08-S05]`) | Umbrella risk assessment & risk reduction | No (catalogue scope only) |
| `ISO 3691-4:2023` (`[R08-S01]`, `[R08-S41]`) | Driverless industrial trucks: PLr, person detection, braking, stability, commissioning | No (preview TOC / secondary summaries only) |
| `ISO 13849-1:2023` (`[R08-S03]`) & `ISO 13849-2` (`[R08-S46]`) | SRP/CS categories, MTTFd, DC, CCF, PFH (e.g. SISTEMA), validation/fault injection | No (catalogue/preview only) |
| `IEC 62061:2021` (`[R08-S18]`) | Safety-related control systems (alternative/complement to ISO 13849-1) | No (webstore scope only) |
| `IEC 61496-3:2025` (`[R08-S17]`) | AOPDDR protective laser scanners | No (webstore scope only) |
| `ISO 13850:2015` (`[R08-S06]`) & `IEC 60204-1:2016+A1:2021` (`[R08-S20]`) | Emergency stop and electrical equipment / Clause 9 STO | No (catalogue/webstore only) |
| `ISO 13855:2024` (`[R08-S36]`) & `IEC 61800-5-2` (`[R08-S49]`) | Safeguard positioning; drive STO/SS1/SLS | No (secondary/vendor sources only) |
| `IEC 62619:2022` (`[R08-S25]`) & `UN 38.3` (`[R08-S26]`) | Industrial lithium battery safety & transport | No (webstore / unofficial 6th rev. only) |
| `Regulation (EU) 2023/1230` (`[R08-S27]`–`[R08-S29]`) | EU Machinery Regulation (mandatory 20 Jan 2027 per Commission/DGUV; verify corrigendum); Annex I, III 1.2.1/3.x; 5-yr safety log, 10-yr tech file | EUR-Lex fetched; corrigendum not opened |
| `ANSI/A3 R15.08-1/-2/-3` (`[R08-S12]`–`[R08-S14]`) & `UL 3100` (`[R08-S15]`) | North American IMR manufacturer/integrator/user & AMP scope | No (summaries/excerpts only) |

### Required dossier artifacts for a qualified assessor

1. Licensed copies of applicable standards (above) and resolved `R08 §7` questions (PLr table, test pieces, approach speed, EU corrigendum date).
2. Signed **ISO 12100** risk assessment, completed **STPA / HAZOP / FMEA** worksheets, and assessed `config/safety/hazard-log.yaml`.
3. Electrical schematics, wiring diagrams, BOM with safety component certificates (`IEC 61496-3` scanner, safety controller, drive STO/SS1, brake, `IEC 62619` / `UN 38.3` battery pack).
4. **SISTEMA** / `ISO 13849-1` PFH, MTTFd, DC, CCF calculations and controlled safety-controller configuration + hashes.
5. **L1 HIL** timestamped fault-injection records and **L2 bench** test records (including `#18` physical CAN bench and `#19` IMU calibration).
6. **L3 system** test records: stopping distances across speeds/loads/floors/brake wear, ISO 3691-4 person-detection tests, stability tests, E-stop/STO/brake checks, EMC/electrical safety reports, and commissioning checklist.
7. Instruction handbook, intended operating envelope / danger zones, warning systems, marking, and 5-year intervention / 10-year technical-file retention plan.

### Third-party review plan (4 external gates — all **`BLOCKED-EXT-ASSESS`**)

1. **Pre-design-freeze consultation:** confirm applicable standards per target jurisdiction (EU / US), Annex I conformity module (B+C / H / G vs A where eligible), PLr targets, and mobile-manipulator exclusions.
2. **L1/L2 witness & circuit review:** verify safety schematics, fault-injection matrix (`ISO 13849-2`), and bench stopping/response measurements.
3. **L3 system-test witness:** accredited-lab witnessing of stopping distance, person-detection, stability, EMC, and commissioning tests.
4. **Formal conformity decision:** notified body (where required) or qualified assessor issues formal scope-limited report; manufacturer signs Declaration of Conformity only after completion.

```bash
python tools/check_safety_track.py --validate-only
python tools/check_safety_track.py --check-certification-gate
```
