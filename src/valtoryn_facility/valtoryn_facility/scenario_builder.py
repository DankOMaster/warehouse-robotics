#!/usr/bin/env python3
"""Interactive Custom Scenario Builder & Store.

Allows operators to compose, validate, save, load, delete, and export custom
warehouse simulation scenarios with configurable robots, batteries, shelves,
obstacles, pickup/delivery zones, warehouse dimensions, and custom tasks.
"""
from __future__ import annotations

import copy
import math
import random
import threading
import time
import uuid
from collections.abc import Collection
from typing import Any

from .api_common import ORDER_ID_PATTERN


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{field} must be a finite number") from None
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def _integer(value: Any, field: str) -> int:
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be a whole number")
    return value


def _list_of(value: Any, field: str, item_type: type) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    for index, item in enumerate(value):
        if not isinstance(item, item_type):
            expected = "an object" if item_type is dict else "a string"
            raise ValueError(f"{field}[{index}] must be {expected}")
    return value


def _optional_str(value: Any, field: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    return value


def _robot_id(value: Any, field: str, default: str) -> str:
    text = _optional_str(value, field)
    rid = text or default
    if not ORDER_ID_PATTERN.fullmatch(rid):
        raise ValueError(
            f"{field} must be 1-64 characters from A-Z a-z 0-9 . _ : - and start with a letter or digit"
        )
    return rid


class ScenarioBuilderStore:
    """Thread-safe repository for user-authored custom warehouse scenarios."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._saved: dict[str, dict[str, Any]] = {}

    @staticmethod
    def validate(
        payload: dict[str, Any],
        *,
        valid_nodes: Collection[str] | None = None,
        valid_edges: Collection[str] | None = None,
    ) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("scenario name is required")
        width_m = max(16.0, min(80.0, _number(payload.get("width_m", 32.0), "width_m")))
        depth_m = max(12.0, min(60.0, _number(payload.get("depth_m", 22.0), "depth_m")))
        algorithm = str(payload.get("algorithm") or "astar").strip().lower()
        if algorithm not in ("astar", "dijkstra", "congestion_astar"):
            algorithm = "astar"
        sim_speed = max(0.25, min(10.0, _number(payload.get("sim_speed", 1.0), "sim_speed")))
        count = max(1, min(24, _integer(payload.get("robot_count", 6), "robot_count")))

        raw_robots = _list_of(payload.get("robots", []), "robots", dict)
        robots: list[dict[str, Any]] = []
        seen_robot_ids: set[str] = set()
        for idx, r in enumerate(raw_robots[:30]):
            battery = _number(r.get("battery", 0.9), f"robots[{idx}].battery")
            rid = _robot_id(r.get("robot_id"), f"robots[{idx}].robot_id", f"amr_{idx + 1:02d}")
            if rid in seen_robot_ids:
                raise ValueError(f"robots[{idx}].robot_id duplicates {rid!r}")
            seen_robot_ids.add(rid)
            at_node = _optional_str(r.get("at_node"), f"robots[{idx}].at_node")
            if valid_nodes is not None and at_node and at_node not in valid_nodes:
                raise ValueError(f"robots[{idx}].at_node unknown node {at_node!r}")
            robots.append(
                {
                    "robot_id": rid,
                    "at_node": at_node,
                    "battery": round(max(0.05, min(1.0, battery)), 2),
                }
            )
        if not robots:
            robots = [{"robot_id": f"amr_{i + 1:02d}", "at_node": "", "battery": 0.9} for i in range(count)]

        shelves = [
            {
                "label": str(s.get("label") or f"Shelf {i + 1}"),
                "x": _number(s.get("x", 0.0), f"shelves[{i}].x"),
                "y": _number(s.get("y", 0.0), f"shelves[{i}].y"),
            }
            for i, s in enumerate(_list_of(payload.get("shelves", []), "shelves", dict)[:20])
        ]

        obstacles: list[dict[str, Any]] = []
        for i, o in enumerate(_list_of(payload.get("obstacles", []), "obstacles", dict)[:15]):
            edge_ids = _list_of(o.get("edge_ids", []), f"obstacles[{i}].edge_ids", str).copy()
            node_ids = _list_of(o.get("node_ids", []), f"obstacles[{i}].node_ids", str).copy()
            if valid_edges is not None:
                for eid in edge_ids:
                    if eid not in valid_edges:
                        raise ValueError(f"obstacles[{i}].edge_ids unknown edge {eid!r}")
            if valid_nodes is not None:
                for nid in node_ids:
                    if nid not in valid_nodes:
                        raise ValueError(f"obstacles[{i}].node_ids unknown node {nid!r}")
            obstacles.append(
                {
                    "label": str(o.get("label") or f"Obstacle {i + 1}"),
                    "edge_ids": edge_ids,
                    "node_ids": node_ids,
                }
            )

        tasks = []
        sorted_valid_nodes = sorted(valid_nodes) if valid_nodes else []
        default_pickup = (
            "pick_1"
            if valid_nodes is None or "pick_1" in valid_nodes or not sorted_valid_nodes
            else sorted_valid_nodes[0]
        )
        default_dropoff = (
            "drop_1"
            if valid_nodes is None or "drop_1" in valid_nodes or not sorted_valid_nodes
            else sorted_valid_nodes[-1]
        )
        seed_raw = payload.get("random_seed", 42)
        random_seed = _integer(seed_raw, "random_seed")
        traffic_density = str(payload.get("traffic_density") or "medium").strip().lower()
        if traffic_density not in ("low", "medium", "high"):
            raise ValueError("traffic_density must be 'low', 'medium', or 'high'")
        order_count = max(0, min(50, _integer(payload.get("order_count", 0), "order_count")))
        warehouse_id = _optional_str(payload.get("warehouse_id"), "warehouse_id")
        failure_injections = _list_of(payload.get("failure_injections", []), "failure_injections", dict)[:10]

        for i, t in enumerate(_list_of(payload.get("tasks", []), "tasks", dict)[:30]):
            pickup_node = _optional_str(t.get("pickup_node"), f"tasks[{i}].pickup_node") or default_pickup
            dropoff_node = _optional_str(t.get("dropoff_node"), f"tasks[{i}].dropoff_node") or default_dropoff
            if valid_nodes is not None:
                if pickup_node not in valid_nodes:
                    raise ValueError(f"tasks[{i}].pickup_node unknown node {pickup_node!r}")
                if dropoff_node not in valid_nodes:
                    raise ValueError(f"tasks[{i}].dropoff_node unknown node {dropoff_node!r}")
            tasks.append(
                {
                    "pickup_node": pickup_node,
                    "dropoff_node": dropoff_node,
                    "priority": max(0, min(3, _integer(t.get("priority", 1), f"tasks[{i}].priority"))),
                    "sku": _optional_str(t.get("sku"), f"tasks[{i}].sku"),
                }
            )
        if not tasks and order_count > 0 and sorted_valid_nodes:
            tasks = ScenarioBuilderStore.generate_seeded_workload(
                random_seed,
                sorted_valid_nodes,
                order_count,
                traffic_density=traffic_density,
            )

        return {
            "name": name,
            "description": str(payload.get("description") or "Custom built scenario"),
            "width_m": width_m,
            "depth_m": depth_m,
            "algorithm": algorithm,
            "sim_speed": sim_speed,
            "random_seed": random_seed,
            "traffic_density": traffic_density,
            "order_count": order_count or len(tasks),
            "warehouse_id": warehouse_id,
            "scheduling_policy": str(payload.get("scheduling_policy") or "multi_objective"),
            "traffic_policy": str(payload.get("traffic_policy") or "deadlock_avoidance"),
            "min_battery": max(0.10, min(0.60, _number(payload.get("min_battery", 0.25), "min_battery"))),
            "duration_s": max(10.0, min(600.0, _number(payload.get("duration_s", 120.0), "duration_s"))),
            "task_arrival_rate_per_min": max(0.5, min(60.0, _number(payload.get("task_arrival_rate_per_min", 6.0), "task_arrival_rate_per_min"))),
            "failure_injections": copy.deepcopy(failure_injections),
            "pickup_zones": _list_of(payload.get("pickup_zones", []), "pickup_zones", str).copy(),
            "delivery_zones": _list_of(payload.get("delivery_zones", []), "delivery_zones", str).copy(),
            "robots": robots,
            "shelves": shelves,
            "obstacles": obstacles,
            "tasks": tasks,
        }

    @staticmethod
    def generate_seeded_workload(
        seed: int,
        nodes: Collection[str],
        order_count: int,
        *,
        traffic_density: str = "medium",
    ) -> list[dict[str, Any]]:
        """Generate a reproducible task list from ``seed`` and available facility nodes."""
        ordered = sorted(nodes)
        if len(ordered) < 2 or order_count <= 0:
            return []
        rng = random.Random(int(seed))
        picks = [n for n in ordered if n.startswith("pick")] or ordered[: max(1, len(ordered) // 2)]
        drops = [n for n in ordered if n.startswith("drop")] or ordered[len(ordered) // 2 :]
        prio_pool = (
            [0, 1] if traffic_density == "low"
            else [0, 1, 1, 2] if traffic_density == "medium"
            else [1, 2, 2, 3]
        )
        out: list[dict[str, Any]] = []
        for _ in range(min(50, order_count)):
            p = rng.choice(picks)
            d_choices = [n for n in drops if n != p] or ordered
            d = rng.choice(d_choices)
            out.append({"pickup_node": p, "dropoff_node": d, "priority": rng.choice(prio_pool), "sku": ""})
        return out

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        clean = self.validate(payload)
        sid = str(payload.get("id") or f"custom-{uuid.uuid4().hex[:8]}")
        clean["id"] = sid
        clean["updated_at"] = round(time.time(), 2)
        with self._lock:
            self._saved[sid] = clean
            return copy.deepcopy(clean)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [copy.deepcopy(v) for v in reversed(list(self._saved.values()))]

    def get(self, scenario_id: str) -> dict[str, Any]:
        with self._lock:
            if scenario_id not in self._saved:
                raise KeyError(f"unknown custom scenario {scenario_id!r}")
            return copy.deepcopy(self._saved[scenario_id])

    def duplicate(self, scenario_id: str, new_name: str | None = None) -> dict[str, Any]:
        """Clone an existing saved scenario with a new ID and optional name."""
        with self._lock:
            base = self.get(scenario_id)
            base.pop("id", None)
            base.pop("updated_at", None)
            base["name"] = (new_name or "").strip() or f"{base['name']} (Copy)"
            return self.save(base)

    def delete(self, scenario_id: str) -> bool:
        with self._lock:
            return self._saved.pop(scenario_id, None) is not None
