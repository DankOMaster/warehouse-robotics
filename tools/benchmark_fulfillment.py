#!/usr/bin/env python3
"""Reproducible baseline vs optimized fulfillment benchmark.

Runs identical deterministic software-simulation workloads under:
  - ``baseline``: Dijkstra routing, unoptimized FIFO order submission
  - ``optimized``: Congestion-aware A*, multi-factor robot scoring, stop ordering

Reports actual measured wall-clock and simulated metrics only; no fabricated
targets or speed assertions are enforced because hardware varies.

Usage:
  python tools/benchmark_fulfillment.py
  python tools/benchmark_fulfillment.py --report generated/fulfillment_benchmark_report.json
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Any

from valtoryn_facility.fulfillment_scenarios import build_fulfillment_stack

ROOT = Path(__file__).resolve().parent.parent

WORKLOAD_ORDERS = [
    ("drop_1", "LOW", [{"sku": "SKU-107", "quantity": 1}, {"sku": "SKU-101", "quantity": 1}]),
    ("drop_2", "NORMAL", [{"sku": "SKU-104", "quantity": 1}]),
    ("drop_3", "HIGH", [{"sku": "SKU-102", "quantity": 1}, {"sku": "SKU-109", "quantity": 1}]),
    ("drop_4", "URGENT", [{"sku": "SKU-106", "quantity": 1}]),
    ("drop_1", "NORMAL", [{"sku": "SKU-110", "quantity": 1}]),
    ("drop_2", "HIGH", [{"sku": "SKU-108", "quantity": 1}]),
    ("drop_3", "LOW", [{"sku": "SKU-112", "quantity": 1}]),
    ("drop_4", "NORMAL", [{"sku": "SKU-101", "quantity": 1}]),
]


def run_mode(mode: str, *, robot_count: int, max_ticks: int) -> dict[str, Any]:
    use_opt = mode == "optimized"
    algo = "congestion_astar" if use_opt else "dijkstra"
    service, sim, twin = build_fulfillment_stack(robot_count=robot_count, algorithm=algo)
    fp = twin.fulfillment

    t0 = time.perf_counter()
    for idx, (drop, prio, items) in enumerate(WORKLOAD_ORDERS, start=1):
        fp.create_order(
            {
                "customer_name": f"Bench-{idx}",
                "priority": prio,
                "dropoff_node": drop,
                "items": items,
            },
            use_optimizer=use_opt,
        )

    for _ in range(max_ticks):
        sim.step_once()
        oms_sum = twin.oms.summary()
        pack = fp.packing.snapshot(sim.clock())
        if (
            oms_sum["active"] == 0
            and pack["total_queue_depth"] == 0
            and pack["total_active"] == 0
            and not service.coordinator.pending_orders()
        ):
            break

    wall_s = time.perf_counter() - t0
    m = fp.metrics()
    total_dist = round(sum(twin._total_dist.values()), 2)
    completed = int(m["completed_orders"])
    dist_per_order = round(total_dist / max(1, completed), 2) if completed else 0.0
    slotting = fp.slotting_report()
    return {
        "mode": mode,
        "algorithm": algo,
        "robots": robot_count,
        "wall_seconds": round(wall_s, 4),
        "sim_time_s": m["sim_time"],
        "total_orders": m["total_orders"],
        "completed_orders": completed,
        "failed_orders": m["failed_orders"],
        "failed_order_rate_pct": m["failed_order_rate_pct"],
        "avg_fulfillment_time_s": m["avg_fulfillment_time_s"],
        "avg_picking_time_s": m["avg_picking_time_s"],
        "total_travel_distance_m": total_dist,
        "avg_travel_distance_per_order_m": dist_per_order,
        "orders_completed_per_sim_hour": m["orders_per_hour"],
        "inventory_accuracy_pct": m["inventory_accuracy_pct"],
        "picking_efficiency_pct": m["picking_efficiency_pct"],
        "packing_station_utilization_pct": m["packing_station_utilization_pct"],
        "fleet_utilization_pct": m["robot_utilization_pct"],
        "task_reassignment_count": m["task_reassignment_count"],
        "slotting_distance_reduction_pct": slotting["distance_reduction_pct"],
        "consistency_ok": m["consistency_ok"],
        "violations": len(sim.simulator.violations),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robots", type=int, default=6, help="Simulated AMR count")
    parser.add_argument("--max-ticks", type=int, default=600, help="Maximum simulation ticks")
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "generated" / "fulfillment_benchmark_report.json",
    )
    args = parser.parse_args(argv)

    if args.robots < 1 or args.max_ticks < 1:
        parser.error("--robots and --max-ticks must be positive")

    baseline = run_mode("baseline", robot_count=args.robots, max_ticks=args.max_ticks)
    optimized = run_mode("optimized", robot_count=args.robots, max_ticks=args.max_ticks)

    report: dict[str, Any] = {
        "evidence": "simulated",
        "disclaimer": (
            "Deterministic software simulation measurement only; no physical robot, "
            "ROS 2, Gazebo, Wi-Fi, or WMS hardware is involved."
        ),
        "host": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "parameters": {"robots": args.robots, "max_ticks": args.max_ticks, "orders": len(WORKLOAD_ORDERS)},
        "baseline": baseline,
        "optimized": optimized,
        "delta": {
            "avg_fulfillment_time_s": round(
                optimized["avg_fulfillment_time_s"] - baseline["avg_fulfillment_time_s"], 2
            ),
            "avg_travel_distance_per_order_m": round(
                optimized["avg_travel_distance_per_order_m"]
                - baseline["avg_travel_distance_per_order_m"],
                2,
            ),
            "orders_completed_per_sim_hour": round(
                optimized["orders_completed_per_sim_hour"]
                - baseline["orders_completed_per_sim_hour"],
                1,
            ),
            "total_travel_distance_m": round(
                optimized["total_travel_distance_m"] - baseline["total_travel_distance_m"], 2
            ),
        },
    }

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"host: {report['host']['platform']} / Python {report['host']['python']}")
    for row in (baseline, optimized):
        print(
            f"{row['mode']:10s} ({row['algorithm']:16s}) "
            f"done={row['completed_orders']}/{row['total_orders']} "
            f"avg_ft={row['avg_fulfillment_time_s']:5.1f}s "
            f"pick={row['avg_picking_time_s']:4.1f}s "
            f"dist/ord={row['avg_travel_distance_per_order_m']:5.1f}m "
            f"ord/hr={row['orders_completed_per_sim_hour']:5.1f} "
            f"inv_acc={row['inventory_accuracy_pct']:5.1f}% "
            f"pack_util={row['packing_station_utilization_pct']:4.1f}% "
            f"fleet_util={row['fleet_utilization_pct']:4.1f}% "
            f"fail={row['failed_order_rate_pct']:4.1f}% "
            f"reassign={row['task_reassignment_count']} "
            f"viol={row['violations']}"
        )
    print(f"report written to {args.report}")
    ok = baseline["consistency_ok"] and optimized["consistency_ok"] and baseline["violations"] == 0 and optimized["violations"] == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
