"""Intelligent order prioritization, DAG task decomposition, and fulfillment orchestration.

Extends the repository's existing ``OrderManagementSystem``, ``ReservationLedger``,
``FulfillmentPipeline``, and ``battery_energy`` without duplicating them.
Provides:
  - Configurable ``OrderPriorityEngine`` (``fifo``, ``priority``, ``deadline_aware``,
    ``weighted``) with anti-starvation aging and explainable score breakdowns
  - Explicit multi-stage task decomposition (``PICK`` -> ``TRANSPORT`` -> ``DELIVER``
    -> ``CONSOLIDATE``) with cycle-free dependency validation
  - Partial-fulfillment and deadline-violation tracking
  - Idempotent order orchestration state & execution timeline
"""
from __future__ import annotations

import enum
import math
import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .orders_oms import PRIORITY_MAP, normalize_priority
from .warehouse_events import validate_order_transition


class SchedulingPolicy(str, enum.Enum):
    """Supported order prioritization policies."""

    FIFO = "fifo"
    PRIORITY = "priority"
    DEADLINE_AWARE = "deadline_aware"
    WEIGHTED = "weighted"


class TaskKind(str, enum.Enum):
    """Decomposed executable task types for one customer order."""

    PICK = "PICK"
    TRANSPORT = "TRANSPORT"
    DELIVER = "DELIVER"
    CONSOLIDATE = "CONSOLIDATE"
    CHARGE_INTERRUPT = "CHARGE_INTERRUPT"


@dataclass(frozen=True)
class PriorityConfig:
    """Configurable weights and anti-starvation threshold for order prioritization."""

    policy: str = SchedulingPolicy.WEIGHTED.value
    w_urgency: float = 0.40
    w_deadline: float = 0.30
    w_age: float = 0.15
    w_size: float = 0.10
    w_workload: float = 0.05
    starvation_age_s: float = 120.0
    deadline_window_s: float = 300.0

    def __post_init__(self) -> None:
        valid = {p.value for p in SchedulingPolicy}
        if self.policy not in valid:
            raise ValueError(f"policy must be one of {sorted(valid)}, got {self.policy!r}")
        if not math.isfinite(self.starvation_age_s) or self.starvation_age_s < 0.0:
            raise ValueError("starvation_age_s must be finite and >= 0")
        if not math.isfinite(self.deadline_window_s) or self.deadline_window_s <= 0.0:
            raise ValueError("deadline_window_s must be finite and > 0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PriorityDecision:
    """Explainable priority score for one order at scheduling time."""

    order_id: str
    policy: str
    score: float
    starved: bool
    age_s: float
    deadline_slack_s: float | None
    factors: dict[str, float]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class OrderPriorityEngine:
    """Explainable, starvation-resistant order prioritization engine."""

    def __init__(self, config: PriorityConfig | None = None) -> None:
        self.config = config or PriorityConfig()

    def score_order(
        self,
        order_id: str,
        *,
        priority: str,
        created_at: float,
        now: float,
        item_count: int = 1,
        deadline_at: float | None = None,
        estimated_duration_s: float = 30.0,
        dependency_count: int = 0,
        active_orders_count: int = 0,
        available_robots_count: int = 1,
    ) -> PriorityDecision:
        """Score one order (higher score = scheduled earlier)."""
        cfg = self.config
        prio_name = normalize_priority(priority)
        prio_num = PRIORITY_MAP[prio_name]
        age_s = max(0.0, float(now) - float(created_at))
        starved = cfg.starvation_age_s > 0.0 and age_s >= cfg.starvation_age_s
        slack_s = (
            float(deadline_at) - float(now) - float(estimated_duration_s)
            if deadline_at is not None
            else None
        )

        urgency_f = prio_num / 3.0
        if slack_s is None:
            deadline_f = 0.25
        elif slack_s <= 0.0:
            deadline_f = 1.5
        else:
            deadline_f = max(0.0, min(1.0, 1.0 - slack_s / cfg.deadline_window_s))
        age_f = min(2.0, age_s / max(1.0, cfg.starvation_age_s))
        size_f = max(0.0, 1.0 - min(1.0, max(0, item_count - 1) / 8.0))
        load_ratio = active_orders_count / max(1, available_robots_count)
        workload_f = min(1.0, load_ratio / 3.0) * (1.0 if prio_num >= 2 else 0.3)

        if cfg.policy == SchedulingPolicy.FIFO.value:
            score = age_s
            reason = f"FIFO order age={age_s:.1f}s"
        elif cfg.policy == SchedulingPolicy.PRIORITY.value:
            score = (100.0 if starved else 0.0) + prio_num * 10.0 + min(9.9, age_s * 0.01)
            reason = f"priority={prio_name}" + (" (starvation boost)" if starved else "")
        elif cfg.policy == SchedulingPolicy.DEADLINE_AWARE.value:
            score = (
                (10.0 if starved else 0.0)
                + deadline_f * 5.0
                + urgency_f * 1.5
                + age_f * 0.5
            )
            slack_txt = "none" if slack_s is None else f"{slack_s:.1f}s"
            reason = f"deadline_slack={slack_txt}, priority={prio_name}" + (
                " (starvation boost)" if starved else ""
            )
        else:
            base = (
                cfg.w_urgency * urgency_f
                + cfg.w_deadline * deadline_f
                + cfg.w_age * age_f
                + cfg.w_size * size_f
                + cfg.w_workload * workload_f
            )
            # Slight penalty when blocked on many prerequisites; strong boost when starving.
            dep_adj = max(0.0, 1.0 - 0.05 * max(0, dependency_count))
            score = (10.0 if starved else 0.0) + base * dep_adj
            reason = (
                f"weighted(prio={prio_name}, deadline_f={deadline_f:.2f}, "
                f"age={age_s:.1f}s, items={item_count})"
                + (" [starvation boost]" if starved else "")
            )

        return PriorityDecision(
            order_id=order_id,
            policy=cfg.policy,
            score=round(score, 4),
            starved=starved,
            age_s=round(age_s, 2),
            deadline_slack_s=None if slack_s is None else round(slack_s, 2),
            factors={
                "urgency": round(urgency_f, 3),
                "deadline": round(deadline_f, 3),
                "age": round(age_f, 3),
                "size": round(size_f, 3),
                "workload": round(workload_f, 3),
            },
            reason=reason,
        )

    def rank_orders(
        self,
        orders: Sequence[Mapping[str, Any]],
        *,
        now: float,
        available_robots_count: int = 1,
    ) -> list[PriorityDecision]:
        """Return orders sorted highest-priority first with full explanations."""
        active_cnt = len(orders)
        decisions = [
            self.score_order(
                str(o["order_id"]),
                priority=str(o.get("priority", "NORMAL")),
                created_at=float(o.get("created_at", 0.0)),
                now=now,
                item_count=int(o.get("item_count", len(o.get("items", ())))),
                deadline_at=(
                    None if o.get("deadline_at") is None else float(o["deadline_at"])
                ),
                estimated_duration_s=float(o.get("estimated_duration_s", 30.0)),
                dependency_count=int(o.get("dependency_count", 0)),
                active_orders_count=active_cnt,
                available_robots_count=available_robots_count,
            )
            for o in orders
        ]
        decisions.sort(key=lambda d: (-d.score, -d.age_s, d.order_id))
        return decisions


@dataclass
class DecomposedTask:
    """Single executable warehouse task inside an order dependency DAG."""

    task_id: str
    order_id: str
    kind: TaskKind
    sku: str = ""
    quantity: int = 0
    source_node: str = ""
    target_node: str = ""
    depends_on: tuple[str, ...] = ()
    status: str = "PENDING"  # PENDING | READY | IN_PROGRESS | COMPLETED | FAILED | CANCELLED
    assigned_robot: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        d["depends_on"] = list(self.depends_on)
        return d


def decompose_order(
    order_id: str,
    lines: Sequence[Mapping[str, Any]],
    *,
    workstation_node: str,
    consolidate: bool = True,
) -> list[DecomposedTask]:
    """Transform order line items into an explicit dependency DAG.

    Each line item becomes ``PICK -> TRANSPORT -> DELIVER``. When ``consolidate``
    is True and there is at least one line, a final ``CONSOLIDATE`` task depends
    on all ``DELIVER`` tasks for the order.
    """
    if not lines:
        raise ValueError(f"order {order_id!r} has no line items to decompose")
    tasks: list[DecomposedTask] = []
    deliver_ids: list[str] = []
    for idx, line in enumerate(lines, start=1):
        sku = str(line.get("sku", "")).strip().upper()
        qty = int(line.get("quantity", 1))
        pickup = str(line.get("pickup_node", ""))
        drop = str(line.get("dropoff_node") or workstation_node)
        pick_id = f"{order_id}:L{idx}:PICK"
        trans_id = f"{order_id}:L{idx}:TRANSPORT"
        deliv_id = f"{order_id}:L{idx}:DELIVER"
        tasks.append(
            DecomposedTask(
                task_id=pick_id,
                order_id=order_id,
                kind=TaskKind.PICK,
                sku=sku,
                quantity=qty,
                source_node=pickup,
                target_node=pickup,
                status="READY",
            )
        )
        tasks.append(
            DecomposedTask(
                task_id=trans_id,
                order_id=order_id,
                kind=TaskKind.TRANSPORT,
                sku=sku,
                quantity=qty,
                source_node=pickup,
                target_node=drop,
                depends_on=(pick_id,),
            )
        )
        tasks.append(
            DecomposedTask(
                task_id=deliv_id,
                order_id=order_id,
                kind=TaskKind.DELIVER,
                sku=sku,
                quantity=qty,
                source_node=drop,
                target_node=drop,
                depends_on=(trans_id,),
            )
        )
        deliver_ids.append(deliv_id)

    if consolidate:
        tasks.append(
            DecomposedTask(
                task_id=f"{order_id}:CONSOLIDATE",
                order_id=order_id,
                kind=TaskKind.CONSOLIDATE,
                target_node=workstation_node,
                depends_on=tuple(deliver_ids),
            )
        )
    return tasks


def validate_task_dag(tasks: Sequence[DecomposedTask]) -> None:
    """Raise ``ValueError`` if task dependencies reference missing IDs or form a cycle."""
    by_id = {t.task_id: t for t in tasks}
    for task in tasks:
        for dep in task.depends_on:
            if dep not in by_id:
                raise ValueError(f"task {task.task_id!r} depends on unknown task {dep!r}")
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(tid: str) -> None:
        if tid in visited:
            return
        if tid in visiting:
            raise ValueError(f"cyclic task dependency detected at {tid!r}")
        visiting.add(tid)
        for dep in by_id[tid].depends_on:
            _dfs(dep)
        visiting.remove(tid)
        visited.add(tid)

    for tid in by_id:
        _dfs(tid)


@dataclass
class OrchestratedOrderRecord:
    """Lightweight orchestration state record wrapping DAG tasks and timeline."""

    order_id: str
    priority: str
    status: str
    created_at: float
    deadline_at: float | None
    workstation_node: str
    allow_partial: bool
    tasks: dict[str, DecomposedTask] = field(default_factory=dict)
    timeline: list[dict[str, Any]] = field(default_factory=list)
    completed_at: float | None = None
    partial_shortages: list[dict[str, Any]] = field(default_factory=list)

    def ready_tasks(self) -> list[DecomposedTask]:
        done = {tid for tid, t in self.tasks.items() if t.status == "COMPLETED"}
        out: list[DecomposedTask] = []
        for task in self.tasks.values():
            if task.status in ("PENDING", "READY") and all(d in done for d in task.depends_on):
                task.status = "READY"
                out.append(task)
        return out

    def progress_pct(self) -> float:
        if not self.tasks:
            return 0.0
        done = sum(1 for t in self.tasks.values() if t.status == "COMPLETED")
        return round((done / len(self.tasks)) * 100.0, 1)

    def is_delayed(self, now: float) -> bool:
        if self.deadline_at is None:
            return False
        ref = self.completed_at if self.completed_at is not None else now
        return ref > self.deadline_at

    def to_dict(self, now: float = 0.0) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "priority": self.priority,
            "status": self.status,
            "created_at": round(self.created_at, 2),
            "deadline_at": None if self.deadline_at is None else round(self.deadline_at, 2),
            "completed_at": None if self.completed_at is None else round(self.completed_at, 2),
            "workstation_node": self.workstation_node,
            "allow_partial": self.allow_partial,
            "progress_pct": self.progress_pct(),
            "delayed": self.is_delayed(now),
            "tasks": [t.to_dict() for t in self.tasks.values()],
            "partial_shortages": list(self.partial_shortages),
            "timeline": list(self.timeline[-30:]),
        }


class OrderOrchestrator:
    """Thread-safe coordinator for order DAG lifecycle, deadlines, and partial fulfillment."""

    def __init__(self, priority_config: PriorityConfig | None = None) -> None:
        self._lock = threading.RLock()
        self.priority_engine = OrderPriorityEngine(priority_config)
        self.orders: dict[str, OrchestratedOrderRecord] = {}
        self._assigned_tasks: dict[str, str] = {}

    def register_order(
        self,
        order_id: str,
        lines: Sequence[Mapping[str, Any]],
        *,
        priority: str = "NORMAL",
        workstation_node: str,
        created_at: float = 0.0,
        deadline_at: float | None = None,
        allow_partial: bool = False,
        partial_shortages: Sequence[Mapping[str, Any]] = (),
    ) -> OrchestratedOrderRecord:
        """Idempotently register and decompose an order into validated DAG tasks."""
        prio = normalize_priority(priority)
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is not None:
                return existing
            decomposed = decompose_order(
                order_id, lines, workstation_node=workstation_node
            )
            validate_task_dag(decomposed)
            rec = OrchestratedOrderRecord(
                order_id=order_id,
                priority=prio,
                status="VALIDATED",
                created_at=float(created_at),
                deadline_at=None if deadline_at is None else float(deadline_at),
                workstation_node=workstation_node,
                allow_partial=bool(allow_partial),
                tasks={t.task_id: t for t in decomposed},
                timeline=[
                    {
                        "t": round(created_at, 2),
                        "event": "ORDER_DECOMPOSED",
                        "detail": f"{len(decomposed)} DAG tasks created",
                    }
                ],
                partial_shortages=[dict(s) for s in partial_shortages],
            )
            self.orders[order_id] = rec
            return rec

    def transition_order(self, order_id: str, target_status: str, t: float, detail: str = "") -> str:
        with self._lock:
            rec = self.orders[order_id]
            nxt = target_status.strip().upper()
            if not validate_order_transition(rec.status, nxt):
                raise ValueError(f"invalid order transition {rec.status} -> {nxt} for {order_id}")
            rec.status = nxt
            if nxt in ("FULFILLED", "COMPLETED", "PARTIAL") and rec.completed_at is None:
                rec.completed_at = float(t)
            rec.timeline.append({"t": round(t, 2), "event": f"STATUS_{nxt}", "detail": detail})
            return rec.status

    _TERMINAL_ORDER_STATUSES = frozenset({"FULFILLED", "COMPLETED", "PARTIAL", "CANCELLED", "FAILED"})

    def assign_task(self, order_id: str, task_id: str, robot_id: str, t: float) -> DecomposedTask:
        """Assign a ready task to ``robot_id``, enforcing dependencies & preventing duplicates."""
        with self._lock:
            rec = self.orders[order_id]
            if rec.status in self._TERMINAL_ORDER_STATUSES:
                raise ValueError(f"cannot assign task on {rec.status} order {order_id}")
            task = rec.tasks[task_id]
            if task.status not in ("PENDING", "READY"):
                if task.status == "IN_PROGRESS" and self._assigned_tasks.get(task_id) == robot_id:
                    return task
                raise ValueError(f"task {task_id!r} is {task.status}, expected PENDING or READY")
            if task_id in self._assigned_tasks and self._assigned_tasks[task_id] != robot_id:
                raise ValueError(
                    f"task {task_id!r} already assigned to {self._assigned_tasks[task_id]!r}"
                )
            for dep in task.depends_on:
                if rec.tasks[dep].status != "COMPLETED":
                    raise ValueError(f"prerequisite task {dep!r} is not COMPLETED")
            task.status = "IN_PROGRESS"
            task.assigned_robot = robot_id
            self._assigned_tasks[task_id] = robot_id
            rec.timeline.append(
                {"t": round(t, 2), "event": "TASK_ASSIGNED", "detail": f"{task_id} -> {robot_id}"}
            )
            return task

    def complete_task(self, order_id: str, task_id: str, t: float) -> list[DecomposedTask]:
        """Mark ``task_id`` completed and return newly unlocked ready tasks."""
        with self._lock:
            rec = self.orders[order_id]
            if rec.status in self._TERMINAL_ORDER_STATUSES:
                raise ValueError(f"cannot complete task on {rec.status} order {order_id}")
            task = rec.tasks[task_id]
            if task.status != "IN_PROGRESS":
                raise ValueError(f"task {task_id!r} is {task.status}, must be IN_PROGRESS to complete")
            task.status = "COMPLETED"
            self._assigned_tasks.pop(task_id, None)
            rec.timeline.append({"t": round(t, 2), "event": "TASK_COMPLETED", "detail": task_id})
            newly_ready = rec.ready_tasks()
            if all(tk.status == "COMPLETED" for tk in rec.tasks.values()):
                target = "PARTIAL" if rec.partial_shortages else "FULFILLED"
                self.transition_order(order_id, target, t, detail="all DAG tasks complete")
            return newly_ready

    def cancel_order(self, order_id: str, t: float, reason: str = "operator cancel") -> OrchestratedOrderRecord:
        with self._lock:
            rec = self.orders[order_id]
            if not validate_order_transition(rec.status, "CANCELLED"):
                raise ValueError(f"cannot cancel {rec.status} order {order_id}")
            for task in rec.tasks.values():
                if task.status not in ("COMPLETED", "FAILED"):
                    task.status = "CANCELLED"
                    self._assigned_tasks.pop(task.task_id, None)
            rec.status = "CANCELLED"
            rec.timeline.append({"t": round(t, 2), "event": "ORDER_CANCELLED", "detail": reason})
            return rec

    def snapshot(self, now: float = 0.0) -> dict[str, Any]:
        with self._lock:
            items = [r.to_dict(now) for r in self.orders.values()]
            delayed = sum(1 for r in items if r["delayed"])
            completed = sum(1 for r in items if r["status"] in ("FULFILLED", "COMPLETED"))
            partial = sum(1 for r in items if r["status"] == "PARTIAL")
            failed = sum(1 for r in items if r["status"] == "FAILED")
            return {
                "policy": self.priority_engine.config.to_dict(),
                "summary": {
                    "total_orders": len(items),
                    "completed_orders": completed,
                    "partial_orders": partial,
                    "failed_orders": failed,
                    "delayed_orders": delayed,
                },
                "orders": items,
            }
