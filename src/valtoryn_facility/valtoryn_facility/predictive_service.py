"""Facade service uniting predictive forecasting, planning, anomalies, recommendations, and multi-warehouse comparisons."""
from __future__ import annotations

import threading
from typing import Any, Mapping

from .predictive_forecasting import MODEL_VERSION, generate_forecast
from .predictive_pipeline import (
    ANOMALY_METRICS,
    FORECAST_METRICS,
    PredictiveStore,
    collect_warehouse_raw_series,
    engineer_features,
    load_predictive_config,
    prepare_time_series,
)
from .predictive_planning import (
    detect_operational_anomalies,
    estimate_fleet_capacity,
    predict_bottlenecks,
)
from .predictive_recommendations import (
    generate_recommendations,
    transition_recommendation,
)


class PredictiveIntelligenceManager:
    """Warehouse-scoped predictive intelligence engine attached lazily to ``OrderService``."""

    def __init__(
        self,
        service: Any,
        *,
        warehouse_id: str = "site_primary",
        db_path: str = ":memory:",
        config: Mapping[str, Any] | None = None,
    ) -> None:
        self.service = service
        self.warehouse_id = warehouse_id
        self.config = dict(config) if config is not None else load_predictive_config()
        self.store = PredictiveStore(db_path, limits=self.config.get("storage", {}))
        self._lock = threading.RLock()
        self._last_anomaly_ts: dict[str, float] = {}
        self._last_forecasts: dict[tuple[str, str], dict[str, Any]] = {}

    def _now(self, now: float | None = None) -> float:
        if now is not None:
            return float(now)
        clock = getattr(self.service, "clock", None) or getattr(self.service, "_clock", None)
        return float(clock()) if callable(clock) else 0.0

    def record_observation(
        self,
        metric: str,
        ts: float,
        value: float,
        *,
        scope: str = "",
        data_origin: str = "simulated",
    ) -> None:
        self.store.record_observation(
            self.warehouse_id, metric, ts, value, scope=scope, data_origin=data_origin
        )

    def _merged_raw_series(self, now: float) -> dict[str, list[tuple[float, float]]]:
        raw = collect_warehouse_raw_series(self.service, now=now)
        for metric in set(FORECAST_METRICS) | set(ANOMALY_METRICS):
            stored = self.store.get_observations(self.warehouse_id, metric, as_of=now)
            if stored:
                raw[metric] = stored
        return raw

    def run_forecasts(
        self,
        *,
        horizon: str = "daily",
        metrics: list[str] | None = None,
        now: float | None = None,
        include_features: bool = False,
    ) -> dict[str, dict[str, Any]]:
        if horizon not in self.config["horizons"]:
            raise ValueError(f"unknown horizon {horizon!r}; expected {sorted(self.config['horizons'])}")
        ts_now = self._now(now)
        h_cfg = self.config["horizons"][horizon]
        bucket_s = float(h_cfg["bucket_seconds"])
        iqr_mult = float(self.config["forecasting"].get("outlier_iqr_multiplier", 2.5))
        selected = metrics or list(FORECAST_METRICS)
        raw_map = self._merged_raw_series(ts_now)

        results: dict[str, dict[str, Any]] = {}
        with self._lock:
            for metric in selected:
                if metric not in FORECAST_METRICS:
                    raise ValueError(f"unknown forecast metric: {metric!r}")
                series = prepare_time_series(
                    raw_map.get(metric, []),
                    warehouse_id=self.warehouse_id,
                    metric=metric,
                    bucket_seconds=bucket_s,
                    as_of=ts_now,
                    fill_missing="zero",
                    clip_outliers_iqr=iqr_mult,
                    data_origin="simulated",
                )
                fc = generate_forecast(series, horizon, self.config, created_at=ts_now)
                if include_features:
                    fc["features_sample"] = engineer_features(series)[-10:]
                self.store.save_forecast(fc)
                self.store.save_evaluation(fc["evaluation"])
                self._last_forecasts[(metric, horizon)] = fc
                results[metric] = fc
        return results

    def _fleet_context(self, now: float) -> dict[str, Any]:
        coord = self.service.coordinator
        analytics = coord.analytics(now)
        robots = coord.robots
        total_robots = len(robots)
        unavailable = [rid for rid, r in sorted(robots.items()) if not r.available]
        available_robots = total_robots - len(unavailable)
        charging = coord.charging_scheduler.snapshot()
        chargers = len(charging.get("stations") or ()) or len([n for n in self.service.facility.nodes.values() if n.node_type == "charging"])
        charging_now = sum(1 for r in robots.values() if getattr(r, "charging", False))
        charging_ratio = (charging_now / total_robots) if total_robots > 0 else None

        avg_dur = (analytics.get("orders") or {}).get("avg_cycle_time_s")
        avg_dur_f = float(avg_dur) if isinstance(avg_dur, (int, float)) and avg_dur > 0 else None

        ops = getattr(self.service, "_ops_manager", None)
        downtime_ratio: float | None = None
        sla_at_risk = 0
        nav_failures = 0
        if ops is not None:
            dt_total = sum(float(v) for v in getattr(ops, "_downtime_s", {}).values())
            ut_total = sum(float(v) for v in getattr(ops, "_uptime_s", {}).values())
            if dt_total + ut_total > 0.0:
                downtime_ratio = min(0.5, dt_total / (dt_total + ut_total))
            sla_snap = ops.sla_manager.summary(now)
            sla_at_risk = int(sla_snap.get("at_risk_count", 0)) + int(sla_snap.get("breached_count", 0))
        if hasattr(coord, "health_engine"):
            h_robots = coord.health_engine.snapshot().get("robots", ())
            items = h_robots.values() if isinstance(h_robots, Mapping) else h_robots
            for hsnap in items:
                if isinstance(hsnap, Mapping):
                    nav_failures += int(hsnap.get("nav_failure_count", 0))
        if nav_failures == 0 and hasattr(coord, "fault_detector"):
            for flt in coord.fault_detector.active_faults():
                if "NAV" in str(getattr(flt, "category", "")) or "STUCK" in str(getattr(flt, "category", "")):
                    nav_failures += 1

        pending_orders = sum(1 for o in coord.orders if getattr(o, "state", None) and o.state.value == "PENDING")
        deadlocks = coord.detect_deadlocks()
        twin = getattr(self.service, "_twin", None)
        pred_snap = None
        low_stock_ratio = 0.0
        if twin is not None:
            if hasattr(twin, "intelligence"):
                pred_snap = twin.intelligence.predictor.snapshot(include_routes=False)
            if hasattr(twin, "inventory"):
                inv_sum = twin.inventory.summary()
                sku_cnt = max(1, int(inv_sum.get("sku_count", 0)))
                low_stock_ratio = int(inv_sum.get("low_stock_count", 0)) / sku_cnt

        util_pct = float((analytics.get("fleet") or {}).get("utilization_pct", 0.0))
        cong_score = 0.0
        if isinstance(pred_snap, Mapping):
            zones = pred_snap.get("zones") or {}
            if isinstance(zones, Mapping) and zones:
                cong_score = max(float(z.get("predicted_score", 0.0)) for z in zones.values() if isinstance(z, Mapping))

        return {
            "analytics": analytics,
            "total_robots": total_robots,
            "available_robots": available_robots,
            "unavailable_robots": unavailable,
            "charger_count": chargers,
            "charging_ratio": charging_ratio,
            "avg_task_duration_s": avg_dur_f,
            "downtime_ratio": downtime_ratio,
            "sla_at_risk_count": sla_at_risk,
            "nav_failure_count": nav_failures,
            "pending_orders": pending_orders,
            "deadlocks": deadlocks,
            "charging_snapshot": charging,
            "predictor_snapshot": pred_snap,
            "low_stock_ratio": low_stock_ratio,
            "utilization_pct": util_pct,
            "congestion_score": cong_score,
        }

    def capacity_plan(
        self,
        *,
        horizon: str = "daily",
        operating_hours: float | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        ts_now = self._now(now)
        fc = self._last_forecasts.get(("task_volume", horizon))
        if fc is None:
            fc = self.run_forecasts(horizon=horizon, metrics=["task_volume"], now=ts_now)["task_volume"]
        ctx = self._fleet_context(ts_now)
        return estimate_fleet_capacity(
            fc,
            warehouse_id=self.warehouse_id,
            current_robots=ctx["total_robots"],
            available_robots=ctx["available_robots"],
            avg_task_duration_s=ctx["avg_task_duration_s"],
            observed_downtime_ratio=ctx["downtime_ratio"],
            observed_charging_ratio=ctx["charging_ratio"],
            congestion_score=ctx["congestion_score"],
            sla_at_risk_count=ctx["sla_at_risk_count"],
            charger_count=ctx["charger_count"],
            zone_utilization_pct=ctx["utilization_pct"],
            config=self.config,
            operating_hours=operating_hours,
        )

    def bottlenecks(
        self,
        *,
        severity: str = "",
        horizon: str = "daily",
        limit: int = 50,
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        ts_now = self._now(now)
        ctx = self._fleet_context(ts_now)
        cap = self.capacity_plan(horizon=horizon, now=ts_now)
        baseline_ft = self.config.get("capacity", {}).get("default_task_duration_s", 60.0)
        raw_items = predict_bottlenecks(
            warehouse_id=self.warehouse_id,
            analytics=ctx["analytics"],
            predictor_snapshot=ctx["predictor_snapshot"],
            deadlocks=ctx["deadlocks"],
            charging_snapshot=ctx["charging_snapshot"],
            low_stock_ratio=ctx["low_stock_ratio"],
            pending_orders=ctx["pending_orders"],
            available_robots=ctx["available_robots"],
            total_robots=ctx["total_robots"],
            nav_failure_count=ctx["nav_failure_count"],
            baseline_fulfillment_s=float(baseline_ft),
            current_fulfillment_s=ctx["avg_task_duration_s"],
            capacity_deficit=int(cap["capacity_deficit"]),
            config=self.config,
            now=ts_now,
        )
        if severity:
            raw_items = [b for b in raw_items if b["severity"] == severity.upper()]
        return raw_items[: max(1, min(200, int(limit)))]

    def detect_anomalies(
        self,
        *,
        now: float | None = None,
        robot_id: str = "",
        task_id: str = "",
    ) -> list[dict[str, Any]]:
        ts_now = self._now(now)
        raw_map = self._merged_raw_series(ts_now)
        bucket_s = float(self.config["horizons"]["short_term"]["bucket_seconds"])
        prepared = {
            metric: prepare_time_series(
                raw_map.get(metric, []),
                warehouse_id=self.warehouse_id,
                metric=metric,
                bucket_seconds=bucket_s,
                as_of=ts_now,
                fill_missing="none",
                data_origin="simulated",
            )
            for metric in ANOMALY_METRICS
        }
        with self._lock:
            found = detect_operational_anomalies(
                prepared,
                warehouse_id=self.warehouse_id,
                config=self.config,
                now=ts_now,
                last_alert_ts=self._last_anomaly_ts,
                robot_id=robot_id,
                task_id=task_id,
            )
            for anom in found:
                self.store.save_anomaly(anom)
                self._last_anomaly_ts[anom["metric"]] = ts_now
        return found

    def refresh_recommendations(
        self,
        *,
        horizon: str = "daily",
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        ts_now = self._now(now)
        fcs = self.run_forecasts(horizon=horizon, now=ts_now)
        ctx = self._fleet_context(ts_now)
        cap = estimate_fleet_capacity(
            fcs["task_volume"],
            warehouse_id=self.warehouse_id,
            current_robots=ctx["total_robots"],
            available_robots=ctx["available_robots"],
            avg_task_duration_s=ctx["avg_task_duration_s"],
            observed_downtime_ratio=ctx["downtime_ratio"],
            observed_charging_ratio=ctx["charging_ratio"],
            congestion_score=ctx["congestion_score"],
            sla_at_risk_count=ctx["sla_at_risk_count"],
            charger_count=ctx["charger_count"],
            zone_utilization_pct=ctx["utilization_pct"],
            config=self.config,
        )
        bns = self.bottlenecks(horizon=horizon, now=ts_now)
        anoms = self.store.list_anomalies(self.warehouse_id, limit=50)
        return generate_recommendations(
            warehouse_id=self.warehouse_id,
            store=self.store,
            forecasts=fcs,
            capacity=cap,
            bottlenecks=bns,
            anomalies=anoms,
            sla_at_risk_count=ctx["sla_at_risk_count"],
            unavailable_robots=ctx["unavailable_robots"],
            now=ts_now,
        )

    def transition(
        self,
        recommendation_id: str,
        target_status: str,
        *,
        actor: str = "operator",
        note: str = "",
        now: float | None = None,
    ) -> dict[str, Any]:
        return transition_recommendation(
            self.store,
            self.warehouse_id,
            recommendation_id,
            target_status,
            actor=actor,
            note=note,
            now=self._now(now),
        )

    def overview(
        self,
        *,
        horizon: str = "daily",
        category: str = "",
        severity: str = "",
        robot_id: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        ts_now = self._now(now)
        if horizon not in self.config["horizons"]:
            raise ValueError(f"unknown horizon {horizon!r}")
        forecasts = {
            m: self._last_forecasts.get((m, horizon))
            for m in FORECAST_METRICS
        }
        missing_fc = [m for m, val in forecasts.items() if val is None]
        if missing_fc:
            ran = self.run_forecasts(horizon=horizon, metrics=missing_fc, now=ts_now)
            forecasts.update(ran)
        ctx = self._fleet_context(ts_now)
        cap = self.capacity_plan(horizon=horizon, now=ts_now)
        bns = self.bottlenecks(severity=severity, horizon=horizon, now=ts_now)
        anoms = self.store.list_anomalies(
            self.warehouse_id,
            severity=severity,
            robot_id=robot_id,
            from_t=from_t,
            to_t=to_t,
            limit=50,
        )
        recs = self.store.list_recommendations(self.warehouse_id, category=category, limit=50)
        if severity:
            recs = [r for r in recs if r["priority"] == severity.upper()]
        evals = self.store.list_evaluations(self.warehouse_id, horizon=horizon, limit=20)
        return {
            "evidence": "simulated",
            "model_version": MODEL_VERSION,
            "warehouse_id": self.warehouse_id,
            "horizon": horizon,
            "generated_at": ts_now,
            "sla_at_risk_count": ctx["sla_at_risk_count"],
            "forecasts": {k: v for k, v in forecasts.items() if v is not None},
            "capacity": cap,
            "bottlenecks": bns,
            "anomalies": anoms,
            "recommendations": recs,
            "evaluations": evals,
        }


def ensure_predictive_manager(
    service: Any,
    *,
    warehouse_id: str = "site_primary",
) -> PredictiveIntelligenceManager:
    """Lazily attach one isolated ``PredictiveIntelligenceManager`` per ``OrderService``."""
    lock = getattr(service, "_lock", None)
    if lock is not None:
        with lock:
            mgr = getattr(service, "_predictive_manager", None)
            if mgr is None:
                mgr = PredictiveIntelligenceManager(service, warehouse_id=warehouse_id)
                service._predictive_manager = mgr
            return mgr
    mgr = getattr(service, "_predictive_manager", None)
    if mgr is None:
        mgr = PredictiveIntelligenceManager(service, warehouse_id=warehouse_id)
        service._predictive_manager = mgr
    return mgr


def multi_warehouse_intelligence(
    registry: Any,
    *,
    horizon: str = "daily",
) -> dict[str, Any]:
    """Compare forecasts, capacity, inventory demand, and workload across isolated warehouses."""
    summaries = registry.list_warehouses()
    rows: list[dict[str, Any]] = []
    for item in summaries:
        wid = str(item["warehouse_id"])
        svc = registry.get_service(wid)
        mgr = ensure_predictive_manager(svc, warehouse_id=wid)
        ov = mgr.overview(horizon=horizon)
        tv_fc = ov["forecasts"].get("task_volume") or {}
        inv_fc = ov["forecasts"].get("inventory_demand") or {}
        cap = ov["capacity"]
        rows.append(
            {
                "warehouse_id": wid,
                "name": item["name"],
                "robot_count": item["robot_count"],
                "available_robots": cap["available_robots"],
                "required_robots_peak": cap["required_robots_peak"],
                "capacity_deficit": cap["capacity_deficit"],
                "forecast_tasks_total": float((tv_fc.get("summary") or {}).get("total_expected", 0.0)),
                "forecast_inventory_demand": float((inv_fc.get("summary") or {}).get("total_expected", 0.0)),
                "fleet_utilization_pct": item["fleet_utilization_pct"],
                "sla_at_risk_count": ov["sla_at_risk_count"],
                "bottleneck_count": len(ov["bottlenecks"]),
                "insufficient_data": bool(tv_fc.get("insufficient_data", True)),
            }
        )

    cross_recs: list[str] = []
    if len(rows) >= 2:
        over = [r for r in rows if r["capacity_deficit"] > 0]
        under = [r for r in rows if r["fleet_utilization_pct"] < 40.0 and r["capacity_deficit"] == 0]
        if over and under:
            cross_recs.append(
                f"Workload imbalance: {over[0]['warehouse_id']} shows projected deficit ({over[0]['capacity_deficit']}) while {under[0]['warehouse_id']} has {under[0]['fleet_utilization_pct']:.1f}% utilization. Review approved inter-warehouse transfer workflows before moving orders or stock."
            )
        top_inv = max(rows, key=lambda r: r["forecast_inventory_demand"])
        if top_inv["forecast_inventory_demand"] > 0:
            cross_recs.append(
                f"Highest forecasted inventory demand: {top_inv['warehouse_id']} ({top_inv['forecast_inventory_demand']:.1f} units)."
            )
    if not cross_recs:
        cross_recs.append("No cross-warehouse imbalances detected from available simulated data.")

    return {
        "evidence": "simulated",
        "horizon": horizon,
        "warehouse_count": len(rows),
        "warehouses": rows,
        "cross_warehouse_recommendations": cross_recs,
        "note": "Warehouse data remains isolated per registry instance; no automatic cross-site robot or inventory transfers are executed.",
    }
