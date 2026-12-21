#!/usr/bin/env python3
"""Phase 6 — Digital Twin Snapshots, Historical Playback & State Restoration.

Records compact historical frames for live replay scrubbing and supports saving
and restoring named simulation snapshots: robot positions and battery levels, the
open (pending or in-progress) orders as new pending tasks, obstacles, shelf layout,
routing algorithm, and the simulation clock. Inventory is not part of a snapshot:
restoring one resets stock tracking to the catalog defaults.
"""
from __future__ import annotations

import copy
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TwinSnapshot:
    snapshot_id: str
    name: str
    created_at: float
    sim_time: float
    algorithm: str
    active_scenario: str
    robot_count: int
    order_count: int
    payload: dict[str, Any] = field(repr=False)

    def meta(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "name": self.name,
            "created_at": self.created_at,
            "sim_time": round(self.sim_time, 2),
            "algorithm": self.algorithm,
            "active_scenario": self.active_scenario,
            "robot_count": self.robot_count,
            "order_count": self.order_count,
        }


class SnapshotManager:
    """Thread-safe rolling replay buffer and named snapshot repository."""

    def __init__(self, max_frames: int = 360, max_snapshots: int = 25) -> None:
        self._lock = threading.RLock()
        self._frames: deque[dict[str, Any]] = deque(maxlen=max_frames)
        self._snapshots: dict[str, TwinSnapshot] = {}
        self._max_snapshots = max_snapshots
        self._last_record_t = -999.0

    def record_frame(self, state: dict[str, Any], min_interval_s: float = 0.75) -> bool:
        sim_t = float(state.get("sim", {}).get("sim_time", 0.0))
        with self._lock:
            if self._frames and sim_t >= self._last_record_t and (sim_t - self._last_record_t) < min_interval_s:
                return False
            self._last_record_t = sim_t
            frame = {
                "sim_time": round(sim_t, 2),
                "ts": round(time.time(), 2),
                "overview": copy.deepcopy(state.get("overview", {})),
                "analytics": {
                    "throughput_per_hour": state.get("analytics", {}).get("throughput_per_hour", 0.0),
                    "fleet_utilization_pct": state.get("analytics", {}).get("fleet_utilization_pct", 0.0),
                    "total_energy_wh": state.get("analytics", {}).get("total_energy_wh", 0.0),
                    "warehouse_efficiency_pct": state.get("analytics", {}).get("warehouse_efficiency_pct", 100.0),
                    "total_distance_m": state.get("analytics", {}).get("total_distance_m", 0.0),
                },
                "robots": [
                    {
                        "robot_id": r["robot_id"],
                        "status": r["status"],
                        "at_node": r["at_node"],
                        "pose": dict(r["pose"]),
                        "battery_pct": r["battery_pct"],
                        "carried_sku": r["carried_sku"],
                        "destination": r["destination"],
                    }
                    for r in state.get("robots", [])
                ],
                "obstacles": [
                    {"obstacle_id": o["obstacle_id"], "label": o["label"], "x": o["x"], "y": o["y"], "active": o["active"]}
                    for o in state.get("obstacles", [])
                ],
            }
            self._frames.append(frame)
            return True

    def get_frames(
        self,
        *,
        limit: int = 180,
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            out = list(self._frames)
            if from_t is not None:
                out = [f for f in out if f["sim_time"] >= from_t]
            if to_t is not None:
                out = [f for f in out if f["sim_time"] <= to_t]
            if limit > 0:
                out = out[-limit:]
            return out

    def save_snapshot(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        clean = (name or "").strip() or f"Snapshot {time.strftime('%H:%M:%S')}"
        sid = f"snap-{uuid.uuid4().hex[:8]}"
        snap = TwinSnapshot(
            snapshot_id=sid,
            name=clean,
            created_at=round(time.time(), 2),
            sim_time=float(payload.get("sim_time", 0.0)),
            algorithm=str(payload.get("algorithm", "astar")),
            active_scenario=str(payload.get("active_scenario", "normal")),
            robot_count=len(payload.get("robots", [])),
            order_count=len(payload.get("orders", [])),
            payload=copy.deepcopy(payload),
        )
        with self._lock:
            if len(self._snapshots) >= self._max_snapshots:
                oldest = next(iter(self._snapshots))
                self._snapshots.pop(oldest, None)
            self._snapshots[sid] = snap
            return snap.meta()

    def list_snapshots(self) -> list[dict[str, Any]]:
        with self._lock:
            return [s.meta() for s in reversed(list(self._snapshots.values()))]

    def get_snapshot(self, snapshot_id: str) -> TwinSnapshot:
        with self._lock:
            snap = self._snapshots.get(snapshot_id)
            if snap is None:
                raise KeyError(f"unknown snapshot {snapshot_id!r}")
            return snap

    def delete_snapshot(self, snapshot_id: str) -> bool:
        with self._lock:
            return self._snapshots.pop(snapshot_id, None) is not None

    def clear_frames(self) -> None:
        with self._lock:
            self._frames.clear()
            self._last_record_t = -999.0
