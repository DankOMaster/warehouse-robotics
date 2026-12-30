"""Playback controller, versioned layout store, and what-if comparison engine.

Builds directly on ``layout_editor.validate_layout`` and ``replay_sessions.SessionReplayStore``
without duplicating simulation, SQLite storage, or 3D visualization layers.
"""
from __future__ import annotations

import copy
import threading
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from .layout_editor import validate_layout


class ReplayPlaybackState(str, Enum):
    """Playback state for deterministic simulation replay."""

    STOPPED = "STOPPED"
    PLAYING = "PLAYING"
    PAUSED = "PAUSED"


class ReplayController:
    """Stateful playback controller over real recorded simulation frames.

    Always stamps returned frames ``data_origin='replayed'`` and ``is_live=False``
    so replay can never be mistaken for live robot telemetry.
    """

    def __init__(self, frames: list[dict[str, Any]], *, min_speed: float = 0.25, max_speed: float = 16.0) -> None:
        self._frames: list[dict[str, Any]] = sorted(
            (copy.deepcopy(f) for f in frames),
            key=lambda item: float(item.get("sim_time", 0.0)),
        )
        self._min_speed = float(min_speed)
        self._max_speed = float(max_speed)
        self._state = ReplayPlaybackState.STOPPED
        self._index = 0
        self._speed = 1.0

    @property
    def state(self) -> ReplayPlaybackState:
        return self._state

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    def set_speed(self, multiplier: float) -> float:
        num = float(multiplier)
        if num <= 0.0:
            raise ValueError("playback speed multiplier must be > 0")
        self._speed = max(self._min_speed, min(self._max_speed, num))
        return self._speed

    def play(self) -> ReplayPlaybackState:
        if not self._frames:
            self._state = ReplayPlaybackState.STOPPED
            return self._state
        self._state = ReplayPlaybackState.PLAYING
        return self._state

    def pause(self) -> ReplayPlaybackState:
        if self._state is ReplayPlaybackState.PLAYING:
            self._state = ReplayPlaybackState.PAUSED
        return self._state

    def resume(self) -> ReplayPlaybackState:
        if self._state is ReplayPlaybackState.PAUSED and self._frames:
            self._state = ReplayPlaybackState.PLAYING
        return self._state

    def stop(self) -> ReplayPlaybackState:
        self._state = ReplayPlaybackState.STOPPED
        self._index = 0
        return self._state

    def current_frame(self) -> dict[str, Any] | None:
        if not self._frames:
            return None
        frame = copy.deepcopy(self._frames[self._index])
        frame["data_origin"] = "replayed"
        frame["is_live"] = False
        return frame

    def seek(self, sim_time: float) -> dict[str, Any] | None:
        """Seek to the recorded frame closest to ``sim_time`` without exceeding the list."""
        if not self._frames:
            return None
        target = float(sim_time)
        best_idx = 0
        best_dist = abs(float(self._frames[0].get("sim_time", 0.0)) - target)
        for i, frame in enumerate(self._frames[1:], start=1):
            dist = abs(float(frame.get("sim_time", 0.0)) - target)
            if dist < best_dist:
                best_dist = dist
                best_idx = i
        self._index = best_idx
        return self.current_frame()

    def step(self) -> dict[str, Any] | None:
        """Advance by one frame when ``PLAYING``; pause at the end of the timeline."""
        if not self._frames:
            return None
        frame = self.current_frame()
        if self._state is ReplayPlaybackState.PLAYING:
            if self._index < len(self._frames) - 1:
                self._index += 1
            else:
                self._state = ReplayPlaybackState.PAUSED
        return frame

    def status(self) -> dict[str, Any]:
        cur = self._frames[self._index] if self._frames else None
        return {
            "state": self._state.value,
            "index": self._index,
            "frame_count": len(self._frames),
            "speed": self._speed,
            "sim_time": None if cur is None else float(cur.get("sim_time", 0.0)),
            "data_origin": "replayed",
            "is_live": False,
        }


class LayoutVersionStore:
    """Thread-safe versioned store enforcing ``layout_editor.validate_layout`` on save."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._versions: dict[str, list[dict[str, Any]]] = {}

    def save_version(self, layout: dict[str, Any], *, note: str = "") -> dict[str, Any]:
        report = validate_layout(layout)
        if not report["valid"]:
            raise ValueError(f"invalid layout: {'; '.join(report['errors'])}")
        name = str(layout["name"]).strip()
        with self._lock:
            history = self._versions.setdefault(name, [])
            version = len(history) + 1
            entry = {
                "name": name,
                "version": version,
                "note": note,
                "summary": report["summary"],
                "layout": copy.deepcopy(layout),
            }
            history.append(entry)
            return copy.deepcopy(entry)

    def get_version(self, name: str, version: int | None = None) -> dict[str, Any]:
        with self._lock:
            history = self._versions.get(name)
            if not history:
                raise KeyError(f"unknown layout {name!r}")
            if version is None:
                return copy.deepcopy(history[-1])
            if version < 1 or version > len(history):
                raise KeyError(f"unknown version {version} for layout {name!r}")
            return copy.deepcopy(history[version - 1])

    def list_versions(self, name: str) -> list[dict[str, Any]]:
        with self._lock:
            history = self._versions.get(name, [])
            return [
                {"name": e["name"], "version": e["version"], "note": e["note"], "summary": e["summary"]}
                for e in history
            ]


def diff_layouts(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compute structural differences (nodes, edges, zones, assets) between two layouts."""
    def _ids(doc: dict[str, Any], key: str) -> set[str]:
        return {str(item.get("id", "")) for item in doc.get(key, []) if isinstance(item, dict) and item.get("id")}

    diff: dict[str, Any] = {}
    for key in ("nodes", "edges", "zones", "assets"):
        a = _ids(before, key)
        b = _ids(after, key)
        diff[key] = {
            "added": sorted(b - a),
            "removed": sorted(a - b),
            "unchanged_count": len(a & b),
        }
    return diff


@dataclass(frozen=True)
class WhatIfMetrics:
    """Actual recorded metrics from one deterministic scenario run."""

    scenario_name: str
    seed: int
    throughput_per_hr: float
    avg_mission_duration_s: float
    total_distance_m: float
    energy_wh: float
    utilization_pct: float
    idle_time_s: float
    deadlock_count: int = 0
    avg_recovery_time_s: float = 0.0
    deadline_success_rate_pct: float = 100.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compare_whatif_runs(
    baseline: WhatIfMetrics,
    variants: list[WhatIfMetrics],
) -> dict[str, Any]:
    """Compute exact metric deltas between a baseline scenario and what-if variants."""
    if not variants:
        raise ValueError("at least one variant run is required for comparison")
    numeric_fields = (
        "throughput_per_hr",
        "avg_mission_duration_s",
        "total_distance_m",
        "energy_wh",
        "utilization_pct",
        "idle_time_s",
        "deadlock_count",
        "avg_recovery_time_s",
        "deadline_success_rate_pct",
    )
    comparisons: list[dict[str, Any]] = []
    for var in variants:
        deltas: dict[str, float] = {}
        for field_name in numeric_fields:
            base_val = float(getattr(baseline, field_name))
            var_val = float(getattr(var, field_name))
            deltas[field_name] = round(var_val - base_val, 3)
        comparisons.append({
            "scenario_name": var.scenario_name,
            "seed": var.seed,
            "metrics": var.to_dict(),
            "delta_vs_baseline": deltas,
        })
    return {
        "evidence": "simulated",
        "baseline": baseline.to_dict(),
        "variants": comparisons,
    }
