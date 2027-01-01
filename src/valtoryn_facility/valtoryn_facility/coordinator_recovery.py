"""Staged robot recovery, ownership verification, and reassignment reporting.

Mixed into ``FleetCoordinator`` alongside ``ReassignmentMixin`` to keep each
coordinator module cohesive and within the repository size limit.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .coordinator_models import OrderState
from .robot_lifecycle import (
    EVENT_RESERVATION_RELEASED,
    EVENT_ROBOT_AVAILABLE,
    EVENT_ROBOT_RECOVERING,
    RobotLifecycleState,
)

if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class RecoveryMixin(_Host):
    """Recovery validation, consistency checks, and snapshots for ``FleetCoordinator``."""

    def begin_robot_recovery(
        self,
        robot_id: str,
        t: float = 0.0,
        *,
        reason_code: str = "HEALTH_RESTORED",
        detail: str = "",
    ) -> dict[str, Any]:
        """Transition an ``UNAVAILABLE`` or ``DEGRADED`` robot into ``RECOVERING``."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        current = self.robot_lifecycle_state(robot_id)
        if current is RobotLifecycleState.RECOVERING:
            return {"robot_id": robot_id, "state": current.value, "already_recovering": True}
        prev, nxt = self._set_lifecycle_state(robot_id, RobotLifecycleState.RECOVERING)
        self.robots[robot_id].available = False
        f_rec = self.failure_records.get(robot_id)
        if f_rec is not None:
            f_rec.recovery_status = nxt.value
        self._emit_reassignment_event(
            EVENT_ROBOT_RECOVERING,
            now,
            robot_id,
            reason_code=reason_code,
            detail=detail,
            state_from=prev.value,
            state_to=nxt.value,
        )
        return {
            "robot_id": robot_id,
            "state_from": prev.value,
            "state_to": nxt.value,
            "already_recovering": False,
        }

    def complete_robot_recovery(
        self,
        robot_id: str,
        t: float = 0.0,
        *,
        health_ok: bool = True,
        comms_ok: bool = True,
        position_confirmed: bool = False,
        node_id: str | None = None,
        force_position: bool = False,
    ) -> dict[str, Any]:
        """Complete recovery checks, reconcile ownership/reservations, and rejoin."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        current = self.robot_lifecycle_state(robot_id)
        if current is not RobotLifecycleState.RECOVERING:
            raise ValueError(
                f"robot {robot_id!r} must be in RECOVERING state to complete recovery "
                f"(currently {current.value})"
            )

        issues: list[str] = []
        if not health_ok:
            issues.append("health_check_failed")
        if not comms_ok:
            issues.append("comms_check_failed")

        if robot_id in self.holds:
            if not position_confirmed or not node_id:
                issues.append("position_confirmation_required")
            else:
                hold = self.holds[robot_id]
                try:
                    self.clear_hold(robot_id, node_id, t=now, force=force_position)
                except ValueError as exc:
                    issues.append(str(exc))
                else:
                    if hold.node_ids or hold.edge_ids:
                        self._emit_reassignment_event(
                            EVENT_RESERVATION_RELEASED,
                            now,
                            robot_id,
                            task_id=hold.order_id,
                            reason_code="HOLD_CLEARED",
                            detail=f"position confirmed at {node_id}",
                            released_nodes=hold.node_ids,
                            released_edges=hold.edge_ids,
                        )

        if issues:
            return {
                "robot_id": robot_id,
                "recovered": False,
                "state": self.robot_lifecycle_state(robot_id).value,
                "issues": issues,
            }

        # Never restore an old assignment that was transferred or finalized.
        stale_active = self._active.get(robot_id)
        if stale_active is not None and (
            stale_active.robot_id != robot_id or stale_active.state is not OrderState.IN_PROGRESS
        ):
            self._active.pop(robot_id, None)

        if (
            robot_id not in self._active
            and robot_id not in self.charge_tasks
            and robot_id not in self.yield_tasks
            and robot_id not in self.holds
        ):
            rel_n, rel_e, _ = self._cleanup_robot_reservations(
                robot_id, now, "STALE_RESERVATION", "all", ""
            )
            if rel_n or rel_e:
                self.routes.pop(robot_id, None)
                self.route_edges.pop(robot_id, None)
                self.route_index.pop(robot_id, None)

        self.offline.discard(robot_id)
        self._offline_since.pop(robot_id, None)
        self._offline_completions.pop(robot_id, None)
        if robot_id in self._failure_paused:
            self._failure_paused.discard(robot_id)
            self.paused.discard(robot_id)
        self.last_heartbeat[robot_id] = now

        robot = self.robots[robot_id]
        robot.available = (
            robot_id not in self.charge_tasks
            and robot_id not in self.paused
            and robot_id not in self.yield_tasks
            and robot_id not in self.holds
        )
        prev, nxt = self._set_lifecycle_state(robot_id, RobotLifecycleState.AVAILABLE)
        f_rec = self.failure_records.pop(robot_id, None)
        self._emit_reassignment_event(
            EVENT_ROBOT_AVAILABLE,
            now,
            robot_id,
            reason_code="RECOVERY_CHECKS_PASSED",
            detail=(
                f"recovered from {f_rec.reason_code}" if f_rec is not None else "checks passed"
            ),
            state_from=prev.value,
            state_to=nxt.value,
        )
        return {
            "robot_id": robot_id,
            "recovered": True,
            "state_from": prev.value,
            "state_to": nxt.value,
            "available": robot.available,
        }

    def recover_robot(
        self,
        robot_id: str,
        t: float = 0.0,
        *,
        health_ok: bool = True,
        comms_ok: bool = True,
        position_confirmed: bool = False,
        node_id: str | None = None,
        force_position: bool = False,
        reason_code: str = "HEALTH_RESTORED",
    ) -> dict[str, Any]:
        """Run ``begin_robot_recovery`` and ``complete_robot_recovery`` sequentially."""
        if self.robot_lifecycle_state(robot_id) is not RobotLifecycleState.RECOVERING:
            self.begin_robot_recovery(robot_id, t, reason_code=reason_code)
        return self.complete_robot_recovery(
            robot_id,
            t,
            health_ok=health_ok,
            comms_ok=comms_ok,
            position_confirmed=position_confirmed,
            node_id=node_id,
            force_position=force_position,
        )

    def verify_ownership_consistency(self) -> list[str]:
        """Return invariant violations across active orders, reservations, and states."""
        issues: list[str] = []
        seen_order_ids: dict[str, str] = {}
        for rid, order in self._active.items():
            if order.order_id in seen_order_ids:
                issues.append(
                    f"duplicate active ownership for {order.order_id}: "
                    f"{seen_order_ids[order.order_id]} and {rid}"
                )
            seen_order_ids[order.order_id] = rid
            if order.state is not OrderState.IN_PROGRESS:
                issues.append(f"active[{rid}] order {order.order_id} is {order.state.value}")
            if order.robot_id != rid:
                issues.append(
                    f"active[{rid}] order {order.order_id} has robot_id={order.robot_id!r}"
                )
            if self.robot_lifecycle_state(rid) in (
                RobotLifecycleState.UNAVAILABLE,
                RobotLifecycleState.RECOVERING,
            ):
                issues.append(
                    f"robot {rid} holds active order {order.order_id} while "
                    f"{self.robot_lifecycle_state(rid).value}"
                )
        for order in self.orders:
            if order.state is OrderState.IN_PROGRESS:
                if order.robot_id is None or self._active.get(order.robot_id) is not order:
                    issues.append(f"IN_PROGRESS order {order.order_id} missing from _active")
            elif order.state is OrderState.PENDING and order.order_id in seen_order_ids:
                issues.append(f"PENDING order {order.order_id} still listed in _active")
        for node_id, owner in self.node_owner.items():
            if owner not in self.robots:
                issues.append(f"node {node_id} owned by unknown robot {owner!r}")
        for edge_id, owner in self.edge_owner.items():
            if owner not in self.robots:
                issues.append(f"edge {edge_id} owned by unknown robot {owner!r}")
        return issues

    def reassignment_snapshot(self, now: float | None = None) -> dict[str, Any]:
        """Serializable summary for dashboard panels, API endpoints, and benchmarks."""
        moment = self._now(now)
        total = len(self.reassignment_history)
        succeeded = sum(1 for r in self.reassignment_history if r.status == "REASSIGNED")
        waiting = [
            r.to_dict()
            for r in self.reassignment_records.values()
            if r.status in ("REQUEUED", "WAITING_FOR_ROBOT", "WAITING_FOR_PATH")
        ]
        sim_latencies = [
            r.reassignment_latency_s
            for r in self.reassignment_history
            if r.reassignment_latency_s is not None
        ]
        return {
            "summary": {
                "total_reassignments": total,
                "succeeded": succeeded,
                "waiting": len(waiting),
                "skipped_unsafe": sum(
                    1 for r in self.reassignment_history if r.status == "SKIPPED_UNSAFE"
                ),
                "success_rate_pct": round((succeeded / total) * 100.0, 2) if total else None,
                "unavailable_robots": sum(
                    1
                    for rid in self.robots
                    if self.robot_lifecycle_state(rid) is RobotLifecycleState.UNAVAILABLE
                ),
                "recovering_robots": sum(
                    1
                    for rid in self.robots
                    if self.robot_lifecycle_state(rid) is RobotLifecycleState.RECOVERING
                ),
                "degraded_robots": sum(
                    1
                    for rid in self.robots
                    if self.robot_lifecycle_state(rid) is RobotLifecycleState.DEGRADED
                ),
                "avg_detection_latency_s": (
                    round(sum(self._detection_latencies_s) / len(self._detection_latencies_s), 4)
                    if self._detection_latencies_s
                    else None
                ),
                "avg_reassignment_latency_s": (
                    round(sum(sim_latencies) / len(sim_latencies), 4)
                    if sim_latencies
                    else None
                ),
                "avg_cleanup_time_us": (
                    round(sum(self._cleanup_latencies_us) / len(self._cleanup_latencies_us), 2)
                    if self._cleanup_latencies_us
                    else None
                ),
            },
            "weights": self.reassignment_weights.to_dict(),
            "heartbeat_timeout_s": self.heartbeat_timeout,
            "lifecycle_states": {
                rid: self.robot_lifecycle_state(rid).value for rid in sorted(self.robots)
            },
            "failures": {
                rid: rec.to_dict() for rid, rec in sorted(self.failure_records.items())
            },
            "active_reassignments": waiting,
            "history": [r.to_dict() for r in reversed(self.reassignment_history[-50:])],
            "events": [e.to_dict() for e in reversed(self.reassignment_events[-100:])],
            "consistency_issues": self.verify_ownership_consistency(),
            "as_of": round(moment, 3),
        }
