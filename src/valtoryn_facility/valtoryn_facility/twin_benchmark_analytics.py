"""Digital twin data collection, KPI calculation, and bottleneck detection."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .coordinator import OrderState
from .robot_lifecycle import (
    EVENT_ROBOT_UNAVAILABLE,
    EVENT_TASK_REASSIGNED,
    ReassignmentEvent,
)


@dataclass(frozen=True)
class BottleneckThresholdConfig:
    """Configurable thresholds for rule-based bottleneck detection."""

    congestion_wait_events_min: int = 2
    congestion_wait_time_s_min: float = 3.0
    underutilized_pct_max: float = 20.0
    overloaded_pct_min: float = 85.0
    overloaded_share_ratio: float = 1.6
    charging_time_pct_min: float = 25.0
    long_queue_wait_s_min: float = 8.0
    high_failure_rate_pct_min: float = 15.0


@dataclass
class TwinTelemetrySample:
    """Single point-in-time snapshot captured from the simulated digital twin."""

    sim_time_s: float
    robot_positions: dict[str, str]
    robot_batteries: dict[str, float]
    active_tasks: int
    completed_tasks: int
    failed_tasks: int
    charging_robots: int
    congestion_events: int
    reassignments: int
    robot_failures: int


@dataclass
class DigitalTwinCollector:
    """Collects structured simulation telemetry across ticks for benchmarking and analytics."""

    samples: list[TwinTelemetrySample] = field(default_factory=list)
    robot_distance_m: dict[str, float] = field(default_factory=dict)
    reassignment_events: int = 0
    robot_failures: int = 0
    _trips: dict[str, tuple[Any, float]] = field(default_factory=dict)
    _last_event: ReassignmentEvent | None = None

    def track_distance(self, service: Any) -> None:
        """Add up the distance driven. Call after every simulation step: each trip has its own mover."""
        for rid, mover in service._sim_controller.simulator.movers.items():
            trip, driven = self._trips.get(rid, (None, 0.0))
            if trip is not mover:
                driven = 0.0
            self.robot_distance_m[rid] = self.robot_distance_m.get(rid, 0.0) + mover.distance - driven
            self._trips[rid] = (mover, mover.distance)

    def record_tick(self, service: Any) -> TwinTelemetrySample:
        """Capture robot positions, batteries, tasks, charging, and traffic from ``OrderService``."""
        coord = service.coordinator
        an = coord.analytics()
        sim_time = float(an.get("now", 0.0))

        positions: dict[str, str] = {}
        batteries: dict[str, float] = {}
        for rid, robot in sorted(coord.robots.items()):
            positions[rid] = str(robot.at_node)
            batteries[rid] = round(float(robot.battery), 4)

        # The coordinator appends events and drops the oldest ones: read back to the last one seen.
        new_events: list[ReassignmentEvent] = []
        for ev in reversed(coord.reassignment_events):
            if ev is self._last_event:
                break
            new_events.append(ev)
        if new_events:
            self._last_event = new_events[0]
        reassigned, failures = _count_events(new_events)
        self.reassignment_events += reassigned
        self.robot_failures += failures

        orders = an["orders"]
        fleet = an["fleet"]
        sample = TwinTelemetrySample(
            sim_time_s=round(sim_time, 3),
            robot_positions=positions,
            robot_batteries=batteries,
            active_tasks=int(orders["active"]),
            completed_tasks=int(orders["completed"]),
            failed_tasks=int(orders["failed"]),
            charging_robots=int(fleet["charging_robots"]),
            congestion_events=int(fleet["total_contention_events"]),
            reassignments=self.reassignment_events,
            robot_failures=self.robot_failures,
        )
        self.samples.append(sample)
        return sample


def _count_events(events: list[ReassignmentEvent]) -> tuple[int, int]:
    """Return the number of reassigned tasks and of robots that became unavailable."""
    kinds = [ev.event_type for ev in events]
    return kinds.count(EVENT_TASK_REASSIGNED), kinds.count(EVENT_ROBOT_UNAVAILABLE)


def compute_performance_metrics(
    service: Any,
    collector: DigitalTwinCollector | None = None,
    *,
    waiting_tasks: int = 0,
) -> dict[str, Any]:
    """Compute the fleet KPIs from the coordinator, the twin and the collector.

    The caller holds the service lock when the simulation runs in another thread.
    ``waiting_tasks`` are tasks that wait since the start and are not yet with the coordinator.
    Distance needs a collector that saw every step; without one it is ``None``, not zero.
    """
    coord = service.coordinator
    an = coord.analytics()
    orders = an["orders"]
    fleet = an["fleet"]
    robots = an["robots"]
    window_s = max(0.0, float(an.get("window_s", 0.0)))

    total_orders = int(orders["total"]) + waiting_tasks
    completed = int(orders["completed"])
    failed = int(orders["failed"]) + int(orders["rejected"])
    pending = int(orders["pending"]) + waiting_tasks
    completion_rate = round((completed / total_orders) * 100.0, 2) if total_orders > 0 else 0.0

    # The twin's energy model is the one the dashboard shows, idle power included.
    energies: dict[str, float] = {
        str(rc["robot_id"]): float(rc["energy_wh"])
        for rc in service.twin.v2_analytics()["robot_comparison"]
    }
    distances = collector.robot_distance_m if collector else None

    robot_count = max(1, len(robots))
    total_distance = None if distances is None else round(sum(distances.values()), 3)
    avg_distance = None if total_distance is None else round(total_distance / robot_count, 3)
    total_energy = round(sum(energies.values()), 3)
    avg_energy = round(total_energy / robot_count, 3)

    total_busy_s = round(sum(float(r.get("busy_s", 0.0)) for r in robots.values()), 3)
    total_charging_s = round(sum(float(r.get("charging_s", 0.0)) for r in robots.values()), 3)
    total_idle_s = round(
        sum(
            max(0.0, window_s - float(r.get("busy_s", 0.0)) - float(r.get("charging_s", 0.0)))
            for r in robots.values()
        ),
        3,
    )

    per_robot: list[dict[str, Any]] = []
    for rid, rdata in sorted(robots.items()):
        busy_s = float(rdata.get("busy_s", 0.0))
        chg_s = float(rdata.get("charging_s", 0.0))
        idle_s = max(0.0, window_s - busy_s - chg_s)
        per_robot.append(
            {
                "robot_id": rid,
                "utilization_pct": float(rdata.get("utilization_pct", 0.0)),
                "orders_completed": int(rdata.get("orders_completed", 0)),
                "distance_m": None if distances is None else round(distances.get(rid, 0.0), 3),
                "energy_wh": round(energies.get(rid, 0.0), 3),
                "busy_s": round(busy_s, 3),
                "idle_s": round(idle_s, 3),
                "charging_s": round(chg_s, 3),
                "charge_cycles": int(rdata.get("charge_cycles", 0)),
                "battery_pct": round(float(rdata.get("battery", 0.0)) * 100.0, 1),
            }
        )

    # The coordinator's average covers started and pending orders, not rejected ones.
    waited = sum(o.started_at is not None or o.state is OrderState.PENDING for o in coord.orders)
    waits = float(orders["avg_queue_wait_s"]) * waited + window_s * waiting_tasks
    avg_queue_wait = round(waits / max(1, waited + waiting_tasks), 3)
    if collector is None:
        reassigned, robot_failures = _count_events(coord.reassignment_events)
    else:
        reassigned, robot_failures = collector.reassignment_events, collector.robot_failures

    return {
        "sim_duration_s": round(window_s, 3),
        "robot_count": len(robots),
        "total_tasks": total_orders,
        "tasks_completed": completed,
        "task_completion_rate_pct": completion_rate,
        "avg_task_completion_time_s": float(orders["avg_cycle_time_s"]),
        "max_task_completion_time_s": float(orders["max_cycle_time_s"]),
        "robot_utilization_pct": float(fleet["utilization_pct"]),
        "avg_travel_distance_m": avg_distance,
        "total_travel_distance_m": total_distance,
        "fleet_throughput_per_hr": float(orders["completed_per_hour"]),
        "robot_idle_time_s": total_idle_s,
        "robot_busy_time_s": total_busy_s,
        "charging_time_s": total_charging_s,
        "total_energy_wh": total_energy,
        "avg_energy_wh": avg_energy,
        "failed_or_delayed_tasks": failed + pending,
        "failed_tasks": failed,
        "delayed_or_pending_tasks": pending,
        "congestion_events": int(fleet["total_contention_events"]),
        "waiting_time_s": float(fleet["total_wait_s"]),
        "avg_queue_wait_s": avg_queue_wait,
        "active_deadlocks": int(fleet["active_deadlocks"]),
        "reassignment_events": reassigned,
        "robot_failures": robot_failures,
        "charging_stations": coord.charging_snapshot()["stations"],
        "robots": per_robot,
        "raw_bottlenecks": an["bottlenecks"],
    }


def detect_bottlenecks(
    metrics: dict[str, Any],
    thresholds: BottleneckThresholdConfig | None = None,
) -> list[dict[str, Any]]:
    """Rule-based bottleneck detector returning understandable explanations and improvements."""
    cfg = thresholds or BottleneckThresholdConfig()
    findings: list[dict[str, Any]] = []
    raw_bn = metrics.get("raw_bottlenecks") or {}

    # 1. Frequently congested warehouse areas (nodes and edges)
    areas = [(str(n["node_id"]), str(n.get("node_type", "node")), n) for n in raw_bn.get("nodes", [])[:10]]
    areas += [(str(e["edge_id"]), "lane", e) for e in raw_bn.get("edges", [])[:10]]
    for area_id, area_type, node in areas:
        ev_cnt = int(node.get("wait_events", 0))
        wait_s = float(node.get("wait_time_s", 0.0))
        if ev_cnt >= cfg.congestion_wait_events_min or wait_s >= cfg.congestion_wait_time_s_min:
            findings.append(
                {
                    "kind": "congested_area",
                    "severity": "high" if wait_s >= cfg.congestion_wait_time_s_min * 2 else "medium",
                    "target": area_id,
                    "metric_value": round(wait_s, 2),
                    "threshold": cfg.congestion_wait_time_s_min,
                    "explanation": f"Area `{area_id}` ({area_type}) experienced {ev_cnt} wait event(s) totaling {wait_s:.1f}s.",
                    "improvement": "Enable congestion-aware routing, widen single-lane corridors, or stagger dispatch.",
                }
            )

    # 2. Underutilized & 3. Overloaded robots
    robots = metrics.get("robots", [])
    mean_orders = (sum(int(r["orders_completed"]) for r in robots) / len(robots)) if robots else 0.0
    sim_dur = float(metrics.get("sim_duration_s", 0.0))
    for r in robots:
        rid = str(r["robot_id"])
        util = float(r["utilization_pct"])
        done = int(r["orders_completed"])
        if sim_dur >= 5.0 and util <= cfg.underutilized_pct_max:
            findings.append(
                {
                    "kind": "underutilized_robot",
                    "severity": "low",
                    "target": rid,
                    "metric_value": util,
                    "threshold": cfg.underutilized_pct_max,
                    "explanation": f"Robot `{rid}` had only {util:.1f}% utilization ({done} task(s) completed).",
                    "improvement": "Rebalance spawn locations or reduce idle robots if demand stays low.",
                }
            )
        if util >= cfg.overloaded_pct_min or (mean_orders >= 2.0 and done >= mean_orders * cfg.overloaded_share_ratio):
            findings.append(
                {
                    "kind": "overloaded_robot",
                    "severity": "medium",
                    "target": rid,
                    "metric_value": util,
                    "threshold": cfg.overloaded_pct_min,
                    "explanation": f"Robot `{rid}` carried disproportionate workload ({util:.1f}% utilization, {done} tasks vs {mean_orders:.1f} fleet avg).",
                    "improvement": "Use workload-weighted task allocation so pending orders spread evenly across AMRs.",
                }
            )

    # 4. Charging station bottlenecks
    total_time = max(1.0, sim_dur * max(1, len(robots)))
    chg_pct = (float(metrics.get("charging_time_s", 0.0)) / total_time) * 100.0
    stations = metrics.get("charging_stations", [])
    queued = sum(int(s.get("queue_length", 0)) for s in stations if isinstance(s, dict))
    if chg_pct >= cfg.charging_time_pct_min or queued > 0:
        findings.append(
            {
                "kind": "charging_bottleneck",
                "severity": "high" if queued >= 2 else "medium",
                "target": "charging_stations",
                "metric_value": round(chg_pct, 1),
                "threshold": cfg.charging_time_pct_min,
                "explanation": f"Fleet spent {chg_pct:.1f}% of total robot-time charging with {queued} robot(s) queued.",
                "improvement": "Add charging stations or tune opportunity-charging thresholds to avoid peak-hour queues.",
            }
        )

    # 5. Long task waiting times
    avg_wait = float(metrics.get("avg_queue_wait_s", 0.0))
    if avg_wait >= cfg.long_queue_wait_s_min:
        findings.append(
            {
                "kind": "long_task_wait",
                "severity": "high" if avg_wait >= cfg.long_queue_wait_s_min * 2 else "medium",
                "target": "task_queue",
                "metric_value": avg_wait,
                "threshold": cfg.long_queue_wait_s_min,
                "explanation": f"Average task queue wait time reached {avg_wait:.1f}s.",
                "improvement": "Increase fleet size, reduce reservation hold windows, or optimize batching.",
            }
        )

    # 6. High task failure rates
    total_tasks = int(metrics.get("total_tasks", 0))
    failed_tasks = int(metrics.get("failed_tasks", 0))
    fail_pct = (failed_tasks / total_tasks) * 100.0 if total_tasks > 0 else 0.0
    if total_tasks > 0 and fail_pct >= cfg.high_failure_rate_pct_min:
        findings.append(
            {
                "kind": "high_failure_rate",
                "severity": "high",
                "target": "order_execution",
                "metric_value": round(fail_pct, 1),
                "threshold": cfg.high_failure_rate_pct_min,
                "explanation": f"Task failure rate is {fail_pct:.1f}% ({failed_tasks}/{total_tasks} tasks failed/rejected).",
                "improvement": "Inspect robot health, blocked corridors, and capability coverage for failing stations.",
            }
        )

    return findings
