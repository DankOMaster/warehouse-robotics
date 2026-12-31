#!/usr/bin/env python3
"""Deployment profile validator, version metadata, and orchestration status.

Supports ``dev``, ``sim``, ``hil``, ``prod``, and ``hardware`` configuration
checks without claiming that a production or physical deployment has occurred.
"""
from __future__ import annotations

import os
import platform
from typing import Any

APP_VERSION = "0.1.0"
VALID_PROFILES = ("dev", "sim", "hil", "prod", "hardware")


def evaluate_deployment(env: dict[str, str] | None = None) -> dict[str, Any]:
    """Validate runtime environment settings and return deployment status."""
    cfg = dict(os.environ if env is None else env)
    profile = cfg.get("VALTORYN_PROFILE", "sim").strip().lower()
    issues: list[str] = []
    warnings: list[str] = []

    if profile not in VALID_PROFILES:
        issues.append(f"invalid VALTORYN_PROFILE={profile!r}; expected {VALID_PROFILES}")

    host = cfg.get("VALTORYN_HOST", "127.0.0.1").strip()
    raw_port = cfg.get("VALTORYN_PORT", "8080").strip()
    try:
        port = int(raw_port)
        if not 1 <= port <= 65535:
            issues.append(f"VALTORYN_PORT out of range: {port}")
    except ValueError:
        issues.append(f"VALTORYN_PORT must be an integer, got {raw_port!r}")
        port = 8080

    raw_hz = cfg.get("VALTORYN_SYNC_HZ", "4.0").strip()
    try:
        sync_hz = float(raw_hz)
        if not 0.25 <= sync_hz <= 60.0:
            issues.append(f"VALTORYN_SYNC_HZ must be in [0.25, 60], got {sync_hz}")
    except ValueError:
        issues.append(f"VALTORYN_SYNC_HZ must be numeric, got {raw_hz!r}")
        sync_hz = 4.0

    raw_stale = cfg.get("VALTORYN_STALE_AFTER_S", "5.0").strip()
    try:
        stale_s = float(raw_stale)
        if stale_s <= 0:
            issues.append("VALTORYN_STALE_AFTER_S must be > 0")
    except ValueError:
        issues.append(f"VALTORYN_STALE_AFTER_S must be numeric, got {raw_stale!r}")
        stale_s = 5.0

    has_auth = bool(cfg.get("VALTORYN_API_TOKEN") or cfg.get("VALTORYN_CREDENTIALS_FILE"))
    tls_enabled = bool(cfg.get("VALTORYN_TLS_CERT") and cfg.get("VALTORYN_TLS_KEY"))
    if profile == "prod":
        if not has_auth:
            issues.append("prod profile requires VALTORYN_API_TOKEN or VALTORYN_CREDENTIALS_FILE")
        if not tls_enabled:
            warnings.append("prod profile running without VALTORYN_TLS_CERT/VALTORYN_TLS_KEY (terminate TLS at reverse proxy)")
        if host == "0.0.0.0" and not has_auth:
            issues.append("refusing unauthenticated bind on 0.0.0.0 in prod profile")
    elif not has_auth:
        warnings.append("authentication not configured (expected only for local dev/sim)")

    robot_config = cfg.get("VALTORYN_ROBOT_CONFIG", "").strip()
    drive_config = cfg.get("VALTORYN_DRIVE_CONFIG", "").strip()
    daemon_url = cfg.get("VALTORYN_DRIVE_DAEMON_URL", "").strip()
    can_bus = cfg.get("VALTORYN_CAN_BUS", "").strip()
    allow_unvalidated_hw = cfg.get("VALTORYN_ALLOW_UNVALIDATED_HARDWARE", "").strip().lower() in ("1", "true", "yes")
    if profile == "hardware":
        if not has_auth:
            issues.append("hardware profile requires VALTORYN_API_TOKEN or VALTORYN_CREDENTIALS_FILE")
        if not robot_config:
            issues.append("hardware profile requires VALTORYN_ROBOT_CONFIG")
        if not drive_config:
            issues.append("hardware profile requires VALTORYN_DRIVE_CONFIG")
        if can_bus.startswith("virtual"):
            issues.append("hardware profile cannot use a virtual CAN bus")
        if not allow_unvalidated_hw:
            issues.append("hardware profile requires VALTORYN_ALLOW_UNVALIDATED_HARDWARE=true for supervised bench use")
    elif profile == "hil" and can_bus.startswith("socketcan:") and not allow_unvalidated_hw:
        issues.append("hil profile with socketcan requires VALTORYN_ALLOW_UNVALIDATED_HARDWARE=true")

    return {
        "version": APP_VERSION,
        "profile": profile,
        "valid": len(issues) == 0,
        "deployment_state": "configured_not_verified_live",
        "disclaimer": "Configuration report only; does not claim live production deployment or safety certification.",
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "host": host,
            "port": port,
            "sync_hz": sync_hz,
            "stale_after_s": stale_s,
            "auth_configured": has_auth,
            "tls_configured": tls_enabled,
            "robot_config": robot_config,
            "drive_config": drive_config,
            "drive_daemon_url": daemon_url,
            "can_bus": can_bus,
            "allow_unvalidated_hardware": allow_unvalidated_hw,
        },
        "issues": issues,
        "warnings": warnings,
    }
