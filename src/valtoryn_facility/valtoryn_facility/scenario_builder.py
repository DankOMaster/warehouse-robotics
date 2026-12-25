#!/usr/bin/env python3
"""Interactive Custom Scenario Builder & Store.

Allows operators to compose, validate, save, load, delete, and export custom
warehouse simulation scenarios with configurable robots, batteries, shelves,
obstacles, pickup/delivery zones, warehouse dimensions, and custom tasks.
"""
from __future__ import annotations

import copy
import math
import threading
import time
import uuid
from typing import Any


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


class ScenarioBuilderStore:
    """Thread-safe repository for user-authored custom warehouse scenarios."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._saved: dict[str, dict[str, Any]] = {}

    @staticmethod
    def validate(payload: dict[str, Any]) -> dict[str, Any]:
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
        for idx, r in enumerate(raw_robots[:30]):
            battery = _number(r.get("battery", 0.9), f"robots[{idx}].battery")
            robots.append(
                {
                    "robot_id": str(r.get("robot_id") or f"amr_{idx + 1:02d}"),
                    "at_node": str(r.get("at_node") or ""),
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

        obstacles = [
            {
                "label": str(o.get("label") or f"Obstacle {i + 1}"),
                "edge_ids": _list_of(o.get("edge_ids", []), f"obstacles[{i}].edge_ids", str).copy(),
                "node_ids": _list_of(o.get("node_ids", []), f"obstacles[{i}].node_ids", str).copy(),
            }
            for i, o in enumerate(_list_of(payload.get("obstacles", []), "obstacles", dict)[:15])
        ]

        tasks = [
            {
                "pickup_node": str(t.get("pickup_node") or "pick_1"),
                "dropoff_node": str(t.get("dropoff_node") or "drop_1"),
                "priority": max(0, min(3, _integer(t.get("priority", 1), f"tasks[{i}].priority"))),
                "sku": str(t.get("sku") or ""),
            }
            for i, t in enumerate(_list_of(payload.get("tasks", []), "tasks", dict)[:30])
        ]

        return {
            "name": name,
            "description": str(payload.get("description") or "Custom built scenario"),
            "width_m": width_m,
            "depth_m": depth_m,
            "algorithm": algorithm,
            "sim_speed": sim_speed,
            "pickup_zones": _list_of(payload.get("pickup_zones", []), "pickup_zones", str).copy(),
            "delivery_zones": _list_of(payload.get("delivery_zones", []), "delivery_zones", str).copy(),
            "robots": robots,
            "shelves": shelves,
            "obstacles": obstacles,
            "tasks": tasks,
        }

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

    def delete(self, scenario_id: str) -> bool:
        with self._lock:
            return self._saved.pop(scenario_id, None) is not None
