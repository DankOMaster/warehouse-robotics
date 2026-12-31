"""Intelligent warehouse order batching with compatibility, deadline, and split rules.

Groups compatible pending tasks to reduce empty travel while enforcing robot
payload capacity, capability matching, urgent-task non-delay, and battery-safe
batch sizing. Pure Python, deterministic, and zero external dependencies.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class BatchTask:
    """One task candidate for order batching."""

    task_id: str
    pickup_node: str
    dropoff_node: str
    payload_kg: float = 0.0
    priority: int = 1
    required_capabilities: tuple[str, ...] = ("navigation.autonomous", "traffic.route_following")
    deadline_t: float | None = None
    created_at: float = 0.0
    pickup_xy: tuple[float, float] = (0.0, 0.0)
    dropoff_xy: tuple[float, float] = (0.0, 0.0)

    def __post_init__(self) -> None:
        if (
            isinstance(self.payload_kg, bool)
            or not isinstance(self.payload_kg, (int, float))
            or not math.isfinite(self.payload_kg)
            or self.payload_kg < 0.0
        ):
            raise ValueError(f"payload_kg must be a finite number >= 0, got {self.payload_kg!r}")


@dataclass(frozen=True)
class BatchPolicyConfig:
    """Configurable constraints governing batch formation and splitting."""

    max_batch_size: int = 3
    max_payload_kg: float = 100.0
    max_pickup_radius_m: float = 12.0
    max_dropoff_radius_m: float = 15.0
    urgent_priority_threshold: int = 4
    allow_mixed_capabilities: bool = False
    deadline_margin_s: float = 10.0

    def __post_init__(self) -> None:
        if self.max_batch_size < 1:
            raise ValueError("max_batch_size must be >= 1")
        if (
            isinstance(self.max_payload_kg, bool)
            or not isinstance(self.max_payload_kg, (int, float))
            or not math.isfinite(self.max_payload_kg)
            or self.max_payload_kg <= 0.0
        ):
            raise ValueError("max_payload_kg must be a finite number > 0")
        if self.max_pickup_radius_m < 0.0 or self.max_dropoff_radius_m < 0.0:
            raise ValueError("radius limits must be >= 0")


@dataclass
class OrderBatch:
    """A validated group of compatible warehouse tasks."""

    batch_id: str
    tasks: list[BatchTask] = field(default_factory=list)
    total_payload_kg: float = 0.0
    required_capabilities: tuple[str, ...] = ()
    max_priority: int = 0
    earliest_deadline_t: float | None = None
    reason: str = ""

    @property
    def task_ids(self) -> tuple[str, ...]:
        return tuple(t.task_id for t in self.tasks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "task_ids": list(self.task_ids),
            "size": len(self.tasks),
            "total_payload_kg": round(self.total_payload_kg, 2),
            "required_capabilities": list(self.required_capabilities),
            "max_priority": self.max_priority,
            "earliest_deadline_t": self.earliest_deadline_t,
            "reason": self.reason,
        }


def _euclid(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def is_batch_compatible(
    batch: OrderBatch,
    task: BatchTask,
    policy: BatchPolicyConfig,
) -> tuple[bool, str]:
    """Return ``(compatible, reason)`` for adding ``task`` to ``batch``."""
    if len(batch.tasks) >= policy.max_batch_size:
        return False, "max_batch_size_reached"
    if batch.total_payload_kg + task.payload_kg > policy.max_payload_kg:
        return False, "payload_capacity_exceeded"
    if task.priority >= policy.urgent_priority_threshold:
        return False, "urgent_task_not_delayed_for_batching"
    if batch.max_priority >= policy.urgent_priority_threshold:
        return False, "urgent_batch_isolated"
    if not policy.allow_mixed_capabilities:
        if set(task.required_capabilities) != set(batch.required_capabilities):
            return False, "incompatible_capabilities"
    anchor = batch.tasks[0]
    if _euclid(anchor.pickup_xy, task.pickup_xy) > policy.max_pickup_radius_m:
        return False, "pickup_distance_exceeded"
    if _euclid(anchor.dropoff_xy, task.dropoff_xy) > policy.max_dropoff_radius_m:
        return False, "dropoff_distance_exceeded"
    if batch.earliest_deadline_t is not None and task.deadline_t is not None:
        if abs(batch.earliest_deadline_t - task.deadline_t) > max(60.0, policy.deadline_margin_s * 6.0):
            return False, "deadline_window_mismatch"
    return True, "compatible"


@dataclass(frozen=True)
class UnbatchableTask:
    """A task that cannot be placed in any batch under the active policy."""

    task_id: str
    payload_kg: float
    status: str = "not_possible"
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "payload_kg": round(self.payload_kg, 2),
            "status": self.status,
            "reason": self.reason,
        }


@dataclass
class BatchPlan:
    """Result of order batching, separating valid batches from infeasible tasks."""

    batches: list[OrderBatch] = field(default_factory=list)
    unbatchable: list[UnbatchableTask] = field(default_factory=list)


def _validate_task_payload(task: BatchTask) -> None:
    if (
        isinstance(task.payload_kg, bool)
        or not isinstance(task.payload_kg, (int, float))
        or not math.isfinite(task.payload_kg)
        or task.payload_kg < 0.0
    ):
        raise ValueError(
            f"task {task.task_id!r} has invalid payload_kg {task.payload_kg!r}: must be a finite number >= 0"
        )


def plan_order_batches(
    tasks: list[BatchTask],
    policy: BatchPolicyConfig | None = None,
) -> BatchPlan:
    """Deterministically group compatible tasks and separate overweight infeasible tasks."""
    cfg = policy or BatchPolicyConfig()
    for task in tasks:
        _validate_task_payload(task)

    # Urgent tasks first as solo batches so they are never delayed for batching.
    ordered = sorted(
        tasks,
        key=lambda t: (
            -t.priority,
            float("inf") if t.deadline_t is None else t.deadline_t,
            t.created_at,
            t.task_id,
        ),
    )
    batches: list[OrderBatch] = []
    unbatchable: list[UnbatchableTask] = []
    seq = 0

    for task in ordered:
        if task.payload_kg > cfg.max_payload_kg:
            unbatchable.append(
                UnbatchableTask(
                    task_id=task.task_id,
                    payload_kg=task.payload_kg,
                    status="not_possible",
                    reason=f"payload_kg ({task.payload_kg:g}) exceeds max_payload_kg ({cfg.max_payload_kg:g})",
                )
            )
            continue
        if task.priority >= cfg.urgent_priority_threshold:
            seq += 1
            batches.append(
                OrderBatch(
                    batch_id=f"batch-{seq:04d}",
                    tasks=[task],
                    total_payload_kg=task.payload_kg,
                    required_capabilities=tuple(sorted(set(task.required_capabilities))),
                    max_priority=task.priority,
                    earliest_deadline_t=task.deadline_t,
                    reason="urgent singleton batch",
                )
            )
            continue
        placed = False
        for batch in batches:
            ok, _reason = is_batch_compatible(batch, task, cfg)
            if ok:
                batch.tasks.append(task)
                batch.total_payload_kg += task.payload_kg
                batch.required_capabilities = tuple(
                    sorted(set(batch.required_capabilities) | set(task.required_capabilities))
                )
                batch.max_priority = max(batch.max_priority, task.priority)
                if task.deadline_t is not None:
                    batch.earliest_deadline_t = (
                        task.deadline_t
                        if batch.earliest_deadline_t is None
                        else min(batch.earliest_deadline_t, task.deadline_t)
                    )
                batch.reason = f"grouped {len(batch.tasks)} compatible task(s)"
                placed = True
                break
        if not placed:
            seq += 1
            batches.append(
                OrderBatch(
                    batch_id=f"batch-{seq:04d}",
                    tasks=[task],
                    total_payload_kg=task.payload_kg,
                    required_capabilities=tuple(sorted(set(task.required_capabilities))),
                    max_priority=task.priority,
                    earliest_deadline_t=task.deadline_t,
                    reason="new batch seed",
                )
            )
    return BatchPlan(batches=batches, unbatchable=unbatchable)


def form_order_batches(
    tasks: list[BatchTask],
    policy: BatchPolicyConfig | None = None,
    *,
    infeasible: list[UnbatchableTask] | None = None,
) -> list[OrderBatch]:
    """Deterministically group compatible tasks; urgent tasks stay singleton batches.

    Tasks exceeding ``policy.max_payload_kg`` are excluded from batches and, when
    ``infeasible`` is supplied, appended there with ``status="not_possible"`` and reason.
    """
    plan = plan_order_batches(tasks, policy)
    if infeasible is not None:
        infeasible.extend(plan.unbatchable)
    return plan.batches


def split_batch(
    batch: OrderBatch,
    *,
    remove_task_ids: set[str] | None = None,
    max_size: int = 1,
) -> list[OrderBatch]:
    """Split a batch into smaller batches (e.g., on failure, urgent arrival, or overload)."""
    excluded = remove_task_ids or set()
    remaining = [t for t in batch.tasks if t.task_id not in excluded]
    if not remaining:
        return []
    chunk = max(1, int(max_size))
    out: list[OrderBatch] = []
    for idx in range(0, len(remaining), chunk):
        slice_tasks = remaining[idx : idx + chunk]
        deadlines = [t.deadline_t for t in slice_tasks if t.deadline_t is not None]
        out.append(
            OrderBatch(
                batch_id=f"{batch.batch_id}-s{(idx // chunk) + 1}",
                tasks=slice_tasks,
                total_payload_kg=sum(t.payload_kg for t in slice_tasks),
                required_capabilities=tuple(
                    sorted({c for t in slice_tasks for c in t.required_capabilities})
                ),
                max_priority=max(t.priority for t in slice_tasks),
                earliest_deadline_t=min(deadlines) if deadlines else None,
                reason="split from parent batch",
            )
        )
    return out


def policy_to_dict(policy: BatchPolicyConfig) -> dict[str, Any]:
    return asdict(policy)
