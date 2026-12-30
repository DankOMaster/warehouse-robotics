#!/usr/bin/env python3
"""Validate L0-L4 safety mapping, hazard log, fail-closed BT stubs, and fault matrix.

Fails closed on any unbacked safety claim or relaxed fail-closed stub:

* Validates ``config/safety/l0-l4-mapping.yaml`` against
  ``schemas/l0-l4-mapping.schema.json`` and verifies every ``evidence_artifact``
  exists on disk.
* Rejects ``L1``-``L4`` items without ``hardware_test_ref`` (and ``L4`` without
  ``assessor_report_ref``), and rejects ``certified_safety_function_exists: true``
  or ``production_safety_approved: true`` unless every protective-domain and
  regulatory item is at ``L4`` with an assessor report reference.
* Validates ``config/safety/hazard-log.yaml`` against
  ``schemas/hazard-log.schema.json``, verifies ``fault_matrix_rows`` exist in
  ``docs/engineering/FAULT_REACTION_MATRIX.md``, and rejects
  ``risk_assessment_complete: true`` or ``qualified_assessor_reviewed: true``
  while any hazard remains unassessed.
* Directly inspects ``dock_robot_stub.hpp`` and ``payload_stubs.hpp`` to confirm
  every behavior-tree stub returns ``BT::NodeStatus::FAILURE`` and never
  ``BT::NodeStatus::SUCCESS``.
* With ``--check-certification-gate``, exits ``2`` (``blocked``) whenever any
  Section 2 hardware fault reaction is ``[UNRESOLVED]``, any hazard is not
  ``ASSESSED``, any safety item sits below its target level, or external
  assessment is incomplete.

Exit status: 0 valid (or gate pass), 1 schema/invariant/stub violation,
2 certification gate blocked.

Usage::

    python tools/check_safety_track.py --validate-only
    python tools/check_safety_track.py --check-certification-gate
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from valtoryn_tooling.site_pilot_readiness import (
    DEFAULT_FAULT_MATRIX,
    check_fault_reaction_matrix,
)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MAPPING = ROOT / "config" / "safety" / "l0-l4-mapping.yaml"
DEFAULT_MAPPING_SCHEMA = ROOT / "schemas" / "l0-l4-mapping.schema.json"
DEFAULT_HAZARD_LOG = ROOT / "config" / "safety" / "hazard-log.yaml"
DEFAULT_HAZARD_SCHEMA = ROOT / "schemas" / "hazard-log.schema.json"
DEFAULT_STUBS = (
    ROOT / "src" / "valtoryn_task_bt" / "include" / "valtoryn_task_bt" / "dock_robot_stub.hpp",
    ROOT / "src" / "valtoryn_task_bt" / "include" / "valtoryn_task_bt" / "payload_stubs.hpp",
)
LEVEL_ORDER = {"NONE": -1, "L0": 0, "L1": 1, "L2": 2, "L3": 3, "L4": 4}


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


def _fault_matrix_row_ids(path: Path) -> set[int]:
    ids: set[int] = set()
    if not path.exists():
        return ids
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 4 and cells[0].isdigit():
                ids.add(int(cells[0]))
    return ids


def check_fail_closed_stubs(stub_paths: tuple[Path, ...] = DEFAULT_STUBS) -> list[str]:
    """Assert docking and payload BT stubs unconditionally return FAILURE."""
    errors: list[str] = []
    for path in stub_paths:
        if not path.is_file():
            errors.append(f"stub missing: {path}")
            continue
        text = path.read_text(encoding="utf-8")
        if "BT::NodeStatus::SUCCESS" in text:
            errors.append(f"{path.name}: stub must never return BT::NodeStatus::SUCCESS")
        tick_count = len(re.findall(r"BT::NodeStatus\s+tick\s*\(", text))
        fail_count = len(re.findall(r"return\s+BT::NodeStatus::FAILURE\s*;", text))
        if tick_count == 0 or fail_count < tick_count:
            errors.append(
                f"{path.name}: expected at least {tick_count} explicit FAILURE return(s), found {fail_count}"
            )
    return errors


def validate_mapping(
    mapping: dict[str, Any],
    *,
    schema_path: Path = DEFAULT_MAPPING_SCHEMA,
    repo_root: Path = ROOT,
) -> list[str]:
    errors = _schema_errors(mapping, schema_path, "l0-l4-mapping")
    if errors:
        return errors

    seen_ids: set[str] = set()
    items = mapping["items"]
    for item in items:
        iid = item["id"]
        if iid in seen_ids:
            errors.append(f"l0-l4-mapping: duplicate item id {iid!r}")
        seen_ids.add(iid)

        artifact = repo_root / item["evidence_artifact"]
        if not artifact.is_file():
            errors.append(f"{iid}: evidence_artifact not found: {item['evidence_artifact']}")

        lvl = LEVEL_ORDER[item["current_level"]]
        tgt = LEVEL_ORDER[item["target_level"]]
        if lvl > tgt:
            errors.append(f"{iid}: current_level {item['current_level']} exceeds target_level {item['target_level']}")
        if lvl >= 1 and not item.get("hardware_test_ref"):
            errors.append(f"{iid}: level {item['current_level']} requires hardware_test_ref")
        if lvl >= 4 and not item.get("assessor_report_ref"):
            errors.append(f"{iid}: level L4 requires assessor_report_ref")
        if item["role"] in ("protective_safety_domain", "regulatory_assurance") and item["classification"] == "validated" and lvl < 4:
            errors.append(f"{iid}: protective/regulatory item cannot be validated below L4")

    if mapping["certified_safety_function_exists"] or mapping["production_safety_approved"]:
        required_l4 = [
            item
            for item in items
            if item["role"] in ("protective_safety_domain", "regulatory_assurance")
        ]
        not_l4 = [
            item["id"]
            for item in required_l4
            if item["current_level"] != "L4" or not item.get("assessor_report_ref")
        ]
        if not required_l4 or not_l4:
            errors.append(
                "l0-l4-mapping: cannot claim certified/production safety while "
                f"protective/regulatory items lack L4 + assessor_report_ref: {not_l4 or 'none defined'}"
            )
    return errors


def validate_hazard_log(
    hazard_log: dict[str, Any],
    *,
    schema_path: Path = DEFAULT_HAZARD_SCHEMA,
    fault_matrix_path: Path = DEFAULT_FAULT_MATRIX,
) -> list[str]:
    errors = _schema_errors(hazard_log, schema_path, "hazard-log")
    if errors:
        return errors

    matrix_rows = _fault_matrix_row_ids(fault_matrix_path)
    seen_ids: set[str] = set()
    hazards = hazard_log["hazards"]
    for hz in hazards:
        hid = hz["hazard_id"]
        if hid in seen_ids:
            errors.append(f"hazard-log: duplicate hazard_id {hid!r}")
        seen_ids.add(hid)
        for row_id in hz["fault_matrix_rows"]:
            if row_id not in matrix_rows:
                errors.append(f"{hid}: fault_matrix_row #{row_id} not found in {fault_matrix_path.name}")
        if hz["status"] == "ASSESSED" and LEVEL_ORDER[hz["current_level"]] < LEVEL_ORDER[hz["target_level"]]:
            errors.append(f"{hid}: status ASSESSED requires current_level >= target_level")

    if hazard_log["risk_assessment_complete"] or hazard_log["qualified_assessor_reviewed"]:
        open_hz = [h["hazard_id"] for h in hazards if h["status"] != "ASSESSED"]
        if open_hz:
            errors.append(
                "hazard-log: cannot mark risk assessment complete/reviewed with unassessed hazards: "
                + ", ".join(open_hz)
            )
    return errors


def evaluate_certification_gate(
    mapping: dict[str, Any],
    hazard_log: dict[str, Any],
    *,
    fault_matrix_path: Path = DEFAULT_FAULT_MATRIX,
) -> tuple[dict[str, Any], int]:
    """Return (report, exit_code) where exit 2 means blocked on external/hardware evidence."""
    blockers: list[str] = []
    frm_ok, unresolved_rows = check_fault_reaction_matrix(fault_matrix_path)
    if not frm_ok:
        blockers.append(
            f"{len(unresolved_rows)} unresolved hardware fault reaction(s) in {fault_matrix_path.name}"
        )

    below_target = [
        item["id"]
        for item in mapping["items"]
        if LEVEL_ORDER[item["current_level"]] < LEVEL_ORDER[item["target_level"]]
    ]
    if below_target:
        blockers.append(f"{len(below_target)} safety item(s) below target level: {', '.join(below_target)}")

    unassessed_hz = [h["hazard_id"] for h in hazard_log["hazards"] if h["status"] != "ASSESSED"]
    if unassessed_hz:
        blockers.append(f"{len(unassessed_hz)} unassessed hazard(s): {', '.join(unassessed_hz)}")

    if not hazard_log["qualified_assessor_reviewed"]:
        blockers.append("hazard log has not been reviewed by a qualified independent assessor")

    if not mapping["certified_safety_function_exists"]:
        blockers.append("no certified safety function exists (L4 external assessment incomplete)")

    report: dict[str, Any] = {
        "tool": "check_safety_track",
        "certified_safety_function_exists": bool(mapping["certified_safety_function_exists"]),
        "production_safety_approved": bool(mapping["production_safety_approved"]),
        "status": "blocked" if blockers else "pass",
        "counts": {
            "mapping_items": len(mapping["items"]),
            "items_below_target": len(below_target),
            "hazards": len(hazard_log["hazards"]),
            "hazards_unassessed": len(unassessed_hz),
            "unresolved_hw_fault_rows": len(unresolved_rows),
        },
        "blockers": blockers,
        "note": (
            "Software checks never substitute for physical testing or external "
            "conformity assessment (no self-certification permitted)."
        ),
    }
    return report, (2 if blockers else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--hazard-log", type=Path, default=DEFAULT_HAZARD_LOG)
    parser.add_argument("--fault-matrix", type=Path, default=DEFAULT_FAULT_MATRIX)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--check-certification-gate", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    mapping = _load_yaml(args.mapping)
    hazard_log = _load_yaml(args.hazard_log)

    errors: list[str] = []
    errors.extend(validate_mapping(mapping))
    errors.extend(validate_hazard_log(hazard_log, fault_matrix_path=args.fault_matrix))
    errors.extend(check_fail_closed_stubs())
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1

    if args.check_certification_gate:
        report, code = evaluate_certification_gate(
            mapping, hazard_log, fault_matrix_path=args.fault_matrix
        )
        text = json.dumps(report, indent=2, allow_nan=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(text)
        return code

    _, unresolved_rows = check_fault_reaction_matrix(args.fault_matrix)
    print(
        f"safety track valid: {len(mapping['items'])} mapping item(s), "
        f"{len(hazard_log['hazards'])} hazard(s), fail-closed stubs intact; "
        f"{len(unresolved_rows)} unresolved HW fault row(s), certified=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
