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
from .mission_checkpoint import MissionStage
from .recovery_policies import RecoveryPolicyConfig, RecoveryStrategy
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


EXTENDED_FAULT_SCENARIOS = (
    "disconnect_during_navigation",
    "fail_during_delivery",
    "stuck_in_corridor",
    "fail_after_pickup_before_delivery",
    "replacement_becomes_unavailable",
    "all_candidates_unavailable",
    "recovery_timeout",
    "delayed_heartbeat_after_failure",
    "simultaneous_dual_robot_failure",
    "duplicate_failure_event",
)


def _find_active_robot(coord: FleetCoordinator, fallback: str = "amr_01") -> str:
    for rid in sorted(coord.robots):
        if coord.active_order(rid) is not None:
            return rid
    return fallback


def run_extended_scenario(scenario_id: str) -> dict[str, Any]:
    """Execute one of the 10 extended deterministic failure-injection scenarios (A-J)."""
    if scenario_id not in EXTENDED_FAULT_SCENARIOS:
        raise KeyError(
            f"unknown extended scenario {scenario_id!r}; expected {EXTENDED_FAULT_SCENARIOS}"
        )

    coord, _sim, detector, engine = _build_stack(4)
    _submit_sample_order(coord, "ord-01", "pick_1", "drop_1", priority=3)
    coord.assign_pending(t=0.0)
    coord.tick(0.25, t=0.0)
    owner = _find_active_robot(coord)

    result: dict[str, Any]
    if scenario_id == "disconnect_during_navigation":
        coord.go_offline(owner, 1.0)
        flt = detector.record_explicit_fault(
            owner, FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 2.0,
            robot_state=coord.robot_lifecycle_state(owner).value,
            task_id="ord-01", detail="disconnected during navigation", injected_at=1.0,
        )
        engine.handle_fault(coord, flt, 2.0, release_reservations="all")
        new_owner = _find_active_robot(coord, fallback="")
        result = {"original_robot": owner, "replacement_robot": new_owner, "reassigned": bool(new_owner and new_owner != owner)}

    elif scenario_id == "fail_during_delivery":
        flt = detector.record_explicit_fault(
            owner, FaultCategory.NAVIGATION_FAILURE, FaultSeverity.HIGH, 2.0,
            robot_state=coord.robot_lifecycle_state(owner).value,
            task_id="ord-01", detail="navigation abort during delivery", injected_at=1.5,
        )
        engine.handle_fault(coord, flt, 2.0, release_reservations="all")
        new_owner = _find_active_robot(coord, fallback="")
        result = {"original_robot": owner, "replacement_robot": new_owner, "reassigned": bool(new_owner and new_owner != owner)}

    elif scenario_id == "stuck_in_corridor":
        flt = detector.record_explicit_fault(
            owner, FaultCategory.ROBOT_STUCK, FaultSeverity.HIGH, 5.0,
            robot_state=coord.robot_lifecycle_state(owner).value,
            task_id="ord-01", detail="no corridor progress for 15s", injected_at=4.0,
        )
        engine.handle_fault(coord, flt, 5.0, release_reservations="all")
        new_owner = _find_active_robot(coord, fallback="")
        result = {"original_robot": owner, "replacement_robot": new_owner, "reassigned": bool(new_owner and new_owner != owner)}

    elif scenario_id == "fail_after_pickup_before_delivery":
        cp = engine.checkpoint_store.create("ord-01", owner, "pick_1", "drop_1", now=0.0, last_confirmed_node="pick_1")
        engine.checkpoint_store.advance("ord-01", owner, MissionStage.EN_ROUTE_TO_PICKUP, now=0.5)
        engine.checkpoint_store.advance("ord-01", owner, MissionStage.AT_PICKUP, now=1.0, node_id="pick_1")
        engine.checkpoint_store.advance("ord-01", owner, MissionStage.PICKED_UP, now=1.2, node_id="pick_1")
        flt = detector.record_explicit_fault(
            owner, FaultCategory.TASK_EXECUTION_TIMEOUT, FaultSeverity.HIGH, 2.5,
            robot_state=coord.robot_lifecycle_state(owner).value,
            task_id="ord-01", detail="timeout after pickup", injected_at=2.0,
        )
        engine.handle_fault(coord, flt, 2.5)
        requires_recon = cp.requires_reconciliation
        reconciled = engine.checkpoint_store.reconcile(
            "ord-01", 3.0, pickup_confirmed=True, dropoff_confirmed=False, confirmed_node="pick_1", note="sensor confirmed"
        )
        result = {
            "required_reconciliation": requires_recon,
            "reconciled_stage": reconciled.stage.value,
            "pickup_confirmed": reconciled.pickup_confirmed,
            "dropoff_confirmed": reconciled.dropoff_confirmed,
        }

    elif scenario_id == "replacement_becomes_unavailable":
        coord.mark_robot_unavailable(owner, "HEARTBEAT_TIMEOUT", 2.0, detail="first failure", release_reservations="all")
        second = _find_active_robot(coord, fallback="")
        if second:
            coord.mark_robot_unavailable(second, "NAV_FAILURE", 3.0, detail="replacement failed", release_reservations="all")
        third = _find_active_robot(coord, fallback="")
        result = {"first": owner, "second": second, "third": third, "chain_recovered": third not in ("", owner, second)}

    elif scenario_id == "all_candidates_unavailable":
        for rid in sorted(coord.robots):
            coord.mark_robot_unavailable(rid, "SIM_ALL_DOWN", 2.0, reassign_now=False)
        reassigned = coord.reconcile_reassignments(2.0)
        snap = coord.reassignment_snapshot(2.0)
        result = {"reassigned_count": len(reassigned), "waiting_count": snap["summary"]["waiting"]}

    elif scenario_id == "recovery_timeout":
        engine.update_policy_config(RecoveryPolicyConfig(strategy=RecoveryStrategy.RETRY_BEFORE_REASSIGN, recovery_timeout_s=5.0))
        flt = detector.record_explicit_fault(
            owner, FaultCategory.NAVIGATION_FAILURE, FaultSeverity.HIGH, 2.0,
            robot_state=coord.robot_lifecycle_state(owner).value, task_id="ord-01", detail="persistent fault",
        )
        engine.handle_fault(coord, flt, 2.0)
        outcome = engine.attempt_recovery(coord, owner, 10.0, health_ok=False, comms_ok=False, position_confirmed=False)
        result = {"status": outcome["status"], "state": outcome["state"], "escalated": outcome["status"] == "recovery_timeout"}

    elif scenario_id == "delayed_heartbeat_after_failure":
        flt = detector.record_explicit_fault(
            owner, FaultCategory.HEARTBEAT_TIMEOUT, FaultSeverity.HIGH, 5.0,
            robot_state=coord.robot_lifecycle_state(owner).value, task_id="ord-01", detail="timeout at t=5",
        )
        engine.handle_fault(coord, flt, 5.0)
        accepted = engine.evaluate_heartbeat(coord, owner, heartbeat_ts=3.0, now=6.0)
        result = {
            "stale_heartbeat_accepted": accepted,
            "robot_state": coord.robot_lifecycle_state(owner).value,
            "remained_unavailable": coord.robot_lifecycle_state(owner).value == "UNAVAILABLE",
        }

    elif scenario_id == "simultaneous_dual_robot_failure":
        _submit_sample_order(coord, "ord-02", "pick_2", "drop_2", priority=4)
        coord.assign_pending(t=0.5)
        coord.tick(0.25, t=0.5)
        active_robots = [rid for rid in sorted(coord.robots) if coord.active_order(rid) is not None][:2]
        for rid in active_robots:
            flt = detector.record_explicit_fault(
                rid, FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 2.0,
                robot_state=coord.robot_lifecycle_state(rid).value, detail="simultaneous failure",
            )
            engine.handle_fault(coord, flt, 2.0)
        issues = coord.verify_ownership_consistency()
        result = {"failed_robots": active_robots, "consistency_issues": issues}

    else:  # duplicate_failure_event
        flt = detector.record_explicit_fault(
            owner, FaultCategory.HEARTBEAT_TIMEOUT, FaultSeverity.HIGH, 2.0,
            robot_state=coord.robot_lifecycle_state(owner).value, task_id="ord-01", detail="dup event",
        )
        wf1 = engine.handle_fault(coord, flt, 2.0, dedup_key="evt-1")
        wf2 = engine.handle_fault(coord, flt, 2.5, dedup_key="evt-1")
        wf3 = engine.handle_fault(coord, flt, 3.0, dedup_key="evt-1")
        snap = engine.snapshot(total_robots=len(coord.robots))
        result = {
            "same_workflow": wf1 is wf2 is wf3,
            "duplicate_events_suppressed": snap["duplicate_events_suppressed"],
            "consistency_issues": coord.verify_ownership_consistency(),
        }

    return {
        "scenario": scenario_id,
        "evidence": "simulated",
        "result": result,
        "consistency_issues": coord.verify_ownership_consistency(),
    }


def run_all_extended_scenarios() -> list[dict[str, Any]]:
    return [run_extended_scenario(s) for s in EXTENDED_FAULT_SCENARIOS]
