#!/usr/bin/env python3
"""Nine reproducible fleet-intelligence and optimization simulation scenarios.

Kept separate from ``scenarios.py`` so the 7 existing 3D fleet-view scenarios
pinned by ``tests/test_warehouse_ai2.py`` stay completely unchanged.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import RobotState
from .facility_model import load_facility
from .order_service import OrderService
from .sim import LiveSimController
from .twin_core import DEFAULT_ROBOT_CAPS

DEFAULT_FACILITY = Path(__file__).resolve().parents[3] / "facilities" / "warehouse_ai2.yaml"


@dataclass(frozen=True)
class IntelligenceScenarioSpec:
    scenario_id: str
    name: str
    description: str
    robot_count: int
    task_count: int
    max_ticks: int = 560


INTELLIGENCE_SCENARIOS: dict[str, IntelligenceScenarioSpec] = {
    "low_traffic": IntelligenceScenarioSpec(
        "low_traffic", "Low Warehouse Traffic", "4 AMRs handle 2 spaced tasks with minimal contention.", 4, 2, 360
    ),
    "high_traffic": IntelligenceScenarioSpec(
        "high_traffic", "High Warehouse Traffic", "10 AMRs execute 10 concurrent tasks across all aisles.", 10, 10, 720
    ),
    "multiple_simultaneous_tasks": IntelligenceScenarioSpec(
        "multiple_simultaneous_tasks", "Multiple Simultaneous Tasks", "6 AMRs process 6 simultaneous multi-corridor tasks.", 6, 6, 600
    ),
    "robot_failure_mid_task": IntelligenceScenarioSpec(
        "robot_failure_mid_task", "Robot Failure During Task Execution", "An assigned AMR enters maintenance while tasks are queued; pending work is reassigned.", 4, 4, 560
    ),
    "battery_depletion": IntelligenceScenarioSpec(
        "battery_depletion", "Battery Depletion", "Half the fleet starts low battery, exercising battery-aware allocation and auto-charging.", 6, 4, 620
    ),
    "blocked_aisle": IntelligenceScenarioSpec(
        "blocked_aisle", "Blocked Warehouse Aisle", "Central lane obstacle triggers dynamic congestion-aware rerouting.", 6, 6, 640
    ),
    "multi_robot_deadlock": IntelligenceScenarioSpec(
        "multi_robot_deadlock", "Multi-Robot Deadlock", "Opposing tasks converge on narrow central lanes with deadlock cycle detection and yielding.", 4, 4, 640
    ),
    "emergency_task_priority": IntelligenceScenarioSpec(
        "emergency_task_priority", "Emergency Task Priority", "Urgent P3 task arrives behind LOW P0 backlog and gets prioritized dispatch.", 3, 4, 560
    ),
    "high_congestion": IntelligenceScenarioSpec(
        "high_congestion", "High-Congestion Environment", "12 AMRs operate simultaneously in shared central lanes, triggering predictive alerts.", 12, 8, 720
    ),
}


def list_intelligence_scenarios() -> list[dict[str, Any]]:
    return [asdict(s) for s in INTELLIGENCE_SCENARIOS.values()]


def build_intelligence_stack(
    robot_count: int = 6,
    *,
    facility_path: Path = DEFAULT_FACILITY,
    algorithm: str = "congestion_astar",
    strategy: str = "weighted_intelligent",
    enable_dynamic_reroute: bool = True,
) -> tuple[OrderService, LiveSimController, Any]:
    facility = load_facility(facility_path)
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=round(0.70 + 0.28 * ((i % 4) / 3.0), 2),
        )
        for i in range(max(1, robot_count))
    }
    coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=2.0, resolve_deadlocks=True)
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    twin = service.twin
    twin.set_routing_algorithm(algorithm)  # type: ignore[arg-type]
    twin.intelligence.allocator.set_strategy(strategy)
    twin.intelligence._enable_dynamic_reroute = enable_dynamic_reroute
    return service, sim, twin


def run_intelligence_scenario(
    scenario_id: str,
    *,
    algorithm: str = "congestion_astar",
    strategy: str = "weighted_intelligent",
    enable_dynamic_reroute: bool = True,
    seed: int = 42,
) -> dict[str, Any]:
    import random

    rng = random.Random(seed)
    key = scenario_id.strip().lower()
    if key not in INTELLIGENCE_SCENARIOS:
        raise KeyError(f"unknown intelligence scenario {scenario_id!r}; expected {list(INTELLIGENCE_SCENARIOS)}")
    spec = INTELLIGENCE_SCENARIOS[key]
    service, sim, twin = build_intelligence_stack(
        spec.robot_count,
        algorithm=algorithm,
        strategy=strategy,
        enable_dynamic_reroute=enable_dynamic_reroute,
    )
    fi = twin.intelligence
    coord: FleetCoordinator = service.coordinator
    picks = ["pick_1", "pick_2", "pick_3", "pick_4"]
    drops = ["drop_1", "drop_2", "drop_3", "drop_4"]
    # Deterministic seed-based rotation of initial pickup/dropoff order when seed != 42
    if seed != 42:
        offset = rng.randrange(4)
        picks = picks[offset:] + picks[:offset]
        drops = drops[offset:] + drops[:offset]

    if key == "low_traffic":
        pairs = [("pick_1", "drop_1", 1), ("pick_4", "drop_4", 1)]
    elif key == "blocked_aisle":
        if "e_bmid_bme" in twin.facility.edges:
            twin.add_obstacle({"label": "Blocked Central Aisle", "edge_ids": ["e_bmid_bme"]})
        pairs = [(picks[i % 4], drops[i % 4], 1 + (i % 2)) for i in range(spec.task_count)]
    elif key == "battery_depletion":
        for i, rid in enumerate(sorted(coord.robots)[: max(1, spec.robot_count // 2)]):
            coord.robots[rid].battery = 0.20 + 0.03 * i
            coord.maybe_send_to_charge(rid, 0.0)
        pairs = [(picks[i % 4], drops[i % 4], 1) for i in range(spec.task_count)]
    elif key == "multi_robot_deadlock":
        pairs = [("pick_2", "drop_3", 1), ("pick_3", "drop_2", 1), ("pick_1", "drop_4", 2), ("pick_4", "drop_1", 2)]
    elif key == "emergency_task_priority":
        pairs = [("pick_4", "drop_4", 0), ("pick_3", "drop_3", 0), ("pick_2", "drop_2", 0)]
    elif key == "robot_failure_mid_task":
        pairs = [("pick_1", "drop_1", 1), ("pick_2", "drop_2", 1), ("pick_3", "drop_3", 2), ("pick_4", "drop_4", 3)]
    else:
        pairs = [(picks[i % 4], drops[(i + 1) % 4], i % 4) for i in range(spec.task_count)]

    # Keep a simple priority-aware backlog buffer so busy fleets don't reject excess burst tasks.
    backlog: list[tuple[str, str, int]] = []
    for idx, (p, d, pr) in enumerate(pairs):
        if key == "robot_failure_mid_task" and idx == spec.task_count - 1:
            twin.create_v2_task(pickup_node=p, dropoff_node=d, priority=pr, robot_id="amr_01", auto_dispatch=False)
            continue
        res = fi.allocate_and_create_task(
            pickup_node=p, dropoff_node=d, priority=pr, strategy=strategy, require_candidate=True
        )
        if res["allocation"] is None:
            backlog.append((p, d, pr))

    if key == "robot_failure_mid_task":
        twin.start_robot_maintenance("amr_01")

    emergency_injected = False
    for step in range(spec.max_ticks):
        if key == "emergency_task_priority" and not emergency_injected and step == 6:
            emergency_injected = True
            backlog.insert(0, ("pick_1", "drop_1", 3))
        if backlog and step % 4 == 0:
            backlog.sort(key=lambda item: -item[2])
            if any(r.available and r.battery >= coord.min_battery for r in coord.robots.values()):
                still: list[tuple[str, str, int]] = []
                for p, d, pr in backlog:
                    if any(r.available and r.battery >= coord.min_battery for r in coord.robots.values()):
                        res = fi.allocate_and_create_task(
                            pickup_node=p, dropoff_node=d, priority=pr, strategy=strategy, require_candidate=True
                        )
                        if res["allocation"] is None:
                            still.append((p, d, pr))
                    else:
                        still.append((p, d, pr))
                backlog = still
        sim.step_once()
        if not backlog and not coord.pending_orders() and not any(o.state is OrderState.IN_PROGRESS for o in coord.orders):
            break

    an = twin.v2_analytics()
    coord_an = coord.analytics(sim.clock())
    snap = fi.snapshot()
    completed = sum(1 for o in coord.orders if o.state is OrderState.COMPLETED)
    total_orders = len(coord.orders) + len(backlog)
    waits = [
        max(0.0, (o.started_at if o.started_at is not None else sim.clock()) - o.created_at)
        for o in coord.orders
    ]
    idle_time_s = round(
        sum(max(0.0, sim.clock() - float(rkpi.get("busy_s", 0.0))) for rkpi in coord_an["robots"].values()),
        2,
    )
    # Deadline threshold per task: 75% of scenario max sim time (or explicit request.deadline_s)
    default_deadline = round(spec.max_ticks * 0.25 * 0.75, 2)
    deadline_violations = 0
    for o in coord.orders:
        dl = o.request.deadline_s if o.request.deadline_s is not None else (o.created_at + default_deadline)
        finish_t = o.completed_at if o.completed_at is not None else sim.clock()
        if finish_t > dl:
            deadline_violations += 1
    deadline_violations += len(backlog)

    return {
        "scenario": asdict(spec),
        "seed": seed,
        "mode": {"algorithm": algorithm, "strategy": strategy, "dynamic_reroute": enable_dynamic_reroute},
        "sim_time_s": round(sim.clock(), 2),
        "total_tasks": total_orders,
        "completed_tasks": completed,
        "completion_rate_pct": round((completed / max(1, total_orders)) * 100.0, 1),
        "throughput_per_hour": an["throughput_per_hour"],
        "total_distance_m": an["total_distance_m"],
        "avg_robot_distance_m": an["avg_distance_m"],
        "avg_task_completion_time_s": an["avg_delivery_time_s"],
        "avg_task_wait_s": round(sum(waits) / len(waits), 2) if waits else 0.0,
        "robot_idle_time_s": idle_time_s,
        "energy_consumption_wh": an["total_energy_wh"],
        "fleet_utilization_pct": an["fleet_utilization_pct"],
        "congestion_duration_s": snap["congestion"]["total_high_congestion_s"],
        "traffic_conflicts": snap["routing"].get("total_conflicts", 0),
        "deadlocks": an["deadlock_events_count"],
        "deadline_violations": deadline_violations,
        "reassignments": snap["allocator"]["reassignment_count"],
        "reroutes": snap["routing"]["reroute_count"],
        "severity_counts": snap["congestion"]["severity_counts"],
        "violations": len(sim.simulator.violations),
    }
