#!/usr/bin/env python3
"""Validate robot profiles, drive configs, capability discovery, and deploy envs.

Reuses ``schemas/robot-config.schema.json`` and adds hardware-profile checks
for optional dimensions, kinematics, battery SOC ordering, navigation frames,
target profile/backend compatibility, drive EDS parity, and deploy templates.

Usage:
  python tools/check_hardware_profile.py
  python tools/check_hardware_profile.py --robot config/robots/ref-amr-diff-v1-hil.yaml --report-json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Mapping

from jsonschema import Draft202012Validator

from valtoryn_facility.deployment_config import evaluate_deployment
from valtoryn_facility.hardware_driver import discover_robot_capabilities, interface_catalog
from valtoryn_tooling._common import load_yaml

ROOT = Path(__file__).resolve().parent.parent
ROBOT_SCHEMA_PATH = ROOT / "schemas" / "robot-config.schema.json"
ROBOT_DIR = ROOT / "config" / "robots"
DRIVE_DIR = ROOT / "config" / "drives"
DEPLOY_DIR = ROOT / "config" / "deployments"
DEFAULT_URDF_JOINTS = ("wheel_left_joint", "wheel_right_joint")


def _parse_env_file(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        env[key.strip()] = val.strip()
    return env


def validate_drive_config(drive_cfg: Mapping[str, Any], label: str) -> list[str]:
    """Validate CiA 402 drive YAML structure without requiring physical hardware."""
    errors: list[str] = []
    drives = drive_cfg.get("drives")
    if not isinstance(drives, list) or not drives:
        return [f"{label}: 'drives' must be a non-empty list"]
    seen_names: set[str] = set()
    seen_nodes: set[int] = set()
    for idx, entry in enumerate(drives):
        if not isinstance(entry, Mapping):
            errors.append(f"{label}: drives[{idx}] must be a mapping")
            continue
        name = entry.get("name")
        node_id = entry.get("node_id")
        if not isinstance(name, str) or not name:
            errors.append(f"{label}: drives[{idx}].name must be a non-empty string")
        elif name in seen_names:
            errors.append(f"{label}: duplicate drive name {name!r}")
        else:
            seen_names.add(name)
        if isinstance(node_id, bool) or not isinstance(node_id, int) or not 1 <= node_id <= 127:
            errors.append(f"{label}: drives[{idx}].node_id must be an integer in [1, 127]")
        elif node_id in seen_nodes:
            errors.append(f"{label}: duplicate CAN node_id {node_id}")
        else:
            seen_nodes.add(node_id)
        for key in ("max_velocity", "heartbeat_period", "heartbeat_timeout", "sdo_timeout"):
            if key in entry:
                raw = entry[key]
                if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(float(raw)) or float(raw) <= 0.0:
                    errors.append(f"{label}: drives[{idx}].{key} must be positive and finite")
        hp = entry.get("heartbeat_period")
        ht = entry.get("heartbeat_timeout")
        if isinstance(hp, (int, float)) and isinstance(ht, (int, float)) and float(ht) <= float(hp):
            errors.append(f"{label}: drives[{idx}].heartbeat_timeout must exceed heartbeat_period")
    return errors


def validate_robot_profile(
    config: Mapping[str, Any],
    schema: Mapping[str, Any],
    label: str,
    *,
    repo_root: Path = ROOT,
) -> tuple[list[str], list[str]]:
    """Return ``(errors, warnings)`` for one robot configuration profile."""
    errors: list[str] = []
    warnings: list[str] = []
    validator = Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(config), key=lambda e: [str(p) for p in e.absolute_path]):
        loc = "/".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(f"{label}: {loc}: {err.message}")
    if errors:
        return errors, warnings

    target = config.get("target") or {}
    profile = target.get("profile")
    backend = target.get("backend")
    if backend:
        if profile == "simulation" and backend == "physical":
            errors.append(f"{label}: target profile 'simulation' cannot use backend 'physical'")
        elif profile == "hardware" and backend in ("mock", "gazebo"):
            errors.append(f"{label}: target profile 'hardware' cannot use simulation backend '{backend}'")

    battery = config.get("battery")
    if isinstance(battery, Mapping):
        crit = battery.get("critical_soc")
        low = battery.get("min_soc")
        resume = battery.get("charge_resume_soc")
        if crit is not None and low is not None and float(crit) > float(low):
            errors.append(f"{label}: battery.critical_soc ({crit}) must be <= battery.min_soc ({low})")
        if low is not None and resume is not None and float(low) >= float(resume):
            errors.append(f"{label}: battery.min_soc ({low}) must be < battery.charge_resume_soc ({resume})")

    kin = config.get("kinematics")
    if isinstance(kin, Mapping):
        for mod in config.get("modules", []):
            if str(mod.get("type", "")).endswith("chassis.differential"):
                params = mod.get("parameters") or {}
                if "wheel_radius_m" in kin and "wheel_radius" in params:
                    if not math.isclose(float(kin["wheel_radius_m"]), float(params["wheel_radius"]), rel_tol=1e-6):
                        errors.append(
                            f"{label}: kinematics.wheel_radius_m ({kin['wheel_radius_m']}) disagrees "
                            f"with chassis module wheel_radius ({params['wheel_radius']})"
                        )
                if "wheel_separation_m" in kin and "wheel_separation" in params:
                    if not math.isclose(float(kin["wheel_separation_m"]), float(params["wheel_separation"]), rel_tol=1e-6):
                        errors.append(
                            f"{label}: kinematics.wheel_separation_m ({kin['wheel_separation_m']}) disagrees "
                            f"with chassis module wheel_separation ({params['wheel_separation']})"
                        )

    hw = config.get("hardware")
    if isinstance(hw, Mapping) and hw.get("drive_config"):
        drive_path = repo_root / str(hw["drive_config"])
        if not drive_path.is_file():
            errors.append(f"{label}: hardware.drive_config not found at {hw['drive_config']}")
        else:
            drive_cfg = load_yaml(drive_path)
            errors.extend(validate_drive_config(drive_cfg, str(hw["drive_config"])))
            names = tuple(
                str(d.get("name")) for d in drive_cfg.get("drives", []) if isinstance(d, Mapping) and d.get("name")
            )
            if names and names != DEFAULT_URDF_JOINTS:
                warnings.append(
                    f"{label}: drive joint names {list(names)} differ from generated URDF joint names "
                    f"{list(DEFAULT_URDF_JOINTS)}; align before physical ros2_control bring-up"
                )
            for entry in drive_cfg.get("drives", []):
                if isinstance(entry, Mapping) and entry.get("model") == "unconfigured":
                    if config["target"]["profile"] == "hardware":
                        errors.append(
                            f"{label}: hardware profile references placeholder drive model 'unconfigured' "
                            f"for {entry.get('name')}"
                        )
                    else:
                        warnings.append(
                            f"{label}: drive {entry.get('name')} uses placeholder model 'unconfigured'"
                        )
    return errors, warnings


def run_checks(robot_paths: list[Path]) -> dict[str, Any]:
    schema = load_yaml(ROBOT_SCHEMA_PATH)
    errors: list[str] = []
    warnings: list[str] = []
    capabilities: list[dict[str, Any]] = []

    for rpath in robot_paths:
        cfg = load_yaml(rpath)
        errs, warns = validate_robot_profile(cfg, schema, str(rpath.relative_to(ROOT)) if rpath.is_relative_to(ROOT) else str(rpath))
        errors.extend(errs)
        warnings.extend(warns)
        drive_cfg = None
        hw = cfg.get("hardware")
        if isinstance(hw, Mapping) and hw.get("drive_config"):
            dp = ROOT / str(hw["drive_config"])
            if dp.is_file():
                drive_cfg = load_yaml(dp)
        capabilities.append(discover_robot_capabilities(cfg, drive_cfg).to_dict())

    for dpath in sorted(DRIVE_DIR.glob("*.yaml")):
        errors.extend(validate_drive_config(load_yaml(dpath), str(dpath.relative_to(ROOT))))

    deploy_profiles: list[dict[str, Any]] = []
    for epath in sorted(DEPLOY_DIR.glob("*.env.example")):
        env = _parse_env_file(epath)
        result = evaluate_deployment(env)
        deploy_profiles.append({"file": str(epath.relative_to(ROOT)), "profile": result["profile"], "valid": result["valid"], "issues": result["issues"]})
        if result["profile"] in ("dev", "sim", "hil") and not result["valid"]:
            errors.extend(f"{epath.relative_to(ROOT)}: {issue}" for issue in result["issues"])

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "robot_capabilities": capabilities,
        "deployment_templates": deploy_profiles,
        "supported_interfaces": interface_catalog(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate robot hardware profiles and drive configs.")
    parser.add_argument("--robot", action="append", default=[], help="Specific robot config YAML(s).")
    parser.add_argument("--report-json", action="store_true", help="Print full JSON report.")
    args = parser.parse_args(argv)

    robot_paths = [Path(p) for p in args.robot] if args.robot else sorted(ROBOT_DIR.glob("*.yaml"))
    report = run_checks(robot_paths)
    if args.report_json:
        print(json.dumps(report, indent=2))
    else:
        if report["errors"]:
            print("HARDWARE PROFILE CHECK FAILED")
            for err in report["errors"]:
                print(f"  ERROR {err}")
        else:
            print(
                f"hardware profile check OK: {len(robot_paths)} robot config(s), "
                f"{len(report['deployment_templates'])} deployment template(s), "
                f"{len(report['warnings'])} warning(s)"
            )
            for warn in report["warnings"]:
                print(f"  WARN {warn}")
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
