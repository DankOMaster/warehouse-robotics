"""Service-level facade wiring recovery status, history, policy, and manual triggers.

Keeps ``order_commands.py`` and ``order_views.py`` small while reusing the
existing ``OrderService`` lock, ``FleetCoordinator``, ``FaultDetector``,
``AutonomousRecoveryEngine``, and ``CheckpointStore``.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from .api_common import ApiError
from .fault_detector import FaultDetector, FaultThresholds
from .fault_recovery_engine import AutonomousRecoveryEngine
from .mission_checkpoint import CheckpointStore
from .recovery_policies import RecoveryPolicyConfig


def _ensure_engine(service: Any) -> AutonomousRecoveryEngine:
    engine = getattr(service, "_recovery_engine", None)
    if engine is None:
        detector = FaultDetector(FaultThresholds())
        store = CheckpointStore()
        engine = AutonomousRecoveryEngine(
            detector,
            policy_config=RecoveryPolicyConfig(),
            checkpoint_store=store,
        )
        service._recovery_engine = engine
    return engine


def get_recovery_status(service: Any) -> dict[str, Any]:
    """Return live failure-detection, workflow, checkpoint, and policy status."""
    with service._lock:
        engine = _ensure_engine(service)
        coord = service.coordinator
        unavailable = sum(
            1
            for rid in coord.robots
            if coord.robot_lifecycle_state(rid).value in ("UNAVAILABLE", "DEGRADED")
        )
        return {
            "evidence": "software_state",
            "recovery": engine.snapshot(
                total_robots=len(coord.robots),
                unavailable_robots=unavailable,
            ),
            "reassignment": coord.reassignment_snapshot(),
            "active_faults": engine.detector.active_faults(),
        }


def get_recovery_history(service: Any, *, limit: int = 50) -> dict[str, Any]:
    """Return bounded task reassignment and recovery outcome history."""
    with service._lock:
        engine = _ensure_engine(service)
        coord = service.coordinator
        snap = coord.reassignment_snapshot()
        return {
            "reassignment_history": snap["history"][:limit],
            "reassignment_events": snap["events"][:limit],
            "fault_history": engine.detector.fault_history(limit=limit),
            "workflow_history": engine.snapshot()["recent_history"][:limit],
            "consistency_issues": snap["consistency_issues"],
        }


def update_recovery_policy(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    """Validate and apply a new recovery policy configuration."""
    with service._lock:
        engine = _ensure_engine(service)
        current = engine.policy_config.to_dict()
        merged = {**current, **body}
        try:
            config = RecoveryPolicyConfig.from_dict(merged)
        except (TypeError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", f"invalid recovery policy: {exc}") from exc
        engine.update_policy_config(config)
        engine.detector.thresholds = replace(
            engine.detector.thresholds,
            heartbeat_timeout_s=config.heartbeat_timeout_s,
            comms_loss_timeout_s=config.comms_loss_timeout_s,
            task_timeout_s=config.task_timeout_s,
            stuck_duration_s=config.stuck_duration_s,
        )
        service.coordinator.heartbeat_timeout = config.heartbeat_timeout_s
        return {"policy": config.to_dict(), "updated": True}


def trigger_manual_recovery(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    """Manually trigger recovery for a robot or reconcile an uncertain checkpoint."""
    with service._lock:
        engine = _ensure_engine(service)
        coord = service.coordinator
        now = service._time(body)
        action = str(body.get("action", "recover_robot")).strip().lower()

        if action == "reconcile_checkpoint":
            task_id = str(body.get("task_id", "")).strip()
            if not task_id:
                raise ApiError(400, "INVALID_REQUEST", "'task_id' is required")
            confirmed_node = str(body.get("confirmed_node", "")).strip()
            if not confirmed_node:
                raise ApiError(400, "INVALID_REQUEST", "'confirmed_node' is required")
            try:
                cp = engine.checkpoint_store.reconcile(
                    task_id,
                    now,
                    pickup_confirmed=bool(body.get("pickup_confirmed", False)),
                    dropoff_confirmed=bool(body.get("dropoff_confirmed", False)),
                    confirmed_node=confirmed_node,
                    note=str(body.get("note", "manual API reconciliation")),
                )
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
            return {"action": action, "checkpoint": cp.to_dict()}

        robot_id = str(body.get("robot_id", "")).strip()
        if not robot_id or robot_id not in coord.robots:
            raise ApiError(404, "ROBOT_NOT_FOUND", f"unknown robot {robot_id!r}")
        res = engine.attempt_recovery(
            coord,
            robot_id,
            now,
            health_ok=bool(body.get("health_ok", True)),
            comms_ok=bool(body.get("comms_ok", True)),
            position_confirmed=bool(body.get("position_confirmed", True)),
            force=bool(body.get("force", True)),
        )
        return {"action": action, "result": res}
