#!/usr/bin/env python3
"""Dynamic congestion-aware route optimization and conflict detection layer.

Works strictly on top of ``FleetCoordinator`` and ``pathfinding.py`` so existing
whole-route reservation invariants, safety holds, and e-stop semantics are never
bypassed. Recalculates routes only when a conflict-free replacement exists and
improves cost beyond the configured ratio.
"""
from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from typing import Any

from .congestion_predictor import load_intelligence_yaml
from .coordinator import FleetCoordinator
from .facility_model import FacilityMap
from .pathfinding import find_path


@dataclass(frozen=True)
class RouterConfig:
    reroute_severity: str = "HIGH"
    reroute_cooldown_s: float = 3.0
    min_cost_improvement_ratio: float = 0.05
    min_penalty_threshold: float = 0.8
    congestion_weight: float = 2.5


def load_router_config() -> RouterConfig:
    raw = load_intelligence_yaml().get("dynamic_routing") or {}
    return RouterConfig(
        reroute_severity=str(raw.get("reroute_severity", "HIGH")).upper(),
        reroute_cooldown_s=max(0.5, float(raw.get("reroute_cooldown_s", 3.0))),
        min_cost_improvement_ratio=max(0.0, float(raw.get("min_cost_improvement_ratio", 0.05))),
        min_penalty_threshold=max(0.1, float(raw.get("min_penalty_threshold", 0.8))),
        congestion_weight=max(0.1, float(raw.get("congestion_weight", 2.5))),
    )


class DynamicRouteOptimizer:
    """Detects multi-robot route conflicts and performs safe congestion-aware reroutes."""

    def __init__(self, facility: FacilityMap, config: RouterConfig | None = None) -> None:
        self.facility = facility
        self.config = config or load_router_config()
        self._lock = threading.RLock()
        self._last_reroute_t: dict[str, float] = {}
        self._reroute_counts_by_order: dict[str, int] = {}
        self._reroute_events: deque[dict[str, Any]] = deque(maxlen=80)
        self._conflict_count = 0
        self._cumulative_conflicts = 0

    def detect_route_conflicts(self, coord: FleetCoordinator) -> list[dict[str, Any]]:
        """Identify upcoming node/edge overlaps across active reserved routes."""
        node_claims: dict[str, list[tuple[str, int]]] = {}
        for rid, route in sorted(coord.routes.items()):
            idx = coord.route_index.get(rid, 0)
            for offset in range(1, min(6, len(route) - idx)):
                nid = route[idx + offset]
                node_claims.setdefault(nid, []).append((rid, offset))

        conflicts: list[dict[str, Any]] = []
        for nid, claims in sorted(node_claims.items()):
            if len(claims) < 2:
                continue
            claims.sort(key=lambda item: (item[1], item[0]))
            conflicts.append(
                {
                    "node_id": nid,
                    "robots": [{"robot_id": r, "steps_ahead": s} for r, s in claims],
                    "severity": "HIGH" if claims[1][1] <= 2 else "MEDIUM",
                }
            )
        with self._lock:
            self._conflict_count = len(conflicts)
            self._cumulative_conflicts += len(conflicts)
        return conflicts

    def evaluate_reroutes(
        self,
        coord: FleetCoordinator,
        sim_time: float,
        *,
        edge_penalties: dict[str, float],
        blocked_nodes: set[str] | None = None,
        blocked_edges: set[str] | None = None,
        robot_estops: set[str] | None = None,
        global_estop: bool = False,
    ) -> list[dict[str, Any]]:
        """Safely reroute active robots whose remaining route hits heavy predicted congestion."""
        if global_estop or not edge_penalties:
            return []
        estops = robot_estops or set()
        bn = blocked_nodes or set()
        be = blocked_edges or set()
        events: list[dict[str, Any]] = []

        for rid in sorted(list(coord.routes)):
            if rid in estops or rid in coord.paused or rid in coord.holds or rid in coord.offline:
                continue
            order = coord.active_order(rid)
            if order is None:
                continue
            with self._lock:
                if sim_time - self._last_reroute_t.get(rid, -999.0) < self.config.reroute_cooldown_s:
                    continue
                if self._reroute_counts_by_order.get(order.order_id, 0) >= 2:
                    continue
            route = coord.routes[rid]
            edges = coord.route_edges.get(rid, ())
            idx = coord.route_index.get(rid, 0)
            if idx >= len(route) - 1:
                continue
            rem_edges = edges[idx:]
            cur_penalty = sum(edge_penalties.get(e, 0.0) for e in rem_edges)
            if cur_penalty < self.config.min_penalty_threshold:
                continue

            cur_node = route[idx]
            goal_node = order.request.dropoff_node
            avoid_nodes = set(bn) | {n for n, o in coord.node_owner.items() if o != rid}
            avoid_edges = set(be) | {e for e, o in coord.edge_owner.items() if o != rid}
            avoid_nodes.discard(cur_node)
            alt = find_path(
                self.facility,
                cur_node,
                goal_node,
                algorithm="congestion_astar",
                blocked_nodes=avoid_nodes,
                blocked_edges=avoid_edges,
                edge_congestion=edge_penalties,
                congestion_weight=self.config.congestion_weight,
            )
            if alt.route is None or alt.route.node_ids == route[idx:]:
                continue
            # Never skip an unreached pickup node.
            pickup = order.request.pickup_node
            if pickup in route[idx + 1 :] and pickup not in alt.route.node_ids:
                continue
            alt_penalty = sum(edge_penalties.get(e, 0.0) for e in alt.route.edge_ids)
            if cur_penalty > 0 and (cur_penalty - alt_penalty) / cur_penalty < self.config.min_cost_improvement_ratio:
                continue
            # Also require the robot to still hold zero conflict and skip ping-pong loops.
            if coord.reroute_robot(rid, t=sim_time, reason="predicted congestion bypass"):
                evt = {
                    "t": round(sim_time, 2),
                    "robot_id": rid,
                    "order_id": order.order_id,
                    "old_penalty": round(cur_penalty, 2),
                    "new_penalty": round(alt_penalty, 2),
                    "new_nodes": list(alt.route.node_ids),
                }
                with self._lock:
                    self._last_reroute_t[rid] = sim_time
                    self._reroute_counts_by_order[order.order_id] = self._reroute_counts_by_order.get(order.order_id, 0) + 1
                    self._reroute_events.appendleft(evt)
                events.append(evt)
        return events

    def recommend_route(
        self,
        start: str,
        goal: str,
        *,
        edge_penalties: dict[str, float],
        blocked_nodes: set[str] | None = None,
        blocked_edges: set[str] | None = None,
    ) -> dict[str, Any]:
        """Compute optimal next-task route comparing A* baseline vs congestion-aware A*."""
        bn = blocked_nodes or set()
        be = blocked_edges or set()
        base = find_path(self.facility, start, goal, algorithm="astar", blocked_nodes=bn, blocked_edges=be)
        opt = find_path(
            self.facility,
            start,
            goal,
            algorithm="congestion_astar",
            blocked_nodes=bn,
            blocked_edges=be,
            edge_congestion=edge_penalties,
            congestion_weight=self.config.congestion_weight,
        )
        return {
            "start": start,
            "goal": goal,
            "baseline": base.to_dict(),
            "recommended": opt.to_dict(),
            "rerouted": bool(base.route and opt.route and base.route.node_ids != opt.route.node_ids),
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "reroute_count": len(self._reroute_events),
                "active_conflicts": self._conflict_count,
                "total_conflicts": self._cumulative_conflicts,
                "recent_reroutes": list(self._reroute_events)[:12],
            }

    def reset(self) -> None:
        with self._lock:
            self._last_reroute_t.clear()
            self._reroute_counts_by_order.clear()
            self._conflict_count = 0
            self._cumulative_conflicts = 0
            self._reroute_events.clear()
            self._conflict_count = 0
