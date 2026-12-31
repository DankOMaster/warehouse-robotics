# Production hardening specification

> **Status:** Post-pilot engineering specification and checkable baseline. Targets are `[REC]` **PROPOSED**, not production SLAs. No production deployment, SLA guarantee, or safety certification is claimed by this document.
> **Related:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [SITE_PILOT.md](SITE_PILOT.md), [FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md), [ADR-017](../architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-017--consolidated-operator-ui-shell-python-312-floor-and-language-boundary).

## 1. SLOs and SLIs

Machine-readable definitions live in [`config/slos/fleet-slos.yaml`](../../config/slos/fleet-slos.yaml) (schema: [`schemas/slo-definitions.schema.json`](../../schemas/slo-definitions.schema.json)) and are checked by `tools/check_slo.py`:

| Service | SLO IDs | Indicators |
|---|---|---|
| Fleet coordinator | `SLO-FC-01`..`03` | Tick step p99 latency, deadlock recovery rate within 120 s, double-granted reservation conflicts (must be `0`) |
| Order API | `SLO-API-01`..`04` | Availability, request p99 latency, 5xx rate, idempotency violations (must be `0`) |
| Dispatch | `SLO-DSP-01`..`02` | Assignment p99 latency, ineligible robot dispatches (must be `0`) |
| Charging | `SLO-CHG-01`..`02` | Low-battery dispatch violations (must be `0`), charge handshake completion rate |

```bash
python tools/check_slo.py config/slos/fleet-slos.yaml --validate-only
python tools/check_slo.py config/slos/fleet-slos.yaml --metrics generated/sli_snapshot.json --check-production-gate
```

`check_slo.py` fails closed: missing or non-finite metrics exit `2` (`incomplete`), breached targets exit `1` (`breach`), and any `[UNRESOLVED]` Section 2 hardware row in `FAULT_REACTION_MATRIX.md` blocks `--check-production-gate` with exit `2` (`blocked`).

## 2. Monitoring, alerting, structured logging, and audit retention

- **Monitoring & alerting:** export per-window JSON SLI snapshots covering all `SLO-*` metric fields. Fire warning alerts when `alert_threshold` is crossed and paging alerts on SLO breach or any zero-tolerance invariant (`SLO-FC-03`, `SLO-API-04`, `SLO-DSP-02`, `SLO-CHG-01`).
- **Structured logging:** emit JSON lines with UTC ISO-8601 timestamp, component, severity, robot/order ID, correlation ID, and software version/commit SHA. Do not log bearer tokens, secrets, or personal data.
- **Audit trail retention:** record authentication credential name, HTTP route, outcome, and state-mutating payload metadata in the API audit log (`state_io.py` / `api_audit`). For compliance-relevant safety software versions and intervention logs, retain records for **at least 5 years** as indicated for EU Machinery Regulation Annex III 1.2.1(f) (`[FACT R08-S27]`). Technical documentation and declarations must be retained for **at least 10 years** (`[FACT R08-S27]`).

## 3. Upgrade and rollback strategy

Per [HARDWARE_ABSTRACTION.md](../architecture/HARDWARE_ABSTRACTION.md#2-ros2_control-structure-adopted-as-is), cold reconfiguration is the default because `ros2_control` URDF reload is unsupported.

| Artifact | Upgrade rule | Rollback trigger & action |
|---|---|---|
| ROS 2 packages & container images | Pin by tag/digest with verified SBOM (`gen_sbom.py`) and SHA-256 checksums (`release.yml`); stage on one non-production robot before fleet rollout | Crash loop, C3 identity failure, or SLO breach -> revert to previous digest-pinned image and restart cold |
| Robot/drive config (`config/robots/`, `config/drives/`) | Validate C1/C2 via `check_config.py`; regenerate URDF/launch/params; require C5 re-validation for safety-relevant fields (FR-D3, proposed) | Identity/EDS mismatch or unexpected statusword -> stop, restore prior config snapshot, re-verify C3 |
| Drive / MCU firmware | Track acceptable range in module manifest `hardware_identity.firmware_range`; bench-validate (`CAN_BENCH_VALIDATION.md`) before updating a fleet | Failed NMT/enable sequence or fault latch -> halt motion, re-flash prior validated firmware on bench |

Safety-relevant changes drop affected safety requirements back to the lowest verification level required by the L0–L4 ladder ([SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md)).

## 4. Incident response runbook & post-incident review template

### Severity and response

1. **SEV-1 (safety / unintended motion / E-stop event):** keep robot stopped in safe state (hardware E-stop/STO), clear personnel from zone, freeze power/config changes, preserve raw logs (rosbag2/MCAP, drive snapshots, API audit log, safety controller fault code). Do not restart into automatic mode until cleared by the responsible safety owner.
2. **SEV-2 (fleet stall / reservation conflict / API outage):** pause automatic dispatch, record active orders and reservations, inspect `SLO-*` breaches, restore service or roll back recent release.
3. **SEV-3 (degraded throughput / non-critical telemetry loss):** create tracked issue with commit SHA, config variant, and log excerpt.

### Post-incident review template

```markdown
- Incident ID / date (UTC):
- Severity / affected site / robot variant / commit SHA:
- Summary of observed behaviour (facts only):
- Evidence preserved (paths + SHA-256 checksums):
- Immediate containment taken:
- Root cause (software / config / hardware / environment / procedure):
- Affected SLOs, fault-reaction rows, and L0-L4 / E0-E4 evidence impacted:
- Corrective actions (owner, issue link, verification check):
- Re-validation required before resuming automatic operation:
```

## 5. Backup and restore

| State | Source | Backup rule | Restore verification |
|---|---|---|---|
| Facility graph & assets | `facilities/*.yaml`, maps, masks | Version-controlled with `facility_map_version`; immutable tagged snapshots | `python tools/check_facility.py` |
| Order & coordinator state | Persisted JSON (`state_io.py`) | Atomic snapshot with mandatory SHA-256 checksum (optional HMAC) off-host | Load check rejects corrupt/tampered file (`StateFormatError`) |
| Shift telemetry | SQLite WAL (`telemetry_store.py`) | Consistent SQLite online backup API copy (never copy active WAL blindly) | Integrity check (`PRAGMA integrity_check`) |
| Robot/SLO/drive config | `config/` & `modules/` | Version-controlled Git tag + SHA-256 manifest | `check_config.py`, `check_params.py`, `check_slo.py --validate-only` |

Test restore procedures offline before relying on them in operations.

## 6. Security hardening

- **Token rotation:** use named per-role bearer credentials (`wms`, `operator`, `gateway:<robot_id>`, `admin`) rather than a shared token; rotate on a fixed schedule and immediately on personnel/device change. Never pass secrets in CLI argv (use token files or environment injection).
- **TLS:** terminate TLS on the HTTP Order API and fleet MQTT links (mTLS profile for MQTT remains open per NFR-4). Warn or refuse plaintext credentials.
- **Rate limiting:** keep per-client rate limiting active on the HTTP API and enforce strict input validation (open gaps tracked in `#352` / `#564`).
- **Dependency audit:** run `.github/workflows/audit.yml` (`pip-audit`), `tools/audit_deps.py`, and CycloneDX SBOM generation (`tools/gen_sbom.py`). Keep exact pins in `requirements*.txt` (Dependabot-managed).
- **Network boundary:** never expose the unauthenticated drive daemon TCP endpoint (`:7700`) outside loopback/trusted robot-internal network (`SAFETY_DISCLAIMER.md`).
