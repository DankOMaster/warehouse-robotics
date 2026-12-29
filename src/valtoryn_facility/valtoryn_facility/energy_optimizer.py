"""Fleet-wide energy optimization and analytics snapshot builder.

Aggregates energy consumption, charging station utilization, queue wait times,
energy per completed task, and charging distribution using deterministic,
explainable metrics from live coordinator state.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def compute_fleet_energy_analytics(
    *,
    robots_view: Sequence[Mapping[str, Any]],
    stations_view: Sequence[Mapping[str, Any]],
    orders_completed: int,
    nominal_capacity_wh: float = 1200.0,
    sim_time_s: float = 0.0,
    total_charging_time_s: float = 0.0,
    queue_wait_times_s: Sequence[float] = (),
    unnecessary_charge_trips: int = 0,
    telemetry_source: str = "SIMULATED",
    decision_history: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Compute fleet-wide energy KPIs from live telemetry without mock values."""
    total_consumed_soc = sum(float(r.get("energy_consumed_soc", 0.0)) for r in robots_view)
    total_charged_soc = sum(float(r.get("energy_charged_soc", 0.0)) for r in robots_view)
    total_consumed_wh = total_consumed_soc * nominal_capacity_wh
    total_charged_wh = total_charged_soc * nominal_capacity_wh
    energy_per_task_wh = (
        total_consumed_wh / orders_completed if orders_completed > 0 else 0.0
    )

    valid_socs = [
        float(r["soc"]) for r in robots_view if r.get("soc") is not None and r.get("valid", True)
    ]
    avg_soc_pct = (sum(valid_socs) / len(valid_socs) * 100.0) if valid_socs else None
    min_soc_pct = (min(valid_socs) * 100.0) if valid_socs else None

    station_count = len(stations_view)
    busy_stations = sum(
        1 for s in stations_view if s.get("status") in ("OCCUPIED", "RESERVED")
    )
    healthy_stations = sum(
        1 for s in stations_view if s.get("status") not in ("FAULTED", "OFFLINE")
    )
    occupancy_pct = (busy_stations / station_count * 100.0) if station_count > 0 else 0.0
    total_capacity_s = max(1e-6, healthy_stations * max(1.0, sim_time_s))
    utilization_pct = min(100.0, (total_charging_time_s / total_capacity_s) * 100.0) if sim_time_s > 0 else occupancy_pct

    total_sessions = sum(int(s.get("sessions_completed", 0)) for s in stations_view)
    avg_queue_wait_s = (
        sum(queue_wait_times_s) / len(queue_wait_times_s) if queue_wait_times_s else 0.0
    )
    max_queue_wait_s = max(queue_wait_times_s) if queue_wait_times_s else 0.0

    robot_count = len(robots_view)
    charging_now = sum(1 for r in robots_view if r.get("charge_state") == "CHARGING")
    fleet_availability_pct = (
        ((robot_count - charging_now) / robot_count * 100.0) if robot_count > 0 else 0.0
    )

    return {
        "telemetry_source": telemetry_source,
        "nominal_capacity_wh": round(nominal_capacity_wh, 1),
        "total_energy_consumed_wh": round(total_consumed_wh, 2),
        "total_energy_charged_wh": round(total_charged_wh, 2),
        "energy_per_completed_task_wh": round(energy_per_task_wh, 2),
        "orders_completed": int(orders_completed),
        "avg_fleet_soc_pct": None if avg_soc_pct is None else round(avg_soc_pct, 1),
        "min_fleet_soc_pct": None if min_soc_pct is None else round(min_soc_pct, 1),
        "station_occupancy_pct": round(occupancy_pct, 1),
        "station_utilization_pct": round(utilization_pct, 1),
        "total_sessions_completed": total_sessions,
        "avg_queue_wait_s": round(avg_queue_wait_s, 2),
        "max_queue_wait_s": round(max_queue_wait_s, 2),
        "fleet_availability_pct": round(fleet_availability_pct, 1),
        "unnecessary_charge_trips": int(unnecessary_charge_trips),
        "recent_decisions": list(decision_history[-15:]),
    }


def optimize_charging_distribution(
    robots: Sequence[Mapping[str, Any]],
    stations: Sequence[Mapping[str, Any]],
    *,
    max_concurrent: int | None = None,
) -> dict[str, Any]:
    """Recommend a balanced fleet charging schedule across healthy stations.

    Explainable greedy assignment: orders needy robots by urgency (critical,
    lowest SoC) and assigns them to healthy stations minimizing projected queue
    depth and energy balance.
    """
    healthy = [s for s in stations if s.get("status") not in ("FAULTED", "OFFLINE")]
    needy = [
        r for r in robots
        if r.get("valid", True)
        and r.get("soc") is not None
        and r.get("charge_state") in ("LOW_BATTERY", "CRITICAL_BATTERY")
    ]
    needy.sort(
        key=lambda r: (
            0 if r.get("charge_state") == "CRITICAL_BATTERY" else 1,
            float(r["soc"]),
            str(r.get("robot_id", "")),
        )
    )
    cap = len(healthy) if max_concurrent is None else max(0, int(max_concurrent))
    load: dict[str, int] = {
        str(s["station_id"]): int(s.get("queue_length", 0))
        + (0 if s.get("status") == "AVAILABLE" else 1)
        for s in healthy
    }
    plan: list[dict[str, Any]] = []
    deferred: list[str] = []
    for idx, robot in enumerate(needy):
        rid = str(robot["robot_id"])
        if not healthy or (idx >= cap and robot.get("charge_state") != "CRITICAL_BATTERY"):
            deferred.append(rid)
            continue
        best_sid = min(sorted(load), key=lambda sid: (load[sid], sid))
        load[best_sid] += 1
        plan.append(
            {
                "robot_id": rid,
                "station_id": best_sid,
                "priority": "URGENT" if robot.get("charge_state") == "CRITICAL_BATTERY" else "NORMAL",
                "soc_pct": round(float(robot["soc"]) * 100.0, 1),
            }
        )
    return {
        "healthy_stations": len(healthy),
        "assignments": plan,
        "deferred_robots": deferred,
    }
