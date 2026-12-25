"""SQLite time-series telemetry recorder and CSV/JSON shift report exporter.

Records historical shift frames (robot poses, reservations, orders, and KPI/
bottleneck snapshots) plus discrete event markers (pose arrivals, reservation
waits, deadlock siding yields, and order completions) into a stdlib SQLite
database (in-memory or disk-backed) for replay scrubbing and CSV/JSON export.
"""
from __future__ import annotations

import csv
import io
import json
import sqlite3
import threading
import time
import weakref
from pathlib import Path
from typing import Any


def classify_event(message: str) -> str:
    """Categorize a coordinator event log line into a shift-replay category."""
    low = message.lower()
    if "wait_for_cycle" in low:
        return "wait_for_cycle"
    if "yielding to siding" in low or "yield_to_siding" in low or "cleared aisle by yielding" in low or "deadlock" in low:
        return "deadlock_yield"
    if "completed" in low or "cancelled" in low or "failed" in low:
        return "order_completion"
    if "held at" in low or "verification" in low or "offline" in low:
        return "fault"
    if "queued" in low or "blocked" in low or "waiting" in low:
        return "reservation_wait"
    if "started on" in low or "docked at charger" in low or "charged to" in low:
        return "order_lifecycle"
    return "pose"


class ShiftRecorder:
    """Thread-safe SQLite store for shift replay frames and discrete events."""

    MAX_FRAMES = 5_000
    MAX_EVENTS = 10_000

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = ":memory:" if db_path is None else str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._finalizer = weakref.finalize(self, self._conn.close)
        self._init_schema()
        self._last_recorded_t: float | None = None
        self._last_discrete_sig: Any = None
        self._seen_event_count = 0
        self._seen_robot_nodes: dict[str, str] = {}
        self._seen_blocked_orders: dict[str, set[str]] = {}

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            if self.db_path != ":memory:":
                cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS shift_frames (
                    frame_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    t REAL NOT NULL,
                    wall_time REAL NOT NULL,
                    robots_json TEXT NOT NULL,
                    reservations_json TEXT NOT NULL,
                    orders_json TEXT NOT NULL,
                    analytics_json TEXT NOT NULL,
                    holds_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_frames_t ON shift_frames(t)"
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS shift_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    t REAL NOT NULL,
                    wall_time REAL NOT NULL,
                    category TEXT NOT NULL,
                    subject_id TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    detail_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_t ON shift_events(t)"
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._finalizer()

    def record_snapshot(
        self,
        *,
        t: float,
        robots: list[dict[str, Any]],
        reservations: dict[str, Any],
        orders: list[dict[str, Any]],
        analytics: dict[str, Any],
        holds: dict[str, Any],
        coordinator_events: list[str] | None = None,
        events_logged: int | None = None,
        min_pose_interval_s: float = 0.5,
        force: bool = False,
    ) -> bool:
        """Persist a shift frame + any newly observed discrete timeline events.

        ``coordinator_events`` holds only the newest events. ``events_logged`` is how many
        were ever logged; without it the list is taken to be complete."""
        wall = round(time.time(), 3)
        sig = (
            tuple(
                (o.get("order_id"), o.get("state"), o.get("robot_id"))
                for o in orders
            ),
            tuple(
                (
                    r.get("robot_id"),
                    r.get("at_node"),
                    r.get("paused"),
                    r.get("charging"),
                    bool(r.get("hold")),
                )
                for r in robots
            ),
            tuple(sorted((reservations.get("nodes") or {}).items())),
            tuple(sorted((reservations.get("edges") or {}).items())),
            tuple(sorted(holds)),
        )
        discrete_changed = sig != self._last_discrete_sig
        elapsed_ok = (
            self._last_recorded_t is None
            or abs(t - self._last_recorded_t) >= min_pose_interval_s
        )
        if not force and not discrete_changed and not elapsed_ok:
            return False

        self._last_recorded_t = t
        self._last_discrete_sig = sig

        compact_orders = [
            {
                "order_id": o.get("order_id"),
                "state": o.get("state"),
                "robot_id": o.get("robot_id"),
                "pickup_node": o.get("pickup_node"),
                "dropoff_node": o.get("dropoff_node"),
                "priority": o.get("priority", 0),
                "created_at": o.get("created_at"),
                "started_at": o.get("started_at"),
                "completed_at": o.get("completed_at"),
                "duration": o.get("duration"),
                "queue_detail": o.get("queue_detail", ""),
            }
            for o in orders
        ]

        new_events: list[tuple[float, float, str, str, str, str]] = []
        # 1. Pose arrival markers when robot discrete node changes.
        for r in robots:
            rid = str(r.get("robot_id", ""))
            at_node = str(r.get("at_node", ""))
            if rid and at_node and self._seen_robot_nodes.get(rid) != at_node:
                self._seen_robot_nodes[rid] = at_node
                pose = r.get("pose") or {}
                new_events.append(
                    (
                        t,
                        wall,
                        "pose",
                        rid,
                        f"{rid} at {at_node}",
                        json.dumps({"node_id": at_node, "pose": pose}),
                    )
                )

        # 2. Reservation wait markers on newly contested/pending nodes.
        for n in (analytics.get("bottlenecks") or {}).get("nodes", ()):
            nid = str(n.get("node_id", ""))
            w_cnt = int(n.get("wait_events", 0) or 0)
            prev_w = self._seen_blocked_orders.get(nid)
            cur_marker = str(w_cnt)
            if w_cnt > 0 and (prev_w is None or cur_marker not in prev_w):
                self._seen_blocked_orders[nid] = {cur_marker}
                new_events.append(
                    (
                        t,
                        wall,
                        "reservation_wait",
                        nid,
                        f"Reservation wait on {nid} (count={w_cnt}, wait={n.get('wait_time_s', 0)}s)",
                        json.dumps(
                            {
                                "node_id": nid,
                                "wait_events": w_cnt,
                                "wait_time_s": n.get("wait_time_s", 0),
                            }
                        ),
                    )
                )

        # 3. Coordinator log lines (yields, order completions, faults).
        if coordinator_events:
            total = len(coordinator_events) if events_logged is None else events_logged
            if total < self._seen_event_count:
                self._seen_event_count = 0
            unseen = min(total - self._seen_event_count, len(coordinator_events))
            for raw_msg in coordinator_events[len(coordinator_events) - unseen :]:
                cat = classify_event(raw_msg)
                if cat in ("wait_for_cycle", "deadlock_yield", "order_completion", "fault", "order_lifecycle"):
                    parts = raw_msg.split(" ", 2)
                    subj = parts[1] if len(parts) > 1 else "fleet"
                    new_events.append(
                        (
                            t,
                            wall,
                            cat,
                            subj,
                            raw_msg,
                            json.dumps({"raw": raw_msg}),
                        )
                    )
            self._seen_event_count = total

        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO shift_frames
                  (t, wall_time, robots_json, reservations_json, orders_json, analytics_json, holds_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    round(float(t), 3),
                    wall,
                    json.dumps(robots, separators=(",", ":")),
                    json.dumps(reservations, separators=(",", ":")),
                    json.dumps(compact_orders, separators=(",", ":")),
                    json.dumps(analytics, separators=(",", ":")),
                    json.dumps(holds, separators=(",", ":")),
                ),
            )
            if new_events:
                cur.executemany(
                    """
                    INSERT INTO shift_events
                      (t, wall_time, category, subject_id, summary, detail_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    new_events,
                )
            # Keep bounded ring buffer in SQLite.
            cur.execute(
                f"DELETE FROM shift_frames WHERE frame_id <= (SELECT MAX(frame_id) - {self.MAX_FRAMES} FROM shift_frames)"
            )
            cur.execute(
                f"DELETE FROM shift_events WHERE event_id <= (SELECT MAX(event_id) - {self.MAX_EVENTS} FROM shift_events)"
            )
            self._conn.commit()
        return True

    def get_history(
        self,
        *,
        limit: int = 400,
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        """Return historical replay frames and event markers."""
        clamped = max(1, min(int(limit), 2000))
        clauses = []
        params: list[Any] = []
        if from_t is not None:
            clauses.append("t >= ?")
            params.append(float(from_t))
        if to_t is not None:
            clauses.append("t <= ?")
            params.append(float(to_t))
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

        with self._lock:
            cur = self._conn.cursor()
            rows = cur.execute(
                f"""
                SELECT frame_id, t, wall_time, robots_json, reservations_json,
                       orders_json, analytics_json, holds_json
                FROM shift_frames
                {where}
                ORDER BY frame_id DESC
                LIMIT ?
                """,
                (*params, clamped),
            ).fetchall()
            rows = list(reversed(rows))

            ev_rows = cur.execute(
                f"""
                SELECT event_id, t, wall_time, category, subject_id, summary, detail_json
                FROM shift_events
                {where}
                ORDER BY event_id DESC
                LIMIT ?
                """,
                (*params, min(clamped * 3, 2000)),
            ).fetchall()
            ev_rows = list(reversed(ev_rows))

        frames = [
            {
                "frame_id": int(r["frame_id"]),
                "t": float(r["t"]),
                "wall_time": float(r["wall_time"]),
                "robots": json.loads(r["robots_json"]),
                "reservations": json.loads(r["reservations_json"]),
                "orders": json.loads(r["orders_json"]),
                "analytics": json.loads(r["analytics_json"]),
                "holds": json.loads(r["holds_json"]),
            }
            for r in rows
        ]
        events = [
            {
                "event_id": int(e["event_id"]),
                "t": float(e["t"]),
                "wall_time": float(e["wall_time"]),
                "category": e["category"],
                "subject_id": e["subject_id"],
                "summary": e["summary"],
                "detail": json.loads(e["detail_json"]),
            }
            for e in ev_rows
        ]
        deadlock_events = [
            e for e in events if e["category"] in ("deadlock_yield", "wait_for_cycle")
        ]
        return {
            "count": len(frames),
            "t_min": frames[0]["t"] if frames else 0.0,
            "t_max": frames[-1]["t"] if frames else 0.0,
            "frames": frames,
            "events": events,
            "deadlock_events": deadlock_events,
        }

    def export_report(
        self,
        *,
        facility_name: str,
        analytics: dict[str, Any],
        orders: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Build structured shift telemetry export payload."""
        hist = self.get_history(limit=2000)
        return {
            "exported_at_wall": round(time.time(), 3),
            "facility": facility_name,
            "window_s": analytics.get("window_s", 0.0),
            "summary": analytics,
            "orders": orders,
            "bottleneck_nodes": (analytics.get("bottlenecks") or {}).get("nodes", []),
            "bottleneck_edges": (analytics.get("bottlenecks") or {}).get("edges", []),
            "events_count": len(hist["events"]),
            "frames_count": hist["count"],
            "events": hist["events"],
            "frames": hist["frames"],
        }

    def export_csv(
        self,
        *,
        facility_name: str,
        analytics: dict[str, Any],
        orders: list[dict[str, Any]],
    ) -> str:
        """Render shift metrics, orders, bottlenecks, and replay events as CSV."""
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "record_type",
                "timestamp_s",
                "wall_time",
                "id",
                "state_or_category",
                "robot_or_subject",
                "pickup_or_node",
                "dropoff_or_target",
                "priority",
                "cycle_time_s",
                "queue_wait_s",
                "utilization_pct",
                "detail",
            ]
        )

        ord_kpi = analytics.get("orders") or {}
        flt_kpi = analytics.get("fleet") or {}
        writer.writerow(
            [
                "SUMMARY",
                analytics.get("now", 0.0),
                round(time.time(), 3),
                facility_name,
                f"completed={ord_kpi.get('completed', 0)}",
                f"robots={flt_kpi.get('total_robots', 0)}",
                flt_kpi.get("top_conflict_node") or "",
                f"{ord_kpi.get('completed_per_hour', 0.0)}/hr",
                "",
                ord_kpi.get("avg_cycle_time_s", 0.0),
                ord_kpi.get("avg_queue_wait_s", 0.0),
                flt_kpi.get("utilization_pct", 0.0),
                f"charge_cycles={flt_kpi.get('total_charge_cycles', 0)} contention={flt_kpi.get('total_contention_events', 0)}",
            ]
        )

        for o in orders:
            created = o.get("created_at")
            started = o.get("started_at")
            completed = o.get("completed_at")
            cycle_s = (
                round(completed - created, 3)
                if created is not None and completed is not None
                else ""
            )
            wait_s = (
                round(started - created, 3)
                if created is not None and started is not None
                else ""
            )
            writer.writerow(
                [
                    "ORDER",
                    completed if completed is not None else (started or created or 0.0),
                    "",
                    o.get("order_id", ""),
                    o.get("state", ""),
                    o.get("robot_id") or "",
                    o.get("pickup_node", ""),
                    o.get("dropoff_node", ""),
                    o.get("priority", 0),
                    cycle_s,
                    wait_s,
                    "",
                    o.get("queue_detail") or o.get("rejection_detail") or "",
                ]
            )

        for bn in (analytics.get("bottlenecks") or {}).get("nodes", []):
            if (
                bn.get("wait_events", 0) == 0
                and bn.get("wait_time_s", 0.0) == 0.0
                and bn.get("reserved_count", 0) == 0
            ):
                continue
            writer.writerow(
                [
                    "BOTTLENECK_NODE",
                    analytics.get("now", 0.0),
                    "",
                    bn.get("node_id", ""),
                    bn.get("node_type", ""),
                    bn.get("currently_owned_by") or "",
                    bn.get("node_id", ""),
                    "",
                    bn.get("wait_events", 0),
                    bn.get("reserved_time_s", 0.0),
                    bn.get("wait_time_s", 0.0),
                    "",
                    f"reserved_count={bn.get('reserved_count', 0)}",
                ]
            )

        hist = self.get_history(limit=2000)
        for ev in hist["events"]:
            writer.writerow(
                [
                    "EVENT",
                    ev["t"],
                    ev["wall_time"],
                    ev["event_id"],
                    ev["category"],
                    ev["subject_id"],
                    (ev.get("detail") or {}).get("node_id", ""),
                    "",
                    "",
                    "",
                    "",
                    "",
                    ev["summary"],
                ]
            )
        return buf.getvalue()
