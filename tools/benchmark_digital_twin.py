#!/usr/bin/env python3
"""Digital twin simulation benchmark.

Compares a baseline with variants that each change one thing (allocation, routing, charging,
traffic strategy or fleet size) on one warehouse layout, and writes JSON and CSV reports.
This is a software simulation, not a measurement of a physical fleet.

Usage:
  python tools/benchmark_digital_twin.py
  python tools/benchmark_digital_twin.py --quick
  python tools/benchmark_digital_twin.py --facility facilities/warehouse_ref.yaml --robots 3 --tasks 6
"""
from __future__ import annotations

import argparse
from pathlib import Path

from valtoryn_facility.twin_benchmarking import (
    compare_benchmarks,
    export_report_csv,
    export_report_json,
    strategy_suite,
)

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Digital Twin Analytics & Simulation Benchmark")
    parser.add_argument("--quick", action="store_true", help="use 4 tasks and a coarser time step")
    parser.add_argument("--facility", default="facilities/warehouse_ai2.yaml", help="layout in facilities/")
    parser.add_argument("--robots", type=int, default=4)
    parser.add_argument("--tasks", type=int, default=12)
    parser.add_argument("--out-json", default="generated/digital_twin_benchmark.json")
    parser.add_argument("--out-csv", default="generated/digital_twin_benchmark.csv")
    args = parser.parse_args(argv)

    try:
        suite = compare_benchmarks(
            strategy_suite(
                facility_path=args.facility,
                robot_count=args.robots,
                task_count=4 if args.quick else args.tasks,
                sim_dt_s=0.5 if args.quick else 0.25,
            )
        )
    except ValueError as exc:
        parser.error(str(exc))
    out_json = ROOT / args.out_json
    out_csv = ROOT / args.out_csv
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(export_report_json(suite), encoding="utf-8")
    out_csv.write_text(export_report_csv(suite["reports"]), encoding="utf-8")

    print(f"Suite {suite['suite_id']} | Winner: {suite['winner_name']} (baseline: {suite['baseline_name']})")
    for row in suite["comparison"]:
        print(
            f"  #{row['rank']} {row['name']}: done={row['completed_tasks']} "
            f"rate={row['completion_rate_pct']}% thr={row['throughput_per_hr']}/hr "
            f"util={row['utilization_pct']}% energy={row['avg_energy_wh']}Wh bottlenecks={row['bottleneck_count']}"
        )
    print(f"Wrote JSON -> {out_json}")
    print(f"Wrote CSV  -> {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
