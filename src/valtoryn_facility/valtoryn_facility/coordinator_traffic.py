"""Dynamic obstacles and rerouting in the fleet coordinator.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .pathfinding import find_path





if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class TrafficMixin(_Host):
    """Obstacles and rerouting around them, mixed into ``FleetCoordinator``."""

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
        congestion_aware: bool = False,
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
        e_cost: dict[str, float] = {}
        n_cost: dict[str, float] = {}
        if congestion_aware:
            e_cost, n_cost = self.traffic_manager.congestion_maps(self)

        def _plan(src: str, dst: str):
            if congestion_aware:
                return find_path(
                    self.facility,
                    src,
                    dst,
                    algorithm="congestion_astar",
                    blocked_nodes=blocked_nodes,
                    blocked_edges=blocked_edges,
                    edge_congestion=e_cost,
                    node_congestion=n_cost,
                    congestion_weight=self.traffic_manager.policy.congestion_weight,
                ).route
            return self.facility.shortest_path(
                src, dst, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
            )

        # If pickup has not yet been reached on the remaining nodes, preserve two-leg routing.
        if current_node != pickup and pickup in route[idx + 1 :]:
            leg1 = _plan(current_node, pickup)
            leg2 = None if leg1 is None else _plan(pickup, dropoff)
            if leg1 is None or leg2 is None:
                return False
            new_nodes = leg1.node_ids + leg2.node_ids[1:]
            new_edges = leg1.edge_ids + leg2.edge_ids
        else:
            leg = _plan(current_node, dropoff)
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

    def detect_traffic_deadlocks(self, t: float | None = None) -> dict[str, Any]:
        """Run wait-for graph deadlock classification via ``traffic_manager``."""
        now = self._now(t)
        return self.traffic_manager.detect(self, now).to_dict()

    def resolve_traffic_deadlocks(self, t: float = 0.0) -> list[dict[str, Any]]:
        """Run idempotent, starvation-aware deadlock recovery via ``traffic_manager``."""
        now = self._touch_time(t)
        actions = self.traffic_manager.resolve(self, now)
        for act in actions:
            self._log(
                now,
                f"traffic_recovery {act['status']} kind={act['kind']} "
                f"victim={act.get('victim_robot') or '-'} {act.get('detail', '')}".rstrip(),
            )
        return actions

    def traffic_snapshot(self, now: float | None = None) -> dict[str, Any]:
        """Serializable traffic, wait-for graph, reservations, and recovery snapshot."""
        return self.traffic_manager.snapshot(self, self._now(now))
