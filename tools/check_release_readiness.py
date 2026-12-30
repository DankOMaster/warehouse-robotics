#!/usr/bin/env python3
"""Evidence-gated release readiness checker for Valtoryn (pre-v1.0 stabilization).

Validates repository release hygiene offline without asserting physical, live,
or safety certification evidence:

* ``--validate-only``: verifies ``pyproject.toml`` license/version, required
  legal notices (``LICENSE``, ``NOTICE``, ``THIRD_PARTY_NOTICES.md``), valid
  JSON Schemas under ``schemas/``, every robot config passes ``check_config.py``,
  every robot config and module manifest appears in
  ``config/interop/interoperability-matrix.yaml``, safety stubs stay
  fail-closed, and field-ops templates/catalog validate.
* ``--target-release v1.0.0``: additionally evaluates the evidence gates
  required before cutting a ``v1.0.0`` claim (version tag alignment, measured
  F-dimension thresholds, unresolved hardware fault reactions, safety
  certification, and live VDA 5050 master status). Exits ``2`` (``blocked``)
  while any evidence gate remains open.

Exit status: 0 valid/pass, 1 hygiene error, 2 target release blocked.

Usage::

    python tools/check_release_readiness.py --validate-only
    python tools/check_release_readiness.py --target-release v1.0.0
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml

from valtoryn_tooling import (
    check_config,
    check_field_ops,
    check_safety_track,
)
from valtoryn_tooling.site_pilot_readiness import (
    DEFAULT_FAULT_MATRIX,
    check_fault_reaction_matrix,
)

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_LEGAL = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")
PYPROJECT = ROOT / "pyproject.toml"
CONFIG_DIR = ROOT / "config" / "robots"
MODULES_DIR = ROOT / "modules"
SCHEMAS_DIR = ROOT / "schemas"
INTEROP_MATRIX = ROOT / "config" / "interop" / "interoperability-matrix.yaml"
THRESHOLDS = ROOT / "config" / "thresholds" / "f-dimensions.yaml"


def _read_pyproject_meta() -> tuple[str, str]:
    text = PYPROJECT.read_text(encoding="utf-8")
    ver_m = re.search(r'^version\s*=\s*"([^"]+)"', text, flags=re.M)
    lic_m = re.search(r'^license\s*=\s*\{\s*text\s*=\s*"([^"]+)"\s*\}', text, flags=re.M)
    return (ver_m.group(1) if ver_m else "", lic_m.group(1) if lic_m else "")


def validate_release_hygiene(repo_root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    version, license_id = _read_pyproject_meta()
    if not version:
        errors.append("pyproject.toml: missing project.version")
    if license_id != "AGPL-3.0-only":
        errors.append(f"pyproject.toml: expected AGPL-3.0-only license, got {license_id!r}")

    for name in REQUIRED_LEGAL:
        if not (repo_root / name).is_file():
            errors.append(f"missing required legal file: {name}")

    for spath in sorted((repo_root / "schemas").rglob("*.json")):
        try:
            doc = json.loads(spath.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{spath.relative_to(repo_root)}: invalid JSON: {exc}")
            continue
        if not isinstance(doc, dict) or "$schema" not in doc or "type" not in doc:
            errors.append(f"{spath.relative_to(repo_root)}: schema missing $schema or type")

    cfg_schema = check_config.load_yaml(check_config.CONFIG_SCHEMA)
    man_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)
    cfg_paths = sorted((repo_root / "config" / "robots").glob("*.yaml"))
    for cpath in cfg_paths:
        errors.extend(check_config.check_config(cpath, cfg_schema, man_schema))
    errors.extend(check_config.check_all_manifests(man_schema))

    matrix = yaml.safe_load((repo_root / "config" / "interop" / "interoperability-matrix.yaml").read_text(encoding="utf-8"))
    subjects = {entry["subject"] for entry in matrix.get("matrix", [])}
    for cpath in cfg_paths:
        cfg_doc = check_config.load_yaml(cpath)
        variant = str(cfg_doc.get("robot", {}).get("variant", ""))
        if not any(s.endswith(f":{cpath.stem}") or (variant and variant in s) for s in subjects):
            errors.append(f"interoperability matrix missing robot config {cpath.name}")
    for mpath in sorted((repo_root / "modules").glob("*/manifest.yaml")):
        mod_name = mpath.parent.name
        if f"module:{mod_name}" not in subjects:
            errors.append(f"interoperability matrix missing module:{mod_name}")

    errors.extend(check_safety_track.check_fail_closed_stubs())
    catalog = yaml.safe_load((repo_root / "config" / "field_ops" / "regression-catalog.yaml").read_text(encoding="utf-8"))
    errors.extend(check_field_ops.validate_regression_catalog(catalog, repo_root=repo_root))
    return errors


def evaluate_target_release(target_release: str) -> tuple[dict[str, Any], int]:
    version, license_id = _read_pyproject_meta()
    target_ver = target_release.lstrip("v")
    blockers: list[str] = []

    if version != target_ver:
        blockers.append(f"pyproject.toml version is {version!r}, not target {target_ver!r}")

    thresholds = yaml.safe_load(THRESHOLDS.read_text(encoding="utf-8"))
    rows = thresholds.get("thresholds") or thresholds.get("rows") or []
    measured_count = sum(1 for r in rows if isinstance(r, dict) and str(r.get("status", "")).upper() == "MEASURED")
    if measured_count == 0:
        blockers.append("0 MEASURED F-dimension thresholds in config/thresholds/f-dimensions.yaml (#23)")

    frm_ok, unresolved = check_fault_reaction_matrix(DEFAULT_FAULT_MATRIX)
    if not frm_ok:
        blockers.append(f"{len(unresolved)} unresolved hardware fault reaction(s) in FAULT_REACTION_MATRIX.md")

    mapping = yaml.safe_load(check_safety_track.DEFAULT_MAPPING.read_text(encoding="utf-8"))
    if not mapping.get("certified_safety_function_exists", False):
        blockers.append("no certified safety function exists (L1-L4 external assessment incomplete)")

    matrix = yaml.safe_load(INTEROP_MATRIX.read_text(encoding="utf-8"))
    gw = next((e for e in matrix["matrix"] if e["subject"] == "gateway:vda5050_mqtt"), None)
    if gw is None or gw["cells"].get("vda5050_live_fleet_master", {}).get("status") != "tested":
        blockers.append("VDA 5050 live third-party fleet master remains untested (#259/#347)")

    report: dict[str, Any] = {
        "tool": "check_release_readiness",
        "current_version": version,
        "target_release": target_release,
        "license": license_id,
        "status": "blocked" if blockers else "ready",
        "production_approved": False,
        "safety_certified": False,
        "measured_f_thresholds": measured_count,
        "blockers": blockers,
    }
    return report, (2 if blockers else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--target-release", default=None, help="e.g. v1.0.0")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    errors = validate_release_hygiene()
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1

    if args.target_release:
        report, code = evaluate_target_release(args.target_release)
        text = json.dumps(report, indent=2, allow_nan=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(text)
        return code

    version, license_id = _read_pyproject_meta()
    print(f"release hygiene OK: version={version}, license={license_id}, configs/modules/schemas/stubs valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
