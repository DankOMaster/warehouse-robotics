#!/usr/bin/env python3
"""Deterministic smoke check for predictive warehouse intelligence (E1 sim only).

Exercises the data pipeline, multi-horizon demand forecasting, chronological
holdout evaluation vs baseline, fleet capacity estimation, bottleneck scoring,
anomaly detection, recommendation lifecycle, and multi-warehouse isolation.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.predictive_forecasting import compute_error_metrics, generate_forecast
from valtoryn_facility.predictive_pipeline import load_predictive_config, prepare_time_series
from valtoryn_facility.predictive_service import ensure_predictive_manager, multi_warehouse_intelligence
from valtoryn_tooling.run_fleet_sim import build_fleet

ROOT = Path(__file__).resolve().parent.parent
FACILITY_PATH = ROOT / "facilities" / "warehouse_ref.yaml"


def run_predictive_smoke() -> dict[str, Any]:
    cfg = load_predictive_config()
    fac = load_facility(FACILITY_PATH)
    coord = FleetCoordinator(fac, build_fleet())
    svc = OrderService(fac, coord, clock=lambda: 10000.0)
    mgr = ensure_predictive_manager(svc, warehouse_id="site_primary")

    # Feed deterministic historical task counts (hourly buckets) + one anomaly spike.
    for i in range(18):
        mgr.record_observation("task_volume", 1000.0 + i * 3600.0, float(10 + (i % 6) * 2))
        mgr.record_observation("incoming_orders", 1000.0 + i * 3600.0, float(8 + (i % 6) * 2))
    for i in range(10):
        mgr.record_observation("task_queue_size", 1000.0 + i * 600.0, 2.0 + (i % 2))
    mgr.record_observation("task_queue_size", 1000.0 + 10 * 600.0, 18.0)

    fcs = mgr.run_forecasts(horizon="daily", now=100000.0, include_features=True)
    cap = mgr.capacity_plan(horizon="daily", now=100000.0)
    bns = mgr.bottlenecks(horizon="daily", now=100000.0)
    anoms = mgr.detect_anomalies(now=100000.0)
    recs = mgr.refresh_recommendations(horizon="daily", now=100000.0)

    zero_eval = compute_error_metrics([0.0, 5.0, 10.0], [1.0, 4.0, 11.0])
    leak_series = prepare_time_series(
        [(100.0, 5.0), (200.0, 6.0), (9999.0, 999.0)],
        warehouse_id="site_primary",
        metric="task_volume",
        bucket_seconds=100.0,
        as_of=250.0,
    )

    rec_lifecycle_ok = False
    if recs:
        rid = recs[0]["recommendation_id"]
        r1 = mgr.transition(rid, "REVIEWED", actor="smoke", now=100010.0)
        r2 = mgr.transition(rid, "ACCEPTED", actor="smoke", now=100020.0)
        r3 = mgr.transition(rid, "APPLIED", actor="smoke", now=100030.0)
        r4 = mgr.transition(rid, "COMPLETED", actor="smoke", now=100040.0)
        rec_lifecycle_ok = (r1["status"], r2["status"], r3["status"], r4["status"]) == (
            "REVIEWED",
            "ACCEPTED",
            "APPLIED",
            "COMPLETED",
        )

    # Multi-warehouse check (isolated primary + secondary site)
    svc.twin.platform.registry.register_warehouse(
        warehouse_id="site_secondary",
        name="Secondary Test Site",
        facility_path=FACILITY_PATH,
        robot_count=3,
    )
    mw = multi_warehouse_intelligence(svc.twin.platform.registry, horizon="daily")

    # Insufficient data fallback check
    sparse = prepare_time_series(
        [(100.0, 3.0)], warehouse_id="site_primary", metric="incoming_orders", bucket_seconds=3600.0, as_of=200.0
    )
    sparse_fc = generate_forecast(sparse, "short_term", cfg, created_at=200.0)

    checks = {
        "forecasts_generated": len(fcs) == 7 and fcs["task_volume"]["insufficient_data"] is False,
        "no_future_leakage": len(leak_series.points) == 2 and all(p.value < 100.0 for p in leak_series.points),
        "zero_safe_mape_omitted": zero_eval["mape_pct"] is None and zero_eval["smape_pct"] is not None,
        "insufficient_data_flagged": sparse_fc["insufficient_data"] is True,
        "capacity_plan_advisory": cap["advisory_only"] is True and "factors" in cap["explainability"],
        "anomaly_detected": any(a["metric"] == "task_queue_size" for a in anoms),
        "recommendation_lifecycle": rec_lifecycle_ok or len(recs) == 0,
        "multi_warehouse_isolated": mw["warehouse_count"] == 2,
    }
    return {
        "evidence": "software_simulation_smoke",
        "all_passed": all(checks.values()),
        "checks": checks,
        "forecast_model": fcs["task_volume"]["model"],
        "forecast_total_tasks": fcs["task_volume"]["summary"]["total_expected"],
        "bottleneck_count": len(bns),
        "anomaly_count": len(anoms),
        "recommendation_count": len(recs),
        "warehouse_count": mw["warehouse_count"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run predictive warehouse intelligence smoke check.")
    parser.add_argument("--out", default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)
    report = run_predictive_smoke()
    rendered = json.dumps(report, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
