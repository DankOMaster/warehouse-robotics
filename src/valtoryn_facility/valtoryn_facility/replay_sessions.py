#!/usr/bin/env python3
"""Warehouse-scoped persistent simulation session recording and replay store.

Uses stdlib SQLite (WAL mode on disk, or ``:memory:``). Every frame returned by
the replay API is explicitly stamped ``data_origin='replayed'`` and
``is_live=False`` so recorded history can never be mistaken for live telemetry.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
import weakref
from pathlib import Path
from typing import Any


class SessionReplayStore:
    """Thread-safe, multi-warehouse SQLite session recorder and replay engine."""

    def __init__(self, db_path: str | Path | None = None, *, max_sessions_per_warehouse: int = 50) -> None:
        self.db_path = ":memory:" if db_path is None else str(db_path)
        self.max_sessions_per_warehouse = max(1, int(max_sessions_per_warehouse))
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._finalizer = weakref.finalize(self, self._conn.close)
        self._active_by_warehouse: dict[str, str] = {}
        self._last_frame_digest: dict[str, str] = {}
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            if self.db_path != ":memory:":
                cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS replay_sessions (
                    session_id TEXT PRIMARY KEY,
                    warehouse_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    data_origin TEXT NOT NULL,
                    seed INTEGER,
                    config_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    ended_at REAL,
                    frame_count INTEGER NOT NULL DEFAULT 0,
                    event_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_rs_wh ON replay_sessions(warehouse_id, started_at)")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS replay_frames (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    warehouse_id TEXT NOT NULL,
                    sim_time REAL NOT NULL,
                    wall_time REAL NOT NULL,
                    robots_json TEXT NOT NULL,
                    orders_json TEXT NOT NULL,
                    analytics_json TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES replay_sessions(session_id) ON DELETE CASCADE
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_rf_sess_t ON replay_frames(session_id, warehouse_id, sim_time)")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS replay_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    warehouse_id TEXT NOT NULL,
                    sim_time REAL NOT NULL,
                    event_type TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES replay_sessions(session_id) ON DELETE CASCADE
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_re_sess_t ON replay_events(session_id, warehouse_id, sim_time)")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._finalizer()

    def start_session(
        self,
        warehouse_id: str,
        name: str = "",
        *,
        data_origin: str = "simulated",
        seed: int | None = None,
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        wid = warehouse_id.strip()
        if not wid:
            raise ValueError("warehouse_id is required")
        sid = f"ses-{uuid.uuid4().hex[:10]}"
        label = (name or "").strip() or f"Session {time.strftime('%Y-%m-%d %H:%M:%S')}"
        now = round(time.time(), 3)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO replay_sessions
                (session_id, warehouse_id, name, data_origin, seed, config_json, status, started_at)
                VALUES (?, ?, ?, ?, ?, ?, 'RECORDING', ?)
                """,
                (sid, wid, label, data_origin, seed, json.dumps(config or {}), now),
            )
            self._conn.commit()
            self._active_by_warehouse[wid] = sid
            self._prune_locked(wid)
            return self.get_session_meta(sid, wid)

    def active_session_id(self, warehouse_id: str) -> str | None:
        with self._lock:
            return self._active_by_warehouse.get(warehouse_id)

    def stop_session(self, session_id: str, warehouse_id: str) -> dict[str, Any]:
        now = round(time.time(), 3)
        with self._lock:
            row = self._conn.execute(
                "SELECT session_id FROM replay_sessions WHERE session_id=? AND warehouse_id=?",
                (session_id, warehouse_id),
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown session {session_id!r} for warehouse {warehouse_id!r}")
            self._conn.execute(
                "UPDATE replay_sessions SET status='COMPLETED', ended_at=? WHERE session_id=? AND warehouse_id=?",
                (now, session_id, warehouse_id),
            )
            self._conn.commit()
            self._last_frame_digest.pop(session_id, None)
            if self._active_by_warehouse.get(warehouse_id) == session_id:
                self._active_by_warehouse.pop(warehouse_id, None)
            return self.get_session_meta(session_id, warehouse_id)

    def record_frame(self, session_id: str, warehouse_id: str, state: dict[str, Any]) -> None:
        sim_t = float((state.get("sim") or {}).get("sim_time", 0.0))
        wall = round(time.time(), 3)
        robots = [
            {
                "robot_id": r["robot_id"],
                "status": r["status"],
                "at_node": r["at_node"],
                "pose": r["pose"],
                "battery_pct": r["battery_pct"],
            }
            for r in state.get("robots", [])
        ]
        orders = [
            {"order_id": o["order_id"], "state": o["state"], "robot_id": o.get("robot_id")}
            for o in state.get("orders", [])[:50]
        ]
        an = state.get("analytics") or {}
        compact_an = {
            "tasks_completed": an.get("tasks_completed", 0),
            "throughput_per_hour": an.get("throughput_per_hour", 0.0),
            "avg_delivery_time_s": an.get("avg_delivery_time_s", 0.0),
            "fleet_utilization_pct": an.get("fleet_utilization_pct", 0.0),
            "total_distance_m": an.get("total_distance_m", 0.0),
            "total_energy_wh": an.get("total_energy_wh", 0.0),
        }
        r_json = json.dumps(robots)
        o_json = json.dumps(orders)
        a_json = json.dumps(compact_an)
        digest = f"{r_json}|{o_json}|{a_json}"
        with self._lock:
            row = self._conn.execute(
                "SELECT status FROM replay_sessions WHERE session_id=? AND warehouse_id=?",
                (session_id, warehouse_id),
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown session {session_id!r} for warehouse {warehouse_id!r}")
            # Skip duplicate snapshots when state has not changed since the last frame.
            if self._last_frame_digest.get(session_id) == digest:
                return
            # Late frames use the last stored snapshot without restoring the cache.
            if row["status"] != "RECORDING":
                last = self._conn.execute(
                    "SELECT robots_json, orders_json, analytics_json FROM replay_frames "
                    "WHERE session_id=? AND warehouse_id=? ORDER BY id DESC LIMIT 1",
                    (session_id, warehouse_id),
                ).fetchone()
                if last is not None and tuple(last) == (r_json, o_json, a_json):
                    return
            with self._conn:  # commits, or rolls back if a write or the commit fails
                self._conn.execute(
                    """
                    INSERT INTO replay_frames
                    (session_id, warehouse_id, sim_time, wall_time, robots_json, orders_json, analytics_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, warehouse_id, round(sim_t, 3), wall, r_json, o_json, a_json),
                )
                self._conn.execute(
                    "UPDATE replay_sessions SET frame_count = frame_count + 1 WHERE session_id=?",
                    (session_id,),
                )
            if row["status"] == "RECORDING":
                self._last_frame_digest[session_id] = digest

    def record_event(
        self,
        session_id: str,
        warehouse_id: str,
        *,
        sim_time: float,
        event_type: str,
        summary: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        with self._lock, self._conn:
            counted = self._conn.execute(
                "UPDATE replay_sessions SET event_count = event_count + 1 WHERE session_id=? AND warehouse_id=?",
                (session_id, warehouse_id),
            )
            # The session may have been pruned since its last frame was recorded.
            if counted.rowcount == 0:
                raise KeyError(f"unknown session {session_id!r} for warehouse {warehouse_id!r}")
            self._conn.execute(
                """
                INSERT INTO replay_events
                (session_id, warehouse_id, sim_time, event_type, summary, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, warehouse_id, round(sim_time, 3), event_type, summary, json.dumps(payload or {})),
            )

    def get_session_meta(self, session_id: str, warehouse_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM replay_sessions WHERE session_id=? AND warehouse_id=?",
                (session_id, warehouse_id),
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown session {session_id!r} for warehouse {warehouse_id!r}")
            return {
                "session_id": row["session_id"],
                "warehouse_id": row["warehouse_id"],
                "name": row["name"],
                "recorded_origin": row["data_origin"],
                "seed": row["seed"],
                "config": json.loads(row["config_json"]),
                "status": row["status"],
                "started_at": row["started_at"],
                "ended_at": row["ended_at"],
                "frame_count": int(row["frame_count"]),
                "event_count": int(row["event_count"]),
            }

    def list_sessions(self, warehouse_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        clamped = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT session_id FROM replay_sessions WHERE warehouse_id=? ORDER BY started_at DESC LIMIT ?",
                (warehouse_id, clamped),
            ).fetchall()
            return [self.get_session_meta(r["session_id"], warehouse_id) for r in rows]

    def seek_frame(self, session_id: str, warehouse_id: str, target_t: float) -> dict[str, Any]:
        """Return the closest recorded frame at or before ``target_t`` for timeline seeking."""
        meta = self.get_session_meta(session_id, warehouse_id)
        with self._lock:
            row = self._conn.execute(
                """
                SELECT sim_time, wall_time, robots_json, orders_json, analytics_json
                FROM replay_frames
                WHERE session_id=? AND warehouse_id=? AND sim_time <= ?
                ORDER BY sim_time DESC LIMIT 1
                """,
                (session_id, warehouse_id, float(target_t)),
            ).fetchone()
            if row is None:
                row = self._conn.execute(
                    """
                    SELECT sim_time, wall_time, robots_json, orders_json, analytics_json
                    FROM replay_frames
                    WHERE session_id=? AND warehouse_id=?
                    ORDER BY sim_time ASC LIMIT 1
                    """,
                    (session_id, warehouse_id),
                ).fetchone()
        frame = (
            {
                "sim_time": row["sim_time"],
                "wall_time": row["wall_time"],
                "robots": json.loads(row["robots_json"]),
                "orders": json.loads(row["orders_json"]),
                "analytics": json.loads(row["analytics_json"]),
            }
            if row is not None
            else None
        )
        return {
            "session": meta,
            "data_origin": "replayed",
            "is_live": False,
            "target_t": round(float(target_t), 3),
            "frame": frame,
        }

    def get_frames(
        self,
        session_id: str,
        warehouse_id: str,
        *,
        limit: int = 200,
        offset: int = 0,
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        self.get_session_meta(session_id, warehouse_id)
        clauses = ["session_id=?", "warehouse_id=?"]
        params: list[Any] = [session_id, warehouse_id]
        if from_t is not None:
            clauses.append("sim_time >= ?")
            params.append(float(from_t))
        if to_t is not None:
            clauses.append("sim_time <= ?")
            params.append(float(to_t))
        where = " AND ".join(clauses)
        clamped = max(1, min(int(limit), 1000))
        off = max(0, int(offset))
        with self._lock:
            total = int(self._conn.execute(f"SELECT COUNT(*) FROM replay_frames WHERE {where}", params).fetchone()[0])
            rows = self._conn.execute(
                f"SELECT * FROM replay_frames WHERE {where} ORDER BY id ASC LIMIT ? OFFSET ?",
                (*params, clamped, off),
            ).fetchall()
        frames = [
            {
                "sim_time": float(r["sim_time"]),
                "wall_time": float(r["wall_time"]),
                "data_origin": "replayed",
                "is_live": False,
                "robots": json.loads(r["robots_json"]),
                "orders": json.loads(r["orders_json"]),
                "analytics": json.loads(r["analytics_json"]),
            }
            for r in rows
        ]
        return {
            "session_id": session_id,
            "warehouse_id": warehouse_id,
            "data_origin": "replayed",
            "is_live": False,
            "total": total,
            "offset": off,
            "count": len(frames),
            "frames": frames,
        }

    def export_session(self, session_id: str, warehouse_id: str) -> dict[str, Any]:
        meta = self.get_session_meta(session_id, warehouse_id)
        frames = self.get_frames(session_id, warehouse_id, limit=1000)
        with self._lock:
            ev_rows = self._conn.execute(
                "SELECT * FROM replay_events WHERE session_id=? AND warehouse_id=? ORDER BY id ASC",
                (session_id, warehouse_id),
            ).fetchall()
        return {
            "schema_version": "1.0",
            "data_origin": "replayed",
            "is_live": False,
            "session": meta,
            "frames": frames["frames"],
            "events": [
                {
                    "sim_time": float(e["sim_time"]),
                    "event_type": e["event_type"],
                    "summary": e["summary"],
                    "payload": json.loads(e["payload_json"]),
                }
                for e in ev_rows
            ],
        }

    def compare_sessions(self, session_a: str, session_b: str, warehouse_id: str) -> dict[str, Any]:
        def _summary(sid: str) -> dict[str, Any]:
            meta = self.get_session_meta(sid, warehouse_id)
            frames = self.get_frames(sid, warehouse_id, limit=1000)["frames"]
            last_an = frames[-1]["analytics"] if frames else {}
            duration = round(frames[-1]["sim_time"] - frames[0]["sim_time"], 2) if len(frames) >= 2 else 0.0
            return {
                "session_id": sid,
                "name": meta["name"],
                "seed": meta["seed"],
                "frames": len(frames),
                "duration_sim_s": duration,
                "tasks_completed": last_an.get("tasks_completed", 0),
                "throughput_per_hour": last_an.get("throughput_per_hour", 0.0),
                "fleet_utilization_pct": last_an.get("fleet_utilization_pct", 0.0),
                "total_distance_m": last_an.get("total_distance_m", 0.0),
                "total_energy_wh": last_an.get("total_energy_wh", 0.0),
            }

        sa, sb = _summary(session_a), _summary(session_b)
        return {
            "warehouse_id": warehouse_id,
            "data_origin": "replayed",
            "session_a": sa,
            "session_b": sb,
            "delta": {
                "tasks_completed": sb["tasks_completed"] - sa["tasks_completed"],
                "throughput_per_hour": round(sb["throughput_per_hour"] - sa["throughput_per_hour"], 2),
                "total_distance_m": round(sb["total_distance_m"] - sa["total_distance_m"], 2),
                "total_energy_wh": round(sb["total_energy_wh"] - sa["total_energy_wh"], 2),
            },
        }

    def backup_to(self, dest_path: str | Path) -> str:
        """Create a consistent SQLite backup using the online backup API."""
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dst = sqlite3.connect(str(target))
            try:
                self._conn.backup(dst)
            finally:
                dst.close()
        return str(target)

    def _prune_locked(self, warehouse_id: str) -> None:
        rows = self._conn.execute(
            "SELECT session_id FROM replay_sessions WHERE warehouse_id=? ORDER BY started_at DESC",
            (warehouse_id,),
        ).fetchall()
        for old in rows[self.max_sessions_per_warehouse :]:
            self._conn.execute("DELETE FROM replay_sessions WHERE session_id=?", (old["session_id"],))
            self._last_frame_digest.pop(old["session_id"], None)
        if len(rows) > self.max_sessions_per_warehouse:
            self._conn.commit()
