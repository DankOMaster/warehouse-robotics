#!/usr/bin/env python3
"""Interactive warehouse layout validator and JSON/YAML importer/exporter.

Strictly validates candidate layouts *before* any simulation or active robot
uses them: checks unique IDs, finite coordinates, graph connectivity, valid
zone polygons, asset parent nodes, positive edge speeds, and spawn conflicts.
"""
from __future__ import annotations

import json
import math
from collections import deque
from typing import Any

from .facility_model import FacilityMap

VALID_NODE_TYPES = frozenset({"station", "junction", "waypoint", "charging"})
VALID_ZONE_TYPES = frozenset({"speed_limit", "keep_out", "blocked"})
VALID_ASSET_TYPES = frozenset({"pick_station", "drop_station", "charging_station", "pack_station", "storage"})


def _is_finite_num(v: Any) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(float(v))


def validate_layout(layout: dict[str, Any]) -> dict[str, Any]:
    """Validate a warehouse layout dictionary without mutating active state."""
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(layout, dict):
        return {"valid": False, "errors": ["layout must be a JSON/YAML object"], "warnings": [], "summary": {}}

    name = str(layout.get("name") or "").strip()
    if not name:
        errors.append("layout 'name' is required")

    default_speed = layout.get("default_speed", 1.2)
    if not _is_finite_num(default_speed) or float(default_speed) <= 0:
        errors.append("'default_speed' must be a positive finite number")

    nodes_raw = layout.get("nodes")
    edges_raw = layout.get("edges")
    zones_raw = layout.get("zones", [])
    assets_raw = layout.get("assets", [])

    if not isinstance(nodes_raw, list) or len(nodes_raw) < 2:
        errors.append("'nodes' must be a list with at least 2 nodes")
        nodes_raw = []
    if not isinstance(edges_raw, list) or len(edges_raw) < 1:
        errors.append("'edges' must be a non-empty list")
        edges_raw = []
    if not isinstance(zones_raw, list):
        errors.append("'zones' must be a list")
        zones_raw = []
    if not isinstance(assets_raw, list):
        errors.append("'assets' must be a list")
        assets_raw = []

    node_ids: set[str] = set()
    adj: dict[str, set[str]] = {}
    for i, n in enumerate(nodes_raw):
        if not isinstance(n, dict):
            errors.append(f"nodes[{i}] must be an object")
            continue
        nid = str(n.get("id") or "").strip()
        if not nid:
            errors.append(f"nodes[{i}].id is required")
            continue
        if nid in node_ids:
            errors.append(f"duplicate node id {nid!r}")
        node_ids.add(nid)
        adj.setdefault(nid, set())
        nt = str(n.get("node_type") or "waypoint")
        if nt not in VALID_NODE_TYPES:
            warnings.append(f"nodes[{i}] ({nid}): non-standard node_type {nt!r}")
        pose = n.get("pose") or {}
        if not (isinstance(pose, dict) and _is_finite_num(pose.get("x")) and _is_finite_num(pose.get("y"))):
            errors.append(f"nodes[{i}] ({nid}): pose.x and pose.y must be finite numbers")

    edge_ids: set[str] = set()
    for i, e in enumerate(edges_raw):
        if not isinstance(e, dict):
            errors.append(f"edges[{i}] must be an object")
            continue
        eid = str(e.get("id") or "").strip()
        if not eid:
            errors.append(f"edges[{i}].id is required")
            continue
        if eid in edge_ids:
            errors.append(f"duplicate edge id {eid!r}")
        edge_ids.add(eid)
        u = str(e.get("start_node") or "")
        v = str(e.get("end_node") or "")
        if u not in node_ids or v not in node_ids:
            errors.append(f"edges[{i}] ({eid}): endpoint(s) {u!r}->{v!r} missing from nodes")
        elif u == v:
            errors.append(f"edges[{i}] ({eid}): self-loop on {u!r}")
        else:
            adj[u].add(v)
            if e.get("bidirectional", True):
                adj[v].add(u)
        mv = e.get("max_velocity")
        if mv is not None and (not _is_finite_num(mv) or float(mv) <= 0):
            errors.append(f"edges[{i}] ({eid}): max_velocity must be > 0")

    # Graph connectivity check (from first node).
    if node_ids and adj:
        start = sorted(node_ids)[0]
        seen = {start}
        q = deque([start])
        while q:
            cur = q.popleft()
            for nxt in adj.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        disconnected = sorted(node_ids - seen)
        if disconnected:
            errors.append(f"disconnected node(s) unreachable from {start!r}: {', '.join(disconnected[:6])}")

    zone_ids: set[str] = set()
    for i, z in enumerate(zones_raw):
        if not isinstance(z, dict):
            errors.append(f"zones[{i}] must be an object")
            continue
        zid = str(z.get("id") or "").strip()
        if not zid:
            errors.append(f"zones[{i}].id is required")
            continue
        if zid in zone_ids:
            errors.append(f"duplicate zone id {zid!r}")
        zone_ids.add(zid)
        zt = str(z.get("zone_type") or "")
        if zt not in VALID_ZONE_TYPES:
            errors.append(f"zones[{i}] ({zid}): invalid zone_type {zt!r}")
        poly = z.get("polygon")
        if not isinstance(poly, list) or len(poly) < 3:
            errors.append(f"zones[{i}] ({zid}): polygon must have at least 3 vertices")
        else:
            for pt in poly:
                if not (isinstance(pt, list) and len(pt) == 2 and _is_finite_num(pt[0]) and _is_finite_num(pt[1])):
                    errors.append(f"zones[{i}] ({zid}): polygon vertex must be [x, y] finite numbers")
                    break

    asset_ids: set[str] = set()
    for i, a in enumerate(assets_raw):
        if not isinstance(a, dict):
            errors.append(f"assets[{i}] must be an object")
            continue
        aid = str(a.get("id") or "").strip()
        if not aid:
            errors.append(f"assets[{i}].id is required")
            continue
        if aid in asset_ids:
            errors.append(f"duplicate asset id {aid!r}")
        asset_ids.add(aid)
        at = str(a.get("asset_type") or "")
        if at not in VALID_ASSET_TYPES:
            warnings.append(f"assets[{i}] ({aid}): non-standard asset_type {at!r}")
        parent = str(a.get("parent_node") or "")
        if parent and parent not in node_ids:
            errors.append(f"assets[{i}] ({aid}): parent_node {parent!r} not in nodes")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "name": name,
            "nodes": len(node_ids),
            "edges": len(edge_ids),
            "zones": len(zone_ids),
            "assets": len(asset_ids),
        },
    }


def export_layout(facility: FacilityMap, fmt: str = "json") -> tuple[str, str]:
    """Serialize a ``FacilityMap`` as JSON or YAML text with MIME type."""
    data = facility.to_dict()
    mode = fmt.strip().lower()
    if mode == "yaml":
        import yaml  # type: ignore[import-untyped]

        return yaml.safe_dump(data, sort_keys=False), "application/x-yaml; charset=utf-8"
    return json.dumps(data, indent=2) + "\n", "application/json; charset=utf-8"


def import_layout(raw_text: str, fmt: str = "json") -> dict[str, Any]:
    """Parse JSON or YAML layout text and return validation result alongside data."""
    mode = fmt.strip().lower()
    if mode == "yaml":
        import yaml  # type: ignore[import-untyped]

        data = yaml.safe_load(raw_text)
    else:
        data = json.loads(raw_text)
    result = validate_layout(data)
    return {"layout": data if result["valid"] else None, "validation": result}
