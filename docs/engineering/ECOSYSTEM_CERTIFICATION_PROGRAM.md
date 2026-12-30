# Ecosystem certification program and autonomy closure gate

> **Status:** Governance, schema, automated conformance tooling, and example submission candidate implemented (`E0`). **No third-party module has been certified yet, and physical docking and payload pick/drop remain fail-closed (`BLOCKED-HW`, `NONE`).**
> **Related:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [INTERFACE_COMPATIBILITY_POLICY.md](INTERFACE_COMPATIBILITY_POLICY.md), [SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md), [RESIDUAL_GAP_REGISTER.md](RESIDUAL_GAP_REGISTER.md), [VALIDATION_STRATEGY.md](VALIDATION_STRATEGY.md).

## 1. Advanced autonomy closure status (docking & payload pick/drop)

Both capabilities remain **intentionally fail-closed** (`BT::NodeStatus::FAILURE`) because no physical mechanism, charger interlock, retention sensor, hardware fault reaction, or E3 measured evidence exists:

| Capability | BT node(s) | Current status | Missing evidence to flip fail-closed boundary |
|---|---|---|---|
| Autonomous docking | `DockRobotStub` (`dock_robot_stub.hpp`) | **`BLOCKED-HW` — Fail-closed (`NONE`)** | Physical dock actuator, charger electrical interlock, `FAULT_REACTION_MATRIX.md` HW row, E3 accuracy/repeat/fault report, `L1`–`L3` validation |
| Payload pick / drop | `PayloadPickStub`, `PayloadDropStub` (`payload_stubs.hpp`) | **`BLOCKED-HW` — Fail-closed (`NONE`)** | Physical lift/clamp actuator, retention sensing, `FAULT_REACTION_MATRIX.md` row #21 HW definition, E3 success/envelope/fault report, `L1`–`L3` validation |

Verify continuously with:

```bash
python tools/check_ecosystem_cert.py --check-closure-gate
```

`--check-closure-gate` verifies all three stubs still return `BT::NodeStatus::FAILURE` and exits `2` (`blocked`) until measured physical E3 records exist.

## 2. Third-party module certification levels (tied to `E0`–`E4`)

| Program level | Minimum evidence | Required artifacts | Claims permitted |
|---|---|---|---|
| **`none`** (candidate) | `E0` | Valid `manifest.yaml` + submission YAML | Automated schema/compatibility conformance only |
| **`simulation_validated`** | `E1` | Checksummed simulation logs + passing scenario/kinematics check + independent review | Simulated behavior under stated model only |
| **`bench_validated`** | `E2` | Physical bench measurement record (e.g. CAN bench `#18`, IMU `#19`) + checksummed raw data + independent review | Component performance within tested bench conditions |
| **`field_validated`** | `E3` / `E4` | Passing `e3_report.py` record (and `site_pilot_eval.py` for `E4`) + resolved HW fault rows + independent review | Measured performance strictly inside stated envelope |

Note: **none** of these levels constitutes safety certification (`L4` requires independent qualified conformity assessment under [SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md)).

## 3. Safety boundary rules for third-party modules

Every submission (`schemas/ecosystem-certification.schema.json`) is enforced fail-closed by `tools/check_ecosystem_cert.py`:

1. **Never weaken fail-closed behavior** (`weakens_fail_closed: false`).
2. **Never weaken safety gates** (`weakens_safety_gates: false`).
3. **Never weaken fault-reaction requirements** (`weakens_fault_reactions: false`).
4. **Never self-certify:** `review_status: "approved"` or any `granted_level != "none"` requires an `independent_reviewer` distinct from `author` (case-insensitive, non-placeholder).
5. **No unbacked safety claims:** `safety_claim: "safety_certified"` is rejected without a non-placeholder `assessor_report_ref`.
6. **Public interface compatibility:** `manifest_schema_version` must be `1.x`, `ros_distro` must match `jazzy`, and breaking changes require an ADR and major bump ([INTERFACE_COMPATIBILITY_POLICY.md](INTERFACE_COMPATIBILITY_POLICY.md)).

## 4. Review process, validated-configurations entry, and revocation

1. **Author submits:** `manifest.yaml`, submission YAML (from `config/ecosystem/certification-template.yaml`), SHA-256 checksummed evidence artifacts, and compatibility check results.
2. **Automated conformance gate:** `python tools/check_ecosystem_cert.py --submission <file>` and `python tools/check_config.py`.
3. **Independent review:** a reviewer distinct from the author reproduces checks, audits evidence digests and scope claims, and signs off (`independent_reviewer`, `review_status: "approved"`, `granted_level`).
4. **Entry into validated-configurations table:** only after independent review approval merges, add the module/configuration row to `IMPLEMENTATION_STATUS.md` and `config/interop/interoperability-matrix.yaml` with exact `E`-level and sim-vs-field label.
5. **Revocation & re-certification:** if an incident, regression, or flaw invalidates prior evidence, set `review_status: "revoked"`, `granted_level: "none"`, populate `revocation_reason`, downgrade `IMPLEMENTATION_STATUS.md` / `interoperability-matrix.yaml` immediately, and require a fresh submission + independent review to re-certify.

## 5. Author certification checklist

- [ ] Module manifest passes `schemas/module-manifest.schema.json` and `tools/check_config.py`.
- [ ] `manifest_schema_version` is `1.x`, `ros_distro` is `jazzy`, `breaking_changes: false` (or ADR linked).
- [ ] `verification.capabilities.verified` lists **only** capabilities backed by retained checksummed evidence.
- [ ] `safety_attestation` confirms fail-closed behavior, safety gates, and fault reactions are not weakened.
- [ ] `author` and `independent_reviewer` are distinct people/bodies (never self-certified).
- [ ] Every evidence artifact carries a non-placeholder 64-hex SHA-256 digest matching its `E`-level.
- [ ] License & third-party notices comply with `AGPL-3.0-only` and `THIRD_PARTY_NOTICES.md`.

## 6. Example submission candidate

[`config/ecosystem/example-module-submission.yaml`](../../config/ecosystem/example-module-submission.yaml) paired with [`modules/com.valtoryn.payload.tote_carrier_ref/manifest.yaml`](../../modules/com.valtoryn.payload.tote_carrier_ref/manifest.yaml) demonstrates the full workflow. It passes automated conformance (`E0`) and intentionally stays **`granted_level: "none"` / `review_status: "pending_independent_review"`** — **not** self-certified — until an independent reviewer verifies `E1+` evidence.
