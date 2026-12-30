"""Route execution of the fleet coordinator: advancing, completing, holding and releasing.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING



from .coordinator_models import (
    OrderState,
    RobotHold,
    Order,
)
from .robot_lifecycle import RobotLifecycleState


if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class ExecutionMixin(_Host):
    """Moving robots along reserved routes, mixed into ``FleetCoordinator``."""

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
        self.last_heartbeat[robot_id] = float(t)

        task = self.charge_tasks.get(robot_id)
        if (
            task is not None
            and not task.docked
            and node_id == task.charge_node
            and index == len(route) - 1
        ):
            self._dock(robot_id, node_id, t)

        yield_target = self.yield_tasks.get(robot_id)
        if yield_target is not None and node_id == yield_target and index == len(route) - 1:
            self._finish_yield(robot_id, t)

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
            st = self.charging_scheduler.station_for_node(task.charge_node)
            rate = self.charge_rate if st is None else st.charge_rate
            before = robot.battery
            robot.battery = min(1.0, robot.battery + rate * dt)
            if st is not None:
                st.energy_delivered_soc += robot.battery - before
            self._sync_battery_record(robot_id, t, charging=True, charge_rate=rate)
            if robot.battery >= self.charge_resume:
                self._finish_charge(robot_id, t)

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
        self._active.pop(robot_id, None)
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        self._offline_completions.pop(robot_id, None)
        lc = self.robot_lifecycle_state(robot_id)
        if lc in (
            RobotLifecycleState.UNAVAILABLE,
            RobotLifecycleState.RECOVERING,
            RobotLifecycleState.DEGRADED,
        ):
            self.robots[robot_id].available = False
        else:
            self.robots[robot_id].available = True
            if lc is RobotLifecycleState.BUSY:
                self._set_lifecycle_state(robot_id, RobotLifecycleState.AVAILABLE)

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
        lc = self.robot_lifecycle_state(robot_id)
        robot.available = (
            robot_id not in self.charge_tasks
            and lc not in (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.RECOVERING)
        )
        self._log(t, f"{robot_id} hold cleared at {node_id}")

    def _release(self, robot_id: str, t: float | None = None) -> None:
        now = self._touch_time(t)
        self.progress.pop(robot_id, None)
        for node_id in [n for n, owner in self.node_owner.items() if owner == robot_id]:
            self._del_node_owner(node_id, now)
        for edge_id in [e for e, owner in self.edge_owner.items() if owner == robot_id]:
            self._del_edge_owner(edge_id, now)
        self.traffic_manager.reservations.cancel_robot(robot_id, reason="route released")

    def go_offline(self, robot_id: str, t: float = 0.0) -> None:
        now = self._touch_time(t)
        self.offline.add(robot_id)
        self._offline_since.setdefault(robot_id, now)
        order = self.active_order(robot_id)
        if order is not None:
            order.comms_lost = True
            order.history.append(
                f"t={t:.2f} connectivity lost; robot continues its released base"
            )
        self._log(t, f"{robot_id} offline; released base continues")

    def go_online(self, robot_id: str, t: float = 0.0) -> Order | None:
        now = self._touch_time(t)
        self.offline.discard(robot_id)
        self._offline_since.pop(robot_id, None)
        self.last_heartbeat[robot_id] = now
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
