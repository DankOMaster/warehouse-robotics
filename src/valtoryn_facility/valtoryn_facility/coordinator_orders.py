"""Order intake, dispatch, outcomes and progress reporting of the fleet coordinator.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations


from dataclasses import replace
from typing import TYPE_CHECKING, Any

from .dispatch import (
    Assignment,
    OrderRequest,
    Rejection,
    select_robot,
)
from .coordinator_models import (
    IdempotencyConflict,
    OrderState,
    TERMINAL_STATES,
    _finite_non_negative,
    ProgressReport,
    Order,
    _request_differences,
    MAX_DELAY_REASON,
)
from .robot_lifecycle import RobotLifecycleState


if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class OrderFlowMixin(_Host):
    """Orders from submission to outcome, mixed into ``FleetCoordinator``."""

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

    def assign_pending(self, t: float = 0.0) -> list[Order]:
        """Dispatch and reserve every PENDING order that can start now."""
        self._touch_time(t)
        started: list[Order] = []
        pending = list(self._pending)
        pending.sort(key=lambda o: (-o.request.priority, o.created_at, o.order_id))
        occupied = self._occupied_node_owners()
        for order in pending:
            req = (
                replace(order.request, robot_id="")
                if order.order_id in self._unpinned_orders and order.request.robot_id
                else order.request
            )
            health_blocked = self._health_restricted_robots(
                order_priority=order.request.priority
            )
            energy_blocked: set[str] = set()
            while True:
                assignment = select_robot(
                    req,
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
                        | self._non_dispatchable_lifecycle_robots()
                    ),
                    offline=self.offline,
                    occupied_nodes=occupied,
                    paused=self.paused,
                    health_restricted=health_blocked,
                    energy_restricted=energy_blocked,
                    score_penalties=self._health_dispatch_penalties(),
                )
                if (
                    isinstance(assignment, Rejection)
                    or not self.battery_config.enforce_energy_checks
                ):
                    break
                est = self.estimate_task_energy(
                    assignment.robot_id,
                    route_to_pickup=assignment.route_to_pickup,
                    route_to_dropoff=assignment.route_to_dropoff,
                )
                if est.sufficient:
                    self._energy_blocked_robots.discard(assignment.robot_id)
                    break
                energy_blocked.add(assignment.robot_id)
            if isinstance(assignment, Rejection) and energy_blocked:
                self._energy_blocked_robots.update(energy_blocked)
                order.queue_detail = assignment.detail
                order.history.append(f"t={t:.2f} queued: insufficient energy on {sorted(energy_blocked)}")
                continue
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
        if self.robot_lifecycle_state(robot_id) is RobotLifecycleState.AVAILABLE:
            self._set_lifecycle_state(robot_id, RobotLifecycleState.BUSY)
        self.last_heartbeat.setdefault(robot_id, t)
        self._active[robot_id] = order
        self.routes[robot_id] = node_ids
        self.route_edges[robot_id] = edge_ids
        self.route_index[robot_id] = 0
        self._requeued_from.pop(order.order_id, None)
        self.traffic_manager.reservations.cancel_robot(robot_id, reason="replaced route")
        self.traffic_manager.reservations.reserve_route(
            robot_id, node_ids, edge_ids, t, order_id=order.order_id, priority=order.request.priority
        )
        self._log(t, f"{order.order_id} started on {robot_id}")
        started.append(order)
        if (
            order.request.task_type == "vda5050_order"
            and len(node_ids) == 1
            and not edge_ids
        ):
            # The robot already stands on the only node; there is nothing to drive.
            self._finalise(order, t)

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
        self.last_heartbeat[robot_id] = float(t)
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
