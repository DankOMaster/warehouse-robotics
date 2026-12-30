# Field operations runbook and continuous improvement loop

> **Status:** Operational scaffolding and fail-closed procedures only. **No physical deployment, production operation, live third-party VDA 5050 master interoperability, or certified safety function exists today.** Every pre-deployment gate blocks (`exit 2`) while physical E3/E4 evidence (`#21`–`#22`), hardware fault reactions (`FAULT_REACTION_MATRIX.md` Section 2), or external `L4` safety assessment remain incomplete.
> **Related:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md), [FLEET_SCALE_AND_MULTI_SITE.md](FLEET_SCALE_AND_MULTI_SITE.md), [VDA5050_LIVE_INTEROP.md](VDA5050_LIVE_INTEROP.md), [PRODUCTION_HARDENING.md](PRODUCTION_HARDENING.md), [SITE_PILOT.md](SITE_PILOT.md), [MAINTAINERS.md](../../MAINTAINERS.md).

## 1. Deployment procedure and pre-deployment envelope gate

Deployment is permitted **only** inside the measured envelope. Run the fail-closed pre-deployment check before any rollout:

```bash
python tools/check_field_ops.py --check-deploy --site config/sites/multi-site-demo.yaml
python tools/site_pilot_readiness.py <record>.yaml --out generated/site_pilot_readiness.json
python tools/check_safety_track.py --check-certification-gate
python tools/check_slo.py config/slos/fleet-slos.yaml --check-production-gate
```

### Pre-deployment checklist (outside-envelope conditions block deployment)

| Check | Current validated envelope | Blocked condition |
|---|---|---|
| Robot config variant | Config A (`ref-amr-diff-v1`) / Config B (`ref-amr-diff-v2`, Nav2 costmap `/scan_rear` partial) | Any undeclared variant or non-differential chassis |
| Fleet size | **12 robots** max in Python sim (`E1`); **2–3 robots** in weekly Gazebo (`E1`); **0 robots** physically validated (`E3`/`E4`) | Any physical robot deployment until `#18`–`#23` close |
| Site floor / payload / speed | None measured physically (0 `MEASURED` rows in `config/thresholds/f-dimensions.yaml`) | Missing or out-of-envelope E3/E4 tuple (`site_pilot_readiness.py` / `site_pilot_eval.py`) |
| Hardware fault reactions | 10/10 Section 2 rows `[UNRESOLVED]` in [FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md) | Any `[UNRESOLVED]` hardware row |
| Safety certification | `L0` software groundwork only; `certified_safety_function_exists: false` | Any operation around people without `L3` minimum and required `L4` external assessment |
| VDA 5050 external master | `BLOCKED-HW/LIVE` (untested) | Any claim or dependency on live master interoperability |
| Site isolation | Unique `site_id`, `mqtt_namespace`, `api_bind`, `coordinator.port`, `wms_endpoint`, `robot_id`, TLS (`gen_multi_site.py`) | Any cross-site collision or plaintext link when TLS declared |

### Operator roles, escalation paths, and stop conditions

- **Site operator:** monitors alerts and dashboard, initiates pause/cancel or hardware E-stop, logs observed facts (no config edits).
- **On-call robotics maintainer:** triages `SEV-2`/`SEV-3` incidents, captures checksummed logs, executes approved rollback.
- **Safety owner (external/qualified required before human proximity):** sole authority to clear a `SEV-1` stop or approve safety-parameter changes.
- **Mandatory immediate stop conditions:** E-stop or protective-field violation, unexpected motion, repeated drive fault/watchdog trip, unconfirmed ambiguous payload outcome (`NEEDS_VERIFICATION`), localization divergence, or suspected credential compromise / tampered state file (`StateFormatError`).

### Rollback and recovery procedure

- **Degraded coordinator:** pause auto-dispatch, snapshot persisted JSON (`state_io.py` + SHA-256), preserve active reservations, restart previous digest-pinned image cold (see [PRODUCTION_HARDENING.md](PRODUCTION_HARDENING.md#3-upgrade-and-rollback-strategy)). Multi-host failover is **not** implemented.
- **Drive fault:** hardware E-stop/STO first (outside ROS), capture drive error code and daemon snapshot, disable motion, restore prior validated config/EDS snapshot, and re-run C3/bench checks (`CAN_BENCH_VALIDATION.md`).
- **Localization loss:** halt navigation, manually verify robot pose before clearing holds (`clear_hold`), log map/floor condition; do not rely on unvalidated pose-uncertainty stops (row #20 `[UNRESOLVED]`).
- **Network partition:** robots finish their already-released base and await reconciliation (`go_offline`/`go_online`); do **not** dispatch duplicate orders or clear reservations manually until link returns and robot position is verified.

## 2. Incident response and post-incident review

Schema: [`schemas/incident-record.schema.json`](../../schemas/incident-record.schema.json). Template: [`config/field_ops/incident-template.yaml`](../../config/field_ops/incident-template.yaml).

- **Taxonomy (`category`):** `safety` (unexpected motion, E-stop, protective-field, brake, BMS), `functional` (stall, reservation error, dispatch/nav failure, comms desync), `security` (auth bypass, leaked secret, tampering, unexpected network exposure), `data` (corrupt snapshot, missing/mislabelled logs, wrong evidence tag).
- **Severities:** `SEV-1` (safety / unintended motion / security breach), `SEV-2` (fleet stall / API outage / calibration regression), `SEV-3` (degraded throughput / non-critical telemetry gap).
- **Evidence capture:** preserve UTC timeline, commit SHA, robot variant, site ID, raw rosbag2/MCAP, drive snapshots, API audit logs, and SHA-256 digests. Redact bearer tokens and personal data.
- **Claim-narrowing procedure:** whenever an incident invalidates prior evidence (e.g. a failure inside a previously passed envelope condition), record exact narrowed bounds in `claims_narrowed`, downgrade affected `config/safety/l0-l4-mapping.yaml` or `config/interop/interoperability-matrix.yaml` entries immediately, update `IMPLEMENTATION_STATUS.md` and `SAFETY_DISCLAIMER.md`, and link a new regression ID in `config/field_ops/regression-catalog.yaml`.

## 3. Continuous calibration and validation cadence

Schema: [`schemas/calibration-artifact.schema.json`](../../schemas/calibration-artifact.schema.json). Template: [`config/field_ops/calibration-template.yaml`](../../config/field_ops/calibration-template.yaml).

| Cadence | Activity | Tooling / workflow |
|---|---|---|
| Every PR | Deterministic offline checks, safety-track validation, multi-site validation, fleet-scale sim (`6,12`), regression catalog check | `.github/scripts/python-checks.sh` (CI gate) |
| Weekly (scheduled) | Gazebo Harmonic scenario suite, 2-robot and 3-robot checks, dependency vulnerability audit | `.github/workflows/simulation.yml`, `.github/workflows/audit.yml` |
| Per field campaign / post-maintenance | Re-run calibration against newly collected measured logs (`umbmark.py`, `allan_variance.py`, `eval_run.py`) and compare matched simulation runs (`site_pilot_eval.py --e3-report`) | `tools/check_field_ops.py --check-calibration <cand> --baseline <base>` |
| Monthly / quarterly review | Audit `config/thresholds/f-dimensions.yaml`, `config/interop/interoperability-matrix.yaml`, `config/safety/l0-l4-mapping.yaml`, and open `#18`–`#23` blockers | Maintainers (`MAINTAINERS.md`) |

**Promotion regression gate:** `check_field_ops.py --check-calibration` blocks promotion on `E0`/`E1` evidence (`blocked_evidence`, exit `2`), placeholder zero SHA-256 digests (`blocked_evidence`, exit `2`), parameter drift exceeding `--max-drift-pct` (default 10%, `blocked_regression`, exit `1`), or any failed entry in `regression_checks` (`blocked_regression`, exit `1`). Update the validated-configurations table in `IMPLEMENTATION_STATUS.md` **only** after a passing, checksummed promotion record merges.

## 4. Field evidence-to-CI regression suite

Source of truth: [`config/field_ops/regression-catalog.yaml`](../../config/field_ops/regression-catalog.yaml) (schema: [`schemas/field-regression.schema.json`](../../schemas/field-regression.schema.json)).

- **Active in CI (`software_deterministic` → `active_ci`):** `REG-SW-01` (`#278` paused dispatch), `REG-SW-02` (`SLS-1` single-lane stall), `REG-SW-03` (`#38` offline store-and-forward), `REG-SW-04` (`#87`/`#88` NaN/stale/unset-stamp denial), `REG-SW-05` (`SAF-BT-01`/`02` fail-closed stubs), `REG-SW-06` (contention & fleet-scale checks), `REG-SW-07` (`#281` lifecycle cached-state drift).
- **Blocked hardware (`hardware_required` → `blocked_hardware`):** `REG-HW-01` (`#18` physical CAN bench), `REG-HW-02` (`#19` physical IMU Allan variance), `REG-HW-03` (`#20` independent safety controller/scanner/STO/brake).
- **Blocked live external (`live_external_required` → `blocked_live`):** `REG-LIVE-01` (`#259`/`#347` live third-party VDA 5050 master).

## 5. Operations observability and evidence provenance chain

### Telemetry alignment (`fleet_analytics.py`)

Field telemetry snapshots align with `AnalyticsMixin.analytics()` in `src/valtoryn_facility/valtoryn_facility/fleet_analytics.py` (`busy_s`, `charging_s`, `utilization_pct`, `charge_cycles`, `orders_completed`, `cycle_time_s`, `queue_wait_s`, `live_node_wait_s`, `live_edge_wait_s`) and `config/slos/fleet-slos.yaml` (`SLO-FC-*`, `SLO-API-*`, `SLO-DSP-*`, `SLO-CHG-*`). Tag every snapshot explicitly as `simulated` (`E0`/`E1`) or `measured_field` (`E2`–`E4` only; enforced by `check_field_ops.verify_provenance_chain()`).

### End-to-end provenance chain

```text
field_log (SHA-256, E2-E4 measured_field)
  -> calibration_artifact (versioned, SHA-256, diff_summary, regression_checks)
    -> validation_report (e3_report / site_pilot_eval / check_slo / check_safety_track)
      -> status_doc (IMPLEMENTATION_STATUS.md, SAFETY_CERTIFICATION_TRACK.md, CHANGELOG.md)
```

### Audit retention and access boundaries

- Retain safety-software version records and intervention/incident logs for **at least 5 years** (`[FACT R08-S27]`, EU Machinery Regulation Annex III 1.2.1(f)) and technical documentation/declarations for **at least 10 years** (`[FACT R08-S27]`).
- Partition logs, snapshots, and credentials per site (`site_manifest.json`, `shared_credentials_allowed: false`); keep bearer tokens out of logs and CLI argv.

## 6. Roadmap and status-document hygiene triggers

Update `CHANGELOG.md`, `IMPLEMENTATION_STATUS.md`, `ROADMAP.md`, the validated-configurations table, the safety evidence table, and `SAFETY_DISCLAIMER.md` whenever any of the following occurs:

1. A new PR changes user-visible behavior, API validation, CLI flags, or safety/fail-closed behavior.
2. A scheduled calibration or validation run passes or regresses.
3. A `SEV-1` or `SEV-2` incident narrows a previously stated envelope, evidence level, or configuration claim.
4. Physical bench/E3/E4 data, a live VDA 5050 master transcript, or an external `L4` assessor report is added.

Ownership and review assignments live in [MAINTAINERS.md](../../MAINTAINERS.md#operational-review-and-status-doc-ownership).
