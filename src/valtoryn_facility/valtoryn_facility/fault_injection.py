#!/usr/bin/env python3
"""Deterministic simulation-based fault injection and recovery verification harness.

Runs reproducible fault scenarios against the real ``FleetCoordinator``,
``LiveSimController``, ``FaultDetector``, and ``AutonomousRecoveryEngine``
without issuing any unsafe physical robot commands.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator
from .dispatch import OrderRequest, RobotState
from .facility_model import load_facility
from .fault_detector import FaultCategory, FaultDetector, FaultSeverity, FaultThresholds
from .fault_recovery_engine import AutonomousRecoveryEngine, RecoveryPolicy
from .sim import LiveSimController
from .twin_core import DEFAULT_ROBOT_CAPS

DEFAULT_FACILITY = Path(__file__).resolve().parents[3] / "facilities" / "warehouse_ai2.yaml"

FAULT_SCENARIOS = (
    "comms_interruption",
    "navigation_failure",
    "unavailable_during_active_task",
    "battery_depletion",
    "robot_stuck",
    "coordinator_interruption",
    "multi_robot_failure",
)


def _build_stack(robot_count: int = 4) -> tuple[FleetCoordinator, LiveSimController, FaultDetector, AutonomousRecoveryEngine]:
    facility = load_facility(DEFAULT_FACILITY)
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.85,
        )
        for i in range(robot_count)
    }
    coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=1.0, resolve_deadlocks=True)
    detector = FaultDetector(
        FaultThresholds(
            heartbeat_timeout_s=8.0,
            comms_loss_timeout_s=15.0,
            battery_critical_pct=20.0,
            debounce_samples=1,
        )
    )
    engine = AutonomousRecoveryEngine(detector, RecoveryPolicy(max_attempts=3, retry_delay_s=2.0))
    return coord, sim, detector, engine


def _submit_sample_order(coord: FleetCoordinator, order_id: str, pick: str, drop: str, priority: int = 2) -> None:
    coord.submit(
        OrderRequest(
            order_id=order_id,
            idempotency_key=f"fi-{order_id}",
            task_type="move_pallet",
            required_capabilities=("navigation.autonomous", "traffic.route_following"),
            pickup_node=pick,
            dropoff_node=drop,
            priority=priority,
        )
    )


def run_fault_scenario(scenario_id: str) -> dict[str, Any]:
    """Execute one deterministic fault-injection scenario and return observed metrics."""
    if scenario_id not in FAULT_SCENARIOS:
        raise KeyError(f"unknown fault scenario {scenario_id!r}; expected {FAULT_SCENARIOS}")

    coord, sim, detector, engine = _build_stack(4)
    _submit_sample_order(coord, "ord-01", "pick_1", "drop_1", priority=2)
    coord.tick(0.25, t=0.0)
    t_inject = 1.0
    t_detect = 2.0
    t_recover = 8.0

    if scenario_id == "comms_interruption":
        coord.last_heartbeat["amr_01"] = -25.0
        faults = detector.scan_coordinator(coord, t_detect)
        for flt in faults:
            flt.injected_at = t_inject
            engine.handle_fault(coord, flt, t_detect)
        # First attempt fails while comms still down; second succeeds after restore.
        engine.attempt_recovery(coord, "amr_01", t_detect + 1.0, comms_ok=False, health_ok=True, position_confirmed=True)
        outcome = engine.attempt_recovery(coord, "amr_01", t_recover, comms_ok=True, health_ok=True, position_confirmed=True)

    elif scenario_id == "navigation_failure":
        flt = detector.record_explicit_fault(
            "amr_01", FaultCategory.NAVIGATION_FAILURE, FaultSeverity.HIGH, t_detect,
            robot_state=coord.robot_lifecycle_state("amr_01").value,
            task_id="ord-01", detail="injected Nav2 abort", injected_at=t_inject,
        )
        engine.handle_fault(coord, flt, t_detect)
        outcome = engine.attempt_recovery(coord, "amr_01", t_recover, health_ok=True, comms_ok=True, position_confirmed=True)

    elif scenario_id == "unavailable_during_active_task":
        active = coord.active_order("amr_01")
        tid = active.order_id if active else "ord-01"
        target = "amr_01" if active else next((r for r in coord.robots if coord.active_order(r)), "amr_01")
        flt = detector.record_explicit_fault(
            target, FaultCategory.HEARTBEAT_TIMEOUT, FaultSeverity.HIGH, t_detect,
            robot_state=coord.robot_lifecycle_state(target).value,
            task_id=tid, detail="robot dropped mid-task", injected_at=t_inject,
        )
        engine.handle_fault(coord, flt, t_detect)
        outcome = engine.attempt_recovery(coord, target, t_recover, health_ok=True, comms_ok=True, position_confirmed=True)

    elif scenario_id == "battery_depletion":
        coord.robots["amr_02"].battery = 0.12
        faults = detector.scan_coordinator(coord, t_detect)
        for flt in faults:
            engine.handle_fault(coord, flt, t_detect)
        # Attempt fails while battery still critical, succeeds after simulated charge.
        engine.attempt_recovery(coord, "amr_02", t_detect + 1.0, health_ok=True, comms_ok=True, position_confirmed=True)
        coord.robots["amr_02"].battery = 0.80
        outcome = engine.attempt_recovery(coord, "amr_02", t_recover, health_ok=True, comms_ok=True, position_confirmed=True)

    elif scenario_id == "robot_stuck":
        flt = detector.record_explicit_fault(
            "amr_01", FaultCategory.ROBOT_STUCK, FaultSeverity.HIGH, t_detect,
            robot_state=coord.robot_lifecycle_state("amr_01").value,
            detail="no displacement for 15s", injected_at=t_inject,
        )
        engine.handle_fault(coord, flt, t_detect)
        outcome = engine.attempt_recovery(coord, "amr_01", t_recover, health_ok=True, comms_ok=True, position_confirmed=True)

    elif scenario_id == "coordinator_interruption":
        faults = detector.scan_coordinator(coord, 40.0, last_coordinator_tick_t=0.0)
        for flt in faults:
            engine.handle_fault(coord, flt, 40.0)
        outcome = engine.attempt_recovery(coord, "coordinator", 45.0, health_ok=True, comms_ok=True, position_confirmed=True)

    else:  # multi_robot_failure
        _submit_sample_order(coord, "ord-02", "pick_2", "drop_2", priority=3)
        coord.tick(0.25, t=0.5)
        for rid in ("amr_01", "amr_02"):
            flt = detector.record_explicit_fault(
                rid, FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, t_detect,
                robot_state=coord.robot_lifecycle_state(rid).value,
                detail="simultaneous comms drop", injected_at=t_inject,
            )
            engine.handle_fault(coord, flt, t_detect)
        r1 = engine.attempt_recovery(coord, "amr_01", t_recover, health_ok=True, comms_ok=True, position_confirmed=True)
        r2 = engine.attempt_recovery(coord, "amr_02", t_recover, health_ok=True, comms_ok=True, position_confirmed=True)
        outcome = {"amr_01": r1, "amr_02": r2}

    del sim
    unavailable_count = sum(1 for r in coord.robots if coord.robot_lifecycle_state(r).value in ("UNAVAILABLE", "DEGRADED"))
    return {
        "scenario": scenario_id,
        "evidence": "simulated",
        "outcome": outcome,
        "snapshot": engine.snapshot(total_robots=len(coord.robots), unavailable_robots=unavailable_count),
    }


def run_all_fault_scenarios() -> list[dict[str, Any]]:
    return [run_fault_scenario(s) for s in FAULT_SCENARIOS]
