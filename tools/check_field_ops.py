#!/usr/bin/env python3
"""Fail-closed validator and gate checks for field operations and continuous calibration.

Supports four offline checks (no hardware, no live fleet master required):

* ``--validate-only``: validates incident template, calibration template, and
  regression catalog against their JSON Schemas, checks referenced artifact
  paths exist, and enforces mode/status honesty (``hardware_required`` ->
  ``blocked_hardware``, ``live_external_required`` -> ``blocked_live``).
* ``--check-deploy --site <yaml>``: checks whether a candidate site profile is
  inside the repository's validated envelope (Config A/B, fleet size, E3/E4
  record, hardware fault-reaction matrix, and L4 safety status). Exits ``2``
  (``blocked``) whenever any physical/safety prerequisite is missing or out of
  envelope.
* ``--check-calibration <candidate.yaml> [--baseline <baseline.yaml>]``:
  computes parameter diffs and blocks promotion on simulation-only evidence
  (``blocked_evidence``, exit ``2``), excessive drift, or failed regression
  checks (``blocked_regression``, exit ``1``).
* ``verify_provenance_chain(chain)``: programmatic check linking
  ``field_log`` -> ``calibration_artifact`` -> ``validation_report`` ->
  ``status_doc`` with SHA-256 and strict ``measured_field`` labeling.

Exit status: 0 valid/pass, 1 schema/regression error, 2 blocked on missing
physical, live, or safety evidence.

Usage::

    python tools/check_field_ops.py --validate-only
    python tools/check_field_ops.py --check-deploy --site config/sites/multi-site-demo.yaml
    python tools/check_field_ops.py --check-calibration config/field_ops/calibration-template.yaml
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from valtoryn_tooling import check_safety_track
from valtoryn_tooling.site_pilot_readiness import (
    DEFAULT_FAULT_MATRIX,
    check_fault_reaction_matrix,
)

ROOT = Path(__file__).resolve().parent.parent
INCIDENT_TEMPLATE = ROOT / "config" / "field_ops" / "incident-template.yaml"
INCIDENT_SCHEMA = ROOT / "schemas" / "incident-record.schema.json"
CALIBRATION_TEMPLATE = ROOT / "config" / "field_ops" / "calibration-template.yaml"
CALIBRATION_SCHEMA = ROOT / "schemas" / "calibration-artifact.schema.json"
REGRESSION_CATALOG = ROOT / "config" / "field_ops" / "regression-catalog.yaml"
REGRESSION_SCHEMA = ROOT / "schemas" / "field-regression.schema.json"

MAX_SIM_FLEET_SIZE = 12
MAX_GAZEBO_FLEET_SIZE = 3
MAX_PHYSICAL_FLEET_SIZE = 0
ALLOWED_CONFIGS = {
    "config/robots/ref-amr-diff-v1.yaml",
    "config/robots/ref-amr-diff-v2.yaml",
}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ZERO_HASH = "0" * 64


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: YAML document must be a mapping")
    return data


def _schema_errors(doc: dict[str, Any], schema_path: Path, label: str) -> list[str]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for err in sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{label} schema: {loc}: {err.message}")
    return errors


def _fault_matrix_rows(path: Path) -> set[int]:
    rows: set[int] = set()
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 4 and cells[0].isdigit():
                rows.add(int(cells[0]))
    return rows


def validate_incident_record(
    record: dict[str, Any],
    *,
    schema_path: Path = INCIDENT_SCHEMA,
    fault_matrix_path: Path = DEFAULT_FAULT_MATRIX,
) -> list[str]:
    errors = _schema_errors(record, schema_path, "incident-record")
    if errors:
        return errors

    matrix_rows = _fault_matrix_rows(fault_matrix_path)
    for row_id in record["fault_matrix_rows"]:
        if row_id not in matrix_rows:
            errors.append(f"{record['incident_id']}: fault_matrix_row #{row_id} not in {fault_matrix_path.name}")

    if record["status"] != "template" and record["severity"] == "SEV-1" and record["pir_completed"]:
        if not record["evidence_artifacts"]:
            errors.append(f"{record['incident_id']}: closed/completed SEV-1 requires evidence_artifacts")
        if record["category"] == "safety" and not record["claims_narrowed"]:
            errors.append(
                f"{record['incident_id']}: completed safety SEV-1 PIR must record claims_narrowed decision"
            )
    return errors


def validate_regression_catalog(
    catalog: dict[str, Any],
    *,
    schema_path: Path = REGRESSION_SCHEMA,
    repo_root: Path = ROOT,
) -> list[str]:
    errors = _schema_errors(catalog, schema_path, "field-regression")
    if errors:
        return errors

    seen: set[str] = set()
    expected_status = {
        "software_deterministic": "active_ci",
        "hardware_required": "blocked_hardware",
        "live_external_required": "blocked_live",
    }
    for entry in catalog["regressions"]:
        rid = entry["regression_id"]
        if rid in seen:
            errors.append(f"field-regression: duplicate regression_id {rid!r}")
        seen.add(rid)
        if not (repo_root / entry["evidence_artifact"]).is_file():
            errors.append(f"{rid}: evidence_artifact not found: {entry['evidence_artifact']}")
        want = expected_status[entry["mode"]]
        if entry["status"] != want:
            errors.append(
                f"{rid}: mode {entry['mode']!r} requires status {want!r}, got {entry['status']!r}"
            )
    return errors


def evaluate_calibration_gate(
    candidate: dict[str, Any],
    baseline: dict[str, Any] | None = None,
    *,
    schema_path: Path = CALIBRATION_SCHEMA,
    max_drift_pct: float = 10.0,
) -> tuple[dict[str, Any], int]:
    """Check calibration schema, evidence level, parameter drift, and regression checks."""
    errors = _schema_errors(candidate, schema_path, "calibration-artifact")
    if errors:
        return {"tool": "check_field_ops", "status": "invalid", "errors": errors}, 1

    blockers: list[str] = []
    regressions: list[str] = []
    diffs: dict[str, dict[str, float | None]] = {}

    for param, raw_val in candidate["parameters"].items():
        if isinstance(raw_val, bool) or not math.isfinite(float(raw_val)):
            regressions.append(f"parameter {param!r} is non-finite")
            continue
        val = float(raw_val)
        if baseline is not None and param in baseline.get("parameters", {}):
            base_val = float(baseline["parameters"][param])
            delta = val - base_val
            pct = (abs(delta) / abs(base_val) * 100.0) if abs(base_val) > 1e-12 else None
            diffs[param] = {
                "baseline": base_val,
                "candidate": val,
                "delta": round(delta, 6),
                "pct_change": round(pct, 3) if pct is not None else None,
            }
            if pct is not None and pct > max_drift_pct:
                regressions.append(
                    f"parameter {param!r} drifted {pct:.2f}% (limit {max_drift_pct:.2f}%)"
                )
        else:
            diffs[param] = {"baseline": None, "candidate": val, "delta": None, "pct_change": None}

    for check in candidate["regression_checks"]:
        if not check["passed"]:
            regressions.append(f"regression check failed: {check['name']}")

    if candidate["evidence_level"] in ("E0", "E1"):
        blockers.append(
            f"evidence_level {candidate['evidence_level']} is simulation/static only; "
            "E2+ physical data required to promote calibration"
        )
    if candidate["source_log_sha256"] == _ZERO_HASH:
        blockers.append("source_log_sha256 is a zero placeholder")

    if regressions:
        status = "blocked_regression"
        code = 1
    elif blockers:
        status = "blocked_evidence"
        code = 2
    else:
        status = "promoted_eligible"
        code = 0

    report: dict[str, Any] = {
        "tool": "check_field_ops",
        "check": "calibration_gate",
        "artifact_id": candidate["artifact_id"],
        "calibration_version": candidate["calibration_version"],
        "evidence_level": candidate["evidence_level"],
        "status": status,
        "diffs": diffs,
        "regression_failures": regressions,
        "evidence_blockers": blockers,
        "note": "Promotion requires E2+ measured logs, non-placeholder SHA-256, bounded drift, and passing regression checks.",
    }
    return report, code


def check_pre_deployment_envelope(
    site_cfg: dict[str, Any],
    *,
    e3_report_passed: bool = False,
    e4_pilot_passed: bool = False,
    live_vda_master_tested: bool = False,
    fault_matrix_path: Path = DEFAULT_FAULT_MATRIX,
    safety_mapping_path: Path = check_safety_track.DEFAULT_MAPPING,
) -> tuple[dict[str, Any], int]:
    """Fail-closed pre-deployment check tying site config to validated envelope."""
    blockers: list[str] = []
    sites = site_cfg.get("sites")
    if not isinstance(sites, list) or not sites:
        return {"tool": "check_field_ops", "status": "blocked", "blockers": ["no sites defined"]}, 2

    env = str(site_cfg.get("environment", "unknown"))
    for site in sites:
        sid = str(site.get("site_id", "<unknown>"))
        robots = site.get("robots") or []
        count = len(robots)
        if env == "simulation_only" and count > MAX_SIM_FLEET_SIZE:
            blockers.append(
                f"{sid}: fleet size {count} exceeds software-simulated limit ({MAX_SIM_FLEET_SIZE})"
            )
        if env != "simulation_only" and count > MAX_PHYSICAL_FLEET_SIZE:
            blockers.append(
                f"{sid}: environment {env!r} requests {count} physical robot(s); physical validated limit is {MAX_PHYSICAL_FLEET_SIZE}"
            )
        for robot in robots:
            cref = str(robot.get("config_ref", ""))
            if cref not in ALLOWED_CONFIGS:
                blockers.append(f"{sid}: robot config {cref!r} is outside Config A/B baseline")

    if env != "simulation_only":
        if not e3_report_passed:
            blockers.append("missing passing physical E3 vehicle validation report (#21)")
        if not e4_pilot_passed:
            blockers.append("missing passing E4 site-pilot evaluation report (#22)")
        if not live_vda_master_tested:
            blockers.append("VDA 5050 live third-party fleet master remains untested (#259/#347)")

    frm_ok, unresolved = check_fault_reaction_matrix(fault_matrix_path)
    if not frm_ok:
        blockers.append(
            f"{len(unresolved)} unresolved hardware fault reaction(s) in {fault_matrix_path.name}"
        )

    mapping = _load_yaml(safety_mapping_path)
    if not mapping.get("certified_safety_function_exists", False):
        blockers.append("no certified safety function exists (L1-L4 external assessment incomplete)")

    report: dict[str, Any] = {
        "tool": "check_field_ops",
        "check": "pre_deployment_envelope",
        "environment": env,
        "status": "blocked" if blockers else "in_envelope",
        "deployment_approved": False,
        "limits": {
            "max_software_sim_fleet": MAX_SIM_FLEET_SIZE,
            "max_gazebo_sim_fleet": MAX_GAZEBO_FLEET_SIZE,
            "max_physical_fleet": MAX_PHYSICAL_FLEET_SIZE,
        },
        "blockers": blockers,
    }
    return report, (2 if blockers else 0)


def verify_provenance_chain(chain: dict[str, Any]) -> list[str]:
    """Validate field_log -> calibration_artifact -> validation_report -> status_doc links."""
    errors: list[str] = []
    for link in ("field_log", "calibration_artifact", "validation_report", "status_doc"):
        entry = chain.get(link)
        if not isinstance(entry, dict):
            errors.append(f"provenance: missing object {link!r}")
            continue
        if not str(entry.get("ref", "")).strip():
            errors.append(f"provenance: {link}.ref must be non-empty")
        sha = str(entry.get("sha256", ""))
        if not _SHA256_RE.fullmatch(sha) or sha == _ZERO_HASH:
            errors.append(f"provenance: {link}.sha256 must be a non-placeholder 64-hex digest")

    field_log = chain.get("field_log")
    if isinstance(field_log, dict):
        if field_log.get("label") == "measured_field" and field_log.get("evidence_level") not in ("E2", "E3", "E4"):
            errors.append(
                "provenance: field_log labeled 'measured_field' must carry evidence_level E2, E3, or E4"
            )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--check-deploy", action="store_true")
    parser.add_argument("--site", type=Path, default=ROOT / "config" / "sites" / "multi-site-demo.yaml")
    parser.add_argument("--check-calibration", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    def _emit(payload: dict[str, Any], code: int) -> int:
        text = json.dumps(payload, indent=2, allow_nan=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(text)
        return code

    if args.check_deploy:
        report, code = check_pre_deployment_envelope(_load_yaml(args.site))
        return _emit(report, code)

    if args.check_calibration is not None:
        base = _load_yaml(args.baseline) if args.baseline is not None else None
        report, code = evaluate_calibration_gate(_load_yaml(args.check_calibration), base)
        return _emit(report, code)

    incident = _load_yaml(INCIDENT_TEMPLATE)
    calibration = _load_yaml(CALIBRATION_TEMPLATE)
    catalog = _load_yaml(REGRESSION_CATALOG)
    errors = []
    errors.extend(validate_incident_record(incident))
    errors.extend(_schema_errors(calibration, CALIBRATION_SCHEMA, "calibration-artifact"))
    errors.extend(validate_regression_catalog(catalog))
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1

    active = sum(1 for r in catalog["regressions"] if r["status"] == "active_ci")
    blocked = len(catalog["regressions"]) - active
    print(
        f"field ops valid: templates OK, {len(catalog['regressions'])} regression(s) "
        f"({active} active_ci, {blocked} blocked_hw/live)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
