#!/usr/bin/env python3
"""Run reproducible autonomous warehouse fulfillment simulation scenarios.

Usage:
  python tools/run_fulfillment_scenarios.py --list
  python tools/run_fulfillment_scenarios.py --all
  python tools/run_fulfillment_scenarios.py --scenario low_inventory --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from valtoryn_facility.fulfillment_scenarios import (
    FULFILLMENT_SCENARIOS,
    list_fulfillment_scenarios,
    run_fulfillment_scenario,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List available scenarios")
    parser.add_argument("--all", action="store_true", help="Run every fulfillment scenario")
    parser.add_argument("--scenario", default="", help="Run a single scenario by id")
    parser.add_argument("--baseline", action="store_true", help="Disable optimizer / use Dijkstra")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args(argv)

    if args.list:
        specs = list_fulfillment_scenarios()
        if args.json:
            print(json.dumps(specs, indent=2))
        else:
            for s in specs:
                print(f"{s['scenario_id']:26s} robots={s['robot_count']:2d}  {s['name']}")
        return 0

    if args.all:
        ids = list(FULFILLMENT_SCENARIOS)
    elif args.scenario:
        ids = [args.scenario]
    else:
        ids = ["single_order_one_robot", "multi_order_multi_robot", "low_inventory"]

    results = []
    failed = 0
    for sid in ids:
        res = run_fulfillment_scenario(sid, use_optimizer=not args.baseline)
        results.append(res)
        if not res["consistency_ok"] or res["violations"] > 0:
            failed += 1

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    else:
        for res in results:
            m = res["metrics"]
            print(
                f"{res['scenario']['scenario_id']:26s} algo={res['algorithm']:16s} "
                f"done={m['completed_orders']}/{m['total_orders']} "
                f"failed={m['failed_orders']} short_rej={res['rejected_insufficient_stock']} "
                f"reassign={m['task_reassignment_count']} "
                f"dist={res['total_distance_m']:6.1f}m "
                f"ok={res['consistency_ok']} viol={res['violations']}"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
