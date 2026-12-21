#!/usr/bin/env python3
"""Phase 12 — Interactive Custom Scenario Builder & Store.

Allows operators to compose, validate, save, load, delete, and export custom
warehouse simulation scenarios with configurable robots, batteries, shelves,
obstacles, pickup/delivery zones, warehouse dimensions, and custom tasks.
"""
from __future__ import annotations

import copy
import threading
import time
import uuid
from typing import Any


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
        width_m = max(16.0, min(80.0, float(payload.get("width_m", 32.0))))
        depth_m = max(12.0, min(60.0, float(payload.get("depth_m", 22.0))))
        algorithm = str(payload.get("algorithm") or "astar").strip().lower()
        if algorithm not in ("astar", "dijkstra", "congestion_astar"):
            algorithm = "astar"
        sim_speed = max(0.25, min(10.0, float(payload.get("sim_speed", 1.0))))

        raw_robots = payload.get("robots") or []
        robots: list[dict[str, Any]] = []
        for idx, r in enumerate(raw_robots[:30]):
            if not isinstance(r, dict):
                continue
            robots.append(
                {
                    "robot_id": str(r.get("robot_id") or f"amr_{idx + 1:02d}"),
                    "at_node": str(r.get("at_node") or ""),
                    "battery": round(max(0.05, min(1.0, float(r.get("battery", 0.9)))), 2),
                }
            )
        if not robots:
            count = max(1, min(24, int(payload.get("robot_count", 6))))
            robots = [{"robot_id": f"amr_{i + 1:02d}", "at_node": "", "battery": 0.9} for i in range(count)]

        shelves = [
            {
                "label": str(s.get("label") or f"Shelf {i + 1}"),
                "x": float(s.get("x", 0.0)),
                "y": float(s.get("y", 0.0)),
            }
            for i, s in enumerate((payload.get("shelves") or [])[:20])
            if isinstance(s, dict)
        ]

        obstacles = [
            {
                "label": str(o.get("label") or f"Obstacle {i + 1}"),
                "edge_ids": list(o.get("edge_ids") or []),
                "node_ids": list(o.get("node_ids") or []),
            }
            for i, o in enumerate((payload.get("obstacles") or [])[:15])
            if isinstance(o, dict)
        ]

        tasks = [
            {
                "pickup_node": str(t.get("pickup_node") or "pick_1"),
                "dropoff_node": str(t.get("dropoff_node") or "drop_1"),
                "priority": max(0, min(3, int(t.get("priority", 1)))),
                "sku": str(t.get("sku") or ""),
            }
            for t in (payload.get("tasks") or [])[:30]
            if isinstance(t, dict)
        ]

        return {
            "name": name,
            "description": str(payload.get("description") or "Custom built scenario"),
            "width_m": width_m,
            "depth_m": depth_m,
            "algorithm": algorithm,
            "sim_speed": sim_speed,
            "pickup_zones": list(payload.get("pickup_zones") or []),
            "delivery_zones": list(payload.get("delivery_zones") or []),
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
