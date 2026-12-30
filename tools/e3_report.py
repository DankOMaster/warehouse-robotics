#!/usr/bin/env python3
"""Validate an E3 vehicle-validation report (issue #21, protocol VS-1).

`tools/e3_campaign.py` writes a report from a manifest and real hardware logs.
This module checks that a report is machine-valid and internally consistent
before anything trusts it:

* schema check against ``schemas/e3-report.schema.json`` (when ``jsonschema``
  is installed and the schema resource is available) plus the semantic checks
  below, which run either way;
* the report must be an ``e3_campaign`` report labelled ``E3`` with a known
  status, a non-placeholder campaign id, robot, variant and ground-truth
  reference (VS-2), and at least one measured condition;
* the declared domain must match the conditions actually measured, so a report
  cannot widen the envelope by editing the summary block;
* a ``pass`` status needs positive evidence: no blockers, ground-truth
  uncertainty and clock synchronization recorded, at least five repeats per
  condition and per scored metric (VS-1 provisional floor), every applied
  threshold ``MEASURED`` with verdict recomputed against its limit and
  aggregated metric, and at least one fault-injection check recorded as
  ``pass`` (VALIDATION_STRATEGY section 2.6).

It cannot verify that the logs exist or came from a real robot; that remains
the reviewer's job. It refuses a report with missing or invalid evidence.

Exit status: 0 valid, 1 invalid.

Usage::

    python tools/e3_report.py generated/e3_campaign.json
    python tools/e3_report.py config/e3/report-template.json   # refused (template)
"""

from __future__ import annotations

import argparse
import importlib.resources
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, TypeGuard

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "e3-report.schema.json"
E3_STATUSES = ("pass", "breach", "incomplete", "thresholds_unmeasured", "no_threshold_match")
GT_METHODS = ("motion_capture", "surveyed_marks", "total_station")
MIN_REPEATS = 5
_PLACEHOLDER_WORDS = {
    "tbd",
    "todo",
    "tba",
    "unknown",
    "placeholder",
    "unconfigured",
    "none",
    "n/a",
    "xxx",
}


def _is_placeholder(value: Any) -> bool:
    text = str(value or "").strip()
    if not text or text.startswith("<"):
        return True
    upper = text.upper()
    if "TEMPLATE" in upper:
        return True
    lower = text.lower()
    if lower in _PLACEHOLDER_WORDS:
        return True
    return bool(re.fullmatch(r"(tbd|todo|tba|unknown|placeholder|xxx)[\s:_-]*.*", lower))


def _is_finite_number(value: Any) -> TypeGuard[int | float]:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _load_schema() -> dict[str, Any] | None:
    try:
        pkg_res = importlib.resources.files("valtoryn_tooling").joinpath("schemas/e3-report.schema.json")
        if pkg_res.is_file():
            data = json.loads(pkg_res.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
    except (FileNotFoundError, ModuleNotFoundError, OSError, TypeError):
        pass
    if SCHEMA_PATH.exists():
        data = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    return None


def _expected_verdict(tested: float, comparator: str, limit: float) -> bool | None:
    if comparator == "<=":
        return tested <= limit + 1e-9
    if comparator == ">=":
        return tested >= limit - 1e-9
    return None


def _semantic_errors(report: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if report.get("tool") != "e3_campaign":
        errors.append(f"tool must be 'e3_campaign', got {report.get('tool')!r}")
    if report.get("evidence") != "E3":
        errors.append(f"evidence must be 'E3', got {report.get('evidence')!r}")
    if report.get("synthetic") is True:
        errors.append("report is marked synthetic; generated evidence cannot be E3")
    status = report.get("status")
    if status not in E3_STATUSES:
        errors.append(f"unknown status {status!r}")
    for field in ("campaign_id", "robot", "variant"):
        if _is_placeholder(report.get(field)):
            errors.append(f"{field} is missing or still a placeholder")

    gt = report.get("ground_truth")
    if not isinstance(gt, dict):
        errors.append("ground_truth must be an object (VS-2)")
    else:
        if gt.get("method") not in GT_METHODS:
            errors.append(f"ground_truth.method must be one of {list(GT_METHODS)}")
        if _is_placeholder(gt.get("reference")):
            errors.append("ground_truth.reference is missing or a placeholder")
        uncertainty = gt.get("uncertainty_m")
        if uncertainty is not None and (not _is_finite_number(uncertainty) or float(uncertainty) <= 0):
            errors.append("ground_truth.uncertainty_m must be a positive finite number")
        if status == "pass":
            if uncertainty is None or not _is_finite_number(uncertainty) or float(uncertainty) <= 0:
                errors.append("pass report requires positive finite ground_truth.uncertainty_m (VS-2)")
            if _is_placeholder(gt.get("clock_sync")):
                errors.append("pass report requires non-placeholder ground_truth.clock_sync (VS-2)")

    blockers = report.get("blockers")
    if not isinstance(blockers, list) or any(not isinstance(b, str) for b in blockers):
        errors.append("blockers must be a list of strings")
    elif any(_is_placeholder(b) for b in blockers):
        errors.append("blockers contains a template placeholder")

    conditions = report.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        errors.append("report has no measured conditions")
        conditions = []

    seen: set[str] = set()
    floors: set[str] = set()
    payloads: set[float] = set()
    speeds: set[float] = set()
    manoeuvres: set[str] = set()
    applied = unmeasured = breached = 0

    for index, cond in enumerate(conditions):
        if not isinstance(cond, dict):
            errors.append(f"condition {index} is not an object")
            continue
        cid = str(cond.get("id") or f"#{index}")
        if cid in seen:
            errors.append(f"duplicate condition id {cid!r}")
        seen.add(cid)

        floor = cond.get("floor")
        if _is_placeholder(floor):
            errors.append(f"{cid}: floor is missing or a placeholder")
        else:
            floors.add(str(floor))
        manoeuvre = cond.get("manoeuvre")
        if _is_placeholder(manoeuvre):
            errors.append(f"{cid}: manoeuvre is missing or a placeholder")
        else:
            manoeuvres.add(str(manoeuvre))
        payload = cond.get("payload_kg")
        if not _is_finite_number(payload) or float(payload) < 0:
            errors.append(f"{cid}: payload_kg must be a finite non-negative number")
        else:
            payloads.add(float(payload))
        speed = cond.get("speed_mps")
        if not _is_finite_number(speed) or float(speed) <= 0:
            errors.append(f"{cid}: speed_mps must be a finite positive number")
        else:
            speeds.add(float(speed))
        runs = cond.get("runs")
        if not isinstance(runs, int) or isinstance(runs, bool) or runs < 1:
            errors.append(f"{cid}: runs must be a positive integer")
        metrics = cond.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            errors.append(f"{cid}: no aggregated metrics recorded")
            metrics = {}

        thresholds = cond.get("thresholds")
        if not isinstance(thresholds, list):
            errors.append(f"{cid}: thresholds must be a list")
            continue

        scored_fields: set[str] = set()
        for row in thresholds:
            if not isinstance(row, dict):
                errors.append(f"{cid}: threshold row is not an object")
                continue
            tid = row.get("id")
            tfield = row.get("field")
            verdict = row.get("verdict")
            if verdict in ("pass", "breach"):
                scored_fields.add(str(tfield))
                if row.get("status") != "MEASURED":
                    if verdict == "pass":
                        errors.append(f"{cid}: passing threshold {tid} is not MEASURED")
                else:
                    applied += 1
                tested = row.get("tested")
                limit = row.get("value")
                comp = row.get("comparator")
                if not _is_finite_number(tested):
                    errors.append(f"{cid}: threshold {tid} has no finite measured value")
                elif not _is_finite_number(limit) or comp not in ("<=", ">="):
                    errors.append(f"{cid}: threshold {tid} must include finite value and comparator")
                else:
                    expected_ok = _expected_verdict(float(tested), str(comp), float(limit))
                    if verdict == "pass" and expected_ok is False:
                        errors.append(
                            f"{cid}: threshold {tid} marked pass but tested={tested} breaches "
                            f"{comp} {limit}"
                        )
                    elif verdict == "breach" and expected_ok is True:
                        errors.append(
                            f"{cid}: threshold {tid} marked breach but tested={tested} satisfies "
                            f"{comp} {limit}"
                        )
                    metric_entry = metrics.get(str(tfield))
                    if isinstance(metric_entry, dict):
                        bound_key = "upper95" if comp == "<=" else "lower95"
                        bound_val = metric_entry.get(bound_key)
                        if _is_finite_number(bound_val) and not math.isclose(
                            float(tested), float(bound_val), rel_tol=0.0, abs_tol=1e-6
                        ):
                            errors.append(
                                f"{cid}: threshold {tid} tested={tested} does not match "
                                f"metrics.{tfield}.{bound_key}={bound_val}"
                            )
                if verdict == "breach":
                    breached += 1
            elif verdict in ("unmeasured", "insufficient_repeats"):
                unmeasured += 1
            else:
                errors.append(f"{cid}: unknown threshold verdict {verdict!r}")
            if status == "pass" and verdict != "pass":
                errors.append(f"{cid}: pass report has a threshold with verdict {verdict!r}")

        if status == "pass":
            if "position_rmse_m" not in metrics:
                errors.append(f"{cid}: pass condition is missing core metric 'position_rmse_m'")
            for mfield in sorted(scored_fields):
                m_entry = metrics.get(mfield)
                if not isinstance(m_entry, dict):
                    errors.append(f"{cid}: scored metric {mfield!r} missing from condition metrics")
                    continue
                mn = m_entry.get("n")
                if not isinstance(mn, int) or isinstance(mn, bool) or mn < MIN_REPEATS:
                    errors.append(
                        f"{cid}: metric {mfield!r} has n={mn!r}; a pass needs at least "
                        f"{MIN_REPEATS} repeats (VS-1)"
                    )

    domain = report.get("domain")
    if not isinstance(domain, dict):
        errors.append("domain must be an object")
    else:
        for field, expected_set, numeric in (
            ("floors", floors, False),
            ("payloads_kg", payloads, True),
            ("speeds_mps", speeds, True),
            ("manoeuvres", manoeuvres, False),
        ):
            raw_list = domain.get(field)
            if not isinstance(raw_list, list) or not raw_list:
                errors.append(f"domain.{field} is empty or not a list")
                continue
            if numeric:
                if any(not _is_finite_number(item) for item in raw_list):
                    errors.append(f"domain.{field} contains non-numeric or non-finite entries")
                    continue
                declared_num = {float(item) for item in raw_list}
                if declared_num != expected_set:
                    errors.append(
                        f"domain.{field} {sorted(declared_num)} does not match the measured "
                        f"conditions {sorted(expected_set)}"
                    )
            else:
                if any(not isinstance(item, str) or _is_placeholder(item) for item in raw_list):
                    errors.append(f"domain.{field} contains invalid or placeholder entries")
                    continue
                declared_str = {str(item) for item in raw_list}
                if declared_str != expected_set:
                    errors.append(
                        f"domain.{field} {sorted(declared_str)} does not match the measured "
                        f"conditions {sorted(expected_set)}"
                    )

    criteria = report.get("acceptance_criteria")
    if not isinstance(criteria, dict):
        errors.append("acceptance_criteria must be an object")
    else:
        if criteria.get("rows_applied") != applied:
            errors.append(
                f"acceptance_criteria.rows_applied={criteria.get('rows_applied')!r} "
                f"does not match {applied} scored threshold row(s)"
            )
        if criteria.get("rows_unmeasured") != unmeasured:
            errors.append(
                f"acceptance_criteria.rows_unmeasured={criteria.get('rows_unmeasured')!r} "
                f"does not match {unmeasured}"
            )
        if criteria.get("rows_breached") != breached:
            errors.append(
                f"acceptance_criteria.rows_breached={criteria.get('rows_breached')!r} "
                f"does not match {breached}"
            )
        if criteria.get("all_measured") is not (unmeasured == 0):
            errors.append("acceptance_criteria.all_measured is inconsistent with the threshold rows")
        expected_pass = unmeasured == 0 and breached == 0 and applied > 0
        if criteria.get("all_pass") is not expected_pass:
            errors.append("acceptance_criteria.all_pass is inconsistent with the threshold rows")

    fault_injection = report.get("fault_injection")
    if not isinstance(fault_injection, list):
        errors.append("fault_injection must be a list")
        fault_injection = []
    for entry in fault_injection:
        if not isinstance(entry, dict):
            errors.append("fault_injection entry is not an object")
            continue
        fid = str(entry.get("id") or "?")
        for field in ("fault", "expected_reaction"):
            if _is_placeholder(entry.get(field)):
                errors.append(f"fault_injection {fid}: {field} is missing or a placeholder")
        if entry.get("result") not in ("pass", "fail", "not_run"):
            errors.append(f"fault_injection {fid}: result must be pass, fail or not_run")

    if status == "pass":
        if blockers:
            errors.append(f"pass report still lists blocker(s): {blockers[0]}")
        if not conditions:
            errors.append("pass report has no measured conditions")
        for cond in conditions:
            if not isinstance(cond, dict):
                continue
            cid = str(cond.get("id"))
            if isinstance(cond.get("runs"), int) and cond["runs"] < MIN_REPEATS:
                errors.append(
                    f"{cid}: {cond['runs']} repeat(s); a pass needs at least {MIN_REPEATS} (VS-1)"
                )
            if not cond.get("thresholds"):
                errors.append(f"{cid}: pass condition has no MEASURED threshold verdicts")
        if not fault_injection:
            errors.append("pass report records no passing fault-injection check (VALIDATION_STRATEGY 2.6)")
        for entry in fault_injection:
            if isinstance(entry, dict) and entry.get("result") != "pass":
                errors.append(
                    f"fault_injection {entry.get('id')}: result is {entry.get('result')!r}; "
                    "a pass needs every recorded fault-injection check to pass"
                )
        if isinstance(criteria, dict) and criteria.get("all_pass") is not True:
            errors.append("pass status but acceptance_criteria.all_pass is not true")
    return errors


def validate_report(report: Any) -> list[str]:
    """Schema (when available) plus semantic checks. Returns [] when valid."""
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    errors: list[str] = []
    jsonschema_mod: Any = None
    try:
        import jsonschema as jsonschema_mod
    except ImportError:
        pass
    if jsonschema_mod is not None:
        schema = _load_schema()
        if schema is not None:
            validator = jsonschema_mod.Draft202012Validator(schema)
            for err in sorted(validator.iter_errors(report), key=lambda e: list(e.path)):
                path = "/".join(str(p) for p in err.path) or "<root>"
                errors.append(f"schema: {path}: {err.message}")
    errors += _semantic_errors(report)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="E3 campaign report JSON")
    args = parser.parse_args(argv)

    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR:  {args.report}: {exc}")
        return 1
    errors = validate_report(report)
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{args.report}: invalid E3 report ({len(errors)} error(s))")
        return 1
    print(f"{args.report}: valid E3 report (status {report.get('status')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
