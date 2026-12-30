#!/usr/bin/env python3
"""Validate a Valtoryn parameter registry file against its JSON Schema.

Usage:
  python tools/check_params.py config/parameters/ref-amr-diff-v1.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "parameter-registry.schema.json"
DEFAULT_PATH = ROOT / "config" / "parameters" / "ref-amr-diff-v1.yaml"


def check(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read {path}: {exc}"]
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [f"invalid YAML in {path}: {exc}"]
    params = doc.get("parameters") if isinstance(doc, dict) else doc
    if not isinstance(params, list):
        return ["top level must be a mapping with 'parameters' list"]
    try:
        import jsonschema
    except ImportError:
        # fall back to a minimal structural check when jsonschema is absent
        required = {"name", "value", "unit", "source"}
        allowed = required | {"source_ref", "calibration_id", "applies_to", "notes"}
        for i, p in enumerate(params):
            if not isinstance(p, dict):
                errors.append(f"parameters[{i}]: must be a mapping")
                continue
            missing = required - set(p)
            extra = set(p) - allowed
            if missing:
                errors.append(f"parameters[{i}]: missing {sorted(missing)}")
            if extra:
                errors.append(f"parameters[{i}]: unexpected keys {sorted(extra)}")
        return errors

    schema = yaml.safe_load(SCHEMA_PATH.read_text())
    for i, p in enumerate(params):
        if not isinstance(p, dict):
            errors.append(f"parameters[{i}]: must be a mapping")
            continue
        for err in jsonschema.Draft202012Validator(schema).iter_errors(p):
            errors.append(f"parameters[{i}] ({p.get('name','?')}): {err.message}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=DEFAULT_PATH,
        help="parameter registry YAML (default: config/parameters/ref-amr-diff-v1.yaml)",
    )
    args = parser.parse_args(argv)
    if not args.path.exists():
        print(f"ERROR: file not found: {args.path}", file=sys.stderr)
        return 1
    if not args.path.is_file():
        print(f"ERROR: not a file: {args.path}", file=sys.stderr)
        return 1
    errors = check(args.path)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"OK: {args.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
