#!/usr/bin/env python3
"""Predictive warehouse what-if simulator and explainable optimization recommender.

Executes deterministic, seeded future-state experiments against the real
``FleetCoordinator``, ``LiveSimController``, ``TwinEngine``, and
``FleetOptimizationEngine`` models (no fabricated or heuristic-only outputs).
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import RobotState
from .facility_model import load_facility
from .fleet_optimizer import FleetOptimizationEngine
from .order_service import OrderService
from .sim import LiveSimController
from .twin_core import DEFAULT_ROBOT_CAPS

ROOT = Path(__file__).resolve().parents[3]
FACILITIES = ROOT / "facilities"


@dataclass(frozen=True)
class WhatIfConfig:
    """Configuration for a deterministic predictive what-if experiment."""

    name: str = "whatif_baseline"
    facility_path: str = "facilities/warehouse_ai2.yaml"
    robot_count: int = 6
    task_arrival_rate_per_min: float = 8.0
    duration_s: float = 90.0
    sim_dt_s: float = 0.25
    seed: int = 42
    scheduling_policy: str = "multi_objective"
    routing_policy: str = "congestion_astar"
    traffic_policy: str = "deadlock_avoidance"
    min_battery: float = 0.25
    blocked_edges: tuple[str, ...] = field(default_factory=tuple)
    disabled_robots: tuple[str, ...] = field(default_factory=tuple)
    priority_weights: tuple[int, ...] = (0, 1, 1, 2, 3)
    record_replay: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.robot_count <= 24:
            raise ValueError("robot_count must be between 1 and 24")
        if not 0.5 <= self.task_arrival_rate_per_min <= 60.0:
            raise ValueError("task_arrival_rate_per_min must be between 0.5 and 60.0")
        if not 5.0 <= self.duration_s <= 600.0:
            raise ValueError("duration_s must be between 5.0 and 600.0")
        if not 0.10 <= self.min_battery <= 0.60:
            raise ValueError("min_battery must be between 0.10 and 0.60")
        if self.traffic_policy not in ("deadlock_avoidance", "fifo_basic"):
            raise ValueError("traffic_policy must be 'deadlock_avoidance' or 'fifo_basic'")
        if self.routing_policy not in ("dijkstra", "astar", "congestion_astar"):
            raise ValueError("routing_policy must be 'dijkstra', 'astar', or 'congestion_astar'")
        FleetOptimizationEngine().get_policy(self.scheduling_policy)


def _resolve_facility(raw_path: str) -> Path:
    candidate = (ROOT / raw_path).resolve()
    if not candidate.is_relative_to(FACILITIES.resolve()) or not candidate.is_file():
        raise ValueError("facility_path must name a file inside facilities/")
    return candidate


def recommend_optimizations(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Analyze real experiment metrics and emit explainable optimization recommendations."""
    recs: list[dict[str, Any]] = []
    cfg = result["config"]
    m = result["metrics"]
    duration = max(1.0, float(m["sim_time_s"]))
    util = float(m["fleet_utilization_pct"])
    comp = float(m["completion_rate_pct"])
    cong_ratio = float(m["congestion_duration_s"]) / duration

    if comp < 85.0 and util >= 55.0:
        recs.append(
            {
                "category": "capacity",
                "severity": "HIGH",
                "action": f"Increase robot_count from {cfg['robot_count']} to {min(24, cfg['robot_count'] + 2)}",
                "reason": f"Completion rate is {comp}% with {util}% fleet utilization.",
            }
        )
    elif util < 20.0 and cfg["robot_count"] > 2 and comp >= 95.0:
        recs.append(
            {
                "category": "efficiency",
                "severity": "LOW",
                "action": f"Reduce robot_count from {cfg['robot_count']} to {max(2, cfg['robot_count'] - 1)}",
                "reason": f"Fleet utilization is only {util}% with {m['robot_idle_time_s']}s total idle time.",
            }
        )

    if cong_ratio > 0.30 and cfg["routing_policy"] != "congestion_astar":
        recs.append(
            {
                "category": "routing",
                "severity": "HIGH",
                "action": "Switch routing_policy to 'congestion_astar' and scheduling_policy to 'congestion_aware'",
                "reason": f"Congestion lasted {m['congestion_duration_s']}s ({cong_ratio:.0%} of run).",
            }
        )

    if m["deadlocks"] > 0 and cfg["traffic_policy"] != "deadlock_avoidance":
        recs.append(
            {
                "category": "traffic",
                "severity": "HIGH",
                "action": "Enable traffic_policy='deadlock_avoidance'",
                "reason": f"Observed {m['deadlocks']} deadlock event(s) under '{cfg['traffic_policy']}'.",
            }
        )

    if m["energy_consumption_wh"] > 0.0 and cfg["scheduling_policy"] == "shortest_distance":
        recs.append(
            {
                "category": "energy",
                "severity": "MEDIUM",
                "action": "Evaluate 'battery_aware' or 'multi_objective' scheduling_policy",
                "reason": "Shortest-distance ignores battery headroom and zone congestion.",
            }
        )

    if not recs:
        recs.append(
            {
                "category": "status",
                "severity": "INFO",
                "action": "Current configuration is well-balanced for this workload",
                "reason": f"Completion {comp}%, utilization {util}%, {m['deadlocks']} deadlocks.",
            }
        )
    return recs


def run_what_if(config: WhatIfConfig) -> dict[str, Any]:
    """Execute one deterministic predictive simulation experiment."""
    rng = random.Random(config.seed)
    facility = load_facility(_resolve_facility(config.facility_path))
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=round(0.65 + 0.30 * ((i % 4) / 3.0), 2),
        )
        for i in range(config.robot_count)
    }
    coord = FleetCoordinator(
        facility,
        robots,
        min_battery=config.min_battery,
        avoid_occupied_nodes=False,
    )
    sim = LiveSimController(
        coord,
        dt=config.sim_dt_s,
        speed=1.0,
        resolve_deadlocks=(config.traffic_policy == "deadlock_avoidance"),
    )
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    twin = service.twin
    twin.set_routing_algorithm(config.routing_policy)  # type: ignore[arg-type]
    twin.intelligence.allocator.set_strategy(config.scheduling_policy)
    twin.intelligence._enable_dynamic_reroute = config.routing_policy == "congestion_astar"

    valid_blocked = [e for e in config.blocked_edges if e in facility.edges]
    if valid_blocked:
        twin.add_obstacle({"label": "What-If Blocked Corridor", "edge_ids": valid_blocked})
    for rid in config.disabled_robots:
        if rid in coord.robots:
            twin.start_robot_maintenance(rid)

    session_id: str | None = None
    if config.record_replay:
        meta = twin.platform.start_recording(config.name, seed=config.seed)
        session_id = meta["session_id"]

    stations = sorted(n.id for n in facility.nodes.values() if n.node_type == "station")
    picks = [n for n in stations if n.startswith("pick")] or stations[: max(1, len(stations) // 2)]
    drops = [n for n in stations if n.startswith("drop")] or stations[max(1, len(stations) // 2) :]

    arrival_interval_s = 60.0 / config.task_arrival_rate_per_min
    next_arrival_t = 0.0
    backlog: list[tuple[str, str, int]] = []
    max_ticks = int(round(config.duration_s / config.sim_dt_s))

    for _ in range(max_ticks):
        now = sim.clock()
        while now >= next_arrival_t:
            p = rng.choice(picks)
            d = rng.choice([dn for dn in drops if dn != p] or drops)
            pr = rng.choice(config.priority_weights)
            backlog.append((p, d, pr))
            next_arrival_t += arrival_interval_s

        if backlog:
            backlog.sort(key=lambda item: -item[2])
            still: list[tuple[str, str, int]] = []
            for p, d, pr in backlog:
                res = twin.intelligence.allocate_and_create_task(
                    pickup_node=p,
                    dropoff_node=d,
                    priority=pr,
                    strategy=config.scheduling_policy,
                    require_candidate=True,
                )
                if res["allocation"] is None:
                    still.append((p, d, pr))
            backlog = still

        sim.step_once()

    if session_id is not None:
        twin.platform.stop_recording(session_id)

    an = twin.v2_analytics()
    coord_an = coord.analytics(sim.clock())
    intel_snap = twin.intelligence.snapshot()
    completed = sum(1 for o in coord.orders if o.state is OrderState.COMPLETED)
    total_tasks = len(coord.orders) + len(backlog)
    idle_s = round(
        sum(max(0.0, sim.clock() - float(rkpi.get("busy_s", 0.0))) for rkpi in coord_an["robots"].values()),
        2,
    )

    result: dict[str, Any] = {
        "evidence": "simulated",
        "config": asdict(config),
        "replay_session_id": session_id,
        "metrics": {
            "sim_time_s": round(sim.clock(), 2),
            "total_tasks": total_tasks,
            "completed_tasks": completed,
            "completion_rate_pct": round((completed / max(1, total_tasks)) * 100.0, 1),
            "throughput_per_hour": an["throughput_per_hour"],
            "avg_completion_time_s": an["avg_delivery_time_s"],
            "fleet_utilization_pct": an["fleet_utilization_pct"],
            "robot_idle_time_s": idle_s,
            "energy_consumption_wh": an["total_energy_wh"],
            "congestion_duration_s": intel_snap["congestion"]["total_high_congestion_s"],
            "traffic_conflicts": intel_snap["routing"].get("total_conflicts", 0),
            "deadlocks": an["deadlock_events_count"],
            "reroutes": intel_snap["routing"]["reroute_count"],
            "reassignments": intel_snap["allocator"]["reassignment_count"],
            "violations": len(sim.simulator.violations),
        },
    }
    result["recommendations"] = recommend_optimizations(result)
    return result


def compare_what_if(configs: list[WhatIfConfig]) -> dict[str, Any]:
    """Run multiple what-if scenarios and compare metrics against the first baseline."""
    if not configs:
        raise ValueError("at least one WhatIfConfig is required")
    runs = [run_what_if(cfg) for cfg in configs]
    base = runs[0]["metrics"]
    comparisons: list[dict[str, Any]] = []
    for run in runs:
        m = run["metrics"]
        comparisons.append(
            {
                "name": run["config"]["name"],
                "completion_rate_pct": m["completion_rate_pct"],
                "delta_completion_pct": round(m["completion_rate_pct"] - base["completion_rate_pct"], 1),
                "throughput_per_hour": m["throughput_per_hour"],
                "delta_throughput": round(m["throughput_per_hour"] - base["throughput_per_hour"], 2),
                "avg_completion_time_s": m["avg_completion_time_s"],
                "energy_consumption_wh": m["energy_consumption_wh"],
                "deadlocks": m["deadlocks"],
            }
        )
    return {"evidence": "simulated", "runs": runs, "comparison": comparisons}
