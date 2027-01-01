#!/usr/bin/env python3
"""CLI runner for the 9 reproducible fleet-intelligence simulation scenarios.

Usage:
  python tools/run_intelligence_scenarios.py --list
  python tools/run_intelligence_scenarios.py --all
  python tools/run_intelligence_scenarios.py --scenario high_congestion --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from valtoryn_facility.intelligence_scenarios import (
    INTELLIGENCE_SCENARIOS,
    list_intelligence_scenarios,
    run_intelligence_scenario,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List available scenarios")
    parser.add_argument("--all", action="store_true", help="Run every scenario")
    parser.add_argument("--scenario", default="", help="Run a single scenario id")
    parser.add_argument("--baseline", action="store_true", help="Use dijkstra + baseline_nearest")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args(argv)

    if args.list:
        specs = list_intelligence_scenarios()
        if args.json:
            print(json.dumps(specs, indent=2))
        else:
            for s in specs:
                print(f"{s['scenario_id']:30s} robots={s['robot_count']:2d} tasks={s['task_count']:2d}  {s['name']}")
        return 0

    ids = list(INTELLIGENCE_SCENARIOS) if args.all else ([args.scenario] if args.scenario else ["low_traffic", "high_congestion", "robot_failure_mid_task"])
    algo = "dijkstra" if args.baseline else "congestion_astar"
    strat = "baseline_nearest" if args.baseline else "weighted_intelligent"

    results = []
    viol = 0
    for sid in ids:
        res = run_intelligence_scenario(sid, algorithm=algo, strategy=strat, enable_dynamic_reroute=not args.baseline)
        results.append(res)
        viol += res["violations"]

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    else:
        for r in results:
            print(
                f"{r['scenario']['scenario_id']:30s} done={r['completed_tasks']:2d}/{r['total_tasks']:2d} "
                f"({r['completion_rate_pct']:5.1f}%) avg_ct={r['avg_task_completion_time_s']:5.1f}s "
                f"dist={r['avg_robot_distance_m']:5.1f}m cong={r['congestion_duration_s']:5.1f}s "
                f"deadlocks={r['deadlocks']} reassign={r['reassignments']} reroutes={r['reroutes']} viol={r['violations']}"
            )
    return 1 if viol > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
