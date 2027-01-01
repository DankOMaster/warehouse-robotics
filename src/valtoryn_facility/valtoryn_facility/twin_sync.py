#!/usr/bin/env python3
"""Digital-twin synchronization engine with staleness and consistency checks.

Ingests live simulation (or replayed/physical) state snapshots, validates basic
state invariants, computes canonical SHA-256 checksums, tracks ingestion
latency, and classifies connection health as SYNCED, STALE, or DISCONNECTED.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

VALID_ORIGINS = frozenset({"simulated", "replayed", "physical"})


@dataclass(frozen=True)
class SyncConfig:
    update_hz: float = 4.0
    stale_after_s: float = 5.0
    disconnect_after_s: float = 15.0
    max_latency_samples: int = 120


class TwinSyncEngine:
    """Thread-safe synchronization, checksum, and staleness monitor for one warehouse."""

    def __init__(self, warehouse_id: str, config: SyncConfig | None = None) -> None:
        self.warehouse_id = warehouse_id
        self.config = config or SyncConfig()
        self._lock = threading.RLock()
        self._seq = 0
        self._data_origin = "simulated"
        self._last_wall_ts: float | None = None
        self._last_sim_time: float | None = None
        self._last_checksum = ""
        self._disconnected = False
        self._reconnect_count = 0
        self._dropped_updates = 0
        self._consistency_issues: list[str] = []
        self._latencies_ms: deque[float] = deque(maxlen=self.config.max_latency_samples)
        self._events: deque[dict[str, Any]] = deque(maxlen=80)

    def _compute_checksum(self, state: dict[str, Any]) -> str:
        compact = {
            "robots": sorted(
                (
                    r.get("robot_id", ""),
                    r.get("at_node", ""),
                    round(float((r.get("pose") or {}).get("x", 0.0)), 2),
                    round(float((r.get("pose") or {}).get("y", 0.0)), 2),
                    round(float(r.get("battery", 0.0)), 3),
                    r.get("status", ""),
                )
                for r in state.get("robots", [])
            ),
            "orders": sorted(
                (o.get("order_id", ""), o.get("state", ""), o.get("robot_id") or "")
                for o in state.get("orders", [])
            ),
            "inv": (state.get("inventory_summary") or {}).get("total_units"),
        }
        blob = json.dumps(compact, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]

    def _check_consistency(self, state: dict[str, Any], sim_time: float) -> list[str]:
        issues: list[str] = []
        if self._last_sim_time is not None and sim_time + 1e-6 < self._last_sim_time:
            issues.append(f"sim_time regression: {sim_time:.2f} < {self._last_sim_time:.2f}")
        seen_rids: set[str] = set()
        for r in state.get("robots", []):
            rid = str(r.get("robot_id") or "")
            if not rid:
                issues.append("robot entry missing robot_id")
                continue
            if rid in seen_rids:
                issues.append(f"duplicate robot_id {rid}")
            seen_rids.add(rid)
            batt = r.get("battery")
            if isinstance(batt, (int, float)) and not (0.0 <= float(batt) <= 1.0):
                issues.append(f"{rid}: battery out of [0,1] ({batt})")
        seen_oids: set[str] = set()
        for o in state.get("orders", []):
            oid = str(o.get("order_id") or "")
            if oid in seen_oids:
                issues.append(f"duplicate order_id {oid}")
            if oid:
                seen_oids.add(oid)
        inv_units = (state.get("inventory_summary") or {}).get("total_units")
        if isinstance(inv_units, (int, float)) and inv_units < 0:
            issues.append(f"negative total inventory units: {inv_units}")
        return issues

    def ingest_state(
        self,
        state: dict[str, Any],
        *,
        origin: str = "simulated",
        wall_time: float | None = None,
    ) -> dict[str, Any]:
        """Ingest one state snapshot and update sync health, checksum, and latency."""
        if origin not in VALID_ORIGINS:
            raise ValueError(f"unknown data origin {origin!r}; expected {sorted(VALID_ORIGINS)}")
        t0 = time.perf_counter()
        now = time.time() if wall_time is None else float(wall_time)
        sim_t = float((state.get("sim") or {}).get("sim_time", 0.0))

        with self._lock:
            if self._disconnected:
                self._disconnected = False
                self._reconnect_count += 1
                self._events.appendleft({"ts": round(now, 3), "kind": "reconnected", "detail": f"origin={origin}"})

            issues = self._check_consistency(state, sim_t)
            if issues and any("regression" in i for i in issues) and origin != "replayed":
                # Drop regressed non-replay timestamps rather than overwriting newer state.
                self._dropped_updates += 1
                self._consistency_issues = issues
                self._events.appendleft({"ts": round(now, 3), "kind": "dropped_regression", "detail": issues[0]})
                return self.health(now_wall=now)

            self._seq += 1
            self._data_origin = origin
            self._last_wall_ts = now
            self._last_sim_time = sim_t
            self._last_checksum = self._compute_checksum(state)
            self._consistency_issues = issues
            lat_ms = (time.perf_counter() - t0) * 1000.0
            self._latencies_ms.append(lat_ms)
            return self.health(now_wall=now)

    def mark_disconnected(self, reason: str = "telemetry link lost", *, wall_time: float | None = None) -> None:
        now = time.time() if wall_time is None else float(wall_time)
        with self._lock:
            self._disconnected = True
            self._events.appendleft({"ts": round(now, 3), "kind": "disconnected", "detail": reason})

    def reconnect(self, *, wall_time: float | None = None) -> dict[str, Any]:
        now = time.time() if wall_time is None else float(wall_time)
        with self._lock:
            if self._disconnected:
                self._disconnected = False
                self._reconnect_count += 1
                self._events.appendleft({"ts": round(now, 3), "kind": "reconnected", "detail": "manual reconnect"})
            return self.health(now_wall=now)

    def health(self, *, now_wall: float | None = None) -> dict[str, Any]:
        now = time.time() if now_wall is None else float(now_wall)
        with self._lock:
            age_s = None if self._last_wall_ts is None else round(max(0.0, now - self._last_wall_ts), 3)
            if self._disconnected:
                sync_state = "DISCONNECTED"
            elif age_s is None:
                sync_state = "WAITING"
            elif age_s >= self.config.disconnect_after_s:
                sync_state = "DISCONNECTED"
            elif age_s >= self.config.stale_after_s:
                sync_state = "STALE"
            elif self._data_origin == "replayed":
                sync_state = "REPLAY"
            else:
                sync_state = "SYNCED"

            lats = sorted(self._latencies_ms)
            avg_lat = round(sum(lats) / len(lats), 4) if lats else 0.0
            p95_lat = round(lats[min(len(lats) - 1, int(round(0.95 * len(lats) + 0.5)) - 1)], 4) if lats else 0.0
            return {
                "warehouse_id": self.warehouse_id,
                "sync_state": sync_state,
                "data_origin": self._data_origin,
                "is_live_physical": self._data_origin == "physical" and sync_state == "SYNCED",
                "stale": sync_state in ("STALE", "DISCONNECTED"),
                "update_hz": self.config.update_hz,
                "stale_after_s": self.config.stale_after_s,
                "disconnect_after_s": self.config.disconnect_after_s,
                "sequence": self._seq,
                "age_seconds": age_s,
                "last_sim_time": self._last_sim_time,
                "state_checksum": self._last_checksum,
                "avg_ingest_ms": avg_lat,
                "p95_ingest_ms": p95_lat,
                "dropped_updates": self._dropped_updates,
                "reconnect_count": self._reconnect_count,
                "consistency_ok": len(self._consistency_issues) == 0,
                "consistency_issues": list(self._consistency_issues),
                "recent_events": list(self._events)[:10],
            }

    def reset(self) -> None:
        with self._lock:
            self._seq = 0
            self._last_wall_ts = None
            self._last_sim_time = None
            self._last_checksum = ""
            self._disconnected = False
            self._consistency_issues.clear()
            self._latencies_ms.clear()
            self._events.clear()
