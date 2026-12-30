"""Failure-aware task reassignment and stale-reservation cleanup.

Mixed into ``FleetCoordinator`` to handle heartbeat timeouts, navigation failures,
offline/comms-loss events, stuck robots (via ``occupancy.StallDetector``), safe
reservation cleanup, weighted replacement selection, and idempotent requeueing.
Recovery and snapshot reporting live in ``coordinator_recovery``.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import TYPE_CHECKING, Any, cast

from .coordinator_models import TERMINAL_STATES, Order, OrderState, RobotHold
from .dispatch import Assignment
from .occupancy import STALLED
from .reassignment_scoring import ReassignmentWeights, rank_replacement_candidates
from .robot_lifecycle import (
    EVENT_RESERVATION_RELEASED,
    EVENT_ROBOT_UNAVAILABLE,
    EVENT_TASK_INTERRUPTED,
    EVENT_TASK_REASSIGNED,
    EVENT_TASK_REQUEUED,
    FailureKind,
    FailureRecord,
    ReassignmentEvent,
    ReassignmentRecord,
    RobotLifecycleState,
    transition_lifecycle_state,
)

if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object

_VALID_RELEASE_MODES = frozenset({"all", "stale_only", "none"})


def _normalize_release_mode(release_reservations: bool | str) -> str:
    if isinstance(release_reservations, bool):
        return "all" if release_reservations else "none"
    mode = str(release_reservations).strip().lower()
    if mode not in _VALID_RELEASE_MODES:
        raise ValueError(
            f"release_reservations must be bool or one of {sorted(_VALID_RELEASE_MODES)}, "
            f"got {release_reservations!r}"
        )
    return mode


class ReassignmentMixin(_Host):
    """Failure detection and task reassignment mixed into ``FleetCoordinator``."""

    MAX_REASSIGNMENT_EVENTS = 1_000
    MAX_REASSIGNMENT_HISTORY = 500

    # ---- lifecycle state helpers --------------------------------------
    def robot_lifecycle_state(self, robot_id: str) -> RobotLifecycleState:
        """Return the validated lifecycle state for ``robot_id``."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        state = self.lifecycle_states.get(robot_id)
        if state is None:
            state = (
                RobotLifecycleState.BUSY
                if robot_id in self._active
                else RobotLifecycleState.AVAILABLE
            )
            self.lifecycle_states[robot_id] = state
        return state

    def _set_lifecycle_state(
        self, robot_id: str, target: RobotLifecycleState
    ) -> tuple[RobotLifecycleState, RobotLifecycleState]:
        current = self.robot_lifecycle_state(robot_id)
        nxt = transition_lifecycle_state(current, target, robot_id=robot_id)
        self.lifecycle_states[robot_id] = nxt
        return current, nxt

    def _non_dispatchable_lifecycle_robots(self) -> set[str]:
        blocked = (
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.DEGRADED,
        )
        return {rid for rid, st in self.lifecycle_states.items() if st in blocked}

    # ---- structured event logging -------------------------------------
    def _emit_reassignment_event(
        self, event_type: str, t: float, robot_id: str, *,
        task_id: str = "", reason_code: str = "", detail: str = "",
        previous_robot_id: str = "", replacement_robot_id: str = "",
        state_from: str = "", state_to: str = "",
        released_nodes: tuple[str, ...] = (), released_edges: tuple[str, ...] = (),
        metadata: dict[str, Any] | None = None,
    ) -> ReassignmentEvent:
        evt = ReassignmentEvent(
            event_type=event_type, timestamp=float(t), robot_id=robot_id,
            task_id=task_id, reason_code=reason_code, detail=detail,
            previous_robot_id=previous_robot_id, replacement_robot_id=replacement_robot_id,
            state_from=state_from, state_to=state_to,
            released_nodes=released_nodes, released_edges=released_edges,
            metadata=dict(metadata or {}),
        )
        self.reassignment_events.append(evt)
        excess = len(self.reassignment_events) - self.MAX_REASSIGNMENT_EVENTS
        if excess > 0:
            del self.reassignment_events[:excess]
        parts = [event_type, f"robot={robot_id}"]
        if task_id:
            parts.append(f"task={task_id}")
        if reason_code:
            parts.append(f"reason={reason_code}")
        if previous_robot_id and replacement_robot_id:
            parts.append(f"{previous_robot_id}->{replacement_robot_id}")
        if detail:
            parts.append(detail)
        self._log(t, " ".join(parts))
        return evt

    # ---- configuration & health monitoring ----------------------------
    def set_reassignment_weights(self, weights: ReassignmentWeights) -> None:
        """Update the weighted scoring parameters used for replacement selection."""
        self.reassignment_weights = weights

    def record_heartbeat(self, robot_id: str, t: float) -> None:
        """Record a health heartbeat from ``robot_id`` at coordinator time ``t``."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        self.last_heartbeat[robot_id] = self._touch_time(t)

    def check_robot_health(
        self,
        t: float,
        *,
        heartbeat_timeout: float | None = None,
        comms_loss_timeout: float | None = None,
        release_reservations: bool | str = "stale_only",
        auto_reassign: bool = True,
    ) -> list[dict[str, Any]]:
        """Check ``last_heartbeat``, ``offline``, and ``StallDetector`` for failures."""
        now = self._touch_time(t)
        hb_limit = self.heartbeat_timeout if heartbeat_timeout is None else heartbeat_timeout
        detections: list[dict[str, Any]] = []
        for robot_id in sorted(self.robots):
            if self.robot_lifecycle_state(robot_id) is RobotLifecycleState.UNAVAILABLE:
                continue
            if robot_id in self.offline and comms_loss_timeout is not None:
                since = self._offline_since.setdefault(robot_id, now)
                if now - since >= comms_loss_timeout:
                    res = self.mark_robot_unavailable(
                        robot_id, FailureKind.COMMS_LOSS.value, now,
                        detail=f"offline for {now - since:.2f}s (limit {comms_loss_timeout:.2f}s)",
                        fault_injected_at=since, release_reservations=release_reservations,
                        reassign_now=auto_reassign,
                    )
                    detections.append({"kind": FailureKind.COMMS_LOSS.value, **res})
                    continue
            if hb_limit is not None and hb_limit > 0.0:
                last_hb = self.last_heartbeat.get(robot_id)
                active = self._active.get(robot_id)
                if last_hb is None and active is not None and active.started_at is not None:
                    last_hb = active.started_at
                if last_hb is not None and now - last_hb > hb_limit:
                    res = self.mark_robot_unavailable(
                        robot_id, FailureKind.HEARTBEAT_TIMEOUT.value, now,
                        detail=f"no heartbeat for {now - last_hb:.2f}s (limit {hb_limit:.2f}s)",
                        fault_injected_at=last_hb + hb_limit,
                        release_reservations=release_reservations, reassign_now=auto_reassign,
                    )
                    detections.append({"kind": FailureKind.HEARTBEAT_TIMEOUT.value, **res})

        for event in self._stall_detector.check(cast(Any, self), now):
            if event.kind != STALLED or self.robot_lifecycle_state(event.robot_id) is RobotLifecycleState.UNAVAILABLE:
                continue
            res = self.mark_robot_unavailable(
                event.robot_id, FailureKind.STUCK_DETECTED.value, now,
                detail=event.detail, release_reservations=release_reservations,
                reassign_now=auto_reassign,
            )
            detections.append({"kind": FailureKind.STUCK_DETECTED.value, **res})
        return detections

    def handle_navigation_failure(
        self,
        robot_id: str,
        reason: str,
        t: float = 0.0,
        *,
        fault_injected_at: float | None = None,
        release_reservations: bool | str = "stale_only",
        auto_reassign: bool = True,
    ) -> dict[str, Any]:
        """React to a navigation failure reported by Nav2, a gateway, or a simulator."""
        return self.mark_robot_unavailable(
            robot_id,
            FailureKind.NAVIGATION_FAILURE.value,
            t,
            detail=reason or "navigation failed",
            fault_injected_at=fault_injected_at,
            release_reservations=release_reservations,
            reassign_now=auto_reassign,
        )

    def mark_robot_degraded(
        self, robot_id: str, reason_code: str, t: float = 0.0, *, detail: str = ""
    ) -> dict[str, Any]:
        """Mark a robot ``DEGRADED`` so new work avoids it until recovery passes."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        prev, nxt = self._set_lifecycle_state(robot_id, RobotLifecycleState.DEGRADED)
        self.failure_records[robot_id] = FailureRecord(
            robot_id=robot_id, reason_code=reason_code, detail=detail,
            detected_at=now, recovery_status="DEGRADED",
        )
        self._log(now, f"{robot_id} degraded ({reason_code}): {detail}".rstrip())
        return {"robot_id": robot_id, "state_from": prev.value, "state_to": nxt.value, "reason_code": reason_code}

    # ---- failure handling & reservation cleanup -----------------------
    def _cleanup_robot_reservations(
        self, robot_id: str, t: float, reason_code: str, mode: str, order_id: str
    ) -> tuple[tuple[str, ...], tuple[str, ...], bool]:
        """Release stale reservations owned by ``robot_id`` without touching others."""
        t0 = time.perf_counter()
        route = self.routes.get(robot_id, ())
        edges = self.route_edges.get(robot_id, ())
        index = self.route_index.get(robot_id, 0)
        owned_nodes = [n for n, owner in self.node_owner.items() if owner == robot_id]
        owned_edges = [e for e, owner in self.edge_owner.items() if owner == robot_id]
        released_nodes: list[str] = []
        released_edges: list[str] = []
        preserved_hold = False

        if mode == "none":
            if owned_nodes or owned_edges:
                preserved_hold = True
                if robot_id not in self.holds:
                    keep_n = tuple(route[index : index + 2]) if route else tuple(owned_nodes)
                    keep_e = tuple(edges[index : index + 1]) if edges else tuple(owned_edges)
                    self.holds[robot_id] = RobotHold(
                        robot_id, reason_code, t, order_id, keep_n, keep_e
                    )
        elif mode == "all" or not route or index >= len(route) - 1:
            for n in owned_nodes:
                self._del_node_owner(n, t)
                released_nodes.append(n)
            for e in owned_edges:
                self._del_edge_owner(e, t)
                released_edges.append(e)
            self.holds.pop(robot_id, None)
            self.progress.pop(robot_id, None)
        else:
            keep_n = tuple(route[index : index + 2])
            keep_e = tuple(edges[index : index + 1])
            keep_n_set, keep_e_set = set(keep_n), set(keep_e)
            for n in owned_nodes:
                if n not in keep_n_set:
                    self._del_node_owner(n, t)
                    released_nodes.append(n)
            for e in owned_edges:
                if e not in keep_e_set:
                    self._del_edge_owner(e, t)
                    released_edges.append(e)
            self.progress.pop(robot_id, None)
            if keep_n or keep_e:
                preserved_hold = True
                self.holds[robot_id] = RobotHold(
                    robot_id, reason_code, t, order_id, keep_n, keep_e
                )

        elapsed_us = (time.perf_counter() - t0) * 1e6
        self._cleanup_latencies_us.append(elapsed_us)
        if len(self._cleanup_latencies_us) > self.MAX_REASSIGNMENT_HISTORY:
            del self._cleanup_latencies_us[: len(self._cleanup_latencies_us) - self.MAX_REASSIGNMENT_HISTORY]
        if mode == "all":
            self.traffic_manager.reservations.cancel_robot(robot_id, reason=reason_code)
        else:
            for n in released_nodes:
                self.traffic_manager.reservations.release_resource(robot_id, n, reason=reason_code)
            for e in released_edges:
                self.traffic_manager.reservations.release_resource(robot_id, e, reason=reason_code)

        rel_n, rel_e = tuple(sorted(released_nodes)), tuple(sorted(released_edges))
        if rel_n or rel_e:
            self._emit_reassignment_event(
                EVENT_RESERVATION_RELEASED,
                t,
                robot_id,
                task_id=order_id,
                reason_code="STALE_RESERVATION" if mode == "stale_only" else reason_code,
                detail=f"released {len(rel_n)} node(s) and {len(rel_e)} edge(s)",
                released_nodes=rel_n,
                released_edges=rel_e,
                metadata={"cleanup_us": round(elapsed_us, 2), "preserved_hold": preserved_hold},
            )
        return rel_n, rel_e, preserved_hold

    def _is_task_safe_to_reassign(self, order: Order, robot_id: str) -> tuple[bool, str]:
        if order.state in TERMINAL_STATES:
            return False, f"terminal state {order.state.value}"
        if order.state is OrderState.NEEDS_VERIFICATION:
            return False, "ambiguous pick/drop requires human verification"
        if order.state is OrderState.IN_PROGRESS and order.robot_id not in (None, robot_id):
            return False, f"already owned by {order.robot_id}"
        if (
            order.request.pickup_node not in self.facility.nodes
            or order.request.dropoff_node not in self.facility.nodes
        ):
            return False, "invalid facility node reference"
        if not order.request.required_capabilities:
            return False, "undeclared task requirements"
        return True, "safe"

    def _record_reassignment_entry(self, record: ReassignmentRecord) -> None:
        self.reassignment_records[record.task_id] = record
        self.reassignment_history.append(record)
        excess = len(self.reassignment_history) - self.MAX_REASSIGNMENT_HISTORY
        if excess > 0:
            del self.reassignment_history[:excess]

    def _requeue_active_order(
        self, robot_id: str, order: Order, now: float, reason_code: str, detail: str, mode: str
    ) -> tuple[bool, tuple[str, ...], tuple[str, ...], bool]:
        safe, safe_detail = self._is_task_safe_to_reassign(order, robot_id)
        if not safe:
            self._record_reassignment_entry(
                ReassignmentRecord(
                    task_id=order.order_id, from_robot=robot_id, reason_code=reason_code,
                    priority=order.request.priority, status="SKIPPED_UNSAFE",
                    interrupted_at=now, detail=safe_detail,
                )
            )
            return False, (), (), False
        rel_n, rel_e, preserved_hold = self._cleanup_robot_reservations(
            robot_id, now, reason_code, mode, order.order_id
        )
        if order.started_at is not None:
            self._robot_busy_s[robot_id] = self._robot_busy_s.get(robot_id, 0.0) + max(0.0, now - order.started_at)
        self._active.pop(robot_id, None)
        for mapping in (self.routes, self.route_edges, self.route_index, self._offline_completions):
            mapping.pop(robot_id, None)
        order.state, order.robot_id, order.started_at = OrderState.PENDING, None, None
        order.route_nodes, order.route_edges = (), ()
        # Keep order.request immutable so WMS idempotent replays never conflict.
        if order.request.robot_id:
            self._unpinned_orders.add(order.order_id)
        order.queue_detail = f"requeued after {robot_id} {reason_code}"
        order.history.append(f"t={now:.2f} interrupted on {robot_id} ({reason_code}); requeued")
        if order not in self._pending:
            self._pending.append(order)
        self._requeued_from[order.order_id] = robot_id
        self._record_reassignment_entry(
            ReassignmentRecord(
                task_id=order.order_id, from_robot=robot_id, reason_code=reason_code,
                priority=order.request.priority, status="REQUEUED", interrupted_at=now,
                detail=detail, requeued_at=now, released_nodes=rel_n,
                released_edges=rel_e, preserved_hold=preserved_hold,
            )
        )
        self._emit_reassignment_event(
            EVENT_TASK_INTERRUPTED, now, robot_id, task_id=order.order_id,
            reason_code=reason_code, detail=detail,
        )
        self._emit_reassignment_event(
            EVENT_TASK_REQUEUED, now, robot_id, task_id=order.order_id,
            reason_code=reason_code, detail=f"priority={order.request.priority}",
        )
        return True, rel_n, rel_e, preserved_hold

    def mark_robot_unavailable(
        self,
        robot_id: str,
        reason_code: str,
        t: float = 0.0,
        *,
        detail: str = "",
        fault_injected_at: float | None = None,
        release_reservations: bool | str = "stale_only",
        reassign_now: bool = True,
    ) -> dict[str, Any]:
        """Mark ``robot_id`` ``UNAVAILABLE``, clean stale reservations, and requeue tasks."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        mode = _normalize_release_mode(release_reservations)
        current = self.robot_lifecycle_state(robot_id)
        if current is RobotLifecycleState.UNAVAILABLE:
            reassigned = self.reconcile_reassignments(now) if reassign_now else []
            return {
                "robot_id": robot_id,
                "already_unavailable": True,
                "state": current.value,
                "interrupted_tasks": [],
                "reassigned": reassigned,
            }

        prev, nxt = self._set_lifecycle_state(robot_id, RobotLifecycleState.UNAVAILABLE)
        self.robots[robot_id].available = False
        if reason_code in (FailureKind.ROBOT_OFFLINE.value, FailureKind.COMMS_LOSS.value):
            self.offline.add(robot_id)
            self._offline_since.setdefault(robot_id, now)
        elif robot_id not in self.paused:
            self.paused.add(robot_id)
            self._failure_paused.add(robot_id)

        det_latency = None if fault_injected_at is None else max(0.0, now - float(fault_injected_at))
        if det_latency is not None:
            self._detection_latencies_s.append(det_latency)
            if len(self._detection_latencies_s) > self.MAX_REASSIGNMENT_HISTORY:
                del self._detection_latencies_s[
                    : len(self._detection_latencies_s) - self.MAX_REASSIGNMENT_HISTORY
                ]

        active_order = self._active.get(robot_id)
        pinned_pending = [
            o for o in self._pending if o.state is OrderState.PENDING and o.request.robot_id == robot_id
        ]
        self._emit_reassignment_event(
            EVENT_ROBOT_UNAVAILABLE, now, robot_id,
            task_id=active_order.order_id if active_order is not None else "",
            reason_code=reason_code, detail=detail, state_from=prev.value, state_to=nxt.value,
            metadata={} if det_latency is None else {"detection_latency_s": round(det_latency, 4)},
        )

        interrupted_ids: list[str] = []
        released_nodes: tuple[str, ...] = ()
        released_edges: tuple[str, ...] = ()
        preserved_hold = False
        if active_order is not None:
            ok, released_nodes, released_edges, preserved_hold = self._requeue_active_order(
                robot_id, active_order, now, reason_code, detail, mode
            )
            if ok:
                interrupted_ids.append(active_order.order_id)
        else:
            released_nodes, released_edges, preserved_hold = self._cleanup_robot_reservations(
                robot_id, now, reason_code, mode, ""
            )
            if mode == "all":
                for mapping in (
                    self.charge_tasks, self.yield_tasks,
                    self.routes, self.route_edges, self.route_index,
                ):
                    mapping.pop(robot_id, None)

        for order in pinned_pending:
            safe, safe_detail = self._is_task_safe_to_reassign(order, robot_id)
            if not safe:
                self._record_reassignment_entry(
                    ReassignmentRecord(
                        task_id=order.order_id, from_robot=robot_id, reason_code=reason_code,
                        priority=order.request.priority, status="SKIPPED_UNSAFE",
                        interrupted_at=now, detail=safe_detail,
                    )
                )
                continue
            # Keep order.request immutable so WMS idempotent replays never conflict.
            self._unpinned_orders.add(order.order_id)
            order.queue_detail = f"requeued after pinned robot {robot_id} {reason_code}"
            order.history.append(f"t={now:.2f} unpinned from {robot_id} ({reason_code}); awaiting reassignment")
            self._requeued_from[order.order_id] = robot_id
            interrupted_ids.append(order.order_id)
            self._record_reassignment_entry(
                ReassignmentRecord(
                    task_id=order.order_id, from_robot=robot_id, reason_code=reason_code,
                    priority=order.request.priority, status="REQUEUED",
                    interrupted_at=now, detail=detail or "pinned robot unavailable", requeued_at=now,
                )
            )
            self._emit_reassignment_event(
                EVENT_TASK_REQUEUED, now, robot_id, task_id=order.order_id,
                reason_code=reason_code, detail=f"unpinned priority={order.request.priority}",
            )

        self.failure_records[robot_id] = FailureRecord(
            robot_id=robot_id, reason_code=reason_code, detail=detail, detected_at=now,
            fault_injected_at=fault_injected_at, detection_latency_s=det_latency,
            preserved_hold=preserved_hold,
            interrupted_task_id=interrupted_ids[0] if interrupted_ids else "",
            recovery_status=nxt.value,
        )
        reassigned = self.reconcile_reassignments(now) if reassign_now else []
        return {
            "robot_id": robot_id,
            "already_unavailable": False,
            "state": nxt.value,
            "reason_code": reason_code,
            "interrupted_tasks": interrupted_ids,
            "released_nodes": list(released_nodes),
            "released_edges": list(released_edges),
            "preserved_hold": preserved_hold,
            "reassigned": reassigned,
        }

    # ---- reassignment dispatch ----------------------------------------
    def reconcile_reassignments(self, t: float = 0.0) -> list[dict[str, Any]]:
        """Attempt to assign every requeued pending task in strict priority order."""
        now = self._touch_time(t)
        targets = [
            o for o in self._pending
            if o.state is OrderState.PENDING and o.order_id in self._requeued_from
        ]
        targets.sort(key=lambda o: (-o.request.priority, o.created_at, o.order_id))
        reassigned: list[dict[str, Any]] = []
        occupied = self._occupied_node_owners()
        unavail_extra = set(self.charge_tasks) | set(self.holds) | set(self.yield_tasks)

        for order in targets:
            old_rid = self._requeued_from[order.order_id]
            rec = self.reassignment_records.get(order.order_id)
            if rec is not None:
                rec.attempt_count += 1
            workloads = Counter(
                rid for rid, active in self._active.items() if active.state is OrderState.IN_PROGRESS
            )
            selection = rank_replacement_candidates(
                order.request, self.robots, self.facility,
                weights=self.reassignment_weights, min_battery=self.min_battery,
                battery_range_m=self.battery_range_m, exclude_robot_ids={old_rid},
                lifecycle_states=self.lifecycle_states, offline=self.offline,
                paused=self.paused,
                unavailable=unavail_extra | self._health_restricted_robots(order_priority=order.request.priority),
                workload_by_robot=dict(workloads),
                blocked_nodes=self._all_blocked_nodes(),
                blocked_edges=self._all_blocked_edges(), occupied_nodes=occupied,
                allow_degraded=self.health_engine.policy.allow_degraded_dispatch,
                health_penalties=self._health_score_penalties(),
            )
            best = selection.best
            if best is None:
                status = "WAITING_FOR_PATH" if selection.path_temporarily_blocked else "WAITING_FOR_ROBOT"
                order.queue_detail = f"{status}: no eligible replacement for {old_rid}"
                if rec is not None:
                    rec.status, rec.detail = status, order.queue_detail
                continue

            assignment = Assignment(
                order_id=order.order_id, robot_id=best.robot_id,
                route_to_pickup=best.route_to_pickup, route_to_dropoff=best.route_to_dropoff,
            )
            started: list[Order] = []
            t0 = time.perf_counter()
            self._try_start(order, assignment, now, started, occupied)
            if not started:
                if rec is not None:
                    rec.status = "WAITING_FOR_PATH"
                    rec.detail = "route conflict during atomic reservation"
                continue
            self._reassignment_wall_us.append((time.perf_counter() - t0) * 1e6)
            if len(self._reassignment_wall_us) > self.MAX_REASSIGNMENT_HISTORY:
                del self._reassignment_wall_us[
                    : len(self._reassignment_wall_us) - self.MAX_REASSIGNMENT_HISTORY
                ]

            reason = rec.reason_code if rec is not None else "ROBOT_UNAVAILABLE"
            if rec is not None:
                rec.to_robot = best.robot_id
                rec.status = "REASSIGNED"
                rec.reassigned_at = now
                rec.candidate_score = best.score
                rec.detail = (
                    f"assigned to {best.robot_id} (score={best.score:.3f}, "
                    f"eta={best.eta_to_pickup_s:.1f}s, batt={best.battery:.0%})"
                )
            self._requeued_from.pop(order.order_id, None)
            self._emit_reassignment_event(
                EVENT_TASK_REASSIGNED, now, best.robot_id, task_id=order.order_id,
                reason_code=reason,
                detail=f"score={best.score:.3f} priority={order.request.priority}",
                previous_robot_id=old_rid, replacement_robot_id=best.robot_id,
                metadata={
                    "eta_to_pickup_s": round(best.eta_to_pickup_s, 3),
                    "battery": round(best.battery, 4),
                    "workload": best.workload,
                },
            )
            reassigned.append({
                "task_id": order.order_id,
                "from_robot": old_rid,
                "to_robot": best.robot_id,
                "reason_code": reason,
                "score": round(best.score, 4),
                "priority": order.request.priority,
            })

        self._pending = [o for o in self._pending if o.state is OrderState.PENDING]
        return reassigned
