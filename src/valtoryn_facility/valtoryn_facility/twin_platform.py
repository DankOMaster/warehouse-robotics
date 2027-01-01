#!/usr/bin/env python3
"""Unified multi-warehouse digital-twin platform hub attached to ``TwinEngine``.

Composes:
  - ``TwinSyncEngine`` (state checksums, latency, stale/disconnect detection)
  - ``SessionReplayStore`` (warehouse-scoped persistent recording & replay)
  - ``WarehouseRegistry`` (isolated multi-warehouse management & comparison)
  - ``layout_editor`` (pre-simulation layout validation & import/export)
  - ``deployment_config`` (environment profile checks & version status)
"""
from __future__ import annotations

import os
import threading
from typing import Any

from .deployment_config import evaluate_deployment
from .layout_editor import export_layout, validate_layout
from .replay_sessions import SessionReplayStore
from .twin_sync import SyncConfig, TwinSyncEngine
from .warehouse_registry import WarehouseRegistry

# One sync sample, in millionths. Counting in whole numbers keeps rounding
# errors from building up.
_SAMPLE = 1_000_000


class TwinPlatformHub:
    """Thread-safe platform layer attached to ``TwinEngine`` as ``self.platform``."""

    def __init__(self, twin: Any, *, primary_warehouse_id: str = "site_primary") -> None:
        self.twin = twin
        self.warehouse_id = primary_warehouse_id
        self._lock = threading.RLock()
        # Serialize store updates and hub publication for both starts and stops.
        self._lifecycle_lock = threading.Lock()
        sync_hz = _env_float("VALTORYN_SYNC_HZ", 4.0)
        stale_s = _env_float("VALTORYN_STALE_AFTER_S", 5.0)
        self.sync = TwinSyncEngine(
            primary_warehouse_id,
            SyncConfig(update_hz=sync_hz, stale_after_s=stale_s, disconnect_after_s=max(stale_s * 3.0, 15.0)),
        )
        replay_db = os.environ.get("VALTORYN_REPLAY_DB") or None
        max_ses = int(_env_float("VALTORYN_MAX_SESSIONS", 50.0))
        self.replays = SessionReplayStore(replay_db, max_sessions_per_warehouse=max_ses)
        self.registry = WarehouseRegistry(primary_warehouse_id, twin.service)
        self._tick_counter = 0
        self._sample_credit = 0
        self._active_session_id: str | None = None
        self._prev_order_states: dict[str, tuple[str, str]] = {}
        self._prev_unavailable: set[str] = set()
        self._prev_high_zones: set[str] = set()

    def on_tick(self, dt: float) -> None:
        """Sample live simulation state into sync health and active replay session.

        ``dt`` is the simulated time since the last tick. The sync rate is in
        samples per simulated second, at most one per tick.
        """
        with self._lock:
            self._tick_counter += 1
            if self._tick_counter == 1:
                self._sample_credit = 0
            else:
                hz = max(0.25, self.sync.config.update_hz)
                self._sample_credit += round(min(1.0, dt * hz) * _SAMPLE)
                if self._sample_credit < _SAMPLE:
                    return
                self._sample_credit -= _SAMPLE
            active_sid = self._active_session_id
            # Taken together with the session ID: a tick still running when the next
            # recording starts must not mark that recording's events as written.
            tracking = (self._prev_order_states, self._prev_unavailable, self._prev_high_zones)
        st = self.twin.v2_state()
        self.sync.ingest_state(st, origin="simulated")
        if active_sid is not None:
            try:
                self.replays.record_frame(active_sid, self.warehouse_id, st)
                self._record_state_events(active_sid, st, *tracking)
            except KeyError:
                with self._lock:
                    if self._active_session_id == active_sid:
                        self._active_session_id = None

    def _record_state_events(
        self,
        session_id: str,
        st: dict[str, Any],
        prev_order_states: dict[str, tuple[str, str]],
        prev_unavailable: set[str],
        prev_high_zones: set[str],
    ) -> None:
        sim_t = float((st.get("sim") or {}).get("sim_time", 0.0))
        for o in st.get("orders", []):
            oid = o["order_id"]
            ostate = str(o.get("state", ""))
            rid = str(o.get("robot_id") or "")
            prev = prev_order_states.get(oid)
            if prev != (ostate, rid):
                if ostate == "IN_PROGRESS" and rid:
                    self.replays.record_event(
                        session_id,
                        self.warehouse_id,
                        sim_time=sim_t,
                        event_type="TASK_ASSIGNED",
                        summary=f"Order {oid} assigned to {rid}",
                        payload={"order_id": oid, "robot_id": rid},
                    )
                elif ostate == "COMPLETED":
                    self.replays.record_event(
                        session_id,
                        self.warehouse_id,
                        sim_time=sim_t,
                        event_type="TASK_COMPLETED",
                        summary=f"Order {oid} completed by {rid or 'unknown'}",
                        payload={"order_id": oid, "robot_id": rid},
                    )
                # Only now: if the write fails, the next sample tries again.
                prev_order_states[oid] = (ostate, rid)

        unavail = {
            r["robot_id"]
            for r in st.get("robots", [])
            if (
                r.get("estop")
                or (not r.get("available", True) and not r.get("current_order_id") and not r.get("charging"))
                or str(r.get("status", "")).upper() in ("OFFLINE", "FAULT", "ESTOP", "MAINT", "MAINTENANCE", "UNAVAILABLE")
            )
        }
        for rid in sorted(unavail - prev_unavailable):
            self.replays.record_event(
                session_id,
                self.warehouse_id,
                sim_time=sim_t,
                event_type="ROBOT_FAILURE",
                summary=f"Robot {rid} entered unavailable/fault state",
                payload={"robot_id": rid},
            )
            prev_unavailable.add(rid)
        prev_unavailable.intersection_update(unavail)

        intel = getattr(self.twin, "intelligence", None)
        if intel is not None:
            zones = intel.predictor.snapshot().get("zones", [])
            high_zones = {z["zone"] for z in zones if z.get("severity") in ("HIGH", "CRITICAL")}
            for z in sorted(high_zones - prev_high_zones):
                self.replays.record_event(
                    session_id,
                    self.warehouse_id,
                    sim_time=sim_t,
                    event_type="CONGESTION_ALERT",
                    summary=f"High/Critical congestion predicted in {z}",
                    payload={"zone": z},
                )
                prev_high_zones.add(z)
            prev_high_zones.intersection_update(high_zones)

    def start_recording(self, name: str = "", *, seed: int | None = None, warehouse_id: str = "") -> dict[str, Any]:
        wid = warehouse_id.strip() or self.warehouse_id
        self.registry.get_service(wid)  # fail closed on unknown warehouse
        with self._lifecycle_lock:
            meta = self.replays.start_session(
                wid,
                name,
                data_origin="simulated",
                seed=seed,
                config={"algorithm": self.twin.algorithm, "scenario": self.twin.active_scenario},
            )
            if wid == self.warehouse_id:
                with self._lock:
                    self._active_session_id = meta["session_id"]
                    # Replaced, not cleared: a running tick may still hold the old ones.
                    self._prev_order_states = {}
                    self._prev_unavailable = set()
                    self._prev_high_zones = set()
        return meta

    def stop_recording(self, session_id: str, *, warehouse_id: str = "") -> dict[str, Any]:
        wid = warehouse_id.strip() or self.warehouse_id
        with self._lifecycle_lock:
            meta = self.replays.stop_session(session_id, wid)
            with self._lock:
                if self._active_session_id == session_id:
                    self._active_session_id = None
        return meta

    def summary(self) -> dict[str, Any]:
        with self._lock:
            active_sid = self._active_session_id
        return {
            "warehouse_id": self.warehouse_id,
            "sync": self.sync.health(),
            "active_session_id": active_sid,
            "warehouse_count": len(self.registry._warehouses),
            "session_count": len(self.replays.list_sessions(self.warehouse_id, limit=50)),
            "deployment": evaluate_deployment(),
        }

    def validate_layout(self, layout: dict[str, Any]) -> dict[str, Any]:
        return validate_layout(layout)

    def export_active_layout(self, fmt: str = "json") -> tuple[str, str]:
        return export_layout(self.twin.facility, fmt=fmt)

    def reset(self) -> None:
        with self._lock:
            self._tick_counter = 0
            self.sync.reset()


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default
