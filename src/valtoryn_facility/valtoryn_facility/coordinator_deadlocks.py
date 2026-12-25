"""Deadlock detection and resolution (sidings, yields) in the fleet coordinator.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .pathfinding import detect_deadlock_cycles
from .coordinator_models import (
    OrderState,
)


if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class DeadlockMixin(_Host):
    """Finding and breaking deadlocks, mixed into ``FleetCoordinator``."""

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

        A paused robot must not move. A robot with a charge task already owns its
        whole route, so it clears the corridor on its own; replacing that route
        would leave the charge task without one.
        """
        robot = self.robots.get(robot_id)
        if robot is None or robot_id in self.holds or robot_id in self.offline:
            return None
        if robot_id in self.yield_tasks:
            return self.yield_tasks[robot_id]
        if robot_id in self.charge_tasks or robot_id in self.paused:
            return None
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
        for cycle in detect_deadlock_cycles(wait_for):
            findings.append({"kind": "wait_for_cycle", "cycle": cycle, "size": len(cycle)})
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
                candidate_ids = (
                    [order.request.robot_id]
                    if order.request.robot_id
                    else sorted(self.robots)
                )
                for rid in candidate_ids:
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
