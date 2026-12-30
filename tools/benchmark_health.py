#!/usr/bin/env python3
"""Deterministic synthetic benchmark for predictive fleet health & maintenance.

Measures:
- Health scoring latency (us)
- Anomaly detection latency (us)
- Ground-truth false-positive rate (FPR) and false-negative rate (FNR)
- Maintenance alert accuracy (%)
- Fleet robot availability (%) and task completion impact comparing baseline
  dispatch against health-aware fleet allocation.

All signals are synthetic/simulated; results are NOT physical hardware evidence.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.health_engine import FleetHealthEngine, HealthPolicyConfig
from valtoryn_facility.health_scoring import HealthStatus
from valtoryn_facility.health_telemetry import RobotHealthSample
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES

REPO = Path(__file__).resolve().parents[1]


def _build_four_robots(facility) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="behavior", verified=True, verification_ref="sim:bench")
        for name in MOVE_CAPABILITIES
    }
    picks = [n for n in sorted(facility.nodes) if n.startswith("pick_")]
    return {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            capabilities=dict(caps),
            at_node=picks[i % len(picks)],
            battery=0.90,
        )
        for i in range(4)
    }


def _nominal(rid: str, t: float) -> RobotHealthSample:
    return RobotHealthSample(
        robot_id=rid,
        timestamp=t,
        battery_voltage_v=25.0,
        battery_pct=88.0 - (t % 20) * 0.05,
        charging_cycles=100.0,
        motor_temp_c=37.0 + (t % 5) * 0.3,
        motor_current_a=5.0,
        cpu_utilization_pct=34.0,
        memory_utilization_pct=42.0,
        nav_failure_count=0,
        localization_quality=0.94,
        sensor_status="OK",
        comm_latency_ms=32.0 + (t % 7),
        uptime_s=1000.0 + t,
        data_origin="simulated",
        is_simulated=True,
    )


def evaluate_detection(samples: int = 120) -> dict[str, Any]:
    engine = FleetHealthEngine()
    tp = fp = tn = fn = 0
    score_us: list[float] = []
    anom_us: list[float] = []

    for i in range(samples):
        rid = f"amr_{(i % 4) + 1:02d}"
        t = float(i * 5)
        is_fault = (i % 6 == 5)
        if is_fault:
            mode = (i // 6) % 4
            if mode == 0:
                s = RobotHealthSample(
                    robot_id=rid, timestamp=t, battery_pct=20.0, motor_temp_c=77.0,
                    nav_failure_count=1, sensor_status="OK", comm_latency_ms=35.0,
                    data_origin="simulated", is_simulated=True,
                )
            elif mode == 1:
                s = RobotHealthSample(
                    robot_id=rid, timestamp=t, battery_pct=70.0, motor_temp_c=40.0,
                    nav_failure_count=5, sensor_status="OK", comm_latency_ms=40.0,
                    data_origin="simulated", is_simulated=True,
                )
            elif mode == 2:
                s = RobotHealthSample(
                    robot_id=rid, timestamp=t, battery_pct=70.0, motor_temp_c=41.0,
                    nav_failure_count=0, sensor_status="ERROR", localization_quality=0.30,
                    comm_latency_ms=45.0, data_origin="simulated", is_simulated=True,
                )
            else:
                s = RobotHealthSample(
                    robot_id=rid, timestamp=t, battery_pct=75.0, motor_temp_c=42.0,
                    nav_failure_count=0, sensor_status="OK", comm_latency_ms=1400.0,
                    data_origin="simulated", is_simulated=True,
                )
        else:
            s = _nominal(rid, t)

        t0 = time.perf_counter()
        res = engine.ingest(s)
        _ = (time.perf_counter() - t0) * 1e6
        predicted = bool(res["anomalies"])
        if is_fault and predicted:
            tp += 1
        elif is_fault and not predicted:
            fn += 1
        elif not is_fault and predicted:
            fp += 1
        else:
            tn += 1

    score_us = list(engine._scoring_latencies_us)
    anom_us = list(engine._anomaly_latencies_us)
    fpr = fp / max(1, fp + tn)
    fnr = fn / max(1, fn + tp)
    acc = (tp + tn) / max(1, tp + tn + fp + fn)
    return {
        "samples": samples,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "alert_accuracy_pct": round(acc * 100.0, 2),
        "avg_scoring_latency_us": round(sum(score_us) / max(1, len(score_us)), 2),
        "avg_anomaly_latency_us": round(sum(anom_us) / max(1, len(anom_us)), 2),
    }


def compare_allocation(orders: int = 12, *, health_aware: bool) -> dict[str, Any]:
    facility = load_facility()
    robots = _build_four_robots(facility)
    policy = HealthPolicyConfig(
        health_aware_selection=health_aware,
        allow_degraded_dispatch=not health_aware,
    )
    coord = FleetCoordinator(facility, robots, health_policy=policy)
    rids = sorted(robots)
    unhealthy_rid = rids[0]
    degraded_rid = rids[1] if len(rids) > 1 else rids[0]

    # Seed telemetry: one critical, one degraded, rest healthy.
    if health_aware:
        coord.record_health_telemetry(
            RobotHealthSample(
                robot_id=unhealthy_rid, timestamp=0.0, battery_pct=12.0,
                motor_temp_c=79.0, nav_failure_count=6, sensor_status="ERROR",
                data_origin="simulated", is_simulated=True,
            )
        )
        coord.record_health_telemetry(
            RobotHealthSample(
                robot_id=degraded_rid, timestamp=0.0, battery_pct=30.0,
                motor_temp_c=65.0, localization_quality=0.52, sensor_status="DEGRADED",
                data_origin="simulated", is_simulated=True,
            )
        )
        for rid in rids[2:]:
            coord.record_health_telemetry(_nominal(rid, 0.0))

    picks = [n for n in sorted(facility.nodes) if n.startswith("pick_")]
    drops = [n for n in sorted(facility.nodes) if n.startswith("drop_")]
    assigned_unhealthy = 0
    completed = 0
    t = 1.0
    for i in range(orders):
        oid = f"ord-{i:03d}"
        req = OrderRequest(
            order_id=oid,
            idempotency_key=f"k-{oid}",
            task_type="move_pallet",
            required_capabilities=MOVE_CAPABILITIES,
            pickup_node=picks[i % len(picks)],
            dropoff_node=drops[i % len(drops)],
        )
        coord.submit(req, t=t)
        started = coord.assign_pending(t=t)
        for order in started:
            if order.robot_id in (unhealthy_rid, degraded_rid):
                assigned_unhealthy += 1
            # Simulate baseline fault failure when critical robot is given work.
            if not health_aware and order.robot_id == unhealthy_rid:
                coord.report_outcome(order.order_id, confirmed=False, t=t + 2.0)
            else:
                coord.report_outcome(order.order_id, confirmed=True, t=t + 2.0)
                completed += 1
        t += 5.0

    avail_count = sum(
        1 for rid in rids
        if coord.health_engine.robot_status(rid) not in (HealthStatus.CRITICAL,)
    )
    return {
        "mode": "health_aware" if health_aware else "baseline",
        "orders_submitted": orders,
        "orders_completed": completed,
        "completion_rate_pct": round(100.0 * completed / max(1, orders), 2),
        "assigned_to_unhealthy_or_degraded": assigned_unhealthy,
        "robot_availability_pct": round(100.0 * avail_count / max(1, len(rids)), 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=120)
    parser.add_argument("--orders", type=int, default=12)
    parser.add_argument("--output", type=Path, default=REPO / "generated" / "health_benchmark.json")
    args = parser.parse_args()

    detection = evaluate_detection(args.samples)
    aware = compare_allocation(args.orders, health_aware=True)
    report = {
        "disclaimer": "Synthetic deterministic benchmark; simulated signals only, not hardware validation.",
        "detection": detection,
        "allocation_baseline": compare_allocation(args.orders, health_aware=False),
        "allocation_health_aware": aware,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    ok = (
        detection["fn"] == 0
        and detection["fp"] == 0
        and aware["assigned_to_unhealthy_or_degraded"] == 0
        and aware["orders_completed"] == args.orders
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
