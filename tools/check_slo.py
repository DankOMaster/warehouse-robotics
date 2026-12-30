#!/usr/bin/env python3
"""Validate and evaluate fleet SLO/SLI definitions and the production fault gate.

Provides a deterministic, fail-closed check for ``config/slos/fleet-slos.yaml``:

* ``--validate-only`` checks schema conformance and duplicate SLO IDs/fields.
* Evaluating a JSON metrics snapshot compares each declared SLO against the
  measured value (``<=``, ``>=``, ``==``). Missing or non-finite metrics are
  treated as ``incomplete`` (exit 2), never as a pass.
* ``--check-production-gate`` additionally verifies that
  ``docs/engineering/FAULT_REACTION_MATRIX.md`` contains no undefined or
  ``[UNRESOLVED]`` Section 2 hardware reactions. Any unresolved row blocks
  production readiness (exit 2).

Exit status: 0 all checks pass, 1 invalid definition or SLO breach,
2 incomplete metrics or blocked production gate.

Usage::

    python tools/check_slo.py config/slos/fleet-slos.yaml --validate-only
    python tools/check_slo.py config/slos/fleet-slos.yaml --metrics snap.json
    python tools/check_slo.py config/slos/fleet-slos.yaml --check-production-gate
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import yaml

from valtoryn_tooling.site_pilot_readiness import (
    DEFAULT_FAULT_MATRIX,
    check_fault_reaction_matrix,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "slo-definitions.schema.json"
DEFAULT_SLOS = ROOT / "config" / "slos" / "fleet-slos.yaml"


def load_slos(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: SLO definition file must be a mapping")
    return data


def validate_slos(definition: dict[str, Any]) -> list[str]:
    """Validate structure against JSON Schema and reject duplicates."""
    errors: list[str] = []
    jsonschema_mod: Any = None
    try:
        import jsonschema as jsonschema_mod
    except ImportError:
        pass
    if jsonschema_mod is not None and SCHEMA_PATH.exists():
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = jsonschema_mod.Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(definition), key=lambda e: list(e.path)):
            loc = "/".join(str(p) for p in err.path) or "<root>"
            errors.append(f"schema: {loc}: {err.message}")
    else:
        for key in ("schema_version", "status", "environment", "slos"):
            if key not in definition:
                errors.append(f"schema: missing required field {key!r}")

    slos = definition.get("slos")
    if isinstance(slos, list):
        seen_ids: set[str] = set()
        seen_fields: set[str] = set()
        for entry in slos:
            if not isinstance(entry, dict):
                errors.append("slo entry must be a mapping")
                continue
            sid = str(entry.get("id", ""))
            field = str(entry.get("metric_field", ""))
            if sid in seen_ids:
                errors.append(f"duplicate SLO id {sid!r}")
            seen_ids.add(sid)
            if field in seen_fields:
                errors.append(f"duplicate metric_field {field!r}")
            seen_fields.add(field)
            target = entry.get("target")
            if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target):
                errors.append(f"{sid}: target must be a finite number")
    return errors


def _compare(value: float, comparator: str, target: float) -> bool:
    if comparator == "<=":
        return value <= target
    if comparator == ">=":
        return value >= target
    if comparator == "==":
        return math.isclose(value, target, abs_tol=1e-9)
    raise ValueError(f"unsupported comparator: {comparator!r}")


def evaluate_slos(
    definition: dict[str, Any],
    metrics: dict[str, Any] | None = None,
    *,
    check_production_gate: bool = False,
    fault_matrix_path: Path | None = DEFAULT_FAULT_MATRIX,
) -> tuple[dict[str, Any], int]:
    """Evaluate SLOs against optional measured metrics and production gate."""
    results: list[dict[str, Any]] = []
    breaches = 0
    missing = 0

    if metrics is not None:
        for slo in definition.get("slos", []):
            field = slo["metric_field"]
            raw = metrics.get(field)
            if raw is None:
                missing += 1
                results.append(
                    {
                        "id": slo["id"],
                        "service": slo["service"],
                        "metric_field": field,
                        "status": "missing_metric",
                        "detail": f"metric {field!r} absent from snapshot",
                    }
                )
                continue
            if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
                missing += 1
                results.append(
                    {
                        "id": slo["id"],
                        "service": slo["service"],
                        "metric_field": field,
                        "status": "invalid_metric",
                        "detail": f"metric {field!r} must be a finite number (got {raw!r})",
                    }
                )
                continue
            val = float(raw)
            target = float(slo["target"])
            ok = _compare(val, slo["comparator"], target)
            if not ok:
                breaches += 1
            alert = slo.get("alert_threshold")
            alert_triggered = (
                isinstance(alert, (int, float))
                and not isinstance(alert, bool)
                and not _compare(val, slo["comparator"], float(alert))
            )
            results.append(
                {
                    "id": slo["id"],
                    "service": slo["service"],
                    "metric_field": field,
                    "measured": val,
                    "comparator": slo["comparator"],
                    "target": target,
                    "unit": slo["unit"],
                    "alert_triggered": alert_triggered,
                    "status": "pass" if ok else "breach",
                }
            )

    production_blockers: list[str] = []
    if check_production_gate:
        if fault_matrix_path is None:
            production_blockers.append("fault-reaction matrix path not provided")
        else:
            frm_ok, unresolved = check_fault_reaction_matrix(fault_matrix_path)
            if not frm_ok:
                production_blockers.append(
                    f"{len(unresolved)} undefined/unresolved hardware fault reaction(s) "
                    f"in {fault_matrix_path.name}: {', '.join(unresolved[:5])}"
                    + (" ..." if len(unresolved) > 5 else "")
                )

    if production_blockers:
        status = "blocked"
        code = 2
    elif missing:
        status = "incomplete"
        code = 2
    elif breaches:
        status = "breach"
        code = 1
    else:
        status = "pass"
        code = 0

    report: dict[str, Any] = {
        "tool": "check_slo",
        "definition_status": definition.get("status"),
        "environment": definition.get("environment"),
        "status": status,
        "production_approved": False,
        "production_blockers": production_blockers,
        "counts": {
            "total_slos": len(definition.get("slos", [])),
            "evaluated": len(results),
            "breaches": breaches,
            "missing_or_invalid": missing,
        },
        "results": results,
        "note": (
            "SLO targets are engineering baselines. Passing SLO checks does not "
            "constitute safety certification or production approval."
        ),
    }
    return report, code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slos", type=Path, nargs="?", default=DEFAULT_SLOS, help="SLO definition YAML")
    parser.add_argument("--metrics", type=Path, help="JSON snapshot of measured SLI values")
    parser.add_argument("--check-production-gate", action="store_true",
                        help="block if FAULT_REACTION_MATRIX.md has unresolved hardware reactions")
    parser.add_argument("--fault-matrix", type=Path, default=DEFAULT_FAULT_MATRIX,
                        help="path to FAULT_REACTION_MATRIX.md")
    parser.add_argument("--validate-only", action="store_true",
                        help="validate the SLO definition schema and stop")
    parser.add_argument("--out", type=Path, help="write JSON report here (default stdout)")
    args = parser.parse_args(argv)

    definition = load_slos(args.slos)
    errors = validate_slos(definition)
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1
    if args.validate_only:
        print(f"{args.slos}: valid SLO definition ({len(definition['slos'])} SLO(s))")
        return 0

    metrics: dict[str, Any] | None = None
    if args.metrics is not None:
        loaded = json.loads(args.metrics.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise SystemExit(f"{args.metrics}: metrics snapshot must be a JSON object")
        metrics = loaded

    report, code = evaluate_slos(
        definition,
        metrics,
        check_production_gate=args.check_production_gate,
        fault_matrix_path=args.fault_matrix,
    )
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
