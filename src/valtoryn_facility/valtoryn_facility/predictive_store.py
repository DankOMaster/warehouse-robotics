"""Warehouse-scoped SQLite persistence store for predictive operations."""
from __future__ import annotations

import json
import math
import sqlite3
import threading
from pathlib import Path
from typing import Any, Mapping


def _finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    fval = float(value)
    return fval if math.isfinite(fval) else None


class PredictiveStore:
    """Thread-safe, warehouse-scoped SQLite store for observations, forecasts, anomalies, evals, and recommendations."""

    def __init__(self, db_path: str | Path = ":memory:", *, limits: Mapping[str, int] | None = None) -> None:
        self._lock = threading.RLock()
        self.db_path = str(db_path)
        self._limits = dict(limits or {})
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        if self.db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS predictive_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    warehouse_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    scope TEXT NOT NULL DEFAULT '',
                    ts REAL NOT NULL,
                    value REAL NOT NULL,
                    data_origin TEXT NOT NULL DEFAULT 'simulated'
                );
                CREATE INDEX IF NOT EXISTS idx_pred_obs_wh_metric_ts
                    ON predictive_observations(warehouse_id, metric, scope, ts);

                CREATE TABLE IF NOT EXISTS predictive_forecasts (
                    forecast_id TEXT PRIMARY KEY,
                    warehouse_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    horizon TEXT NOT NULL,
                    model TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pred_fc_wh_ts
                    ON predictive_forecasts(warehouse_id, created_at);

                CREATE TABLE IF NOT EXISTS predictive_anomalies (
                    anomaly_id TEXT PRIMARY KEY,
                    warehouse_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    detected_at REAL NOT NULL,
                    robot_id TEXT NOT NULL DEFAULT '',
                    task_id TEXT NOT NULL DEFAULT '',
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pred_anom_wh_ts
                    ON predictive_anomalies(warehouse_id, detected_at);

                CREATE TABLE IF NOT EXISTS predictive_evaluations (
                    eval_id TEXT PRIMARY KEY,
                    warehouse_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    horizon TEXT NOT NULL,
                    model TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pred_eval_wh_ts
                    ON predictive_evaluations(warehouse_id, created_at);

                CREATE TABLE IF NOT EXISTS predictive_recommendations (
                    recommendation_id TEXT PRIMARY KEY,
                    warehouse_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    dedup_key TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pred_rec_wh_status
                    ON predictive_recommendations(warehouse_id, status, updated_at);
                """
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def record_observation(
        self,
        warehouse_id: str,
        metric: str,
        ts: float,
        value: float,
        *,
        scope: str = "",
        data_origin: str = "simulated",
    ) -> None:
        val = _finite_float(value)
        ts_v = _finite_float(ts)
        if val is None or ts_v is None:
            raise ValueError("observation timestamp and value must be finite numbers")
        cap = int(self._limits.get("max_observations_per_series", 500))
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO predictive_observations(warehouse_id, metric, scope, ts, value, data_origin) VALUES (?,?,?,?,?,?)",
                (warehouse_id, metric, scope, ts_v, val, data_origin),
            )
            self._conn.execute(
                """
                DELETE FROM predictive_observations
                WHERE id IN (
                    SELECT id FROM predictive_observations
                    WHERE warehouse_id=? AND metric=? AND scope=?
                    ORDER BY ts DESC, id DESC LIMIT -1 OFFSET ?
                )
                """,
                (warehouse_id, metric, scope, cap),
            )

    def get_observations(
        self,
        warehouse_id: str,
        metric: str,
        *,
        scope: str = "",
        as_of: float | None = None,
    ) -> list[tuple[float, float]]:
        with self._lock:
            if as_of is None:
                rows = self._conn.execute(
                    "SELECT ts, value FROM predictive_observations WHERE warehouse_id=? AND metric=? AND scope=? ORDER BY ts ASC, id ASC",
                    (warehouse_id, metric, scope),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT ts, value FROM predictive_observations WHERE warehouse_id=? AND metric=? AND scope=? AND ts<=? ORDER BY ts ASC, id ASC",
                    (warehouse_id, metric, scope, float(as_of)),
                ).fetchall()
        return [(float(r["ts"]), float(r["value"])) for r in rows]

    def _prune(self, table: str, id_col: str, warehouse_id: str, cap: int) -> None:
        order_col = (
            "updated_at"
            if table == "predictive_recommendations"
            else ("detected_at" if table == "predictive_anomalies" else "created_at")
        )
        self._conn.execute(
            f"""
            DELETE FROM {table}
            WHERE {id_col} IN (
                SELECT {id_col} FROM {table}
                WHERE warehouse_id=?
                ORDER BY {order_col} DESC, {id_col} DESC LIMIT -1 OFFSET ?
            )
            """,
            (warehouse_id, max(1, cap)),
        )

    def save_forecast(self, rec: Mapping[str, Any]) -> None:
        cap = int(self._limits.get("max_forecasts", 300))
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO predictive_forecasts VALUES (?,?,?,?,?,?,?,?)",
                (
                    str(rec["forecast_id"]),
                    str(rec["warehouse_id"]),
                    str(rec["metric"]),
                    str(rec["horizon"]),
                    str(rec["model"]),
                    str(rec["model_version"]),
                    float(rec["created_at"]),
                    json.dumps(rec, allow_nan=False),
                ),
            )
            self._prune("predictive_forecasts", "forecast_id", str(rec["warehouse_id"]), cap)

    def list_forecasts(
        self,
        warehouse_id: str,
        *,
        metric: str = "",
        horizon: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["warehouse_id=?"]
        args: list[Any] = [warehouse_id]
        if metric:
            clauses.append("metric=?")
            args.append(metric)
        if horizon:
            clauses.append("horizon=?")
            args.append(horizon)
        args.extend([max(1, min(500, int(limit))), max(0, int(offset))])
        sql = f"SELECT payload_json FROM predictive_forecasts WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT ? OFFSET ?"
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]

    def save_evaluation(self, rec: Mapping[str, Any]) -> None:
        cap = int(self._limits.get("max_evaluations", 300))
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO predictive_evaluations VALUES (?,?,?,?,?,?,?,?)",
                (
                    str(rec["eval_id"]),
                    str(rec["warehouse_id"]),
                    str(rec["metric"]),
                    str(rec["horizon"]),
                    str(rec["model"]),
                    str(rec["model_version"]),
                    float(rec["created_at"]),
                    json.dumps(rec, allow_nan=False),
                ),
            )
            self._prune("predictive_evaluations", "eval_id", str(rec["warehouse_id"]), cap)

    def list_evaluations(
        self,
        warehouse_id: str,
        *,
        metric: str = "",
        horizon: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["warehouse_id=?"]
        args: list[Any] = [warehouse_id]
        if metric:
            clauses.append("metric=?")
            args.append(metric)
        if horizon:
            clauses.append("horizon=?")
            args.append(horizon)
        args.extend([max(1, min(500, int(limit))), max(0, int(offset))])
        sql = f"SELECT payload_json FROM predictive_evaluations WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT ? OFFSET ?"
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]

    def save_anomaly(self, rec: Mapping[str, Any]) -> None:
        cap = int(self._limits.get("max_anomalies", 500))
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO predictive_anomalies VALUES (?,?,?,?,?,?,?,?)",
                (
                    str(rec["anomaly_id"]),
                    str(rec["warehouse_id"]),
                    str(rec["metric"]),
                    str(rec["severity"]),
                    float(rec["detected_at"]),
                    str(rec.get("robot_id", "")),
                    str(rec.get("task_id", "")),
                    json.dumps(rec, allow_nan=False),
                ),
            )
            self._prune("predictive_anomalies", "anomaly_id", str(rec["warehouse_id"]), cap)

    def list_anomalies(
        self,
        warehouse_id: str,
        *,
        metric: str = "",
        severity: str = "",
        robot_id: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["warehouse_id=?"]
        args: list[Any] = [warehouse_id]
        if metric:
            clauses.append("metric=?")
            args.append(metric)
        if severity:
            clauses.append("severity=?")
            args.append(severity.upper())
        if robot_id:
            clauses.append("robot_id=?")
            args.append(robot_id)
        if from_t is not None:
            clauses.append("detected_at>=?")
            args.append(float(from_t))
        if to_t is not None:
            clauses.append("detected_at<=?")
            args.append(float(to_t))
        args.extend([max(1, min(500, int(limit))), max(0, int(offset))])
        sql = f"SELECT payload_json FROM predictive_anomalies WHERE {' AND '.join(clauses)} ORDER BY detected_at DESC LIMIT ? OFFSET ?"
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]

    def save_recommendation(self, rec: Mapping[str, Any]) -> None:
        cap = int(self._limits.get("max_recommendations", 500))
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO predictive_recommendations VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    str(rec["recommendation_id"]),
                    str(rec["warehouse_id"]),
                    str(rec["category"]),
                    str(rec["priority"]),
                    str(rec["status"]),
                    str(rec["dedup_key"]),
                    float(rec["created_at"]),
                    float(rec["updated_at"]),
                    json.dumps(rec, allow_nan=False),
                ),
            )
            self._prune("predictive_recommendations", "recommendation_id", str(rec["warehouse_id"]), cap)

    def get_recommendation(self, warehouse_id: str, recommendation_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM predictive_recommendations WHERE warehouse_id=? AND recommendation_id=?",
                (warehouse_id, recommendation_id),
            ).fetchone()
        return json.loads(row["payload_json"]) if row else None

    def find_open_recommendation_by_key(self, warehouse_id: str, dedup_key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT payload_json FROM predictive_recommendations
                WHERE warehouse_id=? AND dedup_key=? AND status IN ('GENERATED','REVIEWED','ACCEPTED','APPLIED')
                ORDER BY updated_at DESC LIMIT 1
                """,
                (warehouse_id, dedup_key),
            ).fetchone()
        return json.loads(row["payload_json"]) if row else None

    def list_recommendations(
        self,
        warehouse_id: str,
        *,
        category: str = "",
        priority: str = "",
        status: str = "",
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["warehouse_id=?"]
        args: list[Any] = [warehouse_id]
        if category:
            clauses.append("category=?")
            args.append(category)
        if priority:
            clauses.append("priority=?")
            args.append(priority.upper())
        if status:
            clauses.append("status=?")
            args.append(status.upper())
        args.extend([max(1, min(500, int(limit))), max(0, int(offset))])
        sql = f"SELECT payload_json FROM predictive_recommendations WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC LIMIT ? OFFSET ?"
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]
