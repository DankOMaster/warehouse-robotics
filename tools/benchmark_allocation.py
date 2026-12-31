#!/usr/bin/env python3
"""Compare the robot choice and the rerouting limits with those used before #488.

Runs the same random work with four variants (software simulation only):

  - formula: ``old`` is the score before #488, ``current`` is ``multi_objective`` as it is now
  - limits:  ``old`` is a penalty of 3.0 and a wait of 4 s, ``current`` is what the configuration says now

Everything else is the same in all variants, also the congestion penalties and how often they are
updated. The result is therefore only valid with today's penalties and update interval.

Main measure: completed orders in a fixed time. The effect of the formula is the difference
``current - old`` for the same seed, averaged over both limits; the effect of the limits is the same
with the roles exchanged. A current value has a measured advantage only if the whole 95 % interval of
its effect on the completed orders is above zero. With fewer than 30 seeds the interval is too
uncertain, and the command gives no verdict.

The workload part of both formulas has no effect here: only a robot without an order can get one, so
the workload of every candidate is zero.

The full run has 400 simulations and took 46 minutes with 5 processes on a laptop.

Usage:
  python tools/benchmark_allocation.py
  python tools/benchmark_allocation.py --seeds 30 --jobs 8
  python tools/benchmark_allocation.py --quick
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import OrderRequest, RobotState
from valtoryn_facility.dynamic_router import RouterConfig, load_router_config
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fleet_optimizer import CandidateContext
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_benchmark_analytics import DigitalTwinCollector
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

ROOT = Path(__file__).resolve().parent.parent
FACILITY = ROOT / "facilities" / "warehouse_ai2.yaml"

VARIANTS = (
    ("old", "old"),
    ("current", "old"),
    ("old", "current"),
    ("current", "current"),
)
MEASURES = ("completed_orders", "distance_m", "reroutes")
OLD_LIMITS: dict[str, Any] = {"min_penalty_threshold": 3.0, "reroute_cooldown_s": 4.0}
CHARGE_THRESHOLD = 0.35  # as "proactive" in the digital twin benchmark
STEP_S = 0.25
MIN_SEEDS = 2  # a spread needs two runs
MIN_SEEDS_FOR_VERDICT = 30  # the normal approximation is too narrow for small samples
MAX_TASKS = 40  # the router keeps the last 80 new routes, and an order gets at most two


class OldMultiObjectivePolicy:
    """The score of ``weighted_intelligent`` before #488.

    The old code also subtracted a bonus for the priority of the task. It was the same for every
    robot, so it never changed the choice and is left out here.
    """

    name = "multi_objective"
    description = (
        "Score before #488: linear battery cost, fixed weights, no payload cost."
    )

    def score(self, ctx: CandidateContext) -> float:
        headroom = max(
            0.0,
            min(1.0, (ctx.battery - ctx.min_battery) / max(0.1, 1.0 - ctx.min_battery)),
        )
        return (
            ctx.w_distance * min(2.0, ctx.eta_to_pickup_s / 30.0)
            + ctx.w_battery * (1.0 - headroom)
            + ctx.w_workload * min(2.0, ctx.workload / 4.0)
            + ctx.w_congestion * ctx.zone_congestion / 100.0
        )


@dataclass(frozen=True)
class Workload:
    """The random part of a run: the same for all variants of a seed."""

    batteries: tuple[float, ...]
    capacities_kg: tuple[float, ...]
    orders: tuple[OrderRequest, ...]


def make_workload(facility: Any, seed: int, robots: int, tasks: int) -> Workload:
    """Draw start batteries, payload capacities and tasks for one seed."""
    rng = random.Random(seed)
    stations = sorted(n.id for n in facility.nodes.values() if n.node_type == "station")
    pickups = [n for n in stations if n.startswith("pick")]
    dropoffs = [n for n in stations if n.startswith("drop")]
    batteries = tuple(rng.uniform(0.30, 1.0) for _ in range(robots))
    # With equal capacities the payload cost is the same for every robot and cannot matter.
    capacities = tuple(rng.choice((50.0, 100.0)) for _ in range(robots))
    orders = [
        OrderRequest(
            order_id=f"alloc-{i + 1:04d}",
            idempotency_key=f"alloc:{seed}:{i + 1:04d}",
            task_type="move_pallet",
            required_capabilities=("navigation.autonomous", "traffic.route_following"),
            pickup_node=rng.choice(pickups),
            dropoff_node=rng.choice(dropoffs),
            priority=rng.randrange(4),
            payload_kg=round(rng.uniform(5.0, 50.0), 1),
        )
        for i in range(tasks)
    ]
    orders.sort(key=lambda order: -order.priority)
    return Workload(batteries, capacities, tuple(orders))


def limits_config(limits: str) -> RouterConfig:
    config = load_router_config()
    return replace(config, **OLD_LIMITS) if limits == "old" else config


def _release(twin: Any, backlog: list[OrderRequest]) -> list[OrderRequest]:
    """Give waiting tasks to free robots chosen by the allocator; return those still waiting."""
    coord: FleetCoordinator = twin.service.coordinator
    fleet = twin.intelligence
    unavailable = fleet._unavailable_robots() | {
        o.request.robot_id for o in coord.pending_orders()
    }
    waiting: list[OrderRequest] = []
    for request in backlog:
        choice = None
        if any(
            r.available and rid not in unavailable for rid, r in coord.robots.items()
        ):
            choice = fleet.allocator.choose_robot(
                request.order_id,
                coord.robots,
                pickup_node=request.pickup_node,
                dropoff_node=request.dropoff_node,
                priority=request.priority,
                payload_kg=request.payload_kg,
                sim_time=twin.now(),
                zone_congestion=fleet.predictor.predicted_zone_scores(),
                unavailable_robots=unavailable,
                blocked_nodes=set(coord.node_owner),
                blocked_edges=set(coord.edge_owner),
            )
        if choice is None:
            waiting.append(request)
            continue
        coord.submit(replace(request, robot_id=choice.robot_id), twin.now())
        unavailable.add(choice.robot_id)
    return waiting


def run_variant(
    seed: int,
    formula: str,
    limits: str,
    *,
    robots: int = 6,
    tasks: int = 16,
    sim_time_s: float = 300.0,
) -> dict[str, Any]:
    """Simulate one seed with one variant. The same arguments always give the same result."""
    facility = load_facility(FACILITY)
    work = make_workload(facility, seed, robots, tasks)
    spawns = sorted(
        facility.nodes.values(),
        key=lambda n: (0 if n.node_type == "charging" else 1, n.id),
    )
    fleet = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            battery=work.batteries[i],
            payload_capacity_kg=work.capacities_kg[i],
        )
        for i in range(robots)
    }
    coord = FleetCoordinator(
        facility, fleet, avoid_occupied_nodes=True, charge_threshold=CHARGE_THRESHOLD
    )
    sim = LiveSimController(coord, dt=STEP_S, speed=1.0, resolve_deadlocks=True)
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    service.twin.set_routing_algorithm("congestion_astar")
    intelligence = service.twin.intelligence
    intelligence.allocator.set_strategy("multi_objective")
    if formula == "old":
        intelligence.allocator.optimizer.register_policy(OldMultiObjectivePolicy())
    intelligence.router.config = limits_config(limits)

    collector = DigitalTwinCollector()
    backlog = list(work.orders)
    for _ in range(math.ceil(sim_time_s / STEP_S)):
        if backlog:
            backlog = _release(service.twin, backlog)
        sim.step_once()
        collector.track_distance(service)
        if not backlog and not coord.unfinished_orders():
            break
    return {
        "seed": seed,
        "formula": formula,
        "limits": limits,
        "completed_orders": sum(o.state is OrderState.COMPLETED for o in coord.orders),
        "distance_m": round(sum(collector.robot_distance_m.values()), 3),
        "reroutes": intelligence.router.snapshot()["reroute_count"],
        "robots_chosen": {o.order_id: o.request.robot_id for o in coord.orders},
        "violations": len(sim.simulator.violations),
    }


def _estimate(differences: list[float]) -> dict[str, float]:
    """Mean and 95 % interval of paired differences (normal approximation)."""
    mean = statistics.fmean(differences)
    half = 1.96 * statistics.stdev(differences) / math.sqrt(len(differences))
    return {
        "mean": round(mean, 3),
        "low": round(mean - half, 3),
        "high": round(mean + half, 3),
    }


def summarize(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Average each variant and compare the variants seed by seed."""
    table = {(r["seed"], r["formula"], r["limits"]): r for r in runs}
    seeds = sorted({r["seed"] for r in runs})
    averages = [
        {
            "formula": formula,
            "limits": limits,
            **{
                m: round(
                    statistics.fmean(table[s, formula, limits][m] for s in seeds), 3
                )
                for m in MEASURES
            },
        }
        for formula, limits in VARIANTS
    ]
    effects: dict[str, dict[str, dict[str, float]]] = {"formula": {}, "limits": {}}
    for m in MEASURES:
        v = {key: float(run[m]) for key, run in table.items()}
        effects["formula"][m] = _estimate(
            [
                statistics.fmean(
                    v[s, "current", x] - v[s, "old", x] for x in ("old", "current")
                )
                for s in seeds
            ]
        )
        effects["limits"][m] = _estimate(
            [
                statistics.fmean(
                    v[s, x, "current"] - v[s, x, "old"] for x in ("old", "current")
                )
                for s in seeds
            ]
        )
    return {
        "averages": averages,
        "effects": effects,
        "measured_advantage": {
            part: effects[part]["completed_orders"]["low"] > 0
            if len(seeds) >= MIN_SEEDS_FOR_VERDICT
            else None
            for part in effects
        },
    }


def to_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "| Formula | Limits | Completed orders | Distance (m) | New routes |",
        "|---|---|---|---|---|",
    ]
    for a in summary["averages"]:
        lines.append(
            f"| {a['formula']} | {a['limits']} | {a['completed_orders']:.2f} "
            f"| {a['distance_m']:.1f} | {a['reroutes']:.2f} |"
        )
    lines += [
        "",
        "| Current minus old | Completed orders | Distance (m) | New routes |",
        "|---|---|---|---|",
    ]
    for part, effect in summary["effects"].items():
        cells = [
            f"{e['mean']:+.2f} ({e['low']:+.2f} to {e['high']:+.2f})"
            for e in (effect[m] for m in MEASURES)
        ]
        lines.append(f"| {part} | {' | '.join(cells)} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--seeds",
        type=int,
        default=100,
        help="how many seeds to run, starting at 1 (default: 100)",
    )
    parser.add_argument("--robots", type=int, default=6)
    parser.add_argument("--tasks", type=int, default=16)
    parser.add_argument(
        "--sim-time",
        type=float,
        default=300.0,
        help="simulated seconds per run (default: 300)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=min(4, os.cpu_count() or 1),
        help="parallel processes",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="2 short runs per variant, only to see that it works",
    )
    parser.add_argument(
        "--report", type=Path, default=ROOT / "generated" / "allocation_benchmark.json"
    )
    args = parser.parse_args(argv)
    if args.quick:
        args.seeds, args.robots, args.tasks, args.sim_time = 2, 4, 6, 60.0
    if (
        args.seeds < MIN_SEEDS
        or not 1 <= args.tasks <= MAX_TASKS
        or args.robots < 1
        or args.jobs < 1
    ):
        parser.error(
            f"needs at least {MIN_SEEDS} seeds, 1 robot, 1 job and 1 to {MAX_TASKS} tasks"
        )
    nodes = len(load_facility(FACILITY).nodes)
    if args.robots > nodes:
        parser.error(
            f"--robots must be at most {nodes}: every robot starts on its own node"
        )
    if not math.isfinite(args.sim_time) or args.sim_time <= 0:
        parser.error("--sim-time must be a positive number of seconds")

    cases = [
        (seed, *variant) for seed in range(1, args.seeds + 1) for variant in VARIANTS
    ]
    setup = {"robots": args.robots, "tasks": args.tasks, "sim_time_s": args.sim_time}
    if args.jobs == 1:
        runs = [run_variant(*case, **setup) for case in cases]
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            runs = [
                f.result()
                for f in [pool.submit(run_variant, *case, **setup) for case in cases]
            ]

    limits = {
        name: {key: getattr(limits_config(name), key) for key in OLD_LIMITS}
        for name in ("old", "current")
    }
    summary = summarize(runs)
    report = {
        "evidence": "software simulation only",
        "facility": FACILITY.name,
        "seeds": args.seeds,
        "main_measure": "completed_orders",
        **setup,
        "limits": limits,
        **summary,
        "runs": runs,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"{args.seeds} seeds, {args.robots} robots, {args.tasks} tasks, {args.sim_time:g} s simulated; average per run"
    )
    print(to_markdown(summary))
    for part, better in summary["measured_advantage"].items():
        if better is None:
            print(
                f"{part}: no verdict, it needs at least {MIN_SEEDS_FOR_VERDICT} seeds"
            )
        else:
            print(
                f"{part}: {'measured advantage' if better else 'no measured advantage'} in completed orders"
            )
    print(f"report written to {args.report}")
    return 1 if any(r["violations"] for r in runs) else 0


if __name__ == "__main__":
    sys.exit(main())
