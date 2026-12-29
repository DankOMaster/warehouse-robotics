#!/usr/bin/env python3
"""Reproducible order orchestration & fulfillment benchmark.

Compares four scheduling policies (``fifo``, ``priority``, ``deadline_aware``,
``weighted``) on identical deterministic software-simulation workloads with
fixed random seeds. Exports JSON, CSV, and Markdown containing only measured
metrics.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path
from typing import Any

from valtoryn_facility.fulfillment_scenarios import build_fulfillment_stack
from valtoryn_facility.order_orchestrator import OrderPriorityEngine, PriorityConfig, SchedulingPolicy

REPO = Path(__file__).resolve().parents[1]

BASE_SKUS = ("SKU-101", "SKU-102", "SKU-104", "SKU-106", "SKU-107", "SKU-108", "SKU-109", "SKU-110")
DROPS = ("drop_1", "drop_2", "drop_3", "drop_4")
PRIORITIES = ("LOW", "NORMAL", "HIGH", "URGENT")


def _build_workload(orders_n: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    workload: list[dict[str, Any]] = []
    for idx in range(orders_n):
        sku_cnt = 1 if rng.random() < 0.65 else 2
        chosen = rng.sample(BASE_SKUS, sku_cnt)
        prio = rng.choice(PRIORITIES)
        created_at = float(idx * 2)
        slack = {"URGENT": 100.0, "HIGH": 160.0, "NORMAL": 240.0, "LOW": 320.0}[prio]
        workload.append(
            {
                "order_id": f"PO-{idx + 1:03d}",
                "customer_name": f"Orch-{idx + 1}",
                "priority": prio,
                "dropoff_node": rng.choice(DROPS),
                "created_at": created_at,
                "deadline_at": created_at + slack,
                "items": [{"sku": s, "quantity": 1} for s in chosen],
            }
        )
    return workload


def run_policy(
    policy: str,
    *,
    seed: int = 42,
    robots_n: int = 6,
    orders_n: int = 10,
    max_ticks: int = 450,
) -> dict[str, Any]:
    workload = _build_workload(orders_n, seed)
    service, sim, twin = build_fulfillment_stack(
        robot_count=robots_n,
        algorithm="congestion_astar" if policy != "fifo" else "dijkstra",
    )
    fp = twin.fulfillment
    engine = OrderPriorityEngine(PriorityConfig(policy=policy, starvation_age_s=120.0))
    ranked = engine.rank_orders(workload, now=float(orders_n * 2), available_robots_count=robots_n)
    by_id = {w["order_id"]: w for w in workload}

    inv_conflicts = 0
    order_deadlines: dict[str, float] = {}
    for dec in ranked:
        spec = by_id[dec.order_id]
        try:
            co = fp.create_order(
                {
                    "customer_name": spec["customer_name"],
                    "priority": spec["priority"],
                    "dropoff_node": spec["dropoff_node"],
                    "items": spec["items"],
                },
                use_optimizer=(policy != "fifo"),
            )
            coid = co["customer_order_id"]
            order_deadlines[coid] = spec["deadline_at"]
            fp.orchestrator.register_order(
                coid,
                co["items"],
                priority=spec["priority"],
                workstation_node=spec["dropoff_node"],
                created_at=spec["created_at"],
                deadline_at=spec["deadline_at"],
            )
        except ValueError:
            inv_conflicts += 1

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

    m = fp.metrics()
    total_dist = round(sum(twin._prev_dist.values()), 2)
    completed = int(m["completed_orders"])
    total_orders = int(m["total_orders"])

    delays: list[float] = []
    deadline_violations = 0
    for co in twin.oms.orders.values():
        dl = order_deadlines.get(co.customer_order_id)
        if dl is None:
            continue
        end_t = co.completed_at if co.completed_at is not None else sim.clock()
        if end_t > dl:
            deadline_violations += 1
            delays.append(end_t - dl)
        else:
            delays.append(0.0)
    avg_delay = sum(delays) / len(delays) if delays else 0.0
    total_tasks = sum(len(co.items) for co in twin.oms.orders.values())
    done_tasks = sum(1 for co in twin.oms.orders.values() for it in co.items if it.status == "COMPLETED")
    task_rate = (done_tasks / total_tasks * 100.0) if total_tasks > 0 else 0.0

    return {
        "policy": policy,
        "seed": seed,
        "orders_submitted": total_orders,
        "orders_completed": completed,
        "avg_completion_s": round(float(m["avg_fulfillment_time_s"]), 2),
        "throughput_ord_hr": round(float(m["orders_per_hour"]), 2),
        "avg_delay_s": round(avg_delay, 2),
        "task_completion_rate_pct": round(task_rate, 1),
        "robot_utilization_pct": round(float(m["robot_utilization_pct"]), 1),
        "travel_distance_m": total_dist,
        "inventory_conflicts": inv_conflicts,
        "failed_orders": int(m["failed_orders"]),
        "deadline_violations": deadline_violations,
        "consistency_ok": bool(m["consistency_ok"]),
        "violations": len(sim.simulator.violations),
    }


def _render_md(results: list[dict[str, Any]], seed: int) -> str:
    lines = [
        "# Order Orchestration Benchmark Report",
        "",
        f"Deterministic software simulation (`warehouse_ai2.yaml`, seed `{seed}`). "
        "Not physical hardware, ROS 2, or WMS evidence.",
        "",
        "| Policy | Completed | Avg Time (s) | Throughput (ord/hr) | Avg Delay (s) | Task Rate (%) | Util (%) | Dist (m) | Inv Conflicts | Failed | Deadline Viol |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| `{r['policy']}` | {r['orders_completed']}/{r['orders_submitted']} "
            f"| {r['avg_completion_s']:.2f} | {r['throughput_ord_hr']:.2f} "
            f"| {r['avg_delay_s']:.2f} | {r['task_completion_rate_pct']:.1f} "
            f"| {r['robot_utilization_pct']:.1f} | {r['travel_distance_m']:.1f} "
            f"| {r['inventory_conflicts']} | {r['failed_orders']} | {r['deadline_violations']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--quick", action="store_true", help="Run fifo vs weighted only.")
    parser.add_argument("--out-json", type=Path, default=REPO / "generated" / "orchestration_benchmark.json")
    parser.add_argument("--out-csv", type=Path, default=REPO / "generated" / "orchestration_benchmark.csv")
    parser.add_argument("--out-md", type=Path, default=REPO / "generated" / "orchestration_benchmark.md")
    args = parser.parse_args()

    policies = (
        [SchedulingPolicy.FIFO.value, SchedulingPolicy.WEIGHTED.value]
        if args.quick
        else [p.value for p in SchedulingPolicy]
    )
    orders_n = 6 if args.quick else 10
    results = [run_policy(p, seed=args.seed, orders_n=orders_n) for p in policies]

    for p in (args.out_json, args.out_csv, args.out_md):
        p.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps({"disclaimer": "Software simulation only.", "seed": args.seed, "results": results}, indent=2),
        encoding="utf-8",
    )
    if results:
        with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
            writer.writeheader()
            writer.writerows(results)
    args.out_md.write_text(_render_md(results, args.seed), encoding="utf-8")
    print(_render_md(results, args.seed))
    ok = all(r["consistency_ok"] and r["violations"] == 0 for r in results)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
