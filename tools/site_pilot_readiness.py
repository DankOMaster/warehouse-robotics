#!/usr/bin/env python3
"""E4 site-pilot readiness gate (issue #22, SITE_PILOT.md SP-G1).

Checks recorded prerequisites (SP-1..SP-6), validates the E3 report with
``tools/e3_report.py`` (schema, measured data, ground-truth calibration, repeat
floor, passing MEASURED thresholds, fault-injection evidence), enforces E3
freshness and signature metadata, verifies robot/variant match when declared,
checks that site floors, payload, speed, aisle width, and floor/payload/speed
combinations lie inside E3-validated conditions, and blocks when
``docs/engineering/FAULT_REACTION_MATRIX.md`` lists ``[UNRESOLVED]`` hardware
reactions.

Software-side groundwork only: cannot verify the safety case, site agreement,
or physical hardware. Exit status: 0 ready, 1 invalid record, 2 blocked.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from valtoryn_tooling import e3_report

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "site-pilot-conditions.schema.json"
DEFAULT_FAULT_MATRIX = ROOT / "docs" / "engineering" / "FAULT_REACTION_MATRIX.md"
DEFAULT_MAX_E3_AGE_DAYS = 180

PREREQUISITES = (
    ("SP-1", "phase5_closure", "Bench closure record"),
    ("SP-2", "e3_report", "E3 vehicle validation for this variant"),
    ("SP-3", "site_agreement", "signed site agreement"),
    ("SP-4", "safety_case", "ISO 3691-4 safety-case reference"),
    ("SP-5", "site_survey", "site survey"),
    ("SP-6", "logging_plan", "logging plan for both logs"),
)

SURVEY_CHECKLIST_ITEMS = (
    "floor_condition",
    "aisle_widths_measured",
    "obstacles_mapped",
    "charging_zones_verified",
    "network_coverage_logged",
)

SAFETY_BOUNDARY = {
    "software_gate_scope": "groundwork_only",
    "safety_certified": False,
    "production_ready": False,
    "required_for_real_pilot": [
        "independent_safety_controller",
        "protective_scanner",
        "emergency_stop",
        "safe_torque_off_sto",
        "risk_assessment",
        "qualified_conformity_assessment",
    ],
    "fail_closed_stubs": [
        "behavior_tree_docking",
        "payload_pick_drop",
    ],
}


def load_record(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: record must be a mapping")
    return data


def _semantic_errors(record: dict) -> list[str]:
    errors: list[str] = []
    domain = record.get("domain") or {}
    floors = domain.get("floors")
    if isinstance(floors, list):
        if len(set(map(str, floors))) != len(floors):
            errors.append("domain.floors contains duplicates")
        if any(not str(f).strip() for f in floors):
            errors.append("domain.floors contains an empty label")
    mix = record.get("task_mix")
    if isinstance(mix, list):
        classes = [str(item.get("class")) for item in mix if isinstance(item, dict)]
        if len(set(classes)) != len(classes):
            errors.append("task_mix contains duplicate task classes")
    return errors


def validate_record(record: dict) -> list[str]:
    """Structural validity of the readiness record itself."""
    errors: list[str] = []
    try:
        import jsonschema
    except ImportError:
        jsonschema = None
    if jsonschema is not None and SCHEMA_PATH.exists():
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(record), key=lambda e: list(e.path)):
            path = "/".join(str(p) for p in err.path) or "<root>"
            errors.append(f"schema: {path}: {err.message}")
    errors += _semantic_errors(record)
    return errors


def _is_placeholder(value) -> bool:
    return e3_report._is_placeholder(value)


def _string_set(value) -> set[str]:
    return {str(v) for v in value} if isinstance(value, list) else set()


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _finite_numbers(value: object) -> list[float] | None:
    if not isinstance(value, list):
        return None
    out: list[float] = []
    for item in value:
        num = _finite_number(item)
        if num is None:
            return None
        out.append(num)
    return out


def _load_e3_report(path: Path) -> tuple[dict | None, str | None]:
    if not path.exists():
        return None, f"E3 report not found: {path}"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"E3 report is not valid JSON: {exc}"
    if not isinstance(report, dict):
        return None, "E3 report is not a JSON object"
    return report, None


def _parse_iso_utc(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _has_valid_signature(report: dict) -> tuple[bool, str]:
    sig = report.get("signature")
    if isinstance(sig, str):
        if not _is_placeholder(sig):
            return True, f"E3 report signature present ({sig.strip()[:32]})"
        return False, "E3 report signature is empty or a placeholder"
    if isinstance(sig, dict):
        signer = sig.get("signed_by")
        value = sig.get("value")
        if not _is_placeholder(signer) and not _is_placeholder(value):
            return True, f"E3 report signed by {str(signer).strip()}"
        return False, "E3 report signature object must include non-placeholder 'signed_by' and 'value'"
    return False, "E3 report is unsigned (missing 'signature')"


def _has_measured_data(report: dict) -> tuple[bool, str]:
    if report.get("synthetic") is True:
        return False, "E3 report is marked synthetic; synthetic data cannot support E4"
    blockers = report.get("blockers")
    if isinstance(blockers, list) and blockers:
        return False, f"E3 report contains {len(blockers)} blocker(s)"
    conditions = report.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        return False, "E3 report contains no measured conditions"
    empty = []
    for cond in conditions:
        if not isinstance(cond, dict):
            return False, "E3 report condition entry is not an object"
        cid = str(cond.get("id", "<unknown>"))
        runs = cond.get("runs")
        metrics = cond.get("metrics")
        if not isinstance(runs, int) or isinstance(runs, bool) or runs < 1:
            empty.append(f"{cid} (runs={runs!r})")
        elif not isinstance(metrics, dict) or not metrics:
            empty.append(f"{cid} (empty metrics)")
    if empty:
        return False, "E3 report is missing measured data for condition(s): " + ", ".join(empty)
    return True, f"E3 report contains measured data for {len(conditions)} condition(s)"


def check_fault_reaction_matrix(path: Path) -> tuple[bool, list[str]]:
    """Return (ok, unresolved_rows) for Section 2 hardware reactions in the matrix."""
    if not path.exists():
        return False, [f"fault-reaction matrix not found: {path}"]
    text = path.read_text(encoding="utf-8")
    in_section_2 = False
    unresolved: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"^##\s+2\.", stripped):
            in_section_2 = True
            continue
        if in_section_2 and re.match(r"^##\s+\d+\.", stripped):
            break
        if in_section_2 and stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 4 and cells[0].isdigit():
                if "UNRESOLVED" in cells[3].upper() or "UNDEFINED" in cells[3].upper():
                    unresolved.append(f"#{cells[0]} {cells[1]}")
    return (not unresolved), unresolved


def _uncovered_floors(
    conditions: object, site_floors: set[str], site_payload: float, site_speed: float
) -> list[str]:
    if not isinstance(conditions, list):
        return sorted(site_floors)
    tuples: list[tuple[str, float, float]] = []
    for cond in conditions:
        if not isinstance(cond, dict):
            continue
        p = _finite_number(cond.get("payload_kg"))
        s = _finite_number(cond.get("speed_mps"))
        if p is not None and s is not None:
            tuples.append((str(cond.get("floor")), p, s))
    missing: list[str] = []
    for floor in sorted(site_floors):
        covered = any(
            cf == floor and site_payload <= cp + 1e-9 and site_speed <= cs + 1e-9
            for cf, cp, cs in tuples
        )
        if not covered:
            missing.append(floor)
    return missing


def evaluate(
    record: dict,
    *,
    max_e3_age_days: int = DEFAULT_MAX_E3_AGE_DAYS,
    as_of: datetime | None = None,
    fault_matrix_path: Path | None = DEFAULT_FAULT_MATRIX,
) -> tuple[dict, int, list[str]]:
    """Check readiness. Returns (report, exit_code, printed lines)."""
    checks: list[dict] = []
    lines: list[str] = []
    now = as_of.astimezone(timezone.utc) if as_of is not None else datetime.now(timezone.utc)

    def add(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "status": "pass" if ok else "blocked", "detail": detail})
        if not ok:
            lines.append(f"BLOCK {cid}: {detail}")

    for cid, field, label in PREREQUISITES:
        value = record.get(field)
        if _is_placeholder(value):
            add(cid, False, f"{label} is missing or still a placeholder ({field})")
        else:
            add(cid, True, f"{label}: {value}")

    checklist = record.get("site_survey_checklist")
    if isinstance(checklist, dict):
        incomplete = [k for k in SURVEY_CHECKLIST_ITEMS if checklist.get(k) is not True]
        add(
            "SP-5c",
            not incomplete,
            "site survey checklist complete"
            if not incomplete
            else f"incomplete site survey checklist item(s): {', '.join(incomplete)}",
        )

    report_path = Path(str(record.get("e3_report") or ""))
    e3, load_error = (None, None)
    if not _is_placeholder(report_path):
        e3, load_error = _load_e3_report(report_path)

    e3_summary: dict = {"path": str(report_path)}
    if load_error or e3 is None:
        add("DOM-0", False, load_error or "E3 report unavailable")
    else:
        e3_summary.update(
            {
                "tool": e3.get("tool"),
                "evidence": e3.get("evidence"),
                "status": e3.get("status"),
                "robot": e3.get("robot"),
                "variant": e3.get("variant"),
                "generated_at": e3.get("generated_at"),
                "domain": e3.get("domain"),
            }
        )
        type_ok = (
            e3.get("tool") == "e3_campaign"
            and e3.get("evidence") == "E3"
            and e3.get("synthetic") is not True
        )
        add(
            "DOM-0",
            type_ok,
            "E3 report is an e3_campaign report labelled E3"
            if type_ok
            else f"unexpected report (tool={e3.get('tool')!r}, evidence={e3.get('evidence')!r})",
        )

        status = e3.get("status")
        add(
            "SP-2a",
            status == "pass",
            "E3 campaign status is pass"
            if status == "pass"
            else f"E3 campaign status is {status!r}; SP-2 needs a completed validation, "
            "not an incomplete or unmeasured campaign",
        )

        report_errors = e3_report.validate_report(e3)
        measured_ok, measured_detail = _has_measured_data(e3)
        sp2b_ok = not report_errors and measured_ok
        if sp2b_ok:
            sp2b_detail = "E3 report passes schema, evidence, and measured-data checks"
        elif report_errors:
            sp2b_detail = "E3 report is invalid: " + "; ".join(report_errors[:3])
            if len(report_errors) > 3:
                sp2b_detail += f" (+{len(report_errors) - 3} more)"
        else:
            sp2b_detail = measured_detail
        add("SP-2b", sp2b_ok, sp2b_detail)

        gen_dt = _parse_iso_utc(e3.get("generated_at"))
        if gen_dt is None:
            add("SP-2c", False, "E3 report is missing a valid ISO-8601 'generated_at' timestamp")
        elif gen_dt > now + timedelta(days=1):
            add("SP-2c", False, f"E3 report 'generated_at' ({e3.get('generated_at')}) is in the future")
        else:
            age_days = (now - gen_dt).days
            fresh = age_days <= max_e3_age_days
            add(
                "SP-2c",
                fresh,
                f"E3 report age is {age_days} day(s) (limit {max_e3_age_days} day(s))"
                if fresh
                else f"E3 report is stale: {age_days} day(s) old exceeds limit {max_e3_age_days} day(s)",
            )

        sig_ok, sig_detail = _has_valid_signature(e3)
        add("SP-2d", sig_ok, sig_detail)

        if record.get("robot") or record.get("variant"):
            mismatches = []
            if record.get("robot") and e3.get("robot") != record.get("robot"):
                mismatches.append(f"robot {e3.get('robot')!r} != {record.get('robot')!r}")
            if record.get("variant") and e3.get("variant") != record.get("variant"):
                mismatches.append(f"variant {e3.get('variant')!r} != {record.get('variant')!r}")
            add(
                "SP-2e",
                not mismatches,
                "E3 report matches pilot robot and variant"
                if not mismatches
                else "E3 report mismatch: " + ", ".join(mismatches),
            )

        e3_domain = e3.get("domain") if isinstance(e3.get("domain"), dict) else {}
        site_domain = record.get("domain") or {}
        e3_floors = _string_set(e3_domain.get("floors"))
        site_floors = _string_set(site_domain.get("floors"))
        untested = sorted(site_floors - e3_floors)
        add(
            "DOM-1",
            bool(e3_floors) and not untested,
            "site floors are inside the E3 domain"
            if e3_floors and not untested
            else f"site floor(s) not validated at E3: {', '.join(untested) or '<none recorded>'}",
        )

        e3_payloads = _finite_numbers(e3_domain.get("payloads_kg"))
        site_payload = _finite_number(site_domain.get("max_payload_kg"))
        if not e3_payloads:
            add("DOM-2", False, "E3 report records no payload levels")
        elif site_payload is None or site_payload < 0:
            add("DOM-2", False, f"site max_payload_kg is invalid: {site_domain.get('max_payload_kg')!r}")
        else:
            max_p = max(e3_payloads)
            add(
                "DOM-2",
                site_payload <= max_p,
                f"site payload {site_payload:g} kg <= E3 maximum {max_p:g} kg"
                if site_payload <= max_p
                else f"site payload {site_payload:g} kg exceeds the E3-validated maximum {max_p:g} kg",
            )

        e3_speeds = _finite_numbers(e3_domain.get("speeds_mps"))
        site_speed = _finite_number(site_domain.get("max_speed_mps"))
        if not e3_speeds:
            add("DOM-3", False, "E3 report records no speed points")
        elif site_speed is None or site_speed <= 0:
            add("DOM-3", False, f"site max_speed_mps is invalid: {site_domain.get('max_speed_mps')!r}")
        else:
            max_s = max(e3_speeds)
            add(
                "DOM-3",
                site_speed <= max_s,
                f"site speed {site_speed:g} m/s <= E3 maximum {max_s:g} m/s"
                if site_speed <= max_s
                else f"site speed {site_speed:g} m/s exceeds the E3-validated maximum {max_s:g} m/s",
            )

        e3_aisle = _finite_number(e3_domain.get("min_aisle_width_m"))
        site_aisle = _finite_number(site_domain.get("min_aisle_width_m"))
        if e3_aisle is not None and site_aisle is not None:
            add(
                "DOM-4",
                site_aisle >= e3_aisle,
                f"site aisle {site_aisle:g} m >= E3 minimum {e3_aisle:g} m"
                if site_aisle >= e3_aisle
                else f"site aisle {site_aisle:g} m is narrower than E3 minimum {e3_aisle:g} m",
            )

        if site_floors and site_payload is not None and site_speed is not None:
            uncovered = _uncovered_floors(e3.get("conditions"), site_floors, site_payload, site_speed)
            add(
                "DOM-5",
                not uncovered,
                "E3 conditions cover requested floor/payload/speed combinations"
                if not uncovered
                else "untested floor/payload/speed combination for floor(s): " + ", ".join(uncovered),
            )

    if fault_matrix_path is not None:
        frm_ok, unresolved_rows = check_fault_reaction_matrix(fault_matrix_path)
        add(
            "FRM-1",
            frm_ok,
            "all required hardware fault reactions are defined"
            if frm_ok
            else f"{len(unresolved_rows)} undefined/unresolved hardware fault reaction(s) "
            f"in {fault_matrix_path.name}: {', '.join(unresolved_rows[:5])}"
            + (" ..." if len(unresolved_rows) > 5 else ""),
        )

    mix = record.get("task_mix") or []
    classes = len(mix)
    missions = sum(int(item.get("missions", 0)) for item in mix)
    repeats = min((int(item.get("repeats", 0)) for item in mix), default=0)
    warnings = []
    if classes < 3:
        warnings.append(f"{classes} task class(es); E4-T5 proposes at least 3")
    if missions < 10:
        warnings.append(f"{missions} paired mission(s); E4-T5 proposes at least 10")
    if repeats < 5:
        warnings.append(f"fewest repeats per class is {repeats}; E4-T5 proposes at least 5")

    blocked_checks = [c["id"] for c in checks if c["status"] == "blocked"]
    reasons = [f"{c['id']}: {c['detail']}" for c in checks if c["status"] == "blocked"]
    blocked = bool(blocked_checks)
    report = {
        "tool": "site_pilot_readiness",
        "pilot_id": record.get("pilot_id"),
        "site": record.get("site"),
        "decision": "BLOCKED" if blocked else "READY",
        "status": "blocked" if blocked else "ready",
        "blocked_checks": blocked_checks,
        "reasons": reasons,
        "checks": checks,
        "warnings": warnings,
        "e3": e3_summary,
        "domain": record.get("domain"),
        "task_mix": {"classes": classes, "missions": missions, "min_repeats": repeats},
        "evidence_labels": {
            "engineering_ladder": "E0-E4",
            "safety_ladder": "L0-L4",
            "this_gate": "pre-E4-readiness-gate",
        },
        "safety_boundary": SAFETY_BOUNDARY,
        "note": (
            "Ready means the recorded evidence package is complete and in-domain. It is "
            "not a safety judgement: SP-4 is a reference supplied by the safety-case "
            "workstream, and this tool cannot verify it."
        ),
    }
    return report, (2 if blocked else 0), lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="site-pilot readiness record YAML")
    parser.add_argument("--out", type=Path, help="write the readiness report here (default stdout)")
    parser.add_argument(
        "--max-e3-age-days",
        type=int,
        default=DEFAULT_MAX_E3_AGE_DAYS,
        help=f"maximum allowed age of the E3 report in days (default {DEFAULT_MAX_E3_AGE_DAYS})",
    )
    parser.add_argument(
        "--fault-matrix",
        type=Path,
        default=DEFAULT_FAULT_MATRIX,
        help="path to FAULT_REACTION_MATRIX.md (default docs/engineering/FAULT_REACTION_MATRIX.md)",
    )
    parser.add_argument("--validate-only", action="store_true", help="validate record structure and stop")
    args = parser.parse_args(argv)

    record = load_record(args.record)
    errors = validate_record(record)
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1
    if args.validate_only:
        print(f"{args.record}: valid readiness record ({record.get('pilot_id')}); nothing evaluated")
        return 0

    report, code, lines = evaluate(
        record,
        max_e3_age_days=args.max_e3_age_days,
        fault_matrix_path=args.fault_matrix,
    )
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    for line in lines:
        print(line)
    for warning in report["warnings"]:
        print("WARNING:", warning)
    print(f"status: {report['status']}")
    return code


if __name__ == "__main__":
    sys.exit(main())
