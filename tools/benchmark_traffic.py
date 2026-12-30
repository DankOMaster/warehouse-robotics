#!/usr/bin/env python3
"""Reproducible baseline vs intelligent traffic recovery benchmark.

Runs identical deterministic workloads on ``facilities/warehouse_intersection_4way.yaml``
under two modes (software simulation only; no Gazebo or physical hardware):

* ``baseline``    — ``resolve_deadlocks=False``, standard shortest-path dispatch.
* ``intelligent`` — wait-for deadlock recovery, congestion-aware bypass routing,
                    starvation-escalated scoring, and time-aware reservations.

Measures deadlock detection latency, deadlock resolution time, deadlock count,
average waiting time, average task completion time, fleet throughput, route
efficiency, and starvation rate.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import sys
import time
from pathlib import Path
from typing import Any

from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import FleetSimulator
from valtoryn_facility.traffic_recovery import TrafficPolicyConfig

ROOT = Path(__file__).resolve().parent.parent
MOVE_CAPS = ("navigation.autonomous", "traffic.route_following")
STATIONS = (("bay_w", "bay_e"), ("bay_e", "bay_w"), ("bay_n", "bay_s"), ("bay_s", "bay_n"))


def _build_fleet(count: int) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="software", verified=True, verification_ref="sim:bench")
        for name in MOVE_CAPS
    }
    starts = ("bay_w", "bay_e", "bay_n", "bay_s", "charge_nw", "charge_se")
    return {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=starts[i % len(starts)],
            capabilities=dict(caps),
            available=True,
            battery=1.0,
        )
        for i in range(count)
    }


def run_mode(
    mode: str,
    *,
    orders: int = 16,
    robots: int = 4,
    seed: int = 42,
    max_sim_seconds: float = 900.0,
    starvation_threshold_s: float = 30.0,
) -> dict[str, Any]:
    rng = random.Random(seed)
    facility = load_facility(ROOT / "facilities" / "warehouse_intersection_4way.yaml")
    policy = TrafficPolicyConfig(starvation_threshold_s=starvation_threshold_s)
    coord = FleetCoordinator(
        facility, _build_fleet(robots), battery_range_m=2000.0, traffic_policy=policy
    )
    sim = FleetSimulator(coord, dt=0.5, resolve_deadlocks=False)

    ideal_dist = 0.0
    actual_dist = 0.0
    for idx in range(orders):
        p, d = STATIONS[(idx + rng.randint(0, 1)) % len(STATIONS)]
        shortest = facility.shortest_path(p, d)
        if shortest is not None:
            ideal_dist += shortest.length
        coord.submit(
            OrderRequest(
                order_id=f"tr-{idx + 1:04d}",
                idempotency_key=f"tr:{mode}:{seed}:{idx + 1:04d}",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPS,
                pickup_node=p,
                dropoff_node=d,
                priority=rng.choice([0, 1, 2, 5]),
            ),
            t=0.0,
        )

    wall_start = time.perf_counter()
    while sim.time < max_sim_seconds:
        if mode == "intelligent":
            coord.traffic_manager.dispatch_congestion_aware(coord, sim.time)
        sim.step()
        if mode == "intelligent":
            coord.resolve_traffic_deadlocks(sim.time)
        if not coord.unfinished_orders() and not coord.charge_tasks:
            break
    wall_elapsed = time.perf_counter() - wall_start

    completed = [o for o in coord.orders if o.state is OrderState.COMPLETED]
    waits = [
        max(0.0, o.started_at - o.created_at)
        for o in coord.orders
        if o.started_at is not None
    ]
    durations = [o.duration for o in completed if o.duration is not None]
    for o in completed:
        if o.route_edges:
            actual_dist += sum(facility.edge_length(facility.edges[e]) for e in o.route_edges)
    starved_orders = sum(1 for w in waits if w >= starvation_threshold_s)
    snap = coord.traffic_snapshot(sim.time)
    throughput = (len(completed) / sim.time) * 3600.0 if sim.time > 0 else 0.0
    route_eff = (
        round(min(100.0, (ideal_dist / actual_dist) * 100.0), 2)
        if actual_dist > 0 and ideal_dist > 0
        else None
    )

    return {
        "mode": mode,
        "tasks_completed": len(completed),
        "tasks_total": orders,
        "deadlocks_detected": snap["deadlocks_detected"],
        "deadlocks_resolved": snap["deadlocks_resolved"],
        "deadlock_detection_latency_s": snap["avg_detection_latency_s"],
        "deadlock_resolution_latency_s": snap["avg_resolution_latency_s"],
        "deadlock_resolution_wall_us": snap["avg_resolution_wall_us"],
        "avg_waiting_time_s": round(sum(waits) / len(waits), 2) if waits else 0.0,
        "avg_completion_time_s": round(sum(durations) / len(durations), 2) if durations else 0.0,
        "fleet_throughput_orders_per_sim_hour": round(throughput, 2),
        "route_efficiency_pct": route_eff,
        "starvation_rate_pct": round((starved_orders / len(waits)) * 100.0, 2) if waits else 0.0,
        "sim_time_s": round(sim.time, 2),
        "wall_seconds": round(wall_elapsed, 4),
        "reservation_conflicts": snap["reservations"]["conflicts"],
        "violations": list(sim.violations),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=16)
    parser.add_argument("--robots", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--starvation-threshold", type=float, default=30.0)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "generated" / "traffic_benchmark.json",
    )
    args = parser.parse_args(argv)
    if args.quick:
        args.orders = 8
        args.robots = 4

    base = run_mode(
        "baseline", orders=args.orders, robots=args.robots, seed=args.seed,
        starvation_threshold_s=args.starvation_threshold,
    )
    intel = run_mode(
        "intelligent", orders=args.orders, robots=args.robots, seed=args.seed,
        starvation_threshold_s=args.starvation_threshold,
    )
    report = {
        "host": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "parameters": {
            "orders": args.orders,
            "robots": args.robots,
            "seed": args.seed,
            "starvation_threshold_s": args.starvation_threshold,
            "facility": "warehouse-intersection-4way",
        },
        "baseline": base,
        "intelligent": intel,
        "evidence": "simulated (deterministic software coordinator, no Gazebo runtime or hardware)",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"traffic benchmark (orders={args.orders}, robots={args.robots}, seed={args.seed})")
    for row in (base, intel):
        print(
            f"  {row['mode']:<11} completed={row['tasks_completed']}/{row['tasks_total']} "
            f"deadlocks={row['deadlocks_detected']}/{row['deadlocks_resolved']} "
            f"avg_wait={row['avg_waiting_time_s']}s avg_ct={row['avg_completion_time_s']}s "
            f"thr={row['fleet_throughput_orders_per_sim_hour']}/h eff={row['route_efficiency_pct']}% "
            f"starv={row['starvation_rate_pct']}%"
        )
    print(f"  report written to {args.report}")
    ok = not intel["reservation_conflicts"] and not intel["violations"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
