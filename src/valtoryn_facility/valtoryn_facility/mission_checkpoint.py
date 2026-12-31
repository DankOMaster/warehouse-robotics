"""Resumable mission checkpoint tracking and physical-state reconciliation.

Ensures that interrupted tasks preserve progress (pickup vs. delivery state),
reject stale out-of-order updates via monotonic versions, and never assume
physical action completion after a software timeout.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class MissionStage(str, Enum):
    """Execution checkpoint stage for a warehouse delivery mission."""

    ASSIGNED = "ASSIGNED"
    EN_ROUTE_TO_PICKUP = "EN_ROUTE_TO_PICKUP"
    AT_PICKUP = "AT_PICKUP"
    PICKED_UP = "PICKED_UP"
    EN_ROUTE_TO_DROPOFF = "EN_ROUTE_TO_DROPOFF"
    AT_DROPOFF = "AT_DROPOFF"
    DROPPED_OFF = "DROPPED_OFF"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


VALID_STAGE_TRANSITIONS: dict[MissionStage, frozenset[MissionStage]] = {
    MissionStage.ASSIGNED: frozenset(
        {
            MissionStage.ASSIGNED,
            MissionStage.EN_ROUTE_TO_PICKUP,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.EN_ROUTE_TO_PICKUP: frozenset(
        {
            MissionStage.EN_ROUTE_TO_PICKUP,
            MissionStage.AT_PICKUP,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.AT_PICKUP: frozenset(
        {
            MissionStage.AT_PICKUP,
            MissionStage.PICKED_UP,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.PICKED_UP: frozenset(
        {
            MissionStage.PICKED_UP,
            MissionStage.EN_ROUTE_TO_DROPOFF,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.EN_ROUTE_TO_DROPOFF: frozenset(
        {
            MissionStage.EN_ROUTE_TO_DROPOFF,
            MissionStage.AT_DROPOFF,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.AT_DROPOFF: frozenset(
        {
            MissionStage.AT_DROPOFF,
            MissionStage.DROPPED_OFF,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.DROPPED_OFF: frozenset(
        {
            MissionStage.DROPPED_OFF,
            MissionStage.COMPLETED,
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.RECONCILIATION_REQUIRED: frozenset(
        {
            MissionStage.RECONCILIATION_REQUIRED,
            MissionStage.EN_ROUTE_TO_PICKUP,
            MissionStage.PICKED_UP,
            MissionStage.EN_ROUTE_TO_DROPOFF,
            MissionStage.DROPPED_OFF,
            MissionStage.COMPLETED,
            MissionStage.FAILED,
        }
    ),
    MissionStage.COMPLETED: frozenset({MissionStage.COMPLETED}),
    MissionStage.FAILED: frozenset({MissionStage.FAILED}),
}

# Stages where a software timeout or comms loss leaves physical payload state uncertain.
UNCERTAIN_PAYLOAD_STAGES: frozenset[MissionStage] = frozenset(
    {
        MissionStage.AT_PICKUP,
        MissionStage.PICKED_UP,
        MissionStage.EN_ROUTE_TO_DROPOFF,
        MissionStage.AT_DROPOFF,
    }
)

# Stages where physical/sensor confirmation is needed before continuing a mission.
RECONCILIABLE_STAGES: frozenset[MissionStage] = UNCERTAIN_PAYLOAD_STAGES | frozenset(
    {MissionStage.RECONCILIATION_REQUIRED}
)


class CheckpointError(ValueError):
    """Raised on invalid checkpoint transition, stale version, or unverified resume."""


@dataclass
class TaskCheckpoint:
    """Durable, versioned execution checkpoint for one task."""

    task_id: str
    robot_id: str
    pickup_node: str
    dropoff_node: str
    stage: MissionStage = MissionStage.ASSIGNED
    last_confirmed_node: str = ""
    route_index: int = 0
    pickup_confirmed: bool = False
    dropoff_confirmed: bool = False
    payload_uncertain: bool = False
    version: int = 0
    updated_at: float = 0.0
    history: list[str] = field(default_factory=list)

    @property
    def resume_target(self) -> str:
        """Return the valid node where a replacement robot should resume from."""
        if self.payload_uncertain or self.stage is MissionStage.RECONCILIATION_REQUIRED:
            return self.last_confirmed_node or self.pickup_node
        if self.pickup_confirmed and not self.dropoff_confirmed:
            return self.last_confirmed_node or self.pickup_node
        return self.pickup_node

    @property
    def requires_reconciliation(self) -> bool:
        return (
            self.payload_uncertain
            or self.stage is MissionStage.RECONCILIATION_REQUIRED
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["stage"] = self.stage.value
        data["updated_at"] = round(self.updated_at, 3)
        data["resume_target"] = self.resume_target
        data["requires_reconciliation"] = self.requires_reconciliation
        return data


class CheckpointStore:
    """Thread-safe checkpoint registry enforcing monotonic versions and safe handover."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._checkpoints: dict[str, TaskCheckpoint] = {}

    def get(self, task_id: str) -> TaskCheckpoint | None:
        with self._lock:
            return self._checkpoints.get(task_id)

    def create(
        self,
        task_id: str,
        robot_id: str,
        pickup_node: str,
        dropoff_node: str,
        now: float,
        *,
        last_confirmed_node: str = "",
    ) -> TaskCheckpoint:
        with self._lock:
            if task_id in self._checkpoints:
                return self._checkpoints[task_id]
            cp = TaskCheckpoint(
                task_id=task_id,
                robot_id=robot_id,
                pickup_node=pickup_node,
                dropoff_node=dropoff_node,
                stage=MissionStage.ASSIGNED,
                last_confirmed_node=last_confirmed_node,
                version=1,
                updated_at=float(now),
                history=[f"t={now:.2f} assigned to {robot_id}"],
            )
            self._checkpoints[task_id] = cp
            return cp

    def advance(
        self,
        task_id: str,
        robot_id: str,
        target_stage: MissionStage,
        now: float,
        *,
        version: int | None = None,
        node_id: str | None = None,
        route_index: int | None = None,
        pickup_confirmed: bool | None = None,
        dropoff_confirmed: bool | None = None,
        note: str = "",
    ) -> TaskCheckpoint:
        """Advance a checkpoint monotonically; reject stale owners or invalid stages."""
        with self._lock:
            cp = self._checkpoints.get(task_id)
            if cp is None:
                raise CheckpointError(f"unknown task checkpoint {task_id!r}")
            if cp.robot_id != robot_id:
                raise CheckpointError(
                    f"robot {robot_id!r} does not own checkpoint for {task_id!r} "
                    f"(owner={cp.robot_id!r})"
                )
            if version is not None and version <= cp.version:
                raise CheckpointError(
                    f"stale checkpoint version for {task_id!r}: got {version}, current {cp.version}"
                )
            allowed = VALID_STAGE_TRANSITIONS.get(cp.stage, frozenset())
            if target_stage not in allowed:
                raise CheckpointError(
                    f"invalid checkpoint transition for {task_id!r}: "
                    f"{cp.stage.value} -> {target_stage.value}"
                )
            prev = cp.stage
            cp.stage = target_stage
            cp.version = (cp.version + 1) if version is None else version
            cp.updated_at = float(now)
            if node_id:
                cp.last_confirmed_node = node_id
            if route_index is not None:
                cp.route_index = max(0, int(route_index))
            if pickup_confirmed is not None:
                cp.pickup_confirmed = bool(pickup_confirmed)
            elif target_stage is MissionStage.PICKED_UP:
                cp.pickup_confirmed = True
            if dropoff_confirmed is not None:
                cp.dropoff_confirmed = bool(dropoff_confirmed)
            elif target_stage is MissionStage.DROPPED_OFF:
                cp.dropoff_confirmed = True
            detail = f" ({note})" if note else ""
            cp.history.append(
                f"t={now:.2f} {prev.value}->{target_stage.value} robot={robot_id}{detail}"
            )
            return cp

    def record_interruption(
        self,
        task_id: str,
        robot_id: str,
        reason: str,
        now: float,
        *,
        is_timeout: bool = False,
    ) -> TaskCheckpoint:
        """Preserve task progress on failure; require reconciliation if payload is uncertain."""
        with self._lock:
            cp = self._checkpoints.get(task_id)
            if cp is None:
                raise CheckpointError(f"unknown task checkpoint {task_id!r}")
            if cp.stage in (MissionStage.COMPLETED, MissionStage.FAILED):
                return cp
            needs_recon = is_timeout or cp.stage in UNCERTAIN_PAYLOAD_STAGES
            if needs_recon:
                cp.payload_uncertain = True
                cp.stage = MissionStage.RECONCILIATION_REQUIRED
                cp.history.append(
                    f"t={now:.2f} interrupted on {robot_id} ({reason}); reconciliation required"
                )
            else:
                cp.history.append(
                    f"t={now:.2f} interrupted on {robot_id} ({reason}); safe to resume"
                )
            cp.version += 1
            cp.updated_at = float(now)
            return cp

    def reconcile(
        self,
        task_id: str,
        now: float,
        *,
        pickup_confirmed: bool,
        dropoff_confirmed: bool,
        confirmed_node: str,
        note: str = "",
    ) -> TaskCheckpoint:
        """Resolve an uncertain checkpoint after physical/sensor state confirmation."""
        with self._lock:
            cp = self._checkpoints.get(task_id)
            if cp is None:
                raise CheckpointError(f"unknown task checkpoint {task_id!r}")
            if cp.stage in (MissionStage.COMPLETED, MissionStage.FAILED):
                raise CheckpointError(
                    f"cannot reconcile {task_id!r}: task is already {cp.stage.value}"
                )
            if cp.stage not in RECONCILIABLE_STAGES and not cp.payload_uncertain:
                raise CheckpointError(
                    f"cannot reconcile {task_id!r}: stage {cp.stage.value} does not require confirmation"
                )
            if not confirmed_node:
                raise CheckpointError("confirmed_node is required for reconciliation")
            cp.pickup_confirmed = bool(pickup_confirmed)
            cp.dropoff_confirmed = bool(dropoff_confirmed)
            cp.last_confirmed_node = confirmed_node
            cp.payload_uncertain = False
            if cp.dropoff_confirmed:
                cp.stage = MissionStage.DROPPED_OFF
            elif cp.pickup_confirmed:
                cp.stage = MissionStage.EN_ROUTE_TO_DROPOFF
            else:
                cp.stage = MissionStage.EN_ROUTE_TO_PICKUP
            cp.version += 1
            cp.updated_at = float(now)
            detail = f" ({note})" if note else ""
            cp.history.append(
                f"t={now:.2f} reconciled -> {cp.stage.value} at {confirmed_node}{detail}"
            )
            return cp

    def transfer_ownership(
        self,
        task_id: str,
        from_robot: str,
        to_robot: str,
        now: float,
        *,
        allow_unreconciled: bool = False,
    ) -> TaskCheckpoint:
        """Atomically transfer checkpoint ownership to a replacement robot."""
        with self._lock:
            cp = self._checkpoints.get(task_id)
            if cp is None:
                raise CheckpointError(f"unknown task checkpoint {task_id!r}")
            if cp.robot_id != from_robot:
                raise CheckpointError(
                    f"ownership mismatch for {task_id!r}: expected {from_robot!r}, got {cp.robot_id!r}"
                )
            if from_robot == to_robot:
                return cp
            if cp.requires_reconciliation and not allow_unreconciled:
                raise CheckpointError(
                    f"task {task_id!r} requires state reconciliation before handover"
                )
            cp.robot_id = to_robot
            cp.version += 1
            cp.updated_at = float(now)
            cp.history.append(f"t={now:.2f} ownership {from_robot}->{to_robot}")
            return cp

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            items = [cp.to_dict() for cp in self._checkpoints.values()]
            return {
                "total": len(items),
                "reconciliation_required": sum(
                    1 for cp in self._checkpoints.values() if cp.requires_reconciliation
                ),
                "completed": sum(
                    1 for cp in self._checkpoints.values() if cp.stage is MissionStage.COMPLETED
                ),
                "failed": sum(
                    1 for cp in self._checkpoints.values() if cp.stage is MissionStage.FAILED
                ),
                "checkpoints": items,
            }
