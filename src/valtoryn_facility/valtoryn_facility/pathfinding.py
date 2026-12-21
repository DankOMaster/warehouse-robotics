#!/usr/bin/env python3
"""Multi-algorithm pathfinding & dynamic obstacle engine for Warehouse Robotics AI 2.0.

Implements deterministic graph-search planners (explicitly algorithmic, NOT
ML/AI-trained models):
  - ``dijkstra``: exact minimum-time baseline search.
  - ``astar``: A* search with admissible Euclidean/max-speed heuristic.
  - ``congestion_astar``: congestion-aware weighted A* that adds penalties for
    active edge/node occupancy and recent contention wait counts.

Also provides runtime dynamic obstacle tracking and directed wait-for cycle
detection for multi-robot deadlock analysis.
"""
from __future__ import annotations

import heapq
import math
import time
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Literal

from .facility_model import FacilityMap, Route

AlgorithmMode = Literal["astar", "dijkstra", "congestion_astar"]
VALID_ALGORITHMS: tuple[AlgorithmMode, ...] = (
    "astar",
    "dijkstra",
    "congestion_astar",
)


@dataclass
class DynamicObstacle:
    """Runtime obstacle that temporarily blocks one or more facility lanes/nodes."""

    obstacle_id: str
    label: str
    kind: str = "pallet_spill"
    edge_ids: tuple[str, ...] = ()
    node_ids: tuple[str, ...] = ()
    x: float = 0.0
    y: float = 0.0
    radius: float = 0.9
    active: bool = True
    created_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PathResult:
    """Output and performance metrics for one path-planning query."""

    algorithm: str
    route: Route | None
    nodes_expanded: int
    compute_time_ms: float
    efficiency_pct: float = 100.0
    congestion_penalty: float = 0.0
    blocked_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "found": self.route is not None,
            "node_ids": list(self.route.node_ids) if self.route else [],
            "edge_ids": list(self.route.edge_ids) if self.route else [],
            "distance_m": round(self.route.length, 3) if self.route else 0.0,
            "estimated_time_s": round(self.route.duration, 3) if self.route else 0.0,
            "nodes_expanded": self.nodes_expanded,
            "compute_time_ms": round(self.compute_time_ms, 4),
            "efficiency_pct": round(self.efficiency_pct, 2),
            "congestion_penalty": round(self.congestion_penalty, 3),
            "blocked_reason": self.blocked_reason,
        }


class ObstacleManager:
    """Manages runtime dynamic obstacles overlaid on top of the facility graph."""

    def __init__(self, facility: FacilityMap) -> None:
        self.facility = facility
        self._obstacles: dict[str, DynamicObstacle] = {}
        self._seq = 0

    def add(
        self,
        *,
        label: str,
        kind: str = "pallet_spill",
        edge_ids: Iterable[str] = (),
        node_ids: Iterable[str] = (),
        obstacle_id: str | None = None,
        x: float | None = None,
        y: float | None = None,
        radius: float = 0.9,
        active: bool = True,
        created_at: float = 0.0,
    ) -> DynamicObstacle:
        edges = tuple(e for e in edge_ids if e in self.facility.edges)
        nodes = tuple(n for n in node_ids if n in self.facility.nodes)
        if not edges and not nodes:
            raise ValueError("obstacle must reference at least one valid edge or node")
        if obstacle_id is None:
            self._seq += 1
            obstacle_id = f"obs-{self._seq:03d}"
        if x is None or y is None:
            if edges:
                mx, my = self.facility.edge_midpoint(self.facility.edges[edges[0]])
            else:
                pose = self.facility.nodes[nodes[0]].pose
                mx, my = pose.x, pose.y
            x = mx if x is None else x
            y = my if y is None else y
        obs = DynamicObstacle(
            obstacle_id=obstacle_id,
            label=label.strip() or f"Obstacle {obstacle_id}",
            kind=kind,
            edge_ids=edges,
            node_ids=nodes,
            x=round(float(x), 3),
            y=round(float(y), 3),
            radius=max(0.3, float(radius)),
            active=bool(active),
            created_at=round(float(created_at), 3),
        )
        self._obstacles[obs.obstacle_id] = obs
        return obs

    def remove(self, obstacle_id: str) -> bool:
        return self._obstacles.pop(obstacle_id, None) is not None

    def set_active(self, obstacle_id: str, active: bool) -> DynamicObstacle | None:
        obs = self._obstacles.get(obstacle_id)
        if obs is None:
            return None
        obs.active = bool(active)
        return obs

    def clear(self) -> int:
        count = len(self._obstacles)
        self._obstacles.clear()
        return count

    def list(self) -> list[dict[str, Any]]:
        return [o.to_dict() for o in self._obstacles.values()]

    def active_blocked_edges(self) -> set[str]:
        out: set[str] = set()
        for obs in self._obstacles.values():
            if obs.active:
                out.update(obs.edge_ids)
        return out

    def active_blocked_nodes(self) -> set[str]:
        out: set[str] = set()
        for obs in self._obstacles.values():
            if obs.active:
                out.update(obs.node_ids)
        return out


def _max_facility_speed(facility: FacilityMap) -> float:
    speeds = [
        e.max_velocity if e.max_velocity is not None else facility.default_speed
        for e in facility.edges.values()
    ]
    return max(speeds) if speeds else max(0.1, facility.default_speed)


def find_path(
    facility: FacilityMap,
    start: str,
    goal: str,
    *,
    algorithm: AlgorithmMode = "astar",
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
    edge_congestion: dict[str, float] | None = None,
    node_congestion: dict[str, float] | None = None,
    congestion_weight: float = 2.5,
) -> PathResult:
    """Compute a path using A*, Dijkstra, or Congestion-Aware A*."""
    if algorithm not in VALID_ALGORITHMS:
        raise ValueError(f"unknown algorithm {algorithm!r}; expected {VALID_ALGORITHMS}")
    for node_id in (start, goal):
        if node_id not in facility.nodes:
            raise KeyError(f"unknown facility node {node_id!r}")

    t0 = time.perf_counter()
    blocked_n = set(blocked_nodes) | facility.routing_blocked_nodes()
    blocked_e = set(blocked_edges)
    if start in blocked_n or goal in blocked_n:
        dt_ms = (time.perf_counter() - t0) * 1000.0
        reason = "start node blocked" if start in blocked_n else "goal node blocked"
        return PathResult(algorithm, None, 0, dt_ms, 0.0, 0.0, reason)

    if start == goal:
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return PathResult(
            algorithm,
            Route(node_ids=(start,), edge_ids=(), length=0.0, duration=0.0),
            1,
            dt_ms,
            100.0,
            0.0,
        )

    goal_pose = facility.nodes[goal].pose
    max_speed = max(0.1, _max_facility_speed(facility))
    e_cong = edge_congestion or {}
    n_cong = node_congestion or {}

    def heuristic(node_id: str) -> float:
        if algorithm == "dijkstra":
            return 0.0
        p = facility.nodes[node_id].pose
        return math.hypot(goal_pose.x - p.x, goal_pose.y - p.y) / max_speed

    # Priority queue entries: (f_score, g_score, node_id)
    g_score: dict[str, float] = {start: 0.0}
    raw_time: dict[str, float] = {start: 0.0}
    penalty_acc: dict[str, float] = {start: 0.0}
    prev: dict[str, tuple[str, str]] = {}
    closed: set[str] = set()
    heap: list[tuple[float, float, str]] = [(heuristic(start), 0.0, start)]
    expanded = 0

    while heap:
        _, cur_g, cur = heapq.heappop(heap)
        if cur in closed:
            continue
        closed.add(cur)
        expanded += 1
        if cur == goal:
            break
        if cur_g > g_score.get(cur, math.inf) + 1e-12:
            continue
        for nxt, edge in facility.links(cur):
            if edge.id in blocked_e or nxt in blocked_n:
                continue
            if not facility.is_traversable(edge):
                continue
            length = facility.edge_length(edge)
            speed = max(1e-6, facility.effective_speed(edge))
            travel_t = length / speed
            penalty = 0.0
            if algorithm == "congestion_astar":
                penalty = congestion_weight * (
                    float(e_cong.get(edge.id, 0.0)) + 0.5 * float(n_cong.get(nxt, 0.0))
                )
            tentative = cur_g + travel_t + penalty
            if tentative < g_score.get(nxt, math.inf) - 1e-12:
                g_score[nxt] = tentative
                raw_time[nxt] = raw_time[cur] + travel_t
                penalty_acc[nxt] = penalty_acc[cur] + penalty
                prev[nxt] = (cur, edge.id)
                f_score = tentative + heuristic(nxt)
                heapq.heappush(heap, (f_score, tentative, nxt))

    dt_ms = (time.perf_counter() - t0) * 1000.0
    if goal not in closed:
        return PathResult(algorithm, None, expanded, dt_ms, 0.0, 0.0, "no traversable path")

    node_ids: list[str] = [goal]
    edge_ids: list[str] = []
    cur = goal
    while cur != start:
        parent, eid = prev[cur]
        edge_ids.append(eid)
        node_ids.append(parent)
        cur = parent
    node_ids.reverse()
    edge_ids.reverse()
    total_len = sum(facility.edge_length(facility.edges[eid]) for eid in edge_ids)
    total_dur = raw_time[goal]
    route = Route(
        node_ids=tuple(node_ids),
        edge_ids=tuple(edge_ids),
        length=total_len,
        duration=total_dur,
    )
    return PathResult(
        algorithm=algorithm,
        route=route,
        nodes_expanded=expanded,
        compute_time_ms=dt_ms,
        efficiency_pct=100.0,
        congestion_penalty=penalty_acc[goal],
    )


def compare_algorithms(
    facility: FacilityMap,
    start: str,
    goal: str,
    *,
    blocked_nodes: Iterable[str] = (),
    blocked_edges: Iterable[str] = (),
    edge_congestion: dict[str, float] | None = None,
    node_congestion: dict[str, float] | None = None,
    congestion_weight: float = 2.5,
) -> dict[str, Any]:
    """Run Dijkstra, A*, and Congestion-Aware A* on the same query and compare."""
    results: dict[str, PathResult] = {}
    for alg in VALID_ALGORITHMS:
        results[alg] = find_path(
            facility,
            start,
            goal,
            algorithm=alg,
            blocked_nodes=blocked_nodes,
            blocked_edges=blocked_edges,
            edge_congestion=edge_congestion,
            node_congestion=node_congestion,
            congestion_weight=congestion_weight,
        )

    baseline = results["dijkstra"].route
    best_len = baseline.length if baseline else 0.0
    enriched: dict[str, dict[str, Any]] = {}
    for alg_name, res in results.items():
        data = res.to_dict()
        if res.route and res.route.length > 0 and best_len > 0:
            data["efficiency_pct"] = round(min(100.0, (best_len / res.route.length) * 100.0), 2)
        elif res.route and best_len == 0:
            data["efficiency_pct"] = 100.0
        else:
            data["efficiency_pct"] = 0.0
        enriched[alg_name] = data

    dijk_exp = max(1, results["dijkstra"].nodes_expanded)
    astar_exp = results["astar"].nodes_expanded
    reduction_pct = round(max(0.0, (1.0 - astar_exp / dijk_exp) * 100.0), 1)

    return {
        "start": start,
        "goal": goal,
        "algorithm_note": "Deterministic graph-search algorithms (not ML-trained models).",
        "results": enriched,
        "summary": {
            "astar_node_reduction_pct": reduction_pct,
            "congestion_rerouted": (
                results["congestion_astar"].route is not None
                and results["astar"].route is not None
                and results["congestion_astar"].route.node_ids
                != results["astar"].route.node_ids
            ),
            "blocked_edges_count": len(set(blocked_edges)),
            "blocked_nodes_count": len(set(blocked_nodes)),
        },
    }


def detect_deadlock_cycles(wait_for: dict[str, set[str]]) -> list[list[str]]:
    """Detect unique directed cycles in a robot wait-for dependency graph."""
    cycles: list[list[str]] = []
    seen_canonical: set[tuple[str, ...]] = set()
    nodes = sorted(wait_for.keys())

    def dfs(start: str, cur: str, path: list[str], visiting: set[str]) -> None:
        for nxt in sorted(wait_for.get(cur, ())):
            if nxt == start and len(path) >= 2:
                # Canonicalize rotation so A->B->A and B->A->B count once.
                min_idx = path.index(min(path))
                canon = tuple(path[min_idx:] + path[:min_idx])
                if canon not in seen_canonical:
                    seen_canonical.add(canon)
                    cycles.append(list(canon))
            elif nxt not in visiting and nxt in wait_for and nxt > start:
                visiting.add(nxt)
                path.append(nxt)
                dfs(start, nxt, path, visiting)
                path.pop()
                visiting.remove(nxt)

    for start in nodes:
        dfs(start, start, [start], {start})
    return cycles


def aisle_label_for_node(node_id: str) -> str:
    """Map a facility node ID to a human-readable aisle/zone label."""
    lower = node_id.lower()
    if lower.startswith(("a_", "pick_1", "drop_1")):
        return "Aisle A (North)"
    if lower.startswith(("b_", "pick_2", "drop_2")):
        return "Aisle B (North-Mid)"
    if lower.startswith(("c_", "pick_3", "drop_3")):
        return "Aisle C (South-Mid)"
    if lower.startswith(("d_", "pick_4", "drop_4")):
        return "Aisle D (South)"
    if lower.startswith("charge"):
        return "Charging Bays"
    if "north" in lower or "_n" in lower:
        return "North Aisle"
    if "south" in lower or "_s" in lower:
        return "South Aisle"
    if "central" in lower or "_c" in lower:
        return "Central Aisle"
    return "Main Corridor"
