#!/usr/bin/env python3
"""Validate third-party ecosystem module submissions and autonomy closure gates.

Enforces:

* Submission conforms to ``schemas/ecosystem-certification.schema.json``.
* Referenced ``manifest_path`` exists and passes ``module-manifest.schema.json``.
* Interface compatibility matches the v1.0 policy (``manifest_schema_version``
  major ``1``, ``ros_distro == "jazzy"``, no undeclared breaking changes).
* No weakening of fail-closed behavior, safety gates, or fault-reaction
  requirements; ``safety_certified`` requires a non-empty ``assessor_report_ref``.
* No self-certification: granting any certification level or setting
  ``review_status == "approved"`` requires an ``independent_reviewer`` distinct
  from ``author`` (case-insensitive, non-placeholder).
* Evidence-level binding:
  - ``simulation_validated`` -> ``E1``..``E4`` + non-placeholder evidence artifact(s)
  - ``bench_validated`` -> ``E2``..``E4`` + non-placeholder evidence artifact(s)
  - ``field_validated`` -> ``E3``..``E4`` + non-placeholder evidence artifact(s)
* Revocation rule: ``review_status == "revoked"`` requires ``granted_level == "none"``
  and a non-empty ``revocation_reason``.
* ``--check-closure-gate`` checks docking (``DockRobotStub``) and payload
  pick/drop (``PayloadPickStub``, ``PayloadDropStub``) remain fail-closed and
  exits ``2`` (``blocked``) until physical E3 validation records exist.

Exit status: 0 valid/pass, 1 conformance/policy violation, 2 blocked on missing
physical evidence or independent review.

Usage::

    python tools/check_ecosystem_cert.py --validate-only
    python tools/check_ecosystem_cert.py --submission config/ecosystem/example-module-submission.yaml
    python tools/check_ecosystem_cert.py --check-closure-gate
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from valtoryn_tooling import check_config, check_safety_track

ROOT = Path(__file__).resolve().parent.parent
CERT_SCHEMA = ROOT / "schemas" / "ecosystem-certification.schema.json"
TEMPLATE_PATH = ROOT / "config" / "ecosystem" / "certification-template.yaml"
EXAMPLE_SUBMISSION = ROOT / "config" / "ecosystem" / "example-module-submission.yaml"
REQUIRED_ROS_DISTRO = "jazzy"
EVIDENCE_ORDER = {"E0": 0, "E1": 1, "E2": 2, "E3": 3, "E4": 4}
LEVEL_MIN_EVIDENCE = {
    "none": 0,
    "simulation_validated": 1,
    "bench_validated": 2,
    "field_validated": 3,
}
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


def _is_placeholder(text: str) -> bool:
    stripped = text.strip()
    return not stripped or stripped.startswith("<") or stripped.lower() in ("none", "tbd", "n/a")


def validate_submission(
    submission: dict[str, Any],
    *,
    schema_path: Path = CERT_SCHEMA,
    repo_root: Path = ROOT,
    check_manifest_exists: bool = True,
) -> list[str]:
    """Validate submission conformance, safety rules, compatibility, and review rules."""
    errors = _schema_errors(submission, schema_path, "ecosystem-certification")
    if errors:
        return errors

    sid = submission["submission_id"]
    safety = submission["safety_attestation"]
    if safety["weakens_fail_closed"]:
        errors.append(f"{sid}: submission must not weaken fail-closed behavior")
    if safety["weakens_safety_gates"]:
        errors.append(f"{sid}: submission must not weaken safety gates")
    if safety["weakens_fault_reactions"]:
        errors.append(f"{sid}: submission must not weaken fault-reaction requirements")
    if safety["safety_claim"] == "safety_certified" and _is_placeholder(str(safety.get("assessor_report_ref", ""))):
        errors.append(f"{sid}: safety_claim 'safety_certified' requires non-placeholder assessor_report_ref")

    compat = submission["interface_compatibility"]
    if not str(compat["manifest_schema_version"]).startswith("1."):
        errors.append(f"{sid}: incompatible manifest_schema_version {compat['manifest_schema_version']!r} (expected 1.x)")
    if compat["ros_distro"] != REQUIRED_ROS_DISTRO:
        errors.append(f"{sid}: ros_distro {compat['ros_distro']!r} does not match pinned {REQUIRED_ROS_DISTRO!r}")
    if compat["breaking_changes"]:
        errors.append(f"{sid}: breaking interface changes require an ADR and major schema bump")

    status = submission["review_status"]
    granted = submission["granted_level"]
    author = str(submission["author"]).strip().lower()
    reviewer = str(submission["independent_reviewer"]).strip().lower()

    if status == "revoked":
        if granted != "none":
            errors.append(f"{sid}: revoked submission must set granted_level to 'none'")
        if not str(submission.get("revocation_reason", "")).strip():
            errors.append(f"{sid}: revoked submission requires non-empty revocation_reason")

    if status == "approved" or granted != "none":
        if _is_placeholder(reviewer):
            errors.append(f"{sid}: approved/granted submission requires a non-placeholder independent_reviewer")
        elif reviewer == author:
            errors.append(f"{sid}: self-certification forbidden (independent_reviewer equals author)")

        min_ev = LEVEL_MIN_EVIDENCE[granted]
        cur_ev = EVIDENCE_ORDER[submission["evidence_level"]]
        if cur_ev < min_ev:
            errors.append(
                f"{sid}: granted_level {granted!r} requires evidence >= E{min_ev}, got {submission['evidence_level']}"
            )
        artifacts = submission["evidence_artifacts"]
        if granted != "none" and not artifacts:
            errors.append(f"{sid}: granted_level {granted!r} requires at least one evidence artifact")
        for art in artifacts:
            if art["sha256"] == _ZERO_HASH:
                errors.append(f"{sid}: evidence artifact {art['path']!r} uses zero placeholder SHA-256")

    if check_manifest_exists:
        mpath = repo_root / submission["manifest_path"]
        if not mpath.is_file():
            errors.append(f"{sid}: manifest_path not found: {submission['manifest_path']}")
        else:
            manifest = _load_yaml(mpath)
            man_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)
            errors.extend(check_config.validate(manifest, man_schema, submission["manifest_path"]))
            if manifest.get("module_type") != submission["module_type"]:
                errors.append(
                    f"{sid}: manifest module_type {manifest.get('module_type')!r} != {submission['module_type']!r}"
                )
            if manifest.get("module_version") != submission["module_version"]:
                errors.append(
                    f"{sid}: manifest module_version {manifest.get('module_version')!r} != {submission['module_version']!r}"
                )
            man_safety = manifest.get("safety", {})
            if man_safety.get("claim") == "safety_certified" and _is_placeholder(
                str(safety.get("assessor_report_ref", ""))
            ):
                errors.append(f"{sid}: manifest claims safety_certified without assessor_report_ref")

    return errors


def evaluate_autonomy_closure_gate(
    *,
    docking_e3_passed: bool = False,
    payload_e3_passed: bool = False,
) -> tuple[dict[str, Any], int]:
    """Fail-closed status for docking and payload pick/drop capability closure."""
    stub_errors = check_safety_track.check_fail_closed_stubs()
    blockers: list[str] = []
    if stub_errors:
        blockers.extend(stub_errors)
    if not docking_e3_passed:
        blockers.append(
            "docking remains fail-closed (DockRobotStub -> FAILURE): missing physical dock actuator, "
            "charger interlock, hardware fault reactions, and passing E3 report"
        )
    if not payload_e3_passed:
        blockers.append(
            "payload pick/drop remains fail-closed (PayloadPickStub/PayloadDropStub -> FAILURE): "
            "missing physical actuator, retention sensor, hardware fault reactions, and passing E3 report"
        )

    report: dict[str, Any] = {
        "tool": "check_ecosystem_cert",
        "check": "autonomy_closure_gate",
        "docking_status": "validated" if (docking_e3_passed and not stub_errors) else "fail_closed_blocked",
        "payload_pick_drop_status": "validated" if (payload_e3_passed and not stub_errors) else "fail_closed_blocked",
        "stubs_intact": not stub_errors,
        "status": "blocked" if blockers else "pass",
        "blockers": blockers,
    }
    return report, (2 if blockers else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--submission", type=Path)
    parser.add_argument("--check-closure-gate", action="store_true")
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

    if args.check_closure_gate:
        report, code = evaluate_autonomy_closure_gate()
        return _emit(report, code)

    if args.submission is not None:
        sub = _load_yaml(args.submission)
        errors = validate_submission(sub) + check_safety_track.check_fail_closed_stubs()
        if errors:
            for err in errors:
                print("ERROR:  ", err)
            return 1
        print(
            f"{args.submission}: conformance OK (review_status={sub['review_status']}, "
            f"granted_level={sub['granted_level']}, evidence={sub['evidence_level']})"
        )
        return 0

    tmpl = _load_yaml(TEMPLATE_PATH)
    example = _load_yaml(EXAMPLE_SUBMISSION)
    errors = []
    errors.extend(validate_submission(tmpl, check_manifest_exists=False))
    errors.extend(validate_submission(example, check_manifest_exists=True))
    errors.extend(check_safety_track.check_fail_closed_stubs())
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1

    print(
        "ecosystem certification valid: template + example candidate conform "
        f"(granted_level={example['granted_level']}, independent_review_pending); stubs fail-closed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
