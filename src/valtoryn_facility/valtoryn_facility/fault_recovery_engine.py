#!/usr/bin/env python3
"""Autonomous fault recovery state machine with bounded retries and escalation.

Lifecycle:
  NORMAL -> FAULT_DETECTED -> DEGRADED -> RECOVERY_PENDING -> RECOVERING
         -> HEALTH_VERIFICATION -> RECOVERED (-> NORMAL)
  RECOVERING -> RECOVERY_FAILED -> ESCALATION_REQUIRED (when attempts exhausted)
  RECOVERY_FAILED -> RECOVERY_PENDING (while attempts < max_attempts)

Delegates actual robot unavailability, reservation cleanup, task reassignment,
charging dispatch, and recovery checks to ``FleetCoordinator`` so safety holds
and reservation invariants are never bypassed.
"""
from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .coordinator import FleetCoordinator
from .fault_detector import DetectedFault, FaultCategory, FaultDetector
from .robot_lifecycle import RobotLifecycleState

logger = logging.getLogger("valtoryn.fault_recovery")


class RecoveryState(str, Enum):
    NORMAL = "NORMAL"
    FAULT_DETECTED = "FAULT_DETECTED"
    DEGRADED = "DEGRADED"
    RECOVERY_PENDING = "RECOVERY_PENDING"
    RECOVERING = "RECOVERING"
    HEALTH_VERIFICATION = "HEALTH_VERIFICATION"
    RECOVERED = "RECOVERED"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    ESCALATION_REQUIRED = "ESCALATION_REQUIRED"


VALID_RECOVERY_TRANSITIONS: dict[RecoveryState, frozenset[RecoveryState]] = {
    RecoveryState.NORMAL: frozenset({RecoveryState.NORMAL, RecoveryState.FAULT_DETECTED}),
    RecoveryState.FAULT_DETECTED: frozenset({RecoveryState.FAULT_DETECTED, RecoveryState.DEGRADED, RecoveryState.RECOVERY_PENDING}),
    RecoveryState.DEGRADED: frozenset({RecoveryState.DEGRADED, RecoveryState.RECOVERY_PENDING, RecoveryState.ESCALATION_REQUIRED}),
    RecoveryState.RECOVERY_PENDING: frozenset({RecoveryState.RECOVERY_PENDING, RecoveryState.RECOVERING, RecoveryState.ESCALATION_REQUIRED}),
    RecoveryState.RECOVERING: frozenset({RecoveryState.HEALTH_VERIFICATION, RecoveryState.RECOVERY_FAILED}),
    RecoveryState.HEALTH_VERIFICATION: frozenset({RecoveryState.RECOVERED, RecoveryState.RECOVERY_FAILED}),
    RecoveryState.RECOVERED: frozenset({RecoveryState.NORMAL, RecoveryState.FAULT_DETECTED}),
    RecoveryState.RECOVERY_FAILED: frozenset({RecoveryState.RECOVERY_PENDING, RecoveryState.ESCALATION_REQUIRED}),
    RecoveryState.ESCALATION_REQUIRED: frozenset({RecoveryState.ESCALATION_REQUIRED, RecoveryState.RECOVERY_PENDING, RecoveryState.NORMAL}),
}


class InvalidRecoveryTransition(ValueError):
    """Raised when a recovery workflow violates the state transition table."""


def transition_recovery_state(current: RecoveryState, target: RecoveryState, robot_id: str = "") -> RecoveryState:
    allowed = VALID_RECOVERY_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        who = f" for {robot_id!r}" if robot_id else ""
        raise InvalidRecoveryTransition(f"invalid recovery transition{who}: {current.value} -> {target.value}")
    return target


@dataclass(frozen=True)
class RecoveryPolicy:
    """Configurable retry limits and backoff delays for autonomous recovery."""

    max_attempts: int = 3
    retry_delay_s: float = 5.0
    backoff_multiplier: float = 1.5
    auto_reassign_on_fault: bool = True
    auto_charge_on_critical_battery: bool = True


@dataclass
class RecoveryWorkflow:
    """Active or completed recovery workflow for one robot."""

    robot_id: str
    fault_id: str
    category: FaultCategory
    state: RecoveryState = RecoveryState.NORMAL
    attempts: int = 0
    failed_attempts: int = 0
    next_retry_at: float = 0.0
    started_at: float = 0.0
    updated_at: float = 0.0
    task_id: str = ""
    reassigned_to: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["state"] = self.state.value
        data["started_at"] = round(self.started_at, 3)
        data["updated_at"] = round(self.updated_at, 3)
        data["next_retry_at"] = round(self.next_retry_at, 3)
        return data


class AutonomousRecoveryEngine:
    """Thread-safe recovery state machine & strategy orchestrator."""

    def __init__(
        self,
        detector: FaultDetector,
        policy: RecoveryPolicy | None = None,
        *,
        max_history: int = 200,
    ) -> None:
        self.detector = detector
        self.policy = policy or RecoveryPolicy()
        self._lock = threading.RLock()
        self._workflows: dict[str, RecoveryWorkflow] = {}
        self._history: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._failed_recoveries = 0
        self._succeeded_recoveries = 0
        self._tasks_recovered = 0
        self._escalations = 0

    def get_state(self, robot_id: str) -> RecoveryState:
        with self._lock:
            wf = self._workflows.get(robot_id)
            return wf.state if wf is not None else RecoveryState.NORMAL

    def _set_state(self, wf: RecoveryWorkflow, target: RecoveryState, now: float, note: str = "") -> None:
        prev = wf.state
        wf.state = transition_recovery_state(prev, target, wf.robot_id)
        wf.updated_at = float(now)
        if note:
            wf.notes.append(note)
        logger.info(
            "recovery_transition robot=%s fault=%s %s->%s attempts=%d note=%s",
            wf.robot_id,
            wf.fault_id,
            prev.value,
            target.value,
            wf.attempts,
            note,
        )

    def handle_fault(
        self,
        coord: FleetCoordinator,
        fault: DetectedFault,
        now: float,
    ) -> RecoveryWorkflow:
        """Start (or idempotently return) a recovery workflow for ``fault``."""
        rid = fault.robot_id
        with self._lock:
            existing = self._workflows.get(rid)
            if existing is not None and existing.fault_id == fault.fault_id and existing.state not in (
                RecoveryState.NORMAL,
                RecoveryState.RECOVERED,
            ):
                return existing  # idempotent guard

            wf = RecoveryWorkflow(
                robot_id=rid,
                fault_id=fault.fault_id,
                category=fault.category,
                state=RecoveryState.NORMAL,
                started_at=float(now),
                updated_at=float(now),
                task_id=fault.task_id,
            )
            self._workflows[rid] = wf
            self._set_state(wf, RecoveryState.FAULT_DETECTED, now, f"detected {fault.category.value}")
            self._set_state(wf, RecoveryState.DEGRADED, now, "isolating robot from unsuitable dispatch")

        # Apply coordinator containment outside lock where appropriate
        if rid in coord.robots:
            lc = coord.robot_lifecycle_state(rid)
            if fault.category in (
                FaultCategory.COMMUNICATION_LOSS,
                FaultCategory.HEARTBEAT_TIMEOUT,
                FaultCategory.NAVIGATION_FAILURE,
                FaultCategory.ROBOT_STUCK,
            ):
                if lc is not RobotLifecycleState.UNAVAILABLE and lc is not RobotLifecycleState.RECOVERING:
                    res = coord.mark_robot_unavailable(
                        rid,
                        fault.category.value,
                        now,
                        detail=fault.detail,
                        reassign_now=self.policy.auto_reassign_on_fault,
                    )
                    reassigned = res.get("reassigned") or []
                    if reassigned:
                        wf.reassigned_to = str(reassigned[0].get("to_robot", ""))
                        with self._lock:
                            self._tasks_recovered += len(reassigned)
                        wf.notes.append(f"reassigned {len(reassigned)} task(s)")
            elif fault.category is FaultCategory.BATTERY_CRITICAL:
                if lc in (RobotLifecycleState.AVAILABLE, RobotLifecycleState.BUSY):
                    coord.mark_robot_degraded(rid, "BATTERY_CRITICAL", now, detail=fault.detail)
                if self.policy.auto_charge_on_critical_battery:
                    coord.maybe_send_to_charge(rid, now)
            elif fault.category in (
                FaultCategory.REPEATED_PLANNING_FAILURE,
                FaultCategory.TASK_EXECUTION_TIMEOUT,
            ):
                if lc in (RobotLifecycleState.AVAILABLE, RobotLifecycleState.BUSY):
                    coord.mark_robot_degraded(rid, fault.category.value, now, detail=fault.detail)
                if self.policy.auto_reassign_on_fault and coord.active_order(rid) is not None:
                    res = coord.mark_robot_unavailable(
                        rid,
                        fault.category.value,
                        now,
                        detail=fault.detail,
                        reassign_now=True,
                    )
                    reassigned = res.get("reassigned") or []
                    if reassigned:
                        wf.reassigned_to = str(reassigned[0].get("to_robot", ""))
                        with self._lock:
                            self._tasks_recovered += len(reassigned)

        with self._lock:
            self._set_state(wf, RecoveryState.RECOVERY_PENDING, now, "queued for autonomous recovery")
            wf.next_retry_at = float(now)
            return wf

    def attempt_recovery(
        self,
        coord: FleetCoordinator,
        robot_id: str,
        now: float,
        *,
        health_ok: bool = False,
        comms_ok: bool = False,
        position_confirmed: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        """Run one bounded recovery attempt for ``robot_id``."""
        with self._lock:
            wf = self._workflows.get(robot_id)
            if wf is None or wf.state in (RecoveryState.NORMAL, RecoveryState.RECOVERED):
                return {"robot_id": robot_id, "state": RecoveryState.NORMAL.value, "status": "noop"}
            if wf.state is RecoveryState.ESCALATION_REQUIRED:
                return {"robot_id": robot_id, "state": wf.state.value, "status": "escalated"}
            if not force and now < wf.next_retry_at:
                return {
                    "robot_id": robot_id,
                    "state": wf.state.value,
                    "status": "backoff",
                    "next_retry_at": round(wf.next_retry_at, 3),
                }
            if wf.state is RecoveryState.RECOVERY_FAILED:
                self._set_state(wf, RecoveryState.RECOVERY_PENDING, now, "retrying recovery")
            wf.attempts += 1
            self._set_state(wf, RecoveryState.RECOVERING, now, f"attempt {wf.attempts}/{self.policy.max_attempts}")

        # Execute strategy-specific recovery step
        step_ok = True
        step_detail = "verification passed"
        if robot_id in coord.robots:
            lc = coord.robot_lifecycle_state(robot_id)
            if lc in (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.DEGRADED):
                coord.begin_robot_recovery(robot_id, now, reason_code=wf.category.value, detail="autonomous recovery")
            if wf.category is FaultCategory.NAVIGATION_FAILURE:
                if coord.active_order(robot_id) is not None:
                    coord.reroute_robot(robot_id, t=now, reason="nav failure recovery replan")
            if wf.category is FaultCategory.BATTERY_CRITICAL:
                batt_pct = coord.robots[robot_id].battery * 100.0
                if batt_pct <= self.detector.thresholds.battery_critical_pct:
                    step_ok = False
                    step_detail = f"battery still critical ({batt_pct:.1f}%)"

            with self._lock:
                self._set_state(wf, RecoveryState.HEALTH_VERIFICATION, now, "verifying health, comms, position")

            if step_ok and health_ok and comms_ok and position_confirmed:
                rec = coord.complete_robot_recovery(
                    robot_id,
                    now,
                    health_ok=health_ok,
                    comms_ok=comms_ok,
                    position_confirmed=position_confirmed,
                    node_id=coord.robots[robot_id].at_node or None,
                    force_position=position_confirmed,
                )
                step_ok = bool(rec.get("recovered", False))
                if not step_ok:
                    step_detail = "; ".join(rec.get("issues", ["recovery verification failed"]))
            else:
                step_ok = False
                if not comms_ok:
                    step_detail = "comms verification failed"
                elif not health_ok:
                    step_detail = "health verification failed"
                elif not position_confirmed:
                    step_detail = "position confirmation failed"
        else:
            # Coordinator-level or non-robot recovery
            with self._lock:
                self._set_state(wf, RecoveryState.HEALTH_VERIFICATION, now, "verifying coordinator availability")
            step_ok = bool(health_ok and comms_ok)
            if not step_ok:
                step_detail = "coordinator health check failed"

        with self._lock:
            if step_ok:
                self._set_state(wf, RecoveryState.RECOVERED, now, step_detail)
                self._succeeded_recoveries += 1
                self.detector.mark_recovered(robot_id, wf.category, now)
                self._history.append(wf.to_dict())
                return {"robot_id": robot_id, "state": wf.state.value, "status": "recovered", "attempts": wf.attempts}

            wf.failed_attempts += 1
            self._failed_recoveries += 1
            self._set_state(wf, RecoveryState.RECOVERY_FAILED, now, step_detail)
            if wf.attempts >= self.policy.max_attempts:
                self._set_state(wf, RecoveryState.ESCALATION_REQUIRED, now, "max recovery attempts exhausted")
                self._escalations += 1
                self._history.append(wf.to_dict())
                return {
                    "robot_id": robot_id,
                    "state": wf.state.value,
                    "status": "escalation_required",
                    "attempts": wf.attempts,
                    "detail": step_detail,
                }
            delay = self.policy.retry_delay_s * (self.policy.backoff_multiplier ** (wf.attempts - 1))
            wf.next_retry_at = float(now) + delay
            return {
                "robot_id": robot_id,
                "state": wf.state.value,
                "status": "failed_retrying",
                "attempts": wf.attempts,
                "next_retry_at": round(wf.next_retry_at, 3),
                "detail": step_detail,
            }

    def snapshot(self, *, total_robots: int = 1, unavailable_robots: int = 0) -> dict[str, Any]:
        with self._lock:
            active = [
                wf.to_dict()
                for wf in self._workflows.values()
                if wf.state not in (RecoveryState.NORMAL, RecoveryState.RECOVERED)
            ]
            total_attempts = self._succeeded_recoveries + self._failed_recoveries
            return {
                "active_workflows": active,
                "active_count": len(active),
                "succeeded_recoveries": self._succeeded_recoveries,
                "failed_recovery_attempts": self._failed_recoveries,
                "escalations": self._escalations,
                "tasks_recovered": self._tasks_recovered,
                "attempt_success_rate_pct": (
                    round((self._succeeded_recoveries / total_attempts) * 100.0, 1)
                    if total_attempts
                    else None
                ),
                "detector_metrics": self.detector.metrics(
                    total_robots=total_robots, unavailable_robots=unavailable_robots
                ),
                "recent_history": list(self._history)[-20:],
            }
