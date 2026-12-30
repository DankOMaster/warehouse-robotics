#!/usr/bin/env python3
"""Validate and generate isolated per-site deployment bundles from one multi-site YAML.

Enforces site-to-site isolation invariants across N sites:

* unique ``site_id`` values;
* unique ``network.mqtt_namespace`` values (prevents cross-site VDA 5050 bleed);
* unique ``network.api_bind``, ``coordinator.port``, and disjoint API/coordinator ports;
* unique ``wms_endpoint`` values across sites;
* ``mqtts://`` and ``https://`` schemes required when ``tls_enabled`` is true;
* globally unique ``robot_id`` values across sites and unique ``start_node`` per site;
* every ``facility_ref`` loads and passes ``FacilityMap.validate()``, matches optional
  ``facility_map_version``, and contains every declared charging bay (typed
  ``charging``) and robot ``start_node``;
* every robot ``config_ref`` passes ``check_config.py`` (gates C1/C2);
* ``0.0 <= min_battery <= charge_threshold < charge_resume <= 1.0``.

Generated bundles are static configuration artifacts (``E0``) — not physical
deployment or safety evidence.

Exit status: 0 valid/generated, 1 validation error.

Usage::

    python tools/gen_multi_site.py config/sites/multi-site-demo.yaml --validate-only
    python tools/gen_multi_site.py config/sites/multi-site-demo.yaml --out-dir generated/sites
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from valtoryn_facility.facility_model import FacilityMap, load_facility
from valtoryn_tooling import check_config

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "multi-site.schema.json"
DEFAULT_CONFIG = ROOT / "config" / "sites" / "multi-site-demo.yaml"
_BIND_RE = re.compile(r"^([^:\s]+):(\d{1,5})$")


def load_multi_site(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: multi-site config must be a mapping")
    return data


def _resolve_repo_path(ref: str, base_dir: Path) -> Path:
    candidate = Path(ref)
    if candidate.is_absolute():
        return candidate
    repo_candidate = ROOT / ref
    if repo_candidate.exists():
        return repo_candidate
    return base_dir / ref


def _parse_api_bind_port(bind: str) -> int | None:
    match = _BIND_RE.fullmatch(bind.strip())
    if match is None:
        return None
    port = int(match.group(2))
    return port if 1 <= port <= 65535 else None


def _env_token_name(site_id: str) -> str:
    return "VALTORYN_TOKEN_" + re.sub(r"[^A-Z0-9]", "_", site_id.upper())


def validate_multi_site(cfg: dict[str, Any], base_dir: Path = ROOT) -> list[str]:
    """Return schema, facility, and cross-site isolation errors (empty = valid)."""
    errors: list[str] = []
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(cfg), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in err.path) or "<root>"
        errors.append(f"schema: {loc}: {err.message}")
    if errors:
        return errors

    config_schema = check_config.load_yaml(check_config.CONFIG_SCHEMA)
    manifest_schema = check_config.load_yaml(check_config.MANIFEST_SCHEMA)

    seen_sites: set[str] = set()
    seen_namespaces: dict[str, str] = {}
    seen_binds: dict[str, str] = {}
    seen_wms: dict[str, str] = {}
    seen_ports: dict[int, str] = {}
    seen_robots: dict[str, str] = {}

    for site in cfg["sites"]:
        sid = str(site["site_id"])
        if sid in seen_sites:
            errors.append(f"duplicate site_id {sid!r}")
        seen_sites.add(sid)

        net = site["network"]
        ns = str(net["mqtt_namespace"])
        if ns in seen_namespaces:
            errors.append(
                f"{sid}: mqtt_namespace {ns!r} collides with site {seen_namespaces[ns]!r}"
            )
        seen_namespaces[ns] = sid

        broker = str(net["mqtt_broker"])
        wms = str(site["wms_endpoint"])
        if wms in seen_wms:
            errors.append(f"{sid}: wms_endpoint {wms!r} collides with site {seen_wms[wms]!r}")
        seen_wms[wms] = sid

        if net["tls_enabled"]:
            if not broker.startswith("mqtts://"):
                errors.append(f"{sid}: tls_enabled is true but mqtt_broker is not mqtts:// ({broker!r})")
            if not wms.startswith("https://"):
                errors.append(f"{sid}: tls_enabled is true but wms_endpoint is not https:// ({wms!r})")

        bind = str(net["api_bind"])
        if bind in seen_binds:
            errors.append(f"{sid}: api_bind {bind!r} collides with site {seen_binds[bind]!r}")
        seen_binds[bind] = sid
        api_port = _parse_api_bind_port(bind)
        if api_port is None:
            errors.append(f"{sid}: api_bind must be host:port with port 1..65535 (got {bind!r})")
        elif api_port in seen_ports:
            errors.append(f"{sid}: api_bind port {api_port} collides with {seen_ports[api_port]}")
        else:
            seen_ports[api_port] = f"{sid}.network.api_bind"

        coord = site["coordinator"]
        port = int(coord["port"])
        if port in seen_ports:
            errors.append(f"{sid}: coordinator.port {port} collides with {seen_ports[port]}")
        else:
            seen_ports[port] = f"{sid}.coordinator.port"

        min_b, thr_b, res_b = coord["min_battery"], coord["charge_threshold"], coord["charge_resume"]
        if not (0.0 <= min_b <= thr_b < res_b <= 1.0):
            errors.append(
                f"{sid}: battery thresholds must satisfy 0.0 <= min_battery <= charge_threshold < charge_resume <= 1.0"
            )

        fac_path = _resolve_repo_path(str(site["facility_ref"]), base_dir)
        facility: FacilityMap | None = None
        if not fac_path.exists():
            errors.append(f"{sid}: facility_ref not found: {site['facility_ref']}")
        else:
            try:
                loaded = load_facility(fac_path)
            except Exception as exc:  # noqa: BLE001 - report load error cleanly
                errors.append(f"{sid}: failed to load facility {site['facility_ref']}: {exc}")
            else:
                fac_errs, _warns = loaded.validate()
                if fac_errs:
                    for ferr in fac_errs:
                        errors.append(f"{sid}: facility {site['facility_ref']}: {ferr}")
                else:
                    facility = loaded

        if facility is not None:
            expected_ver = site.get("facility_map_version")
            if expected_ver is not None and facility.facility_map_version != int(expected_ver):
                errors.append(
                    f"{sid}: facility_map_version {expected_ver} does not match "
                    f"{site['facility_ref']} version {facility.facility_map_version}"
                )
            for bay in site["charging_bays"]:
                node = facility.nodes.get(bay)
                if node is None:
                    errors.append(f"{sid}: charging bay {bay!r} missing from facility graph")
                elif node.node_type != "charging":
                    errors.append(
                        f"{sid}: node {bay!r} has type {node.node_type!r}, expected 'charging'"
                    )

        seen_starts: dict[str, str] = {}
        for robot in site["robots"]:
            rid = str(robot["robot_id"])
            if rid in seen_robots:
                errors.append(f"{sid}: robot_id {rid!r} collides with site {seen_robots[rid]!r}")
            seen_robots[rid] = sid

            start_node = str(robot["start_node"])
            if start_node in seen_starts:
                errors.append(
                    f"{sid}: robot {rid!r} start_node {start_node!r} collides with {seen_starts[start_node]!r}"
                )
            seen_starts[start_node] = rid

            if facility is not None and start_node not in facility.nodes:
                errors.append(
                    f"{sid}: robot {rid!r} start_node {start_node!r} not in facility graph"
                )

            cfg_path = _resolve_repo_path(str(robot["config_ref"]), base_dir)
            if not cfg_path.exists():
                errors.append(f"{sid}: robot {rid!r} config_ref not found: {robot['config_ref']}")
            else:
                cfg_errs = check_config.check_config(cfg_path, config_schema, manifest_schema)
                for err in cfg_errs:
                    errors.append(f"{sid}: robot {rid!r}: {err}")

    return errors


def _facility_summary(site: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    fac_path = _resolve_repo_path(str(site["facility_ref"]), base_dir)
    if not fac_path.exists():
        return {}
    facility = load_facility(fac_path)
    return {
        "name": facility.name,
        "facility_map_version": facility.facility_map_version,
        "node_count": len(facility.nodes),
        "edge_count": len(facility.edges),
        "zone_count": len(facility.zones),
        "charging_node_ids": sorted(
            nid for nid, node in facility.nodes.items() if node.node_type == "charging"
        ),
    }


def generate_bundles(
    cfg: dict[str, Any],
    out_dir: Path,
    base_dir: Path = ROOT,
) -> list[Path]:
    """Emit isolated per-site JSON deployment manifests under ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for site in cfg["sites"]:
        sid = str(site["site_id"])
        site_dir = out_dir / sid
        site_dir.mkdir(parents=True, exist_ok=True)

        manifest = {
            "schema_version": cfg["schema_version"],
            "environment": cfg["environment"],
            "site_id": sid,
            "data_owner": site["data_owner"],
            "facility_ref": site["facility_ref"],
            "facility_summary": _facility_summary(site, base_dir),
            "charging_bays": site["charging_bays"],
            "isolation": {
                "mqtt_namespace": site["network"]["mqtt_namespace"],
                "api_bind": site["network"]["api_bind"],
                "coordinator_port": site["coordinator"]["port"],
                "tls_enabled": site["network"]["tls_enabled"],
                "wms_endpoint": site["wms_endpoint"],
                "shared_credentials_allowed": False,
                "token_env_var": _env_token_name(sid),
            },
            "partitioning": {
                "coordinator_id": f"coord-{sid}",
                "gateway_id": f"vda-gw-{sid}",
                "state_file": f"state/{sid}/coordinator_state.json",
                "audit_log_file": f"state/{sid}/api_audit.jsonl",
                "telemetry_db": f"state/{sid}/telemetry.sqlite",
            },
            "robot_count": len(site["robots"]),
            "robots": site["robots"],
            "evidence": "E0",
            "production_approved": False,
            "safety_certified": False,
        }
        manifest_path = site_dir / "site_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        written.append(manifest_path)

        coord_path = site_dir / "coordinator_config.json"
        coord_path.write_text(
            json.dumps(
                {
                    "site_id": sid,
                    "coordinator_id": f"coord-{sid}",
                    "data_owner": site["data_owner"],
                    "facility_ref": site["facility_ref"],
                    "coordinator": site["coordinator"],
                    "charging_bays": site["charging_bays"],
                    "robots": [r["robot_id"] for r in site["robots"]],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        written.append(coord_path)

        gw_path = site_dir / "gateway_config.json"
        gw_path.write_text(
            json.dumps(
                {
                    "site_id": sid,
                    "gateway_id": f"vda-gw-{sid}",
                    "mqtt_broker": site["network"]["mqtt_broker"],
                    "mqtt_namespace": site["network"]["mqtt_namespace"],
                    "tls_enabled": site["network"]["tls_enabled"],
                    "wms_endpoint": site["wms_endpoint"],
                    "token_env_var": _env_token_name(sid),
                    "live_master_validated": False,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        written.append(gw_path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, nargs="?", default=DEFAULT_CONFIG, help="multi-site YAML")
    parser.add_argument("--out-dir", type=Path, help="directory for generated per-site bundles")
    parser.add_argument("--validate-only", action="store_true", help="validate and exit")
    args = parser.parse_args(argv)

    cfg = load_multi_site(args.config)
    base_dir = args.config.resolve().parent
    errors = validate_multi_site(cfg, base_dir=base_dir)
    if errors:
        for err in errors:
            print("ERROR:  ", err)
        print(f"{len(errors)} error(s)")
        return 1

    if args.validate_only:
        total_robots = sum(len(s["robots"]) for s in cfg["sites"])
        print(
            f"{args.config}: valid multi-site config ({len(cfg['sites'])} site(s), "
            f"{total_robots} robot(s))"
        )
        return 0

    out_dir = args.out_dir or (ROOT / "generated" / "sites")
    written = generate_bundles(cfg, out_dir, base_dir=base_dir)
    print(f"wrote {len(written)} artifact(s) for {len(cfg['sites'])} site(s) to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
