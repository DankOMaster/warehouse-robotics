# Public interface versioning and compatibility policy (`v1.0` preparation)

> **Status:** Active pre-`1.0` stabilization policy (package version remains `0.1.0` in `pyproject.toml`). Defines compatibility, deprecation, and breaking-change review rules before any `v1.0.0` tag. Does not claim production deployment or safety certification.
> **Related:** [V1_RELEASE_CRITERIA.md](V1_RELEASE_CRITERIA.md), [RESIDUAL_GAP_REGISTER.md](RESIDUAL_GAP_REGISTER.md), [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [ADR-017](../architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-017--consolidated-operator-ui-shell-python-312-floor-and-language-boundary).

## 1. Public surface inventory

| Surface | Path / contract | Schema / version | Stability tier | Compatibility rule |
|---|---|---|---|---|
| Order HTTP API (`/api/v1`) | `src/valtoryn_facility/valtoryn_facility/api_routes_v1.py` | `/api/v1` | **Pre-`1.0` frozen target** | Additive fields only; existing status codes, idempotency, and RBAC scopes (`wms`, `operator`, `gateway:<id>`, `admin`) preserved |
| Digital-twin HTTP API (`/api/v2`) | `src/valtoryn_facility/valtoryn_facility/api_routes_v2.py` | `/api/v2` | **Evolving (`#352`)** | Input validation still tightening; breaking changes require explicit note in `CHANGELOG.md` |
| Robot configuration schema | `schemas/robot-config.schema.json` | `1.0.0` | **Frozen `1.x` contract** | Additive optional properties only; major bump for removed/renamed/tightened required fields |
| Module manifest schema | `schemas/module-manifest.schema.json` | `1.0.0` | **Frozen `1.x` contract** | SemVer range matching (`check_config.py`); `safety.claim: "safety_certified"` prohibited without linked `L4` assessor report |
| Facility graph schema | `schemas/facility-map.schema.json` | `1.0.0` | **Frozen `1.x` contract** | Independent `facility_map_version` monotonically increments per map edit; schema changes follow SemVer |
| ROS 2 hardware plugin boundary | `valtoryn_diff_drive/DiffDriveHardware` (`hardware_interface::SystemInterface`) | `0.1.0` | **Software-stable / HW unvalidated** | Same `velocity` command and `position`/`velocity` state interfaces across `mock`, `gazebo`, and `physical` (`HARDWARE_ABSTRACTION.md §8`) |
| Behavior-tree stub boundary | `dock_robot_stub.hpp`, `payload_stubs.hpp` | `0.1.0` | **Fail-closed contract** | Must return `BT::NodeStatus::FAILURE` until physical mechanisms and `L1`–`L3` validation exist |
| VDA 5050 v3 exporter & gateway | `schemas/vda5050/`, `exporters.py`, `vda_mqtt.py` | VDA `3.0.0` (gaps vs `3.0.1`) | **Prototype / external-untested** | Optional external gateway only (`FR-F2`); open gaps `#256`, `#322`, `#323`, `#329`, `#363`, `#259`/`#347` |
| Governance schemas | `schemas/{multi-site,interoperability-matrix,l0-l4-mapping,hazard-log,incident-record,calibration-artifact,field-regression,e3-report,slo-definitions}.schema.json` | `1.0.0`–`1.1.0` | **Stable additive** | Checked by offline tools in `.github/scripts/python-checks.sh` |

## 2. Deprecation policy

1. **Pre-`1.0` (`0.x`):** deprecations must be noted in `CHANGELOG.md` and emit a warning or error clearly identifying the replacement.
2. **Post-`1.0` target:** any deprecated public endpoint, CLI flag, or schema field stays supported for at least **one minor release cycle** (with `CHANGELOG.md` notice and migration note) before removal in the next **major** release.
3. **Security and fail-closed exceptions:** unsafe defaults, missing input checks, or false-positive stubs may be tightened immediately without a deprecation window (recorded in `CHANGELOG.md`).

## 3. Breaking-change review process

Before merging a breaking change to any surface above:

1. Record the rationale, alternatives, and migration path in an ADR under `docs/architecture/ARCHITECTURE_DECISION_RECORDS.md` (or linked issue for narrow API fixes).
2. Update the affected JSON Schema (`schema_version` / `manifest_schema_version`), generator, and backward-compatibility tests.
3. Verify Config A (`ref-amr-diff-v1.yaml`), Config B (`ref-amr-diff-v2.yaml`), and Config C (`ref-amr-diff-v3-heavy-deck.yaml`) all keep passing `check_config.py`, `gen_urdf.py`, `gen_launch.py`, and `simulate_kinematics.py`.
4. Update `IMPLEMENTATION_STATUS.md`, `CHANGELOG.md`, and `config/interop/interoperability-matrix.yaml` in the same PR (or maintainer follow-up per `CONTRIBUTING.md`).
5. Require maintainer review (`MAINTAINERS.md`) before merge.
