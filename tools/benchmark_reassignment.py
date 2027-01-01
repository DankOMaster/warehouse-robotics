#!/usr/bin/env python3
"""Reproducible deterministic benchmark for failure-aware dynamic task reassignment.

Measures software-coordinator metrics under deterministic fault injection over
the reference facility graph (not physical hardware or Gazebo/ROS 2 timings):

* failure detection latency (simulated seconds)
* task reassignment latency (simulated seconds and wall-clock microseconds)
* task completion rate (%)
* reassignment success rate (%)
* fleet throughput (completed orders per simulated hour and wall-clock orders/s)
* reservation cleanup time (wall-clock microseconds)

Usage:
  python tools/benchmark_reassignment.py
  python tools/benchmark_reassignment.py --quick
  python tools/benchmark_reassignment.py --tasks 24 --robots 6 --failures 4 --report generated/reassignment_bench.json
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
from valtoryn_facility.robot_lifecycle import EVENT_RESERVATION_RELEASED, FailureKind
from valtoryn_facility.sim import FleetSimulator

ROOT = Path(__file__).resolve().parent.parent
MOVE_CAPABILITIES = ("navigation.autonomous", "traffic.route_following")


def _build_fleet(facility: Any, robot_count: int) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="software", verified=True, verification_ref="sim:bench")
        for name in MOVE_CAPABILITIES
    }
    nodes = sorted(facility.nodes)
    fleet: dict[str, RobotState] = {}
    for idx in range(robot_count):
        rid = f"amr_{idx + 1:02d}"
        fleet[rid] = RobotState(
            robot_id=rid,
            at_node=nodes[idx % len(nodes)],
            capabilities=dict(caps),
            available=True,
            battery=1.0,
        )
    return fleet


def run_benchmark(
    *,
    tasks: int = 18,
    robot_count: int = 6,
    failures: int = 3,
    seed: int = 42,
    facility_path: Path | None = None,
    max_sim_seconds: float = 1200.0,
    heartbeat_timeout: float = 5.0,
) -> dict[str, Any]:
    """Run one deterministic simulation with scheduled fault injection."""
    rng = random.Random(seed)
    facility = load_facility(facility_path or (ROOT / "facilities" / "warehouse_ai2.yaml"))
    picks = [
        a.parent_node for a in facility.assets_of_type("pick_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[:2]
    drops = [
        a.parent_node for a in facility.assets_of_type("drop_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[-2:]

    coordinator = FleetCoordinator(
        facility,
        _build_fleet(facility, robot_count),
        heartbeat_timeout=heartbeat_timeout,
        battery_range_m=2000.0,
    )
    sim = FleetSimulator(coordinator, dt=0.5)
    for idx in range(tasks):
        p = rng.choice(picks)
        d = rng.choice([x for x in drops if x != p] or drops)
        coordinator.submit(
            OrderRequest(
                order_id=f"rb-{idx + 1:04d}",
                idempotency_key=f"rb:{seed}:{idx + 1:04d}",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPABILITIES,
                pickup_node=p,
                dropoff_node=d,
                priority=rng.choice([0, 1, 2, 5]),
            ),
            t=0.0,
        )

    injected = 0
    dropped_hb: dict[str, float] = {}
    recover_at: dict[str, float] = {}
    next_fault_step = 4
    wall_start = time.perf_counter()

    while sim.time < max_sim_seconds:
        sim.step()
        # Keep healthy robots' heartbeats fresh; freeze silent/faulted robots' heartbeats
        # so gateway position callbacks during the sim step do not mask the injected drop.
        for rid in sorted(coordinator.robots):
            if rid in dropped_hb:
                coordinator.last_heartbeat[rid] = dropped_hb[rid]
            else:
                coordinator.record_heartbeat(rid, sim.time)

        # Inject deterministic heartbeat failures while robots carry active orders.
        if (
            injected < failures
            and int(round(sim.time / sim.dt)) >= next_fault_step
            and len(coordinator._active) >= 2
        ):
            candidates = sorted(r for r in coordinator._active if r not in dropped_hb)
            if candidates:
                victim = candidates[0]
                dropped_hb[victim] = sim.time
                coordinator.last_heartbeat[victim] = sim.time
                recover_at[victim] = sim.time + heartbeat_timeout + 12.0
                injected += 1
                next_fault_step += 16

        # Run health checks and retry waiting reassignments.
        detections = coordinator.check_robot_health(sim.time, release_reservations="all")
        for det in detections:
            rid = det["robot_id"]
            if det["kind"] == FailureKind.HEARTBEAT_TIMEOUT.value:
                recover_at.setdefault(rid, sim.time + 10.0)
        coordinator.reconcile_reassignments(sim.time)

        # Recover faulted robots after their outage window.
        for rid, target_t in list(recover_at.items()):
            if sim.time >= target_t:
                recover_at.pop(rid)
                dropped_hb.pop(rid, None)
                if coordinator.robot_lifecycle_state(rid).value in ("UNAVAILABLE", "DEGRADED"):
                    coordinator.recover_robot(
                        rid,
                        sim.time,
                        health_ok=True,
                        comms_ok=True,
                        position_confirmed=True,
                        node_id=coordinator.robots[rid].at_node,
                        force_position=True,
                    )

        if not coordinator.unfinished_orders() and not coordinator.charge_tasks and not recover_at:
            break

    wall_elapsed = time.perf_counter() - wall_start
    completed = sum(1 for o in coordinator.orders if o.state is OrderState.COMPLETED)
    snap = coordinator.reassignment_snapshot(sim.time)
    summary = snap["summary"]
    cleanup_events = sum(
        1 for e in coordinator.reassignment_events if e.event_type == EVENT_RESERVATION_RELEASED
    )
    wall_rea = coordinator._reassignment_wall_us
    avg_wall_rea_us = round(sum(wall_rea) / len(wall_rea), 2) if wall_rea else None

    return {
        "host": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "parameters": {
            "tasks": tasks,
            "robots": robot_count,
            "failures_requested": failures,
            "failures_injected": injected,
            "seed": seed,
            "heartbeat_timeout_s": heartbeat_timeout,
            "facility": facility.name,
        },
        "metrics": {
            "failure_detection_latency_s": summary["avg_detection_latency_s"],
            "task_reassignment_latency_s": summary["avg_reassignment_latency_s"],
            "task_reassignment_wall_us": avg_wall_rea_us,
            "task_completion_rate_pct": round((completed / tasks) * 100.0, 2) if tasks else 0.0,
            "reassignment_success_rate_pct": summary["success_rate_pct"],
            "fleet_throughput_orders_per_sim_hour": (
                round((completed / sim.time) * 3600.0, 2) if sim.time > 0 else 0.0
            ),
            "fleet_throughput_orders_per_wall_s": (
                round(completed / wall_elapsed, 2) if wall_elapsed > 0 else 0.0
            ),
            "reservation_cleanup_time_us": summary["avg_cleanup_time_us"],
            "reservation_release_events": cleanup_events,
            "tasks_completed": completed,
            "tasks_total": tasks,
            "reassignments_total": summary["total_reassignments"],
            "reassignments_succeeded": summary["succeeded"],
            "sim_time_s": round(sim.time, 3),
            "wall_seconds": round(wall_elapsed, 6),
            "consistency_issues": snap["consistency_issues"],
            "simulator_violations": list(sim.violations),
        },
        "evidence": "simulated (deterministic software coordinator, no physical hardware)",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, default=18)
    parser.add_argument("--robots", type=int, default=6)
    parser.add_argument("--failures", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--heartbeat-timeout", type=float, default=5.0)
    parser.add_argument("--max-sim-seconds", type=float, default=1200.0)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "generated" / "reassignment_benchmark.json",
    )
    args = parser.parse_args(argv)
    if args.quick:
        args.tasks = 10
        args.robots = 4
        args.failures = 2

    report = run_benchmark(
        tasks=args.tasks,
        robot_count=args.robots,
        failures=args.failures,
        seed=args.seed,
        heartbeat_timeout=args.heartbeat_timeout,
        max_sim_seconds=args.max_sim_seconds,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    m = report["metrics"]
    print(f"reassignment benchmark (seed={args.seed}, tasks={args.tasks}, robots={args.robots}, failures={args.failures})")
    print(f"  failure_detection_latency_s:          {m['failure_detection_latency_s']}")
    print(f"  task_reassignment_latency_s:          {m['task_reassignment_latency_s']}")
    print(f"  task_reassignment_wall_us:            {m['task_reassignment_wall_us']}")
    print(f"  task_completion_rate_pct:             {m['task_completion_rate_pct']}")
    print(f"  reassignment_success_rate_pct:        {m['reassignment_success_rate_pct']}")
    print(f"  fleet_throughput_orders_per_sim_hour: {m['fleet_throughput_orders_per_sim_hour']}")
    print(f"  reservation_cleanup_time_us:          {m['reservation_cleanup_time_us']}")
    print(f"  report written to {args.report}")
    ok = not m["consistency_issues"] and not m["simulator_violations"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
