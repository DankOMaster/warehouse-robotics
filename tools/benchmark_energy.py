#!/usr/bin/env python3
"""Reproducible intelligent energy management & autonomous charging benchmark.

Compares the baseline charging/dispatch configuration (FCFS queue, energy checks
disabled) against the energy-aware configuration and evaluates all five
charging queue scheduling policies under identical fixed seeds and scenarios.

Outputs machine-readable JSON, CSV, and a readable Markdown summary containing
only measured software-simulation metrics.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path
from typing import Any

from valtoryn_facility.battery_energy import BatteryConfig
from valtoryn_facility.charging_scheduler import ChargingSchedulerConfig, QueuePolicy
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import FleetSimulator
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES

REPO = Path(__file__).resolve().parents[1]
NOMINAL_CAPACITY_WH = 1200.0


def run_config(
    *,
    label: str,
    enforce_energy_checks: bool,
    queue_policy: str,
    seed: int = 42,
    robots_n: int = 4,
    stations_n: int = 2,
    orders_n: int = 12,
    max_seconds: float = 480.0,
) -> dict[str, Any]:
    """Run one deterministic simulation scenario and collect all energy KPIs."""
    rng = random.Random(seed)
    facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")
    caps = {
        name: Capability(name=name, kind="behavior", verified=True, verification_ref="sim:energy-bench")
        for name in MOVE_CAPABILITIES
    }
    picks = [n for n in sorted(facility.nodes) if n.startswith("pick_")]
    drops = [n for n in sorted(facility.nodes) if n.startswith("drop_")]
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            capabilities=dict(caps),
            at_node=picks[i % len(picks)],
            battery=round(0.28 + rng.random() * 0.24, 3),
        )
        for i in range(robots_n)
    }
    coord = FleetCoordinator(
        facility,
        robots,
        battery_config=BatteryConfig(
            battery_range_m=150.0,
            low_threshold=0.30,
            critical_threshold=0.14,
            charge_resume=0.82,
            emergency_reserve=0.08,
            enforce_energy_checks=enforce_energy_checks,
            allow_emergency_reassignment=enforce_energy_checks,
        ),
        charging_config=ChargingSchedulerConfig(
            max_stations=stations_n,
            reservation_ttl_s=120.0,
            default_charge_rate=0.025,
            queue_policy=queue_policy,
            starvation_age_s=90.0,
        ),
        charge_threshold=0.30,
        charge_resume=0.82,
        charge_rate=0.025,
    )
    for i in range(orders_n):
        oid = f"eb-{i + 1:02d}"
        p_idx = rng.randrange(len(picks))
        d_idx = rng.randrange(len(drops))
        coord.submit(
            OrderRequest(
                order_id=oid,
                idempotency_key=f"k-{label}-{oid}",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPABILITIES,
                pickup_node=picks[p_idx],
                dropoff_node=drops[d_idx],
                priority=rng.choice((0, 0, 1, 2)),
            ),
            t=0.0,
        )

    sim = FleetSimulator(coord, dt=0.5)
    report = sim.run(max_seconds=max_seconds)
    snap = coord.charging_snapshot(sim.time)
    ea = snap["energy_analytics"]

    completed_orders = [o for o in coord.orders if o.completed_at is not None and o.state.value == "COMPLETED"]
    avg_completion_s = (
        sum(max(0.0, (o.completed_at or 0.0) - o.created_at) for o in completed_orders) / len(completed_orders)
        if completed_orders
        else 0.0
    )
    active_busy_s = sum(
        max(0.0, sim.time - o.started_at)
        for o in coord._active.values()
        if o.started_at is not None
    )
    active_charge_s = sum(
        max(0.0, sim.time - task.started_at)
        for task in coord.charge_tasks.values()
    )
    total_busy_s = sum(coord._robot_busy_s.values()) + active_busy_s
    total_charge_s = sum(coord._robot_charging_s.values()) + active_charge_s
    total_robot_s = max(1e-6, robots_n * max(1.0, sim.time))
    idle_time_s = max(0.0, total_robot_s - total_busy_s - total_charge_s)
    interruptions = sum(
        1 for o in coord.orders if any("LOW_BATTERY_EMERGENCY" in h for h in o.history)
    )
    unnecessary: int | None = None

    return {
        "config": label,
        "seed": seed,
        "enforce_energy_checks": enforce_energy_checks,
        "queue_policy": queue_policy,
        "tasks_submitted": orders_n,
        "tasks_completed": len(completed_orders),
        "avg_task_completion_s": round(avg_completion_s, 2),
        "energy_consumed_wh": ea["total_energy_consumed_wh"],
        "energy_per_task_wh": ea["energy_per_completed_task_wh"],
        "robot_idle_time_s": round(idle_time_s, 2),
        "avg_queue_wait_s": ea["avg_queue_wait_s"],
        "station_utilization_pct": ea["station_utilization_pct"],
        "low_battery_interruptions": interruptions,
        "fleet_availability_pct": ea["fleet_availability_pct"],
        "sessions_completed": ea["total_sessions_completed"],
        "unnecessary_charge_trips": unnecessary,
        "sim_time_s": round(sim.time, 2),
        "converged": bool(report["converged"]),
        "violations": len(report["violations"]),
    }


def _render_markdown(results: list[dict[str, Any]], seed: int) -> str:
    lines = [
        "# Intelligent Energy Management Benchmark Report",
        "",
        f"Deterministic software simulation (`warehouse_ai2.yaml`, seed `{seed}`). "
        "Not physical hardware or BMS evidence.",
        "",
        "| Config | Policy | Completed | Avg Time (s) | Energy/Task (Wh) | Idle (s) | Queue Wait (s) | Bay Util (%) | Interrupts | Avail (%) | Sessions |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| `{r['config']}` | `{r['queue_policy']}` | {r['tasks_completed']}/{r['tasks_submitted']} "
            f"| {r['avg_task_completion_s']:.2f} | {r['energy_per_task_wh']:.2f} "
            f"| {r['robot_idle_time_s']:.1f} | {r['avg_queue_wait_s']:.2f} "
            f"| {r['station_utilization_pct']:.1f} | {r['low_battery_interruptions']} "
            f"| {r['fleet_availability_pct']:.1f} | {r['sessions_completed']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--quick", action="store_true", help="Run baseline vs energy-aware only.")
    parser.add_argument("--out-json", type=Path, default=REPO / "generated" / "energy_benchmark.json")
    parser.add_argument("--out-csv", type=Path, default=REPO / "generated" / "energy_benchmark.csv")
    parser.add_argument("--out-md", type=Path, default=REPO / "generated" / "energy_benchmark.md")
    args = parser.parse_args()

    orders_n = 8 if args.quick else 12
    specs: list[tuple[str, bool, str]] = [
        ("baseline_fcfs", False, QueuePolicy.FCFS.value),
        ("energy_aware_urgency", True, QueuePolicy.URGENCY.value),
    ]
    if not args.quick:
        specs.extend([
            ("energy_aware_fcfs", True, QueuePolicy.FCFS.value),
            ("energy_aware_lowest_battery", True, QueuePolicy.LOWEST_BATTERY.value),
            ("energy_aware_priority", True, QueuePolicy.PRIORITY_AWARE.value),
            ("energy_aware_energy", True, QueuePolicy.ENERGY_AWARE.value),
        ])

    results = [
        run_config(
            label=label,
            enforce_energy_checks=enforce,
            queue_policy=policy,
            seed=args.seed,
            orders_n=orders_n,
        )
        for label, enforce, policy in specs
    ]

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
    args.out_md.write_text(_render_markdown(results, args.seed), encoding="utf-8")
    print(_render_markdown(results, args.seed))
    return 0 if all(r["violations"] == 0 for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
