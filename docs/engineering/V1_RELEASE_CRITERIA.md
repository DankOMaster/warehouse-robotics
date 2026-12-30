# `v1.0` release criteria and evidence-mapping policy

> **Status:** Pre-release criteria only. **Package version remains `0.1.0` in `pyproject.toml`.** A `v1.0.0` tag must **not** be cut claiming physical validation, live VDA 5050 interoperability, production deployment, or safety certification unless every corresponding evidence gate below passes.
> **Related:** [INTERFACE_COMPATIBILITY_POLICY.md](INTERFACE_COMPATIBILITY_POLICY.md), [RESIDUAL_GAP_REGISTER.md](RESIDUAL_GAP_REGISTER.md), [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [SAFETY_CERTIFICATION_TRACK.md](SAFETY_CERTIFICATION_TRACK.md).

## 1. Evidence-backed release criteria

| Release claim | Required evidence gate | Current status |
|---|---|---|
| Reproducible software build & SBOM | `tools/build_packages.py`, `tools/gen_sbom.py` (CycloneDX 1.5), `tools/audit_deps.py`, `release.yml` SLSA attestation | **Implemented** (CI / release workflow) |
| License & notice completeness | `AGPL-3.0-only` across `pyproject.toml` and all ROS `package.xml`, `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` | **Pass** (`test_project_metadata.py`, `audit_deps.py`) |
| Offline configuration & modularity (Configs A, B, C) | `check_config.py`, `gen_urdf.py` (`mock`/`gazebo`/`physical`), `gen_launch.py`, `simulate_kinematics.py` | **Pass (`E0`/`E1` sim only)** |
| Fleet-scale software envelope | `tools/run_fleet_scale_check.py --fleet-sizes 6,12` | **Pass up to 12 robots (`E1`; `SLO-FC-01` over target `#260`)** |
| Gazebo multi-robot physics | Weekly `.github/workflows/simulation.yml` | **Simulated (`E1`, 2–3 robots only; Config B/C not run)** |
| Physical vehicle & site envelope (`E3`/`E4`) | `tools/e3_report.py`, `tools/site_pilot_readiness.py`, `tools/site_pilot_eval.py`, `tools/check_thresholds.py` | **Blocked (`0 MEASURED` rows, `#18`–`#23`)** |
| Live VDA 5050 interoperability | Checksummed transcript per [VDA5050_LIVE_INTEROP.md](VDA5050_LIVE_INTEROP.md) | **Blocked (`BLOCKED-HW/LIVE`, `#259`/`#347`)** |
| Functional safety / certification (`L1`–`L4`) | `tools/check_safety_track.py --check-certification-gate` + external assessor report | **Blocked (`L0` / `NONE` only; `certified=false`)** |
| Tag / version alignment | `pyproject.toml` version matches git tag `vX.Y.Z` (`release.yml`) | **Not tagged `1.0.0`** (stays `0.1.0`) |

Run the offline checker anytime:

```bash
python tools/check_release_readiness.py --validate-only
python tools/check_release_readiness.py --target-release v1.0.0
```

## 2. Release notes template (claim → evidence mapping)

```markdown
## Release vX.Y.Z (YYYY-MM-DD)

- **Repository commit / tag:** `<sha>` / `vX.Y.Z`
- **Build & provenance:** wheels/sdists `SHA256SUMS.txt`, CycloneDX 1.5 SBOM, SLSA attestation URL
- **License:** AGPL-3.0-only (`THIRD_PARTY_NOTICES.md` reviewed)

### Claims and supporting evidence artifacts

| Claim | Evidence level | Artifact / CI run | Scope / limit |
|---|---|---|---|
| Config A / B / C static validation | `E0` | `check_config.py` / CI URL | No physical validation |
| Fleet-scale software sim | `E1` | `run_fleet_scale_check.py` | Max 12 robots (`SLO-FC-01` limit noted) |
| VDA 5050 gateway | `E1` / `NONE` | `mosquitto_smoke_check.py` | Broker only unless live-master transcript attached |
| Safety posture | `L0` / `NONE` | `check_safety_track.py` | No certified safety function unless L4 report linked |

### Explicitly NOT claimed in this release
- Physical validation beyond linked E3/E4 reports
- Safety certification or operation near people without independent certified hardware + assessment
- Live VDA 5050 interoperability without a checksummed master transcript
- Remaining items in `docs/engineering/RESIDUAL_GAP_REGISTER.md`
```

## 3. Versioned documentation snapshot policy

On every tagged release:

1. Record the exact commit SHA alongside `IMPLEMENTATION_STATUS.md`, `SAFETY_CERTIFICATION_TRACK.md`, `RESIDUAL_GAP_REGISTER.md`, and `config/interop/interoperability-matrix.yaml` via the immutable Git tag (do not copy stale prose forward without re-checking).
2. Attach checksummed `SHA256SUMS.txt` and CycloneDX 1.5 SBOM to the GitHub Release (`release.yml`).
3. Never retroactively rewrite release tags or documentation snapshots for an already-published tag; issue a new patch release or addendum if a post-release incident narrows a claim (`FIELD_OPERATIONS_RUNBOOK.md §2`).
