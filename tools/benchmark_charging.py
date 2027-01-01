#!/usr/bin/env python3
"""Deterministic multi-robot battery & charging simulation scenario.

Runs 4 AMRs on ``warehouse_ai2.yaml`` with only 2 active charging bays so
robots drain while hauling orders, request charging, queue behind occupied
stations, recharge, fail over on a simulated bay fault, and return to work.
Software simulation only — not physical robot or BMS evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from valtoryn_facility.battery_energy import BatteryConfig
from valtoryn_facility.charging_scheduler import ChargingSchedulerConfig
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import FleetSimulator
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES

REPO = Path(__file__).resolve().parents[1]


def run_scenario(*, robots_n: int = 4, stations_n: int = 2, orders_n: int = 8) -> dict:
    facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")
    caps = {
        name: Capability(name=name, kind="behavior", verified=True, verification_ref="sim:charging")
        for name in MOVE_CAPABILITIES
    }
    picks = [n for n in sorted(facility.nodes) if n.startswith("pick_")]
    drops = [n for n in sorted(facility.nodes) if n.startswith("drop_")]
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            capabilities=dict(caps),
            at_node=picks[i % len(picks)],
            battery=0.34 if i < 2 else 0.44,
        )
        for i in range(robots_n)
    }
    coord = FleetCoordinator(
        facility,
        robots,
        battery_config=BatteryConfig(
            battery_range_m=160.0,
            low_threshold=0.30,
            critical_threshold=0.12,
            charge_resume=0.82,
            emergency_reserve=0.08,
            enforce_energy_checks=True,
        ),
        charging_config=ChargingSchedulerConfig(
            max_stations=stations_n,
            reservation_ttl_s=120.0,
            default_charge_rate=0.025,
        ),
        charge_threshold=0.30,
        charge_resume=0.82,
        charge_rate=0.025,
    )
    for i in range(orders_n):
        oid = f"chg-{i + 1:02d}"
        coord.submit(
            OrderRequest(
                order_id=oid,
                idempotency_key=f"k-{oid}",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPABILITIES,
                pickup_node=picks[i % len(picks)],
                dropoff_node=drops[i % len(drops)],
                priority=1 if i % 4 == 0 else 0,
            ),
            t=float(i * 2),
        )
    sim = FleetSimulator(coord, dt=0.5)
    report = sim.run(max_seconds=450.0)
    snap = coord.charging_snapshot(sim.time)
    return {
        "disclaimer": "Deterministic software simulation; not physical hardware or BMS validation.",
        "robots": robots_n,
        "stations_configured": stations_n,
        "orders_submitted": orders_n,
        "orders_completed": sum(1 for o in report["orders"] if o["state"] == "COMPLETED"),
        "converged": report["converged"],
        "violations": report["violations"],
        "sim_time_s": report["sim_time"],
        "sessions_completed": sum(s["sessions_completed"] for s in snap["stations"]),
        "events_count": len(snap["events"]),
        "final_batteries": {r["robot_id"]: r["battery_pct"] for r in snap["robots"]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPO / "generated" / "charging_benchmark.json")
    args = parser.parse_args()
    result = run_scenario()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["converged"] and not result["violations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
