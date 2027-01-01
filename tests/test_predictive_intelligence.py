#!/usr/bin/env python3
"""Unit and integration tests for predictive warehouse intelligence."""
from __future__ import annotations

import unittest
from pathlib import Path

from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.ops_detection import collect_detected_incidents
from valtoryn_facility.ops_models import DetectionThresholds
from valtoryn_facility.sla_management import SlaManager
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.predictive_forecasting import (
    compute_error_metrics,
    detect_seasonality,
    detect_trend,
    generate_forecast,
)
from valtoryn_facility.predictive_pipeline import (
    ANOMALY_METRICS,
    PredictiveStore,
    engineer_features,
    load_predictive_config,
    prepare_time_series,
)
from valtoryn_facility.predictive_planning import (
    detect_operational_anomalies,
    estimate_fleet_capacity,
    predict_bottlenecks,
)
from valtoryn_facility.predictive_recommendations import (
    RECOMMENDATION_CATEGORIES,
    generate_recommendations,
    transition_recommendation,
)
from valtoryn_facility.predictive_service import (
    ensure_predictive_manager,
    multi_warehouse_intelligence,
)
from valtoryn_tooling.run_fleet_sim import build_fleet

ROOT = Path(__file__).resolve().parent.parent
FACILITY_PATH = ROOT / "facilities" / "warehouse_ref.yaml"


class PredictivePipelineAndForecastTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_predictive_config()

    def test_prepare_time_series_blocks_future_leakage_missing_and_outliers(self) -> None:
        raw = [
            (0.0, 10.0),
            (100.0, 11.0),
            (200.0, float("nan")),
            (200.0, True),
            (300.0, 12.0),
            (400.0, 11.0),
            (500.0, 10.0),
            (600.0, 12.0),
            (700.0, 11.0),
            (800.0, 500.0),  # outlier
            (2000.0, 9999.0),  # future leak beyond as_of
        ]
        series = prepare_time_series(
            raw,
            warehouse_id="wh1",
            metric="task_volume",
            bucket_seconds=100.0,
            as_of=850.0,
            fill_missing="zero",
            clip_outliers_iqr=2.0,
        )
        self.assertEqual(series.invalid_dropped, 2)
        self.assertEqual(series.missing_count, 1)
        self.assertEqual(series.imputed_count, 1)
        self.assertEqual(series.outlier_count, 2)  # imputed 0.0 (low) and 500.0 (high)
        self.assertTrue(all(p.bucket_ts <= 850.0 for p in series.points))
        self.assertLess(series.points[-1].value, 500.0)
        feats = engineer_features(series)
        self.assertIsNone(feats[0]["lag_1"])
        self.assertEqual(feats[1]["lag_1"], 10.0)

    def test_zero_safe_error_metrics(self) -> None:
        res_zero = compute_error_metrics([0.0, 10.0, 20.0], [2.0, 12.0, 18.0], [0.0, 9.0, 15.0], [5.0, 15.0, 22.0])
        self.assertIsNone(res_zero["mape_pct"])
        self.assertIn("zero", res_zero["mape_note"])
        self.assertIsNotNone(res_zero["smape_pct"])
        self.assertIsNotNone(res_zero["wape_pct"])
        self.assertEqual(res_zero["interval_coverage"], 1.0)

        res_nz = compute_error_metrics([10.0, 20.0], [12.0, 18.0])
        self.assertAlmostEqual(res_nz["mape_pct"], 15.0, places=2)
        self.assertAlmostEqual(res_nz["mae"], 2.0, places=2)
        self.assertAlmostEqual(res_nz["rmse"], 2.0, places=2)

    def test_horizons_seasonality_trend_and_explainability(self) -> None:
        # 2 full cycles of period 6 -> seasonal_naive eligible and autocorrelation strong.
        raw = [(i * 600.0, float(10 + (i % 6) * 5)) for i in range(18)]
        series = prepare_time_series(raw, warehouse_id="wh1", metric="task_volume", bucket_seconds=600.0, as_of=18 * 600.0)
        self.assertTrue(detect_seasonality(series.values, 6)["detected"])
        trend_dir, _slope = detect_trend([float(i * 3 + 5) for i in range(10)])
        self.assertEqual(trend_dir, "rising")

        for horizon, expected_steps in (("short_term", 6), ("daily", 24), ("weekly", 7)):
            fc = generate_forecast(series, horizon, self.cfg, created_at=18 * 600.0)
            self.assertEqual(len(fc["points"]), expected_steps)
            self.assertFalse(fc["insufficient_data"])
            self.assertIn("assumptions", fc["explainability"])
            self.assertIn("limitations", fc["explainability"])
            self.assertIn("confidence_basis", fc["explainability"])
            self.assertIn("beats_baseline_rmse", fc["evaluation"])
            for pt in fc["points"]:
                self.assertLessEqual(pt["lower"], pt["predicted"])
                self.assertLessEqual(pt["predicted"], pt["upper"])

    def test_insufficient_data_fallback_never_claims_validated_accuracy(self) -> None:
        raw = [(0.0, 4.0), (3600.0, 6.0)]
        series = prepare_time_series(raw, warehouse_id="wh1", metric="incoming_orders", bucket_seconds=3600.0, as_of=3600.0)
        fc = generate_forecast(series, "daily", self.cfg, created_at=3600.0)
        self.assertTrue(fc["insufficient_data"])
        self.assertLessEqual(fc["confidence_score"], 0.45)
        self.assertTrue(any("Insufficient history" in lim for lim in fc["explainability"]["limitations"]))


class PlanningBottleneckAnomalyRecommendationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_predictive_config()

    def test_capacity_estimation_reports_deficit_and_advisory_only(self) -> None:
        fc = {
            "horizon": "daily",
            "bucket_seconds": 3600.0,
            "points": [{"step": 1, "bucket_ts": 3600.0, "predicted": 120.0, "lower": 100.0, "upper": 150.0}],
            "summary": {"total_expected": 120.0},
        }
        cap = estimate_fleet_capacity(
            fc,
            warehouse_id="wh1",
            current_robots=2,
            available_robots=2,
            avg_task_duration_s=90.0,
            observed_downtime_ratio=0.1,
            observed_charging_ratio=0.15,
            congestion_score=50.0,
            sla_at_risk_count=1,
            charger_count=1,
            zone_utilization_pct=88.0,
            config=self.cfg,
        )
        self.assertTrue(cap["advisory_only"])
        self.assertFalse(cap["capacity_sufficient"])
        self.assertGreater(cap["capacity_deficit"], 0)
        codes = {f["code"] for f in cap["findings"]}
        self.assertIn("additional_capacity_needed", codes)
        self.assertIn("adjust_charging_schedule", codes)
        self.assertIn("zone_overload_risk", codes)

    def test_all_eight_bottleneck_types_detected(self) -> None:
        bns = predict_bottlenecks(
            warehouse_id="wh1",
            analytics={"fleet": {"contention_events": 10, "top_conflict_node": "n2"}},
            predictor_snapshot={"zones": {"zone_a": {"predicted_score": 78.0, "current_score": 50.0, "incoming_robots": 3}}},
            deadlocks=[{"nodes": ["n2", "n3"]}],
            charging_snapshot={"wait_queue": [{"robot_id": "r1"}, {"robot_id": "r2"}, {"robot_id": "r3"}]},
            low_stock_ratio=0.6,
            pending_orders=9,
            available_robots=1,
            total_robots=4,
            nav_failure_count=5,
            baseline_fulfillment_s=40.0,
            current_fulfillment_s=90.0,
            capacity_deficit=2,
            config=self.cfg,
            now=500.0,
        )
        types = {b["type"] for b in bns}
        expected = {
            "high_traffic_density",
            "congested_zone",
            "task_queue_buildup",
            "slow_order_fulfillment",
            "charging_station_overload",
            "inventory_processing_delay",
            "robot_resource_shortage",
            "repeated_navigation_failure",
        }
        self.assertEqual(types, expected)

    def test_all_nine_anomaly_signals_and_cooldown_guard(self) -> None:
        series_map = {}
        for metric in ANOMALY_METRICS:
            direction = self.cfg["anomalies"]["thresholds"][metric]["direction"]
            base_val = 20.0 if direction == "low" else 10.0
            pts = [(i * 600.0, base_val + (0.2 if i % 2 == 0 else -0.2)) for i in range(8)]
            spike = 1.0 if direction == "low" else 100.0
            pts.append((8 * 600.0, spike))
            series_map[metric] = prepare_time_series(pts, warehouse_id="wh1", metric=metric, bucket_seconds=600.0, as_of=8 * 600.0)

        found = detect_operational_anomalies(series_map, warehouse_id="wh1", config=self.cfg, now=5000.0)
        self.assertEqual({a["metric"] for a in found}, set(ANOMALY_METRICS))
        # Cooldown suppresses immediate duplicate alerts
        suppressed = detect_operational_anomalies(
            series_map,
            warehouse_id="wh1",
            config=self.cfg,
            now=5010.0,
            last_alert_ts={m: 5000.0 for m in ANOMALY_METRICS},
        )
        self.assertEqual(suppressed, [])

    def test_all_nine_recommendation_categories_dedup_and_lifecycle(self) -> None:
        store = PredictiveStore(":memory:")
        self.addCleanup(store.close)
        bns = [
            {"type": "charging_station_overload", "target": "charging_bays", "severity": "HIGH", "risk_score": 70.0, "summary": "charge queue", "factors": {}, "recommended_mitigation": "stagger"},
            {"type": "congested_zone", "target": "z1", "severity": "HIGH", "risk_score": 75.0, "summary": "zone congested", "factors": {}, "recommended_mitigation": "reroute"},
            {"type": "inventory_processing_delay", "target": "inventory", "severity": "HIGH", "risk_score": 80.0, "summary": "low stock", "factors": {}, "recommended_mitigation": "replenish"},
            {"type": "repeated_navigation_failure", "target": "navigation", "severity": "HIGH", "risk_score": 72.0, "summary": "nav failures", "factors": {}, "recommended_mitigation": "inspect"},
        ]
        recs = generate_recommendations(
            warehouse_id="wh1",
            store=store,
            forecasts={"task_volume": {"metric": "task_volume", "horizon": "daily", "confidence_score": 0.7, "summary": {"delta_vs_history_pct": 45.0}}},
            capacity={"capacity_deficit": 2, "upper_ci_deficit": 3, "required_robots_peak": 6, "required_robots_upper_ci": 7, "available_robots": 4, "charger_count": 1, "required_chargers_est": 3},
            bottlenecks=bns,
            anomalies=[{"metric": "incident_frequency"}],
            sla_at_risk_count=2,
            unavailable_robots=["amr_02"],
            now=100.0,
        )
        # workload_rebalance only triggers when capacity_deficit == 0 & upper_ci_deficit > 0; check separately.
        recs2 = generate_recommendations(
            warehouse_id="wh1",
            store=store,
            forecasts={},
            capacity={"capacity_deficit": 0, "upper_ci_deficit": 1, "required_robots_upper_ci": 5, "available_robots": 4},
            bottlenecks=[],
            anomalies=[],
            sla_at_risk_count=0,
            unavailable_robots=[],
            now=101.0,
        )
        all_cats = {r["category"] for r in recs + recs2}
        self.assertEqual(all_cats, set(RECOMMENDATION_CATEGORIES))

        # Dedup check: calling again creates nothing new.
        dup = generate_recommendations(
            warehouse_id="wh1",
            store=store,
            forecasts={},
            capacity={"capacity_deficit": 0, "upper_ci_deficit": 1, "required_robots_upper_ci": 5, "available_robots": 4},
            bottlenecks=[],
            anomalies=[],
            sla_at_risk_count=0,
            unavailable_robots=[],
            now=102.0,
        )
        self.assertEqual(dup, [])

        rid = recs[0]["recommendation_id"]
        self.assertEqual(transition_recommendation(store, "wh1", rid, "REVIEWED", now=110.0)["status"], "REVIEWED")
        self.assertEqual(transition_recommendation(store, "wh1", rid, "ACCEPTED", now=120.0)["status"], "ACCEPTED")
        self.assertEqual(transition_recommendation(store, "wh1", rid, "APPLIED", now=130.0)["status"], "APPLIED")
        self.assertEqual(transition_recommendation(store, "wh1", rid, "COMPLETED", now=140.0)["status"], "COMPLETED")
        with self.assertRaises(ValueError):
            transition_recommendation(store, "wh1", rid, "REJECTED", now=150.0)


class LiveIntegrationAndRegressionTests(unittest.TestCase):
    def test_multi_warehouse_isolation_and_ops_detection_node_id_fix(self) -> None:
        fac = load_facility(FACILITY_PATH)
        coord = FleetCoordinator(fac, build_fleet())
        svc = OrderService(fac, coord, clock=lambda: 1000.0)
        mgr_primary = ensure_predictive_manager(svc, warehouse_id="site_primary")
        mgr_primary.record_observation("task_volume", 100.0, 42.0)

        svc.twin.platform.registry.register_warehouse(
            warehouse_id="site_b",
            name="Site B",
            facility_path=FACILITY_PATH,
            robot_count=2,
        )
        svc_b = svc.twin.platform.registry.get_service("site_b")
        mgr_b = ensure_predictive_manager(svc_b, warehouse_id="site_b")
        self.assertEqual(mgr_b.store.get_observations("site_b", "task_volume"), [])

        mw = multi_warehouse_intelligence(svc.twin.platform.registry, horizon="daily")
        self.assertEqual(mw["warehouse_count"], 2)
        self.assertEqual(len(mw["warehouses"]), 2)

        # Verify ops_detection now reads node_id (not missing "id").
        coord._node_wait_events = {"n1": 10}
        # Inject bottleneck row through analytics monkeypatch.
        orig_analytics = coord.analytics
        coord.analytics = lambda now=None: {
            "orders": {},
            "fleet": {},
            "bottlenecks": {"nodes": [{"node_id": "n_corr", "wait_events": 12, "wait_time_s": 50.0}]},
        }
        try:
            detected = collect_detected_incidents(
                svc,
                SlaManager(),
                DetectionThresholds(congestion_wait_threshold=3),
                now=1000.0,
                downtime_s={},
                zone_for_node=lambda _nid: "aisle_1",
                is_estopped=lambda _rid: False,
            )
        finally:
            coord.analytics = orig_analytics
        cong = [d for d in detected if d["category"].value == "FLEET_CONGESTION"]
        self.assertTrue(cong)
        self.assertIn("n_corr", cong[0]["description"])


if __name__ == "__main__":
    unittest.main()
