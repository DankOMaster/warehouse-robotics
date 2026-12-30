"""Deterministic simulation benchmarking, strategy comparison, and CSV/JSON exports.

Every strategy named in ``BenchmarkConfig`` is applied to the run. The coordinator plans each
route with Dijkstra; ``congestion_astar`` also lets the fleet intelligence reroute robots around
predicted congestion. A-star finds routes of the same cost as Dijkstra, so it is not an option here.
"""
from __future__ import annotations

import csv
import io
import json
import math
import threading
import time
import uuid
from collections import deque
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator, Order
from .dispatch import OrderRequest, RobotState
from .facility_model import load_facility
from .fleet_optimizer import CANONICAL_STRATEGIES, STRATEGY_ALIASES
from .order_service import OrderService
from .sim import LiveSimController
from .twin_benchmark_analytics import (
    DigitalTwinCollector,
    compute_performance_metrics,
    detect_bottlenecks,
)
from .twin_core import DEFAULT_ROBOT_CAPS

ROOT = Path(__file__).resolve().parents[3]
FACILITIES = ROOT / "facilities"

ALLOCATION_ALGORITHMS = tuple(STRATEGY_ALIASES.keys()) + CANONICAL_STRATEGIES
ROUTING_ALGORITHMS = ("dijkstra", "congestion_astar")
# Battery level below which an idle robot goes to charge. The coordinator gives no order to a
# robot below 25 %, so "reactive_low" is just above that.
CHARGE_THRESHOLDS = {"proactive": 0.35, "reactive_low": 0.27, "disabled": 0.0}
TRAFFIC_STRATEGIES = ("deadlock_avoidance", "fifo_basic")
START_BATTERIES = (0.92, 0.60, 0.33)  # different levels, so that charging strategies matter
MAX_ROBOTS, MAX_TASKS, MAX_SIM_TIME_S, MAX_CONFIGS = 24, 200, 600.0, 8

# A benchmark runs in the process that serves the fleet API: one at a time, for a limited time.
BENCHMARK_SLOT = threading.Lock()
HTTP_WALL_BUDGET_S = 120.0


class BenchmarkBudgetError(RuntimeError):
    """The benchmark used up its computing time; there is no partial result."""


@dataclass(frozen=True)
class BenchmarkConfig:
    """Configuration for one reproducible digital-twin simulation benchmark."""

    name: str = "baseline"
    facility_path: str = "facilities/warehouse_ref.yaml"
    robot_count: int = 4
    task_count: int = 8
    allocation_algorithm: str = "weighted_intelligent"  # one of ALLOCATION_ALGORITHMS
    routing_algorithm: str = "dijkstra"  # one of ROUTING_ALGORITHMS
    charging_strategy: str = "proactive"  # one of CHARGE_THRESHOLDS
    traffic_strategy: str = "deadlock_avoidance"  # one of TRAFFIC_STRATEGIES
    sim_dt_s: float = 0.25
    max_sim_time_s: float = 180.0
    seed: int = 42  # rotates which stations the first tasks use

    def __post_init__(self) -> None:
        for name, allowed in (
            ("allocation_algorithm", ALLOCATION_ALGORITHMS),
            ("routing_algorithm", ROUTING_ALGORITHMS),
            ("charging_strategy", tuple(CHARGE_THRESHOLDS)),
            ("traffic_strategy", TRAFFIC_STRATEGIES),
        ):
            if getattr(self, name) not in allowed:
                raise ValueError(f"unknown {name} {getattr(self, name)!r}; expected one of {allowed}")
        if any(type(n) is not int for n in (self.robot_count, self.task_count, self.seed)):
            raise ValueError("robot_count, task_count and seed must be whole numbers")
        for name, low, high in (
            ("robot_count", 1, MAX_ROBOTS),
            ("task_count", 1, MAX_TASKS),
            ("sim_dt_s", 0.05, 1.0),
            ("max_sim_time_s", 1.0, MAX_SIM_TIME_S),
        ):
            value = getattr(self, name)
            if not low <= value <= high:  # also refuses NaN
                raise ValueError(f"{name} must be between {low} and {high}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _resolve_facility_path(raw_path: str) -> Path:
    """Return a layout in ``facilities/``; the path can come from an HTTP request."""
    candidate = (ROOT / raw_path).resolve()
    if not candidate.is_relative_to(FACILITIES.resolve()) or not candidate.is_file():
        raise ValueError("facility_path must name a layout file in facilities/")
    return candidate


def _station_pairs(facility: Any) -> list[tuple[str, str]]:
    stations = sorted(n.id for n in facility.nodes.values() if n.node_type == "station")
    pickups = [n for n in stations if n.startswith("pick")]
    dropoffs = [n for n in stations if n.startswith("drop")]
    if not pickups or not dropoffs:
        # No station names its role: use one half as pickups and the other as dropoffs.
        if len(stations) < 2:
            raise ValueError("facility must contain at least 2 stations")
        half = len(stations) // 2
        pickups, dropoffs = stations[:half], stations[half:]
    pairs: list[tuple[str, str]] = []
    for i in range(max(len(pickups), len(dropoffs))):
        pairs.append((pickups[i % len(pickups)], dropoffs[i % len(dropoffs)]))
    return pairs


def _release_tasks(twin: Any, backlog: list[OrderRequest]) -> list[OrderRequest]:
    """Give waiting tasks to free robots chosen by the allocator; return those still waiting."""
    coord: FleetCoordinator = twin.service.coordinator
    fleet = twin.intelligence
    now = twin.now()
    pending: list[Order] = coord.pending_orders()
    unavailable = fleet._unavailable_robots() | {o.request.robot_id for o in pending}
    waiting: list[OrderRequest] = []
    for request in backlog:
        # The coordinator rejects an order for a busy robot, so a task waits here for a free one.
        if not any(r.available and rid not in unavailable for rid, r in coord.robots.items()):
            waiting.append(request)
            continue
        choice = fleet.allocator.choose_robot(
            request.order_id,
            coord.robots,
            pickup_node=request.pickup_node,
            dropoff_node=request.dropoff_node,
            priority=request.priority,
            sim_time=now,
            zone_congestion=fleet.predictor.predicted_zone_scores(),
            unavailable_robots=unavailable,
            blocked_nodes=set(coord.node_owner),
            blocked_edges=set(coord.edge_owner),
        )
        if choice is None:
            waiting.append(request)
            continue
        order = coord.submit(replace(request, robot_id=choice.robot_id), now)
        order.created_at = 0.0  # every task exists from the start; the time in the backlog counts
        unavailable.add(choice.robot_id)
    return waiting


def run_simulation_benchmark(
    config: BenchmarkConfig, *, wall_budget_s: float | None = None
) -> dict[str, Any]:
    """Run one deterministic simulation benchmark and return a full report with KPIs & bottlenecks.

    Raises ``BenchmarkBudgetError`` when the run needs more than ``wall_budget_s`` seconds.
    """
    t_wall0 = time.perf_counter()
    facility = load_facility(_resolve_facility_path(config.facility_path))

    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots: dict[str, RobotState] = {}
    for i in range(config.robot_count):
        rid = f"amr_{i + 1:02d}"
        robots[rid] = RobotState(
            robot_id=rid,
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=START_BATTERIES[i % len(START_BATTERIES)],
        )

    avoidance = config.traffic_strategy == "deadlock_avoidance"
    coord = FleetCoordinator(
        facility,
        robots,
        avoid_occupied_nodes=avoidance,
        charge_threshold=CHARGE_THRESHOLDS[config.charging_strategy],
    )
    sim = LiveSimController(coord, dt=config.sim_dt_s, speed=1.0, resolve_deadlocks=avoidance)
    svc = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(svc)
    svc.twin.set_routing_algorithm(config.routing_algorithm)
    svc.twin.intelligence.allocator.set_strategy(config.allocation_algorithm)

    pairs = _station_pairs(facility)
    backlog = [
        OrderRequest(
            order_id=f"bench-{idx + 1:04d}",
            idempotency_key=f"bench:{idx + 1:04d}",
            task_type="move_pallet",
            required_capabilities=("navigation.autonomous", "traffic.route_following"),
            pickup_node=pairs[(idx + config.seed) % len(pairs)][0],
            dropoff_node=pairs[(idx + config.seed) % len(pairs)][1],
            priority=1 + (idx % 3),
        )
        for idx in range(config.task_count)
    ]
    backlog.sort(key=lambda request: -request.priority)

    collector = DigitalTwinCollector()
    for step in range(math.ceil(config.max_sim_time_s / config.sim_dt_s)):
        if wall_budget_s is not None and time.perf_counter() - t_wall0 > wall_budget_s:
            raise BenchmarkBudgetError(
                "the benchmark needs too much computing time; use fewer robots, tasks or seconds"
            )
        if backlog:
            backlog = _release_tasks(svc.twin, backlog)
        sim.step_once()
        collector.track_distance(svc)
        if step % 4 == 0:
            collector.record_tick(svc)
        if not backlog and not coord.unfinished_orders():
            break
    collector.record_tick(svc)

    metrics = compute_performance_metrics(svc, collector, waiting_tasks=len(backlog))
    bottlenecks = detect_bottlenecks(metrics)
    wall_ms = round((time.perf_counter() - t_wall0) * 1000.0, 2)

    return {
        "report_id": f"bench-{uuid.uuid4().hex[:10]}",
        "name": config.name,
        "configuration": config.to_dict(),
        "algorithm": f"{config.allocation_algorithm} + {config.routing_algorithm} + {config.charging_strategy} + {config.traffic_strategy}",
        "total_sim_duration_s": metrics["sim_duration_s"],
        "wall_time_ms": wall_ms,
        "robot_count": metrics["robot_count"],
        "task_count": metrics["total_tasks"],
        "completed_tasks": metrics["tasks_completed"],
        "completion_rate_pct": metrics["task_completion_rate_pct"],
        "avg_task_completion_time_s": metrics["avg_task_completion_time_s"],
        "total_throughput_per_hr": metrics["fleet_throughput_per_hr"],
        "avg_energy_consumption_wh": metrics["avg_energy_wh"],
        "total_energy_wh": metrics["total_energy_wh"],
        "robot_utilization_pct": metrics["robot_utilization_pct"],
        "failure_count": metrics["failed_tasks"],
        "avg_travel_distance_m": metrics["avg_travel_distance_m"],
        "robot_idle_time_s": metrics["robot_idle_time_s"],
        "charging_time_s": metrics["charging_time_s"],
        "waiting_time_s": metrics["waiting_time_s"],
        "congestion_events": metrics["congestion_events"],
        "bottlenecks": bottlenecks,
        "bottleneck_count": len(bottlenecks),
        "robots": metrics["robots"],
        "time_series": [
            {
                "sim_time_s": s.sim_time_s,
                "completed_tasks": s.completed_tasks,
                "active_tasks": s.active_tasks,
                "charging_robots": s.charging_robots,
                "congestion_events": s.congestion_events,
            }
            for s in collector.samples[-60:]
        ],
    }


def strategy_suite(**workload: Any) -> list[BenchmarkConfig]:
    """A baseline and variants that each change one thing, so a difference has one cause."""
    base = BenchmarkConfig(name="baseline", allocation_algorithm="baseline_nearest", **workload)
    return [
        base,
        replace(base, name="weighted_allocation", allocation_algorithm="weighted_intelligent"),
        replace(base, name="congestion_rerouting", routing_algorithm="congestion_astar"),
        replace(base, name="reactive_charging", charging_strategy="reactive_low"),
        replace(base, name="fifo_traffic", traffic_strategy="fifo_basic"),
        replace(base, name="one_more_robot", robot_count=base.robot_count + 1)
        if base.robot_count < MAX_ROBOTS
        else replace(base, name="one_fewer_robot", robot_count=base.robot_count - 1),
    ]


def compare_benchmarks(
    configs: list[BenchmarkConfig], *, wall_budget_s: float | None = None
) -> dict[str, Any]:
    """Execute multiple benchmark configs and produce a ranked performance comparison."""
    if not configs:
        raise ValueError("at least one BenchmarkConfig is required")
    if len({(c.facility_path, c.task_count, c.seed, c.sim_dt_s, c.max_sim_time_s) for c in configs}) > 1:
        raise ValueError("compared configurations need the same facility, task count, seed, time step and limit")
    t_wall0 = time.perf_counter()
    reports = []
    for config in configs:
        left = None if wall_budget_s is None else wall_budget_s - (time.perf_counter() - t_wall0)
        reports.append(run_simulation_benchmark(config, wall_budget_s=left))
    baseline = reports[0]
    ranked = sorted(
        reports,
        key=lambda r: (
            -float(r["completion_rate_pct"]),
            -float(r["total_throughput_per_hr"]),
            float(r["avg_task_completion_time_s"]),
        ),
    )
    comparisons: list[dict[str, Any]] = []
    for idx, r in enumerate(ranked, 1):
        comparisons.append(
            {
                "rank": idx,
                "report_id": r["report_id"],
                "name": r["name"],
                "algorithm": r["algorithm"],
                "robot_count": r["robot_count"],
                "completed_tasks": r["completed_tasks"],
                "completion_rate_pct": r["completion_rate_pct"],
                "throughput_per_hr": r["total_throughput_per_hr"],
                "throughput_delta_vs_baseline": round(
                    float(r["total_throughput_per_hr"]) - float(baseline["total_throughput_per_hr"]), 2
                ),
                "avg_completion_time_s": r["avg_task_completion_time_s"],
                "avg_energy_wh": r["avg_energy_consumption_wh"],
                "utilization_pct": r["robot_utilization_pct"],
                "failure_count": r["failure_count"],
                "bottleneck_count": r["bottleneck_count"],
            }
        )
    return {
        "suite_id": f"suite-{uuid.uuid4().hex[:10]}",
        "baseline_name": baseline["name"],
        "winner_name": ranked[0]["name"],
        "comparison": comparisons,
        "reports": reports,
    }


def export_report_json(payload: dict[str, Any]) -> str:
    """Serialize a benchmark report or comparison suite as formatted JSON."""
    return json.dumps(payload, indent=2, sort_keys=False)


_CSV_FIELDS = (
    "report_id",
    "name",
    "algorithm",
    "robot_count",
    "task_count",
    "completed_tasks",
    "completion_rate_pct",
    "total_sim_duration_s",
    "avg_task_completion_time_s",
    "total_throughput_per_hr",
    "avg_energy_consumption_wh",
    "robot_utilization_pct",
    "failure_count",
    "avg_travel_distance_m",
    "robot_idle_time_s",
    "charging_time_s",
    "waiting_time_s",
    "congestion_events",
    "bottleneck_count",
)


def _csv_cell(value: Any) -> Any:
    """Keep text that starts like a formula from being evaluated by a spreadsheet."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_report_csv(reports: list[dict[str, Any]]) -> str:
    """Export one or more benchmark reports as RFC-4180 CSV."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for rep in reports:
        writer.writerow({k: _csv_cell(rep.get(k, "")) for k in _CSV_FIELDS})
    return buf.getvalue()


class BenchmarkHistoryStore:
    """Thread-safe bounded history of recent benchmark reports for dashboard viewing."""

    def __init__(self, maxlen: int = 50) -> None:
        self._lock = threading.Lock()
        self._reports: deque[dict[str, Any]] = deque(maxlen=maxlen)

    def add(self, *reports: dict[str, Any]) -> None:
        """Add the reports of one run or comparison together; the newest is listed first."""
        with self._lock:
            self._reports.extendleft(reports)

    def list_reports(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._reports)[: max(1, limit)]


BENCHMARK_HISTORY = BenchmarkHistoryStore()
