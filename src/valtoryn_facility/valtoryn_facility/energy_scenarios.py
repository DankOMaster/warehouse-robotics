"""Reproducible battery, charging, and energy optimization simulation scenarios."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .battery_energy import BatteryConfig
from .battery_profiles import (
    BatteryProfileRegistry,
    compute_cc_cv_charge_step,
    estimate_charge_time_s,
    estimate_remaining_runtime_s,
    evaluate_partial_charge_target,
)
from .charging_scheduler import ChargingSchedulerConfig, QueuePolicy
from .coordinator import FleetCoordinator
from .dispatch import OrderRequest, RobotState
from .facility_model import load_facility
from .twin_core import DEFAULT_ROBOT_CAPS

DEFAULT_FACILITY = Path(__file__).resolve().parents[3] / "facilities" / "warehouse_ai2.yaml"

ENERGY_SCENARIOS = (
    "low_battery_during_mission",
    "mission_energy_infeasible",
    "competing_for_charging_stations",
    "charging_station_unavailable",
    "waiting_in_charging_queue",
    "charging_interrupted_during_mission",
    "robot_returning_from_charging",
    "charging_congestion",
    "fleet_high_workload",
    "different_robot_battery_profiles",
    "energy_aware_task_reassignment",
)


def _make_coord(socs: list[float], *, enforce_energy: bool = True) -> FleetCoordinator:
    facility = load_facility(DEFAULT_FACILITY)
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=socs[i],
        )
        for i in range(len(socs))
    }
    b_cfg = BatteryConfig(
        critical_threshold=0.15,
        low_threshold=0.25,
        charge_resume=0.80,
        battery_range_m=160.0,
        enforce_energy_checks=enforce_energy,
        allow_emergency_reassignment=True,
    )
    c_cfg = ChargingSchedulerConfig(queue_policy=QueuePolicy.URGENCY, starvation_age_s=30.0)
    return FleetCoordinator(
        facility,
        robots,
        avoid_occupied_nodes=False,
        battery_config=b_cfg,
        charging_config=c_cfg,
    )


def run_energy_scenario(scenario_id: str, *, seed: int = 42) -> dict[str, Any]:
    """Execute one deterministic battery/charging simulation scenario."""
    if scenario_id not in ENERGY_SCENARIOS:
        raise KeyError(
            f"unknown energy scenario {scenario_id!r}; expected {ENERGY_SCENARIOS}"
        )

    if scenario_id == "low_battery_during_mission":
        coord = _make_coord([0.20, 0.90, 0.90, 0.90])
        coord.submit(
            OrderRequest(
                order_id="e-low-1", idempotency_key="e-low-k1", task_type="move_pallet",
                required_capabilities=("navigation.autonomous", "traffic.route_following"),
                pickup_node="pick_1", dropoff_node="drop_1", priority=3,
            )
        )
        coord.assign_pending(t=0.0)
        owner = next((r for r in coord.robots if coord.active_order(r) is not None), "")
        result: dict[str, Any] = {
            "assigned_to": owner,
            "low_battery_skipped": owner != "amr_01",
        }

    elif scenario_id == "mission_energy_infeasible":
        coord = _make_coord([0.08, 0.09])
        coord.submit(
            OrderRequest(
                order_id="e-inf-1", idempotency_key="e-inf-k1", task_type="move_pallet",
                required_capabilities=("navigation.autonomous", "traffic.route_following"),
                pickup_node="pick_1", dropoff_node="drop_1", priority=2,
            )
        )
        started = coord.assign_pending(t=0.0)
        result = {"dispatched": len(started), "kept_pending": len(started) == 0}

    elif scenario_id == "competing_for_charging_stations":
        coord = _make_coord([0.14, 0.16, 0.18, 0.20])
        coord.evaluate_charging_and_energy(t=0.0)
        snap = coord.charging_scheduler.snapshot()
        result = {
            "stations": len(snap["stations"]),
            "active_charge_tasks": len(coord.charge_tasks),
            "queued_robots": sum(len(s.get("queue", [])) for s in snap["stations"]),
        }

    elif scenario_id == "charging_station_unavailable":
        coord = _make_coord([0.14, 0.18, 0.85, 0.85])
        coord.evaluate_charging_and_energy(t=0.0)
        stations = sorted(coord.charging_scheduler.stations)
        coord.fail_charging_station(stations[0], 1.0, reason="simulated relay fault")
        failed = coord.charging_scheduler.stations[stations[0]].status.value
        coord.recover_charging_station(stations[0], 5.0)
        recovered = coord.charging_scheduler.stations[stations[0]].status.value
        result = {"failed_status": failed, "recovered_status": recovered}

    elif scenario_id == "waiting_in_charging_queue":
        coord = _make_coord([0.12, 0.14, 0.16, 0.18])
        sched = coord.charging_scheduler
        stations = sorted(sched.stations)
        for idx, rid in enumerate(("amr_01", "amr_02", "amr_03", "amr_04")):
            sched.enqueue_robot(rid, float(idx), 0.12 + idx * 0.02, priority=1 + idx, station_id=stations[0])
        q_len = len(sched.stations[stations[0]].queue)
        result = {"station": stations[0], "queue_length": q_len}

    elif scenario_id == "charging_interrupted_during_mission":
        soc_after = compute_cc_cv_charge_step(0.45, 10.0, nominal_rate_per_s=0.008)
        eta_full = estimate_charge_time_s(soc_after, 1.0, nominal_rate_per_s=0.008)
        result = {
            "soc_after_10s": round(soc_after, 4),
            "not_instant_100": soc_after < 1.0,
            "remaining_eta_s": eta_full,
        }

    elif scenario_id == "robot_returning_from_charging":
        soc = 0.72
        for _ in range(30):
            soc = compute_cc_cv_charge_step(soc, 2.0, nominal_rate_per_s=0.008, taper_start_soc=0.80)
        result = {
            "final_soc": round(soc, 4),
            "reached_resume": soc >= 0.80,
            "within_bounds": 0.0 <= soc <= 1.0,
        }

    elif scenario_id == "charging_congestion":
        target = evaluate_partial_charge_target(0.22, 0.45, resume_soc=0.80, min_buffer=0.05)
        result = {"needs_charge": target["needs_charge"], "target_soc": target["target_soc"]}

    elif scenario_id == "fleet_high_workload":
        coord = _make_coord([0.85, 0.82, 0.78, 0.90])
        for i in range(4):
            coord.submit(
                OrderRequest(
                    order_id=f"hw-{i:02d}", idempotency_key=f"hw-k-{i:02d}", task_type="move_pallet",
                    required_capabilities=("navigation.autonomous", "traffic.route_following"),
                    pickup_node="pick_1" if i % 2 == 0 else "pick_2",
                    dropoff_node="drop_1" if i % 2 == 0 else "drop_2",
                    priority=(i % 3) + 1,
                )
            )
        coord.assign_pending(t=0.0)
        analytics = coord.charging_snapshot(1.0)["energy_analytics"]
        result = {
            "avg_soc": analytics["avg_fleet_soc_pct"],
            "fleet_availability_pct": analytics["fleet_availability_pct"],
        }

    elif scenario_id == "different_robot_battery_profiles":
        reg = BatteryProfileRegistry()
        reg.assign_robot("amr_01", "standard_amr")
        reg.assign_robot("amr_02", "heavy_deck_amr")
        reg.assign_robot("amr_03", "compact_runner")
        rt_std = estimate_remaining_runtime_s(0.60, reg.for_robot("amr_01"))
        rt_heavy = estimate_remaining_runtime_s(0.60, reg.for_robot("amr_02"), carrying=True)
        rt_compact = estimate_remaining_runtime_s(0.60, reg.for_robot("amr_03"))
        result = {
            "standard_runtime_s": rt_std,
            "heavy_loaded_runtime_s": rt_heavy,
            "compact_runtime_s": rt_compact,
            "profiles_distinct": len({rt_std, rt_heavy, rt_compact}) == 3,
        }

    else:  # energy_aware_task_reassignment
        coord = _make_coord([0.90, 0.90, 0.90, 0.90])
        coord.submit(
            OrderRequest(
                order_id="er-1", idempotency_key="er-k1", task_type="move_pallet",
                required_capabilities=("navigation.autonomous", "traffic.route_following"),
                pickup_node="pick_1", dropoff_node="drop_1", priority=3,
            )
        )
        coord.assign_pending(t=0.0)
        owner = next((r for r in coord.robots if coord.active_order(r) is not None), "amr_01")
        coord.mark_robot_unavailable(owner, "LOW_BATTERY_EMERGENCY", 1.0, release_reservations="all")
        new_owner = next((r for r in coord.robots if coord.active_order(r) is not None), "")
        result = {
            "original_robot": owner,
            "replacement_robot": new_owner,
            "reassigned": bool(new_owner and new_owner != owner),
        }

    return {
        "scenario": scenario_id,
        "seed": seed,
        "evidence": "simulated",
        "result": result,
    }


def run_all_energy_scenarios(*, seed: int = 42) -> list[dict[str, Any]]:
    return [run_energy_scenario(s, seed=seed) for s in ENERGY_SCENARIOS]
