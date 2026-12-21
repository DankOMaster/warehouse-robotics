#!/usr/bin/env python3
"""Minimal reservation/queue fleet coordinator baseline (FR-F4, ADR-008).

Coordination model implemented here:

* **Queueing.** Orders arrive, are dispatched by capability matching, and only
  start when their whole route can be reserved.
* **Reservation.** A robot reserves every node and every lane of its route
  atomically: all-or-nothing. It then releases each node/lane as it advances.
  Because a robot never holds reservations while waiting for more, the baseline
  cannot deadlock; the cost is reduced concurrency on shared aisles. This is
  the documented "minimal baseline", not the full negotiation/RMF behaviour.
* **Order lifecycle.** PENDING -> IN_PROGRESS -> COMPLETED, with REJECTED for
  default-deny/invalid orders, FAILED for a confirmed failed execution, and
  NEEDS_VERIFICATION for an ambiguous pick/drop outcome (FR-F6). Verification
  is never guessed: an ambiguous outcome parks the order until an operator
  resolves it.
* **Idempotency.** Re-submitting a request with the same idempotency key
  returns the existing order and never creates a duplicate (FR-F6).
* **Comms loss.** The whole route is released to the robot at assignment, so a
  robot that loses connectivity finishes its released base and reports on
  reconnect (FR-F3 store-and-forward). The order is only marked COMPLETED
  after that reconciliation, and it records that comms were lost.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .dispatch import (
    DEFAULT_MIN_BATTERY,
    Assignment,
    OrderRequest,
    Rejection,
    RobotState,
    select_robot,
)
from .facility_model import FacilityMap


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different request."""


class OrderState(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    NEEDS_VERIFICATION = "NEEDS_VERIFICATION"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


TERMINAL_STATES = {
    OrderState.COMPLETED,
    OrderState.FAILED,
    OrderState.REJECTED,
    OrderState.CANCELLED,
}

# A delay reason is free text from a robot gateway, so it is bounded before it
# enters responses, events and logs.
MAX_DELAY_REASON = 200


def _finite_non_negative(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number >= 0")
    number = float(value)
    if not math.isfinite(number) or number < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    return number


@dataclass
class ChargeTask:
    """Internal charge dispatch for one robot (not a WMS order).

    The robot reserves a lane route to the nearest reachable charging station,
    docks on arrival, and recharges only while ``tick`` advances simulated
    time. It is released back to the available pool once battery reaches
    ``charge_resume`` (hysteresis above ``charge_threshold`` so a robot does
    not oscillate between charging and dispatch)."""

    robot_id: str
    charge_node: str
    node_ids: tuple[str, ...]
    started_at: float = 0.0
    docked: bool = False
    docked_at: float | None = None


@dataclass
class RobotHold:
    """A robot whose position/payload state is unconfirmed after a failed or
    ambiguous outcome reported mid-route.

    The robot stays unavailable and keeps reserving the node it last
    confirmed and the lane it was driving, so no other robot can be routed
    into where it may physically be, until a positive position confirmation
    (:meth:`FleetCoordinator.clear_hold`)."""

    robot_id: str
    reason: str
    since: float
    order_id: str
    node_ids: tuple[str, ...]
    edge_ids: tuple[str, ...]


@dataclass
class ProgressReport:
    """A timestamped progress/ETA report from one robot gateway (ADR-015).

    The robot states where it is on its reserved route and how many seconds it
    still needs. The coordinator stores that statement; it does not verify it
    and does not extrapolate it. A report adds no time window to any
    reservation. ``reported_at`` is coordinator time ``t`` supplied by the
    caller, not a wall-clock reading."""

    robot_id: str
    order_id: str | None
    node_id: str
    route_index: int
    route_length: int
    eta_seconds: float | None
    delay_reason: str
    reported_at: float

    @property
    def fraction(self) -> float:
        """Route index as a fraction of the nodes left behind (0..1)."""
        if self.route_length <= 1:
            return 1.0
        return min(1.0, max(0.0, self.route_index / (self.route_length - 1)))

    def snapshot(self, now: float | None = None, stale_after: float = 0.0) -> dict[str, Any]:
        age = None if now is None else round(max(0.0, now - self.reported_at), 3)
        return {
            "robot_id": self.robot_id,
            "order_id": self.order_id,
            "node_id": self.node_id,
            "route_index": self.route_index,
            "route_length": self.route_length,
            "fraction": round(self.fraction, 3),
            "eta_seconds": (
                None if self.eta_seconds is None else round(self.eta_seconds, 3)
            ),
            "delay_reason": self.delay_reason,
            "reported_at": round(self.reported_at, 3),
            "age_seconds": age,
            "stale": None if age is None else age > stale_after,
        }


@dataclass
class Order:
    order_id: str
    idempotency_key: str
    request: OrderRequest
    state: OrderState = OrderState.PENDING
    robot_id: str | None = None
    route_nodes: tuple[str, ...] = ()
    route_edges: tuple[str, ...] = ()
    rejection_reason: str = ""
    rejection_detail: str = ""
    queue_detail: str = ""
    comms_lost: bool = False
    created_at: float = 0.0
    started_at: float | None = None
    completed_at: float | None = None
    history: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float | None:
        if self.started_at is None or self.completed_at is None:
            return None
        return self.completed_at - self.started_at

    def snapshot(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "idempotency_key": self.idempotency_key,
            "task_type": self.request.task_type,
            "pickup_node": self.request.pickup_node,
            "dropoff_node": self.request.dropoff_node,
            "state": self.state.value,
            "robot_id": self.robot_id,
            "comms_lost": self.comms_lost,
            "rejection_reason": self.rejection_reason,
            "rejection_detail": self.rejection_detail,
            "queue_detail": self.queue_detail,
            "created_at": round(self.created_at, 3),
            "started_at": None if self.started_at is None else round(self.started_at, 3),
            "completed_at": (
                None if self.completed_at is None else round(self.completed_at, 3)
            ),
            "duration": None if self.duration is None else round(self.duration, 3),
        }


def _request_differences(old: OrderRequest, new: OrderRequest) -> list[str]:
    """Names of the fields that differ between two requests (``order_id`` excluded:
    the API generates a fresh one for every call, so a replay legitimately differs)."""
    fields = (
        "task_type",
        "required_capabilities",
        "pickup_node",
        "dropoff_node",
        "require_verified",
        "priority",
        "robot_id",
    )
    return [f for f in fields if getattr(old, f) != getattr(new, f)]


class FleetCoordinator:
    """Reservation/queue baseline over one facility model and a robot set."""

    def __init__(
        self,
        facility: FacilityMap,
        robots: dict[str, RobotState],
        min_battery: float = DEFAULT_MIN_BATTERY,
        battery_range_m: float = 400.0,
        charge_threshold: float = 0.30,
        charge_resume: float = 0.80,
        charge_rate: float = 0.01,
        progress_stale_after: float = 60.0,
        avoid_occupied_nodes: bool = False,
    ) -> None:
        if progress_stale_after < 0:
            raise ValueError("progress_stale_after must be >= 0")
        self.facility = facility
        self.robots = robots
        self.min_battery = min_battery
        self.battery_range_m = battery_range_m
        self.charge_threshold = charge_threshold
        self.charge_resume = charge_resume
        self.charge_rate = charge_rate
        self.progress_stale_after = progress_stale_after
        self.avoid_occupied_nodes = avoid_occupied_nodes
        self.orders: list[Order] = []
        self.node_owner: dict[str, str] = {}
        self.edge_owner: dict[str, str] = {}
        self.routes: dict[str, tuple[str, ...]] = {}
        self.route_edges: dict[str, tuple[str, ...]] = {}
        self.route_index: dict[str, int] = {}
        self.offline: set[str] = set()
        self.paused: set[str] = set()
        self.dynamic_blocked_nodes: dict[str, str] = {}
        self.dynamic_blocked_edges: dict[str, str] = {}
        self.yield_tasks: dict[str, str] = {}
        self._resume_after_yield: dict[str, list[str]] = {}
        self._yield_cooldown_until: dict[str, float] = {}
        # Indexes that keep lookups independent of backlog size: the order-id
        # index, the PENDING worklist and each robot's active order. Without them
        # every submit/lookup/complete scanned ``self.orders`` and per-order cost
        # grew with the queue (measured by the ``cycle`` benchmark workload).
        self._by_key: dict[str, Order] = {}
        self._by_id: dict[str, Order] = {}
        self._pending: list[Order] = []
        self._active: dict[str, Order] = {}
        self._offline_completions: dict[str, float] = {}
        self.charge_tasks: dict[str, ChargeTask] = {}
        self.holds: dict[str, RobotHold] = {}
        # Latest robot-reported progress/ETA per robot. Runtime-only: these
        # statements describe a live route and are dropped on restart and when
        # the route ends (``_release``).
        self.progress: dict[str, ProgressReport] = {}
        self.last_t = 0.0
        self.events: list[str] = []
        # Derived KPI and bottleneck analytics accumulators (not persisted in snapshot).
        self._analytics_t0: float | None = None
        self._analytics_now: float = 0.0
        self._robot_busy_s: dict[str, float] = {}
        self._robot_charging_s: dict[str, float] = {}
        self._charge_cycles: dict[str, int] = {}
        self._robot_orders_completed: dict[str, int] = {}
        self._node_reserved_at: dict[str, float] = {}
        self._edge_reserved_at: dict[str, float] = {}
        self._node_reserved_s: dict[str, float] = {}
        self._edge_reserved_s: dict[str, float] = {}
        self._node_res_count: dict[str, int] = {}
        self._edge_res_count: dict[str, int] = {}
        self._node_wait_s: dict[str, float] = {}
        self._edge_wait_s: dict[str, float] = {}
        self._node_wait_count: dict[str, int] = {}
        self._edge_wait_count: dict[str, int] = {}
        self._order_blocked_since: dict[str, tuple[float, set[str], set[str]]] = {}

    def _touch_time(self, t: float | None) -> float:
        now = self.last_t if t is None else float(t)
        if now > self._analytics_now:
            self._analytics_now = now
        if self._analytics_t0 is None:
            self._analytics_t0 = now
        else:
            self._analytics_t0 = min(self._analytics_t0, now)
        return now

    def _set_node_owner(self, node_id: str, robot_id: str, t: float) -> None:
        prev = self.node_owner.get(node_id)
        if prev != robot_id:
            if prev is not None:
                self._del_node_owner(node_id, t)
            self._node_reserved_at[node_id] = t
            self._node_res_count[node_id] = self._node_res_count.get(node_id, 0) + 1
        elif node_id not in self._node_reserved_at:
            self._node_reserved_at[node_id] = t
        self.node_owner[node_id] = robot_id

    def _del_node_owner(self, node_id: str, t: float) -> None:
        if node_id in self.node_owner:
            del self.node_owner[node_id]
        start = self._node_reserved_at.pop(node_id, None)
        if start is not None:
            self._node_reserved_s[node_id] = self._node_reserved_s.get(node_id, 0.0) + max(
                0.0, t - start
            )

    def _set_edge_owner(self, edge_id: str, robot_id: str, t: float) -> None:
        prev = self.edge_owner.get(edge_id)
        if prev != robot_id:
            if prev is not None:
                self._del_edge_owner(edge_id, t)
            self._edge_reserved_at[edge_id] = t
            self._edge_res_count[edge_id] = self._edge_res_count.get(edge_id, 0) + 1
        elif edge_id not in self._edge_reserved_at:
            self._edge_reserved_at[edge_id] = t
        self.edge_owner[edge_id] = robot_id

    def _del_edge_owner(self, edge_id: str, t: float) -> None:
        if edge_id in self.edge_owner:
            del self.edge_owner[edge_id]
        start = self._edge_reserved_at.pop(edge_id, None)
        if start is not None:
            self._edge_reserved_s[edge_id] = self._edge_reserved_s.get(edge_id, 0.0) + max(
                0.0, t - start
            )

    def _flush_order_blocker_time(self, order_id: str, t: float) -> tuple[set[str], set[str]]:
        entry = self._order_blocked_since.get(order_id)
        if entry is None:
            return set(), set()
        prev_t, prev_nodes, prev_edges = entry
        dt_wait = max(0.0, t - prev_t)
        if dt_wait > 0.0:
            for node_id in prev_nodes:
                self._node_wait_s[node_id] = self._node_wait_s.get(node_id, 0.0) + dt_wait
            for edge_id in prev_edges:
                self._edge_wait_s[edge_id] = self._edge_wait_s.get(edge_id, 0.0) + dt_wait
        return prev_nodes, prev_edges

    def _clear_order_blockers(self, order_id: str, t: float) -> None:
        self._flush_order_blocker_time(order_id, t)
        self._order_blocked_since.pop(order_id, None)

    def _record_order_blockers(
        self,
        order: Order,
        t: float,
        occupied: dict[str, str],
        assignment: Assignment | None = None,
    ) -> None:
        block_nodes: set[str] = set()
        block_edges: set[str] = set()
        if assignment is not None:
            rid = assignment.robot_id
            for node_id in assignment.node_ids:
                owner = self.node_owner.get(node_id)
                if (owner is not None and owner != rid) or (
                    self.avoid_occupied_nodes
                    and occupied.get(node_id) not in (None, rid)
                ):
                    block_nodes.add(node_id)
            for edge_id in assignment.edge_ids:
                owner = self.edge_owner.get(edge_id)
                if owner is not None and owner != rid:
                    block_edges.add(edge_id)
        else:
            dyn_nodes = set(self.dynamic_blocked_nodes)
            dyn_edges = set(self.dynamic_blocked_edges)
            best_nodes: tuple[str, ...] | None = None
            best_edges: tuple[str, ...] | None = None
            best_dur = float("inf")
            best_rid = ""
            candidates = (
                [order.request.robot_id]
                if order.request.robot_id
                else sorted(self.robots)
            )
            for rid in candidates:
                robot = self.robots.get(rid)
                if robot is None or not robot.at_node:
                    continue
                leg1 = self.facility.shortest_path(
                    robot.at_node,
                    order.request.pickup_node,
                    blocked_nodes=dyn_nodes,
                    blocked_edges=dyn_edges,
                )
                leg2 = self.facility.shortest_path(
                    order.request.pickup_node,
                    order.request.dropoff_node,
                    blocked_nodes=dyn_nodes,
                    blocked_edges=dyn_edges,
                )
                if leg1 is None or leg2 is None:
                    continue
                dur = leg1.duration + leg2.duration
                if dur < best_dur:
                    best_dur = dur
                    best_nodes = leg1.node_ids + leg2.node_ids[1:]
                    best_edges = leg1.edge_ids + leg2.edge_ids
                    best_rid = rid
            if best_nodes is not None and best_edges is not None:
                for node_id in best_nodes:
                    owner = self.node_owner.get(node_id)
                    if (owner is not None and owner != best_rid) or (
                        occupied.get(node_id) not in (None, best_rid)
                    ):
                        block_nodes.add(node_id)
                for edge_id in best_edges:
                    owner = self.edge_owner.get(edge_id)
                    if owner is not None and owner != best_rid:
                        block_edges.add(edge_id)
        prev_nodes, prev_edges = self._flush_order_blocker_time(order.order_id, t)
        for node_id in block_nodes - prev_nodes:
            self._node_wait_count[node_id] = self._node_wait_count.get(node_id, 0) + 1
        for edge_id in block_edges - prev_edges:
            self._edge_wait_count[edge_id] = self._edge_wait_count.get(edge_id, 0) + 1
        self._order_blocked_since[order.order_id] = (t, block_nodes, block_edges)

    # ---- intake -------------------------------------------------------
    def submit(self, request: OrderRequest, t: float = 0.0) -> Order:
        self._touch_time(t)
        existing = self._by_key.get(request.idempotency_key)
        if existing is not None:
            changed = _request_differences(existing.request, request)
            if changed:
                raise IdempotencyConflict(
                    f"idempotency key {request.idempotency_key!r} was already used "
                    f"for order {existing.order_id!r} with a different request "
                    f"({', '.join(changed)})"
                )
            self._log(t, f"idempotent replay for key {request.idempotency_key!r}")
            return existing
        if request.order_id in self._by_id:
            raise ValueError(
                f"order_id {request.order_id!r} already exists with a different idempotency key"
            )

        order = Order(
            order_id=request.order_id,
            idempotency_key=request.idempotency_key,
            request=request,
            created_at=t,
        )
        self.orders.append(order)
        self._by_key[request.idempotency_key] = order
        self._by_id[order.order_id] = order
        order.history.append(f"t={t:.2f} submitted")
        for node_id in (request.pickup_node, request.dropoff_node):
            if node_id not in self.facility.nodes:
                order.state = OrderState.REJECTED
                order.rejection_reason = "INVALID_ORDER"
                order.rejection_detail = f"unknown facility node {node_id!r}"
                order.history.append(f"t={t:.2f} rejected: unknown node {node_id!r}")
                return order
        self._pending.append(order)
        return order

    # ---- dispatch -----------------------------------------------------
    def _all_blocked_nodes(self, exclude_robot: str | None = None) -> set[str]:
        blocked = {
            n for n, owner in self.node_owner.items() if owner != exclude_robot
        }
        blocked.update(self.dynamic_blocked_nodes)
        return blocked

    def _all_blocked_edges(self, exclude_robot: str | None = None) -> set[str]:
        blocked = {
            e for e, owner in self.edge_owner.items() if owner != exclude_robot
        }
        blocked.update(self.dynamic_blocked_edges)
        return blocked

    def _occupied_node_owners(self) -> dict[str, str]:
        if not self.avoid_occupied_nodes:
            return {}
        return {
            robot.at_node: robot_id
            for robot_id, robot in self.robots.items()
            if robot.at_node
        }

    def assign_pending(self, t: float = 0.0) -> list[Order]:
        """Dispatch and reserve every PENDING order that can start now."""
        self._touch_time(t)
        started: list[Order] = []
        pending = list(self._pending)
        pending.sort(key=lambda o: (-o.request.priority, o.created_at, o.order_id))
        occupied = self._occupied_node_owners()
        for order in pending:
            assignment = select_robot(
                order.request,
                self.robots,
                self.facility,
                self.min_battery,
                blocked_nodes=self._all_blocked_nodes(),
                blocked_edges=self._all_blocked_edges(),
                low_battery_retryable=self._has_chargers(),
                recovering=(
                    set(self.charge_tasks)
                    | set(self.holds)
                    | set(self.paused)
                    | set(self.yield_tasks)
                ),
                offline=self.offline,
                occupied_nodes=occupied,
            )
            if isinstance(assignment, Rejection):
                if assignment.retryable:
                    # Transient denial (busy robot, low battery, lanes reserved
                    # by another robot): keep the order queued for the next
                    # dispatch pass instead of rejecting it permanently.
                    order.queue_detail = assignment.detail
                    order.history.append(
                        f"t={t:.2f} queued: {assignment.detail}"
                    )
                    self._record_order_blockers(order, t, occupied)
                    continue
                self._clear_order_blockers(order.order_id, t)
                order.state = OrderState.REJECTED
                order.rejection_reason = assignment.reason
                order.rejection_detail = assignment.detail
                order.history.append(
                    f"t={t:.2f} denied ({assignment.reason}): {assignment.detail}"
                )
                continue
            self._try_start(order, assignment, t, started, occupied)
        # Orders this pass could not start stay queued; the rest left PENDING.
        self._pending = [o for o in pending if o.state is OrderState.PENDING]
        return started

    def _try_start(
        self,
        order: Order,
        assignment: Assignment,
        t: float,
        started: list[Order],
        occupied: dict[str, str] | None = None,
    ) -> None:
        robot_id = assignment.robot_id
        node_ids = assignment.node_ids
        edge_ids = assignment.edge_ids
        if not self._try_reserve(robot_id, node_ids, edge_ids, t=t):
            order.queue_detail = "route held by another robot"
            order.history.append(f"t={t:.2f} queued: route held by another robot")
            self._record_order_blockers(order, t, occupied or {}, assignment=assignment)
            return
        self._clear_order_blockers(order.order_id, t)

        order.state = OrderState.IN_PROGRESS
        order.robot_id = robot_id
        order.route_nodes = node_ids
        order.route_edges = edge_ids
        order.started_at = t
        order.queue_detail = ""
        order.history.append(
            f"t={t:.2f} started on {robot_id} ({len(node_ids)} nodes, "
            f"{len(edge_ids)} lanes reserved)"
        )
        robot = self.robots[robot_id]
        robot.available = False
        self._active[robot_id] = order
        self.routes[robot_id] = node_ids
        self.route_edges[robot_id] = edge_ids
        self.route_index[robot_id] = 0
        self._log(t, f"{order.order_id} started on {robot_id}")
        started.append(order)

    def _try_reserve(
        self,
        robot_id: str,
        node_ids: tuple[str, ...],
        edge_ids: tuple[str, ...],
        t: float | None = None,
    ) -> bool:
        now = self._touch_time(t)
        for node_id in node_ids:
            owner = self.node_owner.get(node_id)
            if owner is not None and owner != robot_id:
                return False
        for edge_id in edge_ids:
            owner = self.edge_owner.get(edge_id)
            if owner is not None and owner != robot_id:
                return False
        for node_id in node_ids:
            self._set_node_owner(node_id, robot_id, now)
        for edge_id in edge_ids:
            self._set_edge_owner(edge_id, robot_id, now)
        return True

    # ---- execution ----------------------------------------------------
    def active_order(self, robot_id: str) -> Order | None:
        return self._active.get(robot_id)

    def advance_to(self, robot_id: str, node_id: str, t: float = 0.0) -> None:
        """Record that a robot reached ``node_id``; release nodes it has left."""
        self._touch_time(t)
        route = self.routes.get(robot_id)
        if route is None:
            raise KeyError(f"robot {robot_id!r} holds no route")
        if node_id not in route:
            raise KeyError(f"node {node_id!r} is not on the route of {robot_id!r}")
        # A route may legitimately revisit a node (a pickup that is not on the
        # way from the robot's position to the dropoff forces a retrace), so
        # look for the node from the current index onwards, never before it.
        current = self.route_index[robot_id]
        try:
            index = route.index(node_id, current)
        except ValueError:
            raise ValueError(
                f"{robot_id!r} cannot move backwards along its route"
            ) from None
        # Only release a node/lane that the route does not visit again: a route
        # that retraces a lane lists it twice, and releasing it on the first pass
        # would drop the reservation the robot still needs later.
        upcoming_nodes = set(route[index:])
        for passed in route[:index]:
            if passed in upcoming_nodes:
                continue
            if self.node_owner.get(passed) == robot_id:
                self._del_node_owner(passed, t)
        edges = self.route_edges[robot_id]
        upcoming_edges = set(edges[index:])
        for passed_edge in edges[:index]:
            if passed_edge in upcoming_edges:
                continue
            if self.edge_owner.get(passed_edge) == robot_id:
                self._del_edge_owner(passed_edge, t)
        self.route_index[robot_id] = index
        self.robots[robot_id].at_node = node_id

        task = self.charge_tasks.get(robot_id)
        if (
            task is not None
            and not task.docked
            and node_id == task.charge_node
            and index == len(route) - 1
        ):
            task.docked = True
            task.docked_at = t
            self._log(t, f"{robot_id} docked at charger node {node_id}")

        yield_target = self.yield_tasks.get(robot_id)
        if yield_target is not None and node_id == yield_target and index == len(route) - 1:
            self._finish_yield(robot_id, t)

    def _finish_yield(
        self,
        robot_id: str,
        t: float,
        cooldown_s: float = 0.0,
    ) -> None:
        siding = self.yield_tasks.pop(robot_id, None)
        if cooldown_s > 0.0:
            self._yield_cooldown_until[robot_id] = float(t) + float(cooldown_s)
        self._release(robot_id, t=t)
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        robot = self.robots[robot_id]
        robot.available = (
            robot_id not in self.holds and robot_id not in self.charge_tasks
        )
        self._log(t, f"{robot_id} cleared aisle by yielding to siding {siding}")
        for waiting_id in self._resume_after_yield.pop(robot_id, []):
            if waiting_id in self.paused:
                self.resume_robot(
                    waiting_id, t=t, reason=f"{robot_id} cleared to siding {siding}"
                )

    # ---- charging -----------------------------------------------------
    def _has_chargers(self) -> bool:
        return any(
            asset.available and asset.parent_node in self.facility.nodes
            for asset in self.facility.assets_of_type("charging_station")
        )

    def maybe_send_to_charge(self, robot_id: str, t: float = 0.0) -> bool:
        """Dispatch an idle, low-battery robot to the nearest reachable charger.

        Returns True when a charge route was reserved. The robot keeps its
        normal lane reservations while driving to the station, so charging
        obeys the same traffic rules as order work. A robot already at a
        charger node docks immediately; one with an empty battery (0%) is
        stranded and is left alone rather than sent driving on nothing."""
        robot = self.robots.get(robot_id)
        if robot is None:
            return False
        if (
            not robot.available
            or robot_id in self.offline
            or robot_id in self.paused
            or robot_id in self.yield_tasks
            or robot_id in self._active
            or robot_id in self.charge_tasks
        ):
            return False
        if not (0.0 < robot.battery < self.charge_threshold):
            return False

        # Charger contention: a charger node hosts at most one robot — skip
        # nodes already claimed by another robot's charge task (docked or
        # still en route).
        claimed = {
            task.charge_node
            for rid, task in self.charge_tasks.items()
            if rid != robot_id
        }
        best: tuple[str, Any] | None = None
        for asset in self.facility.assets_of_type("charging_station"):
            if not asset.available or asset.parent_node not in self.facility.nodes:
                continue
            node_id = asset.parent_node
            if node_id in claimed:
                continue
            route = self.facility.shortest_path(
                robot.at_node,
                node_id,
                blocked_nodes=self.node_owner,
                blocked_edges=self.edge_owner,
            )
            if route is not None and (
                best is None or route.duration < best[1].duration
            ):
                best = (node_id, route)
        if best is None:
            return False

        charge_node, route = best
        if not self._try_reserve(robot_id, route.node_ids, route.edge_ids, t=t):
            return False

        self._touch_time(t)
        self._charge_cycles[robot_id] = self._charge_cycles.get(robot_id, 0) + 1
        robot.available = False
        self.routes[robot_id] = route.node_ids
        self.route_edges[robot_id] = route.edge_ids
        self.route_index[robot_id] = 0
        task = ChargeTask(
            robot_id=robot_id,
            charge_node=charge_node,
            node_ids=route.node_ids,
            started_at=t,
            docked=not route.edge_ids,
            docked_at=t if not route.edge_ids else None,
        )
        self.charge_tasks[robot_id] = task
        self._log(
            t,
            f"{robot_id} dispatched to charger at {charge_node} "
            f"(battery {robot.battery:.0%})",
        )
        return True

    def tick(self, dt: float, t: float = 0.0) -> None:
        """Advance charging for docked robots by ``dt`` seconds of sim time.

        Callers without a simulation clock (e.g. a live robot gateway) drive
        this explicitly; the coordinator itself has no wall-clock assumption."""
        self._touch_time(t)
        if dt <= 0:
            return
        for robot_id, task in list(self.charge_tasks.items()):
            if not task.docked:
                continue
            robot = self.robots[robot_id]
            robot.battery = min(1.0, robot.battery + self.charge_rate * dt)
            if robot.battery >= self.charge_resume:
                self._finish_charge(robot_id, t)

    def _finish_charge(self, robot_id: str, t: float) -> None:
        robot = self.robots[robot_id]
        self._release(robot_id, t=t)
        robot.available = True
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        task = self.charge_tasks.pop(robot_id, None)
        if task is not None:
            self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
                0.0, t - task.started_at
            )
        self._log(t, f"{robot_id} charged to {robot.battery:.0%}; back in service")

    def set_battery(self, robot_id: str, level: float, t: float = 0.0) -> None:
        """Record a *reported* state of charge (0..1) and react to it.

        This is the live-gateway counterpart of ``consume_distance``/``tick``
        (which model battery in simulation): a docked robot that reports at or
        above ``charge_resume`` returns to service, and an idle robot below
        ``charge_threshold`` is sent to a charger. Raises ``ValueError`` for a
        non-finite or out-of-range level and ``KeyError`` for an unknown robot."""
        if not (level == level and 0.0 <= level <= 1.0):
            raise ValueError(f"battery level must be within 0..1, got {level!r}")
        robot = self.robots[robot_id]
        robot.battery = float(level)
        task = self.charge_tasks.get(robot_id)
        if task is not None:
            if task.docked and robot.battery >= self.charge_resume:
                self._finish_charge(robot_id, t)
        else:
            self.maybe_send_to_charge(robot_id, t)

    def consume_distance(self, robot_id: str, distance: float) -> None:
        robot = self.robots[robot_id]
        robot.battery = max(0.0, robot.battery - distance / self.battery_range_m)

    def complete_route(self, robot_id: str, t: float = 0.0) -> Order | None:
        """Finish the active order once the robot has reported its last node.

        Raises ``ValueError`` if the final route node has not been reported."""
        order = self.active_order(robot_id)
        if order is None:
            return None
        route = self.routes.get(robot_id, ())
        if route and self.route_index.get(robot_id, 0) < len(route) - 1:
            # Completing early would release every reservation under a robot
            # that is still driving its route.
            raise ValueError(
                f"{robot_id!r} has not reported the final route node "
                f"{route[-1]!r} (last reported {route[self.route_index.get(robot_id, 0)]!r}); "
                "route cannot be completed"
            )
        if robot_id in self.offline:
            self._offline_completions[robot_id] = t
            order.history.append(
                f"t={t:.2f} released base completed while offline; awaiting reconciliation"
            )
            self._log(t, f"{order.order_id} base completed offline on {robot_id}")
            return None
        return self._finalise(order, t)

    def _finalise(self, order: Order, t: float) -> Order:
        order.state = OrderState.COMPLETED
        order.completed_at = t
        order.history.append(f"t={t:.2f} completed")
        if order.robot_id is not None:
            self._robot_orders_completed[order.robot_id] = (
                self._robot_orders_completed.get(order.robot_id, 0) + 1
            )
        self._detach_robot(order, t=t)
        self._log(t, f"{order.order_id} completed")
        return order

    def _detach_robot(self, order: Order, t: float | None = None) -> None:
        """Release the robot's route resources, but only if ``order`` owns them.

        Resources are keyed by robot, not by order. An order parked in
        NEEDS_VERIFICATION no longer owns its former robot's reservations (the
        robot may already be executing another order), so resolving it later
        must not release, reset or free anything that now belongs to the
        robot's current order."""
        robot_id = order.robot_id
        if robot_id is None or self._active.get(robot_id) is not order:
            return
        now = self._touch_time(t)
        if order.started_at is not None:
            self._robot_busy_s[robot_id] = self._robot_busy_s.get(robot_id, 0.0) + max(
                0.0, now - order.started_at
            )
        self._release(robot_id, t=now)
        self.robots[robot_id].available = True
        self._active.pop(robot_id, None)
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        self._offline_completions.pop(robot_id, None)

    def _hold_or_release(self, order: Order, reason: str, t: float) -> None:
        """Free the robot if its position is known, otherwise hold it in place.

        If the robot already reported the final route node its position is
        known and everything is released as before. Mid-route it may be
        stopped anywhere on its current lane, so the last confirmed node, the
        lane it was driving and the node ahead stay reserved and the robot
        stays unavailable until :meth:`clear_hold`."""
        robot_id = order.robot_id
        if robot_id is None or self._active.get(robot_id) is not order:
            return
        route = self.routes.get(robot_id, ())
        index = self.route_index.get(robot_id, 0)
        if not route or index >= len(route) - 1:
            self._detach_robot(order, t=t)
            return
        now = self._touch_time(t)
        if order.started_at is not None:
            self._robot_busy_s[robot_id] = self._robot_busy_s.get(robot_id, 0.0) + max(
                0.0, now - order.started_at
            )
        edges = self.route_edges.get(robot_id, ())
        keep_nodes = tuple(route[index : index + 2])
        keep_edges = tuple(edges[index : index + 1])
        self._release(robot_id, t=now)
        for node_id in keep_nodes:
            self._set_node_owner(node_id, robot_id, now)
        for edge_id in keep_edges:
            self._set_edge_owner(edge_id, robot_id, now)
        self.robots[robot_id].available = False
        self._active.pop(robot_id, None)
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        self._offline_completions.pop(robot_id, None)
        self.holds[robot_id] = RobotHold(
            robot_id, reason, t, order.order_id, keep_nodes, keep_edges
        )
        order.history.append(
            f"t={t:.2f} {robot_id} held at {route[index]!r} ({reason}); "
            "lane stays reserved until its position is confirmed"
        )
        self._log(t, f"{robot_id} held at {route[index]} ({reason})")

    def abort_charge(self, robot_id: str, t: float = 0.0, reason: str = "charge route failed") -> bool:
        """Give up a charge task whose route could not be driven.

        Like a failed outcome mid-route, the robot's position is unconfirmed,
        so it is held (last node, lane, node ahead stay reserved) rather than
        released. A robot that already reached its charger (route finished)
        is simply returned to service. Returns False if no charge task exists."""
        task = self.charge_tasks.get(robot_id)
        if task is None:
            return False
        route = self.routes.get(robot_id, ())
        index = self.route_index.get(robot_id, 0)
        edges = self.route_edges.get(robot_id, ())
        del self.charge_tasks[robot_id]
        self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
            0.0, t - task.started_at
        )
        self._release(robot_id, t=t)
        robot = self.robots[robot_id]
        for container in (self.routes, self.route_edges, self.route_index):
            container.pop(robot_id, None)
        if not route or index >= len(route) - 1:
            robot.available = True
            self._log(t, f"{robot_id} charge task aborted at {robot.at_node} ({reason})")
            return True
        keep_nodes = tuple(route[index : index + 2])
        keep_edges = tuple(edges[index : index + 1])
        for node_id in keep_nodes:
            self._set_node_owner(node_id, robot_id, t)
        for edge_id in keep_edges:
            self._set_edge_owner(edge_id, robot_id, t)
        robot.available = False
        self.holds[robot_id] = RobotHold(robot_id, reason, t, "", keep_nodes, keep_edges)
        self._log(t, f"{robot_id} held at {route[index]} ({reason})")
        return True

    def clear_hold(
        self, robot_id: str, node_id: str, t: float = 0.0, force: bool = False
    ) -> None:
        """Positively confirm where a held robot is and return it to service.

        ``node_id`` must be inside the area the hold still reserves (its last
        confirmed node, the lane it was driving, the node ahead) unless
        ``force`` is set for an operator who has verified the robot elsewhere.
        Raises ``KeyError`` if the robot is not held and ``ValueError`` for an
        unknown node or a position outside the held area."""
        hold = self.holds.get(robot_id)
        if hold is None:
            raise KeyError(f"robot {robot_id!r} is not held")
        if node_id not in self.facility.nodes:
            raise ValueError(f"unknown facility node {node_id!r}")
        if node_id not in hold.node_ids and not force:
            raise ValueError(
                f"{node_id!r} is outside the area held for {robot_id!r} "
                f"({', '.join(hold.node_ids)}); confirm with force after "
                "verifying the robot's position"
            )
        self._release(robot_id, t=t)
        del self.holds[robot_id]
        robot = self.robots[robot_id]
        robot.at_node = node_id
        robot.available = robot_id not in self.charge_tasks
        self._log(t, f"{robot_id} hold cleared at {node_id}")

    def _release(self, robot_id: str, t: float | None = None) -> None:
        now = self._touch_time(t)
        self.progress.pop(robot_id, None)
        for node_id in [n for n, owner in self.node_owner.items() if owner == robot_id]:
            self._del_node_owner(node_id, now)
        for edge_id in [e for e, owner in self.edge_owner.items() if owner == robot_id]:
            self._del_edge_owner(edge_id, now)

    # ---- progress and wait estimates ----------------------------------
    def report_progress(
        self,
        robot_id: str,
        *,
        eta_seconds: float | None = None,
        delay_reason: str = "",
        t: float = 0.0,
    ) -> ProgressReport:
        """Record a robot's own progress/ETA statement for its current route.

        ``eta_seconds`` is the remaining time the robot reports; ``None`` means
        it gives no time. ``delay_reason`` is optional free text. The report is
        stored against the robot and the current route index; it never changes
        a reservation, the queue order or an order state. Raises ``KeyError``
        when the robot holds no route and ``ValueError`` for a bad ETA or
        reason."""
        route = self.routes.get(robot_id)
        if route is None:
            raise KeyError(f"robot {robot_id!r} holds no reserved route")
        eta = None if eta_seconds is None else _finite_non_negative(eta_seconds, "eta_seconds")
        if not isinstance(delay_reason, str):
            raise ValueError("delay_reason must be a string")
        reason = delay_reason.strip()
        if len(reason) > MAX_DELAY_REASON:
            raise ValueError(
                f"delay_reason must be at most {MAX_DELAY_REASON} characters"
            )
        index = self.route_index.get(robot_id, 0)
        order = self._active.get(robot_id)
        report = ProgressReport(
            robot_id=robot_id,
            order_id=None if order is None else order.order_id,
            node_id=route[index],
            route_index=index,
            route_length=len(route),
            eta_seconds=eta,
            delay_reason=reason,
            reported_at=float(t),
        )
        self.progress[robot_id] = report
        detail = f"ETA {eta:.1f}s" if eta is not None else "no ETA"
        if reason:
            detail += f", delay: {reason}"
        self._log(
            t,
            f"{robot_id} progress {index + 1}/{len(route)} at {route[index]} ({detail})",
        )
        return report

    def robot_progress(self, robot_id: str) -> ProgressReport | None:
        """Latest stored report for ``robot_id``, or ``None``."""
        return self.progress.get(robot_id)

    def progress_view(self, robot_id: str | None, now: float | None = None) -> dict[str, Any] | None:
        """JSON view of a robot's latest report, with age and staleness."""
        if robot_id is None:
            return None
        report = self.progress.get(robot_id)
        if report is None:
            return None
        return report.snapshot(self._now(now), self.progress_stale_after)

    def _now(self, now: float | None) -> float:
        return self.last_t if now is None else float(now)

    def queue_wait_estimate(self, now: float | None = None) -> dict[str, Any]:
        """Lower bound on the wait for a queued order, from reported ETAs.

        The bound is the longest fresh remaining time among robots that hold a
        reservation or a charge task. It is a lower bound, not an arrival
        estimate: a queued order has no assigned robot and no fixed route yet,
        and a robot without a fresh report contributes nothing. Robots that
        hold resources but have no usable report are listed so a caller can
        see that the bound is incomplete."""
        moment = self._now(now)
        holders = (
            set(self.node_owner.values())
            | set(self.edge_owner.values())
            | set(self.charge_tasks)
        )
        fresh: list[tuple[str, float]] = []
        stale: list[str] = []
        unreported: list[str] = []
        for holder in sorted(holders):
            report = self.progress.get(holder)
            if report is None or report.eta_seconds is None:
                unreported.append(holder)
                continue
            if moment - report.reported_at > self.progress_stale_after:
                stale.append(holder)
                continue
            fresh.append((holder, report.eta_seconds))
        return {
            "estimate_seconds": (
                None if not fresh else round(max(eta for _, eta in fresh), 3)
            ),
            "kind": "lower_bound",
            "basis": (
                "longest reported remaining time among robots that hold a "
                "reservation or a charge task"
            ),
            "reporting_robots": [robot_id for robot_id, _ in fresh],
            "stale_robots": stale,
            "unreported_robots": unreported,
        }

    def order_snapshot(self, order: Order, now: float | None = None) -> dict[str, Any]:
        """Order JSON plus live progress or a queue wait estimate.

        ``progress`` is set for an IN_PROGRESS order with a report from its
        robot. ``wait_estimate`` is set for a PENDING order. Both are ``None``
        otherwise. Neither field is persisted: they describe live reports."""
        data = order.snapshot()
        data["progress"] = (
            self.progress_view(order.robot_id, now)
            if order.state is OrderState.IN_PROGRESS
            else None
        )
        data["wait_estimate"] = (
            self.queue_wait_estimate(now) if order.state is OrderState.PENDING else None
        )
        return data

    # ---- verification and connectivity --------------------------------
    def report_outcome(
        self, order_id: str, confirmed: bool | None, t: float = 0.0
    ) -> Order:
        """Report a pick/drop outcome; ``None`` means ambiguous (needs verification)."""
        order = self._order(order_id)
        if order.state not in (OrderState.IN_PROGRESS, OrderState.NEEDS_VERIFICATION):
            raise ValueError(
                f"order {order_id!r} is {order.state.value}; outcome cannot be reported"
            )
        if confirmed is None:
            order.state = OrderState.NEEDS_VERIFICATION
            order.history.append(
                f"t={t:.2f} ambiguous pick/drop outcome; parked for verification"
            )
            self._hold_or_release(order, "ambiguous pick/drop outcome", t)
            self._log(t, f"{order_id} needs verification")
            return order
        if confirmed:
            if order.state is OrderState.NEEDS_VERIFICATION:
                order.history.append(f"t={t:.2f} verification confirmed")
                return self._finalise(order, t)
            order.history.append(f"t={t:.2f} outcome confirmed")
            return self._finalise(order, t)
        order.state = OrderState.FAILED
        order.completed_at = t
        order.history.append(f"t={t:.2f} outcome reported failed")
        self._hold_or_release(order, "outcome reported failed", t)
        self._log(t, f"{order_id} failed")
        return order

    def go_offline(self, robot_id: str, t: float = 0.0) -> None:
        self.offline.add(robot_id)
        order = self.active_order(robot_id)
        if order is not None:
            order.comms_lost = True
            order.history.append(
                f"t={t:.2f} connectivity lost; robot continues its released base"
            )
        self._log(t, f"{robot_id} offline; released base continues")

    def go_online(self, robot_id: str, t: float = 0.0) -> Order | None:
        self.offline.discard(robot_id)
        order = self.active_order(robot_id)
        self._log(t, f"{robot_id} online")
        if robot_id in self._offline_completions and order is not None:
            completed = self._finalise(order, t)
            completed.history.append(f"t={t:.2f} reconciled after reconnect")
            return completed
        return order

    def pause_robot(
        self, robot_id: str, t: float = 0.0, reason: str = "instantAction startPause"
    ) -> bool:
        """Pause a robot in place while preserving any held route reservations."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        already = robot_id in self.paused
        self.paused.add(robot_id)
        order = self.active_order(robot_id)
        if not already:
            if order is not None:
                order.history.append(f"t={t:.2f} {robot_id} paused ({reason})")
            self._log(t, f"{robot_id} paused ({reason})")
        return not already

    def resume_robot(
        self, robot_id: str, t: float = 0.0, reason: str = "instantAction stopPause"
    ) -> bool:
        """Resume a previously paused robot."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        was_paused = robot_id in self.paused
        self.paused.discard(robot_id)
        order = self.active_order(robot_id)
        if was_paused:
            if order is not None:
                order.history.append(f"t={t:.2f} {robot_id} resumed ({reason})")
            self._log(t, f"{robot_id} resumed ({reason})")
        return was_paused

    def cancel_order(
        self, order_id: str, t: float = 0.0, reason: str = "instantAction cancelOrder"
    ) -> Order:
        """Cancel a PENDING, IN_PROGRESS or NEEDS_VERIFICATION order and free its route."""
        order = self._order(order_id)
        if order.state in TERMINAL_STATES:
            raise ValueError(
                f"order {order_id!r} is already terminal ({order.state.value})"
            )
        if order.state is OrderState.PENDING:
            self._pending = [o for o in self._pending if o.order_id != order_id]
            self._clear_order_blockers(order_id, t)
        elif order.state is OrderState.IN_PROGRESS:
            self._detach_robot(order, t=t)
        order.state = OrderState.CANCELLED
        order.completed_at = t
        order.queue_detail = ""
        order.rejection_reason = "CANCELLED"
        order.rejection_detail = reason
        order.history.append(f"t={t:.2f} cancelled ({reason})")
        self._log(t, f"{order.order_id} cancelled ({reason})")
        return order

    # ---- dynamic obstacles, re-routing, and deadlock resolution -------
    def set_dynamic_obstacle(
        self,
        nodes: tuple[str, ...] | list[str] = (),
        edges: tuple[str, ...] | list[str] = (),
        reason: str = "dynamic obstacle",
        t: float = 0.0,
    ) -> None:
        """Mark facility nodes/lanes temporarily blocked by a dynamic obstacle."""
        for node_id in nodes:
            if node_id not in self.facility.nodes:
                raise KeyError(f"unknown facility node {node_id!r}")
        for edge_id in edges:
            if edge_id not in self.facility.edges:
                raise KeyError(f"unknown facility edge {edge_id!r}")
        for node_id in nodes:
            self.dynamic_blocked_nodes[node_id] = reason
        for edge_id in edges:
            self.dynamic_blocked_edges[edge_id] = reason
        self._log(
            t,
            f"dynamic obstacle active ({reason}): "
            f"nodes={sorted(nodes) or '-'} edges={sorted(edges) or '-'}",
        )

    def clear_dynamic_obstacle(
        self,
        nodes: tuple[str, ...] | list[str] = (),
        edges: tuple[str, ...] | list[str] = (),
        t: float = 0.0,
    ) -> None:
        """Remove dynamic obstacle blocks (or all blocks if none specified)."""
        if not nodes and not edges:
            self.dynamic_blocked_nodes.clear()
            self.dynamic_blocked_edges.clear()
            self._log(t, "all dynamic obstacles cleared")
            return
        for node_id in nodes:
            self.dynamic_blocked_nodes.pop(node_id, None)
        for edge_id in edges:
            self.dynamic_blocked_edges.pop(edge_id, None)
        self._log(
            t,
            f"dynamic obstacle cleared: nodes={sorted(nodes) or '-'} edges={sorted(edges) or '-'}",
        )

    def _remaining_route(self, robot_id: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        route = self.routes.get(robot_id, ())
        edges = self.route_edges.get(robot_id, ())
        idx = self.route_index.get(robot_id, 0)
        return route[idx:], edges[idx:]

    def route_blocked_by_obstacle(self, robot_id: str) -> bool:
        """True if ``robot_id``'s remaining route hits a dynamic obstacle or blocked zone."""
        rem_nodes, rem_edges = self._remaining_route(robot_id)
        if not rem_nodes:
            return False
        for node_id in rem_nodes[1:]:
            if node_id in self.dynamic_blocked_nodes:
                return True
            if node_id in self.facility.blocked_nodes():
                return True
        for edge_id in rem_edges:
            if edge_id in self.dynamic_blocked_edges:
                return True
            edge = self.facility.edges.get(edge_id)
            if edge is not None and not self.facility.is_traversable(edge):
                return True
        return False

    def reroute_robot(
        self,
        robot_id: str,
        t: float = 0.0,
        reason: str = "dynamic obstacle ahead",
        avoid_robots: bool = True,
    ) -> bool:
        """Atomically re-route an active robot around dynamic obstacles/reservations.

        Returns True when a new conflict-free route was reserved; returns False
        (preserving the existing safe hold/reservation) if no bypass exists.
        """
        order = self._active.get(robot_id)
        route = self.routes.get(robot_id)
        if order is None or not route or robot_id in self.holds:
            return False
        idx = self.route_index.get(robot_id, 0)
        current_node = route[idx]

        blocked_nodes = self._all_blocked_nodes(exclude_robot=robot_id)
        blocked_edges = self._all_blocked_edges(exclude_robot=robot_id)
        if avoid_robots:
            for other_id, other in self.robots.items():
                if other_id != robot_id and other.at_node:
                    blocked_nodes.add(other.at_node)
        blocked_nodes.discard(current_node)

        pickup = order.request.pickup_node
        dropoff = order.request.dropoff_node
        # If pickup has not yet been reached on the remaining nodes, preserve two-leg routing.
        if current_node != pickup and pickup in route[idx + 1 :]:
            leg1 = self.facility.shortest_path(
                current_node, pickup, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
            )
            leg2 = (
                None
                if leg1 is None
                else self.facility.shortest_path(
                    pickup, dropoff, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
                )
            )
            if leg1 is None or leg2 is None:
                return False
            new_nodes = leg1.node_ids + leg2.node_ids[1:]
            new_edges = leg1.edge_ids + leg2.edge_ids
        else:
            leg = self.facility.shortest_path(
                current_node, dropoff, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
            )
            if leg is None:
                return False
            new_nodes = leg.node_ids
            new_edges = leg.edge_ids

        # Verify no conflict before releasing existing reservations.
        for n in new_nodes:
            owner = self.node_owner.get(n)
            if owner is not None and owner != robot_id:
                return False
        for e in new_edges:
            owner = self.edge_owner.get(e)
            if owner is not None and owner != robot_id:
                return False

        self._release(robot_id, t=t)
        self._try_reserve(robot_id, new_nodes, new_edges, t=t)
        order.route_nodes = new_nodes
        order.route_edges = new_edges
        self.routes[robot_id] = new_nodes
        self.route_edges[robot_id] = new_edges
        self.route_index[robot_id] = 0
        order.history.append(
            f"t={t:.2f} rerouted ({reason}): {' -> '.join(new_nodes)}"
        )
        self._log(t, f"{robot_id} rerouted ({reason}): {' -> '.join(new_nodes)}")
        return True

    def reroute_impacted(self, t: float = 0.0) -> list[str]:
        """Re-route every active robot whose remaining path hits a dynamic obstacle."""
        rerouted: list[str] = []
        for robot_id in sorted(self._active):
            if self.route_blocked_by_obstacle(robot_id):
                if self.reroute_robot(robot_id, t=t, reason="dynamic obstacle"):
                    rerouted.append(robot_id)
        return rerouted

    def _find_siding_route(
        self,
        robot_id: str,
        avoid_nodes: set[str],
    ):
        robot = self.robots[robot_id]
        blocked_nodes = self._all_blocked_nodes(exclude_robot=robot_id)
        blocked_edges = self._all_blocked_edges(exclude_robot=robot_id)
        for other_id, other in self.robots.items():
            if other_id != robot_id and other.at_node:
                blocked_nodes.add(other.at_node)
        blocked_nodes.discard(robot.at_node)

        candidates = []
        for node_id, node in self.facility.nodes.items():
            if node_id == robot.at_node or node_id in avoid_nodes or node_id in blocked_nodes:
                continue
            route = self.facility.shortest_path(
                robot.at_node,
                node_id,
                blocked_nodes=blocked_nodes,
                blocked_edges=blocked_edges,
            )
            if route is not None:
                # Prefer stations/junctions off the main aisle, then shortest duration.
                pref = 0 if node.node_type in ("station", "junction", "charging") else 1
                candidates.append((pref, route.duration, node_id, route))
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        return candidates[0][2], candidates[0][3]

    def yield_to_siding(
        self,
        robot_id: str,
        avoid_nodes: set[str] | None = None,
        t: float = 0.0,
        reason: str = "head-on deadlock yield",
    ) -> str | None:
        """Park ``robot_id`` at a conflict-free siding node so another robot can pass.

        If ``robot_id`` has an active order, that order is safely returned to
        PENDING so it will re-dispatch once the corridor clears. Returns the
        target siding node ID, or None if no conflict-free siding exists.
        """
        robot = self.robots.get(robot_id)
        if robot is None or robot_id in self.holds or robot_id in self.offline:
            return None
        if robot_id in self.yield_tasks:
            return self.yield_tasks[robot_id]
        if t < self._yield_cooldown_until.get(robot_id, -1.0):
            return None

        avoid = set(avoid_nodes or ())
        choice = self._find_siding_route(robot_id, avoid)
        if choice is None:
            # Relax avoid_nodes so any reachable node not owned by another robot works.
            choice = self._find_siding_route(robot_id, set())
        if choice is None:
            return None
        siding_node, route = choice

        if not self._can_reserve_yield(robot_id, route.node_ids, route.edge_ids):
            return None

        active = self._active.get(robot_id)
        if active is not None:
            self._detach_robot(active, t=t)
            active.state = OrderState.PENDING
            active.robot_id = None
            active.started_at = None
            active.queue_detail = f"yielded at {robot.at_node} ({reason})"
            active.history.append(
                f"t={t:.2f} yielded {robot_id} to {siding_node} ({reason}); order re-queued"
            )
            if active not in self._pending:
                self._pending.append(active)

        if not self._try_reserve_yield(robot_id, route.node_ids, route.edge_ids, t=t):
            return None
        robot.available = False
        self.routes[robot_id] = route.node_ids
        self.route_edges[robot_id] = route.edge_ids
        self.route_index[robot_id] = 0
        self.yield_tasks[robot_id] = siding_node
        self._log(t, f"{robot_id} yielding to siding {siding_node} ({reason})")
        return siding_node

    def _can_reserve_yield(
        self,
        robot_id: str,
        node_ids: tuple[str, ...],
        edge_ids: tuple[str, ...],
    ) -> bool:
        """Check whether the yield egress path can be reserved without mutating state."""
        for node_id in node_ids[1:]:
            owner = self.node_owner.get(node_id)
            if owner is not None and owner != robot_id:
                return False
        for edge_id in edge_ids:
            owner = self.edge_owner.get(edge_id)
            if owner is not None and owner != robot_id:
                return False
        return True

    def _try_reserve_yield(
        self,
        robot_id: str,
        node_ids: tuple[str, ...],
        edge_ids: tuple[str, ...],
        t: float | None = None,
    ) -> bool:
        """Reserve the egress path to a siding, tolerating an incoming reservation on start."""
        now = self._touch_time(t)
        if not self._can_reserve_yield(robot_id, node_ids, edge_ids):
            return False
        if self.node_owner.get(node_ids[0]) is None:
            self._set_node_owner(node_ids[0], robot_id, now)
        for node_id in node_ids[1:]:
            self._set_node_owner(node_id, robot_id, now)
        for edge_id in edge_ids:
            self._set_edge_owner(edge_id, robot_id, now)
        return True

    def detect_deadlocks(self) -> list[dict[str, Any]]:
        """Detect head-on contention, occupied-path blocks, and wait-for cycles."""
        findings: list[dict[str, Any]] = []
        wait_for: dict[str, set[str]] = {}
        robot_at = {
            rid: r.at_node for rid, r in self.robots.items() if r.at_node
        }

        # 1. Active route intersecting another robot's physical node or reservation.
        for rid in sorted(list(self._active) + list(self.yield_tasks) + list(self.charge_tasks)):
            rem_nodes, _ = self._remaining_route(rid)
            for other_id, other_node in sorted(robot_at.items()):
                if other_id != rid and other_node in rem_nodes[1:]:
                    wait_for.setdefault(rid, set()).add(other_id)
                    findings.append(
                        {
                            "kind": "occupied_corridor",
                            "blocked_robot": rid,
                            "blocking_robot": other_id,
                            "node": other_node,
                        }
                    )
            for n in rem_nodes[1:]:
                owner = self.node_owner.get(n)
                if owner is not None and owner != rid:
                    wait_for.setdefault(rid, set()).add(owner)

        for blocker, waiters in self._resume_after_yield.items():
            for waiter in waiters:
                if waiter != blocker:
                    wait_for.setdefault(waiter, set()).add(blocker)

        # 2. Pending orders blocked by reservations or another robot's position.
        for order in self._pending:
            candidates = (
                [order.request.robot_id]
                if order.request.robot_id
                else sorted(self.robots)
            )
            eligible_paths: list[tuple[float, str, set[str], list[str]]] = []
            for rid in candidates:
                robot = self.robots.get(rid)
                if (
                    robot is None
                    or not robot.at_node
                    or rid in self.holds
                    or rid in self.offline
                ):
                    continue
                clear_p = self.facility.shortest_path(robot.at_node, order.request.pickup_node)
                clear_d = self.facility.shortest_path(
                    order.request.pickup_node, order.request.dropoff_node
                )
                if clear_p is None or clear_d is None:
                    continue
                path_nodes = set(clear_p.node_ids) | set(clear_d.node_ids)
                blockers = sorted(
                    {
                        self.node_owner[n]
                        for n in path_nodes
                        if n in self.node_owner and self.node_owner[n] != rid
                    }
                    | {
                        other_id
                        for other_id, onode in robot_at.items()
                        if other_id != rid and onode in path_nodes
                    }
                )
                eligible_paths.append((clear_p.duration + clear_d.duration, rid, path_nodes, blockers))
            # If an unconstrained robot is already free to take this order cleanly, don't
            # fabricate wait-for edges from unrelated robots.
            if any(not b for _, _, _, b in eligible_paths):
                continue
            if not eligible_paths:
                continue
            # Otherwise record wait-for against the closest candidate(s).
            eligible_paths.sort(key=lambda item: (item[0], item[1]))
            best_dur, best_rid, best_path, best_blockers = eligible_paths[0]
            for blocker in best_blockers:
                wait_for.setdefault(best_rid, set()).add(blocker)
            findings.append(
                {
                    "kind": "head_on_or_wait",
                    "order_id": order.order_id,
                    "waiting_robot": best_rid,
                    "blockers": best_blockers,
                    "path_nodes": sorted(best_path),
                }
            )

        # 3. Directed wait-for cycles (2-way or 3-way+ intersection deadlocks).
        seen_cycles: set[tuple[str, ...]] = set()
        for start in sorted(wait_for):
            stack: list[tuple[str, list[str]]] = [(start, [start])]
            while stack:
                node, path = stack.pop()
                for nxt in sorted(wait_for.get(node, ())):
                    if nxt == start and len(path) >= 2:
                        canon = tuple(path)
                        if canon not in seen_cycles:
                            seen_cycles.add(canon)
                            findings.append(
                                {
                                    "kind": "wait_for_cycle",
                                    "cycle": list(path),
                                    "size": len(path),
                                }
                            )
                    elif nxt not in path and nxt > start:
                        stack.append((nxt, path + [nxt]))
        return findings

    def resolve_deadlocks(self, t: float = 0.0) -> list[dict[str, Any]]:
        """Attempt dynamic re-routing, cycle breaking, and siding yields."""
        self._touch_time(t)
        actions: list[dict[str, Any]] = []
        for rid in self.reroute_impacted(t):
            actions.append({"action": "rerouted", "robot_id": rid})

        # Check active robots whose remaining route crosses an idle/other robot's node.
        for rid in sorted(list(self._active)):
            rem_nodes, _ = self._remaining_route(rid)
            if not rem_nodes:
                continue
            for other_id in sorted(self.robots):
                if other_id == rid:
                    continue
                other = self.robots[other_id]
                if other.at_node in rem_nodes[1:]:
                    # Prefer yielding an idle robot out of the corridor; if both active,
                    # yield the lower-priority order so the corridor unblocks.
                    if other_id not in self._active and other.available:
                        siding = self.yield_to_siding(
                            other_id, avoid_nodes=set(rem_nodes), t=t,
                            reason=f"clearing corridor for {rid}",
                        )
                        if siding:
                            if len(rem_nodes) > 1 and rem_nodes[1] == other.at_node:
                                self.pause_robot(
                                    rid, t=t, reason=f"waiting for {other_id} to yield"
                                )
                                self._resume_after_yield.setdefault(other_id, []).append(rid)
                            actions.append(
                                {
                                    "action": "yield_to_siding",
                                    "robot_id": other_id,
                                    "siding": siding,
                                    "for_robot": rid,
                                }
                            )
                    elif other_id in self._active:
                        o_self = self._active[rid]
                        o_other = self._active[other_id]
                        if (o_other.request.priority, o_self.order_id) < (
                            o_self.request.priority,
                            o_other.order_id,
                        ):
                            siding = self.yield_to_siding(
                                other_id, avoid_nodes=set(rem_nodes), t=t,
                                reason=f"priority yield to {rid}",
                            )
                            if siding:
                                actions.append(
                                    {
                                        "action": "yield_to_siding",
                                        "robot_id": other_id,
                                        "siding": siding,
                                        "for_robot": rid,
                                    }
                                )

        # Break any 3-way+ multi-robot wait-for cycles before pending scans so
        # the global lowest-priority robot in the cycle yields first.
        if not self.yield_tasks:
            deadlock_findings = self.detect_deadlocks()
            wait_paths = {
                f["waiting_robot"]: set(f.get("path_nodes", ()))
                for f in deadlock_findings
                if f.get("kind") == "head_on_or_wait" and f.get("waiting_robot")
            }
            for finding in deadlock_findings:
                if finding.get("kind") != "wait_for_cycle" or finding.get("size", 0) < 3:
                    continue
                cycle: list[str] = list(finding.get("cycle", []))
                candidates: list[tuple[int, int, str]] = []
                for rid in cycle:
                    robot = self.robots.get(rid)
                    if (
                        robot is None
                        or rid in self.offline
                        or rid in self.holds
                        or rid in self.yield_tasks
                    ):
                        continue
                    is_active = 1 if rid in self._active else 0
                    if is_active:
                        prio = self._active[rid].request.priority
                    else:
                        prio = max(
                            (
                                o.request.priority
                                for o in self._pending
                                if o.request.robot_id == rid
                            ),
                            default=-1000,
                        )
                    candidates.append((is_active, prio, rid))
                if not candidates:
                    continue
                # Yield idle lowest-priority robot first, then lowest active priority.
                candidates.sort(key=lambda item: (item[0], item[1], item[2]))
                for _, _, victim in candidates:
                    avoid = {
                        node
                        for other_id in cycle
                        if other_id != victim
                        for node in self._remaining_route(other_id)[0]
                    }
                    for other_id in cycle:
                        if other_id != victim:
                            avoid |= wait_paths.get(other_id, set())
                    siding = self.yield_to_siding(
                        victim,
                        avoid_nodes=avoid,
                        t=t,
                        reason=f"{len(cycle)}-way intersection deadlock cycle",
                    )
                    if siding:
                        actions.append(
                            {
                                "action": "break_cycle_yield",
                                "robot_id": victim,
                                "siding": siding,
                                "cycle": cycle,
                            }
                        )
                        break

        # Try dispatching any pending orders unlocked by active re-routing/yielding.
        started = self.assign_pending(t)
        for order in started:
            actions.append(
                {"action": "dispatched", "order_id": order.order_id, "robot_id": order.robot_id}
            )

        # If high-priority PENDING orders are still blocked because an idle robot
        # physically occupies a required node on their path, yield that blocker.
        if self._pending and not self.yield_tasks:
            pending = sorted(
                self._pending,
                key=lambda o: (-o.request.priority, o.created_at, o.order_id),
            )
            dyn_nodes = set(self.dynamic_blocked_nodes)
            dyn_edges = set(self.dynamic_blocked_edges)
            for order in pending:
                if order.state is not OrderState.PENDING:
                    continue
                candidates = (
                    [order.request.robot_id]
                    if order.request.robot_id
                    else sorted(self.robots)
                )
                for rid in candidates:
                    robot = self.robots.get(rid)
                    if (
                        robot is None
                        or not robot.available
                        or rid in self.offline
                        or rid in self.paused
                        or rid in self.yield_tasks
                        or not robot.at_node
                    ):
                        continue
                    leg1 = self.facility.shortest_path(
                        robot.at_node,
                        order.request.pickup_node,
                        blocked_nodes=dyn_nodes,
                        blocked_edges=dyn_edges,
                    )
                    leg2 = self.facility.shortest_path(
                        order.request.pickup_node,
                        order.request.dropoff_node,
                        blocked_nodes=dyn_nodes,
                        blocked_edges=dyn_edges,
                    )
                    if leg1 is None or leg2 is None:
                        continue
                    path_nodes = set(leg1.node_ids) | set(leg2.node_ids)
                    for other_id, other in sorted(self.robots.items()):
                        if (
                            other_id != rid
                            and other_id not in self._active
                            and other.available
                            and other_id not in self.yield_tasks
                            and other.at_node in path_nodes
                        ):
                            siding = self.yield_to_siding(
                                other_id,
                                avoid_nodes=path_nodes,
                                t=t,
                                reason=f"unblocking {order.order_id} for {rid}",
                            )
                            if siding:
                                actions.append(
                                    {
                                        "action": "yield_to_siding",
                                        "robot_id": other_id,
                                        "siding": siding,
                                        "for_robot": rid,
                                        "for_order": order.order_id,
                                    }
                                )
                                break
                    break
        return actions

    # ---- reporting ----------------------------------------------------
    def _order(self, order_id: str) -> Order:
        order = self._by_id.get(order_id)
        if order is None:
            raise KeyError(f"unknown order {order_id!r}")
        return order

    def order(self, order_id: str) -> Order:
        """Look an order up by id through the index (backlog-independent)."""
        return self._order(order_id)

    def has_order(self, order_id: str) -> bool:
        return order_id in self._by_id

    def record_event(self, t: float, message: str) -> None:
        """Append an externally observed event (monitors, gateways) to the log."""
        self._log(t, message)

    # The event log is a diagnostic ring buffer: it is persisted and returned
    # in every snapshot, so it must not grow without bound.
    MAX_EVENTS = 10_000

    def _log(self, t: float, message: str) -> None:
        self._touch_time(t)
        self.last_t = max(self.last_t, float(t))
        self.events.append(f"t={t:.2f} {message}")
        excess = len(self.events) - self.MAX_EVENTS
        if excess > 0:
            del self.events[:excess]

    def analytics(self, now: float | None = None) -> dict[str, Any]:
        """Compute live fleet KPIs and lane/node contention analytics."""
        cur_now = self._touch_time(now)
        t0 = cur_now if self._analytics_t0 is None else self._analytics_t0
        window_s = max(0.0, cur_now - t0)

        completed_orders = [o for o in self.orders if o.state is OrderState.COMPLETED]
        cycle_times: list[float] = []
        cycle_samples: list[dict[str, Any]] = []
        queue_waits: list[float] = []

        for o in self.orders:
            if o.started_at is not None:
                queue_waits.append(max(0.0, o.started_at - o.created_at))
            if (
                o.state is OrderState.COMPLETED
                and o.started_at is not None
                and o.completed_at is not None
            ):
                ct = max(0.0, o.completed_at - o.started_at)
                qw = max(0.0, o.started_at - o.created_at)
                cycle_times.append(ct)
                cycle_samples.append(
                    {
                        "order_id": o.order_id,
                        "robot_id": o.robot_id,
                        "cycle_time_s": round(ct, 3),
                        "queue_wait_s": round(qw, 3),
                        "completed_at": round(o.completed_at, 3),
                    }
                )
        cycle_samples.sort(key=lambda item: (item["completed_at"], item["order_id"]))

        pending_waits = [
            max(0.0, cur_now - o.created_at)
            for o in self.orders
            if o.state is OrderState.PENDING
        ]
        all_waits = queue_waits + pending_waits
        avg_cycle = sum(cycle_times) / len(cycle_times) if cycle_times else 0.0
        max_cycle = max(cycle_times) if cycle_times else 0.0
        avg_wait = sum(all_waits) / len(all_waits) if all_waits else 0.0
        max_active_wait = max(pending_waits) if pending_waits else 0.0

        counts = {state.value: 0 for state in OrderState}
        for o in self.orders:
            counts[o.state.value] += 1

        robots_kpi: dict[str, dict[str, Any]] = {}
        util_values: list[float] = []
        effective_horizon = window_s if window_s > 0.0 else 0.0
        for rid, robot in sorted(self.robots.items()):
            busy_s = self._robot_busy_s.get(rid, 0.0)
            active = self._active.get(rid)
            if active is not None and active.started_at is not None:
                busy_s += max(0.0, cur_now - active.started_at)
            charging_s = self._robot_charging_s.get(rid, 0.0)
            charge_task = self.charge_tasks.get(rid)
            if charge_task is not None:
                charging_s += max(0.0, cur_now - charge_task.started_at)
            denom = max(effective_horizon, busy_s, charging_s, 1.0)
            util_pct = (
                min(100.0, (busy_s / denom) * 100.0)
                if (effective_horizon > 0.0 or busy_s > 0.0)
                else 0.0
            )
            util_values.append(util_pct)
            robots_kpi[rid] = {
                "at_node": robot.at_node,
                "available": robot.available,
                "battery": round(robot.battery, 4),
                "executing": rid in self._active,
                "charging": rid in self.charge_tasks,
                "paused": rid in self.paused,
                "yielding": rid in self.yield_tasks,
                "held": rid in self.holds,
                "offline": rid in self.offline,
                "busy_s": round(busy_s, 3),
                "charging_s": round(charging_s, 3),
                "utilization_pct": round(util_pct, 2),
                "charge_cycles": self._charge_cycles.get(rid, 0),
                "orders_completed": self._robot_orders_completed.get(rid, 0),
            }

        # Combine historical waits/reservations with ongoing active waits/reservations.
        live_node_wait_s = dict(self._node_wait_s)
        live_edge_wait_s = dict(self._edge_wait_s)
        for prev_t, prev_nodes, prev_edges in self._order_blocked_since.values():
            dt_live = max(0.0, cur_now - prev_t)
            if dt_live <= 0.0:
                continue
            for node_id in prev_nodes:
                live_node_wait_s[node_id] = live_node_wait_s.get(node_id, 0.0) + dt_live
            for edge_id in prev_edges:
                live_edge_wait_s[edge_id] = live_edge_wait_s.get(edge_id, 0.0) + dt_live

        node_rows: list[dict[str, Any]] = []
        for node_id, node in sorted(self.facility.nodes.items()):
            res_s = self._node_reserved_s.get(node_id, 0.0)
            if node_id in self._node_reserved_at:
                res_s += max(0.0, cur_now - self._node_reserved_at[node_id])
            wait_s = live_node_wait_s.get(node_id, 0.0)
            wait_cnt = self._node_wait_count.get(node_id, 0)
            res_cnt = self._node_res_count.get(node_id, 0)
            node_rows.append(
                {
                    "node_id": node_id,
                    "node_type": node.node_type,
                    "wait_events": wait_cnt,
                    "wait_time_s": round(wait_s, 3),
                    "reserved_count": res_cnt,
                    "reserved_time_s": round(res_s, 3),
                    "currently_owned_by": self.node_owner.get(node_id),
                }
            )
        node_rows.sort(
            key=lambda r: (
                -r["wait_time_s"],
                -r["wait_events"],
                -r["reserved_time_s"],
                r["node_id"],
            )
        )

        edge_rows: list[dict[str, Any]] = []
        for edge_id, edge in sorted(self.facility.edges.items()):
            res_s = self._edge_reserved_s.get(edge_id, 0.0)
            if edge_id in self._edge_reserved_at:
                res_s += max(0.0, cur_now - self._edge_reserved_at[edge_id])
            wait_s = live_edge_wait_s.get(edge_id, 0.0)
            wait_cnt = self._edge_wait_count.get(edge_id, 0)
            res_cnt = self._edge_res_count.get(edge_id, 0)
            edge_rows.append(
                {
                    "edge_id": edge_id,
                    "start": edge.start_node,
                    "end": edge.end_node,
                    "wait_events": wait_cnt,
                    "wait_time_s": round(wait_s, 3),
                    "reserved_count": res_cnt,
                    "reserved_time_s": round(res_s, 3),
                    "currently_owned_by": self.edge_owner.get(edge_id),
                }
            )
        edge_rows.sort(
            key=lambda r: (
                -r["wait_time_s"],
                -r["wait_events"],
                -r["reserved_time_s"],
                r["edge_id"],
            )
        )

        deadlocks = self.detect_deadlocks()
        total_contention = sum(self._node_wait_count.values()) + sum(
            self._edge_wait_count.values()
        )
        total_wait_s = sum(live_node_wait_s.values()) + sum(live_edge_wait_s.values())
        completed_per_hour = (
            (len(completed_orders) / (window_s / 3600.0)) if window_s > 0.0 else 0.0
        )
        active_robots = sum(
            1
            for rid in self.robots
            if rid in self._active or rid in self.charge_tasks or rid in self.yield_tasks
        )
        executing_robots = len(self._active)
        charging_robots = len(self.charge_tasks)
        idle_robots = sum(
            1
            for rid, robot in self.robots.items()
            if robot.available and rid not in self.offline and rid not in self.holds
        )
        total_robots = len(self.robots)
        active_pct = (executing_robots / total_robots * 100.0) if total_robots else 0.0
        idle_pct = (idle_robots / total_robots * 100.0) if total_robots else 0.0
        charging_pct = (charging_robots / total_robots * 100.0) if total_robots else 0.0
        top_conflict_node = (
            node_rows[0]["node_id"]
            if node_rows and (node_rows[0]["wait_events"] > 0 or node_rows[0]["wait_time_s"] > 0)
            else (node_rows[0]["node_id"] if node_rows and node_rows[0]["reserved_count"] > 0 else None)
        )

        return {
            "now": round(cur_now, 3),
            "window_s": round(window_s, 3),
            "orders": {
                "total": len(self.orders),
                "pending": counts[OrderState.PENDING.value],
                "active": counts[OrderState.IN_PROGRESS.value],
                "completed": len(completed_orders),
                "completed_per_hour": round(completed_per_hour, 2),
                "failed": counts[OrderState.FAILED.value],
                "cancelled": counts[OrderState.CANCELLED.value],
                "rejected": counts[OrderState.REJECTED.value],
                "needs_verification": counts[OrderState.NEEDS_VERIFICATION.value],
                "avg_cycle_time_s": round(avg_cycle, 3),
                "max_cycle_time_s": round(max_cycle, 3),
                "avg_queue_wait_s": round(avg_wait, 3),
                "max_active_queue_wait_s": round(max_active_wait, 3),
                "cycle_time_samples": cycle_samples[-25:],
            },
            "fleet": {
                "utilization_pct": round(
                    sum(util_values) / len(util_values) if util_values else 0.0, 2
                ),
                "idle_robots": idle_robots,
                "active_robots": active_robots,
                "executing_robots": executing_robots,
                "charging_robots": charging_robots,
                "total_robots": total_robots,
                "active_pct": round(active_pct, 1),
                "idle_pct": round(idle_pct, 1),
                "charging_pct": round(charging_pct, 1),
                "total_charge_cycles": sum(self._charge_cycles.values()),
                "total_contention_events": total_contention,
                "total_wait_s": round(total_wait_s, 3),
                "top_conflict_node": top_conflict_node,
                "active_deadlocks": len(deadlocks),
                "wait_for_cycles": sum(
                    1 for f in deadlocks if f.get("kind") == "wait_for_cycle"
                ),
            },
            "robots": robots_kpi,
            "bottlenecks": {
                "nodes": node_rows,
                "edges": edge_rows,
            },
        }

    def prune_terminal(self, keep: int) -> int:
        """Drop the oldest finished orders, keeping the newest ``keep``.

        Only COMPLETED/FAILED/REJECTED orders are removed (never PENDING,
        IN_PROGRESS or NEEDS_VERIFICATION). Their idempotency keys are
        forgotten with them, so a replay of a pruned key creates a new order:
        choose ``keep`` larger than the WMS retry window. Returns the number
        removed."""
        if keep < 0:
            raise ValueError("keep must be >= 0")
        finished = [o for o in self.orders if o.state in TERMINAL_STATES]
        doomed = finished[: max(0, len(finished) - keep)]
        if not doomed:
            return 0
        gone = {id(o) for o in doomed}
        self.orders = [o for o in self.orders if id(o) not in gone]
        for order in doomed:
            self._by_id.pop(order.order_id, None)
            if self._by_key.get(order.idempotency_key) is order:
                del self._by_key[order.idempotency_key]
        return len(doomed)

    def pending_orders(self) -> list[Order]:
        return list(self._pending)

    def unfinished_orders(self) -> list[Order]:
        return [
            o
            for o in self.orders
            if o.state not in TERMINAL_STATES
            and o.state is not OrderState.NEEDS_VERIFICATION
        ]

    def snapshot(self) -> dict[str, Any]:
        return {
            "orders": [order.snapshot() for order in self.orders],
            "robots": {
                robot_id: {
                    "at_node": robot.at_node,
                    "available": robot.available,
                    "battery": round(robot.battery, 4),
                    "offline": robot_id in self.offline,
                    "paused": robot_id in self.paused,
                    "yielding": robot_id in self.yield_tasks,
                    "charging": robot_id in self.charge_tasks,
                    "charge_docked": (
                        self.charge_tasks[robot_id].docked
                        if robot_id in self.charge_tasks
                        else False
                    ),
                    "held": robot_id in self.holds,
                    "progress": self.progress_view(robot_id),
                }
                for robot_id, robot in sorted(self.robots.items())
            },
            "reservations": {
                "nodes": dict(sorted(self.node_owner.items())),
                "edges": dict(sorted(self.edge_owner.items())),
            },
            "events": list(self.events),
        }
