"""Energy-aware route planning layered on top of ``FacilityMap`` and ``pathfinding.py``.

Estimates route energy consumption from distance, payload load factor, movement
characteristics (turn/stop overhead), congestion penalties, and charging-station
accessibility. Compares shortest-path baseline routes against energy-aware routes
without replacing existing Nav2 or ROS 2 navigation interfaces.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from .battery_energy import BatteryConfig
from .facility_model import FacilityMap, Route


@dataclass(frozen=True)
class EnergyRouteResult:
    """Computed route paired with its deterministic energy breakdown."""

    route: Route | None
    energy_soc: float
    energy_wh: float
    distance_m: float
    duration_s: float
    nearest_charger_node: str | None
    charger_return_soc: float
    reachable_within_reserve: bool
    congestion_penalty: float
    algorithm: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "found": self.route is not None,
            "node_ids": [] if self.route is None else list(self.route.node_ids),
            "edge_ids": [] if self.route is None else list(self.route.edge_ids),
            "energy_soc": round(self.energy_soc, 4),
            "energy_wh": round(self.energy_wh, 2),
            "distance_m": round(self.distance_m, 2),
            "duration_s": round(self.duration_s, 2),
            "nearest_charger_node": self.nearest_charger_node,
            "charger_return_soc": round(self.charger_return_soc, 4),
            "reachable_within_reserve": self.reachable_within_reserve,
            "congestion_penalty": round(self.congestion_penalty, 3),
            "algorithm": self.algorithm,
        }


class EnergyRoutePlanner:
    """Plans and compares shortest-path vs energy-aware routes on ``FacilityMap``."""

    def __init__(
        self,
        facility: FacilityMap,
        battery_config: BatteryConfig | None = None,
        *,
        nominal_capacity_wh: float = 1200.0,
        congestion_energy_factor: float = 0.25,
        node_transition_overhead_soc: float = 0.002,
        payload_reference_kg: float = 50.0,
    ) -> None:
        self.facility = facility
        self.battery_config = battery_config or BatteryConfig()
        self.nominal_capacity_wh = float(nominal_capacity_wh)
        self.congestion_energy_factor = float(congestion_energy_factor)
        self.node_transition_overhead_soc = float(node_transition_overhead_soc)
        self.payload_reference_kg = max(1.0, float(payload_reference_kg))

    def _effective_load_factor(self, *, carrying: bool, payload_kg: float) -> float:
        if not carrying and payload_kg <= 0.0:
            return 1.0
        extra = self.battery_config.loaded_factor - 1.0
        if payload_kg > 0.0:
            ratio = max(0.0, min(2.0, payload_kg / self.payload_reference_kg))
            return 1.0 + extra * max(0.35, ratio)
        return self.battery_config.loaded_factor

    def estimate_edge_energy_soc(
        self,
        edge_id: str,
        *,
        carrying: bool = False,
        payload_kg: float = 0.0,
        edge_congestion: Mapping[str, float] | None = None,
    ) -> float:
        edge = self.facility.edges[edge_id]
        length = self.facility.edge_length(edge)
        factor = self._effective_load_factor(carrying=carrying, payload_kg=payload_kg)
        cong = max(0.0, float((edge_congestion or {}).get(edge_id, 0.0)))
        cong_mult = 1.0 + self.congestion_energy_factor * min(4.0, cong)
        base = length * self.battery_config.energy_per_m_empty * factor
        eff_speed = self.facility.effective_speed(edge)
        if eff_speed <= 0.0:
            raise ValueError(f"lane {edge_id!r} has non-positive effective speed ({eff_speed})")
        idle = (length / eff_speed) * self.battery_config.idle_drain_per_s
        return base * cong_mult + idle + self.node_transition_overhead_soc

    def _nearest_charger(
        self,
        from_node: str,
        charger_nodes: Iterable[str],
        blocked_nodes: set[str],
        blocked_edges: set[str],
        edge_congestion: Mapping[str, float] | None = None,
    ) -> tuple[str | None, float]:
        best_node: str | None = None
        best_soc = 0.0
        best_cost = math.inf
        for ch in charger_nodes:
            if ch not in self.facility.nodes:
                continue
            path = self.facility.shortest_path(
                from_node, ch, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
            )
            if path is None:
                continue
            ret_soc = sum(
                self.estimate_edge_energy_soc(
                    eid, carrying=False, payload_kg=0.0, edge_congestion=edge_congestion
                )
                for eid in path.edge_ids
            )
            if ret_soc < best_cost:
                best_cost = ret_soc
                best_node = ch
                best_soc = ret_soc
        return best_node, best_soc

    def _evaluate_route(
        self,
        route: Route | None,
        *,
        carrying: bool,
        payload_kg: float,
        edge_congestion: Mapping[str, float] | None,
        current_soc: float | None,
        charger_nodes: Iterable[str],
        blocked_nodes: set[str],
        blocked_edges: set[str],
        algorithm: str,
    ) -> EnergyRouteResult:
        if route is None:
            return EnergyRouteResult(
                route=None,
                energy_soc=0.0,
                energy_wh=0.0,
                distance_m=0.0,
                duration_s=0.0,
                nearest_charger_node=None,
                charger_return_soc=0.0,
                reachable_within_reserve=False,
                congestion_penalty=0.0,
                algorithm=algorithm,
            )
        energy_soc = sum(
            self.estimate_edge_energy_soc(
                eid, carrying=carrying, payload_kg=payload_kg, edge_congestion=edge_congestion
            )
            for eid in route.edge_ids
        )
        cong_sum = sum(max(0.0, float((edge_congestion or {}).get(eid, 0.0))) for eid in route.edge_ids)
        end_node = route.node_ids[-1]
        chargers = tuple(charger_nodes)
        ch_node, ch_soc = self._nearest_charger(
            end_node, chargers, blocked_nodes, blocked_edges, edge_congestion=edge_congestion
        )
        if chargers and ch_node is None:
            reachable = False
        elif current_soc is not None:
            if not math.isfinite(current_soc):
                reachable = False
            else:
                reachable = current_soc >= (energy_soc + ch_soc + self.battery_config.emergency_reserve)
        else:
            reachable = True
        return EnergyRouteResult(
            route=route,
            energy_soc=energy_soc,
            energy_wh=energy_soc * self.nominal_capacity_wh,
            distance_m=route.length,
            duration_s=route.duration,
            nearest_charger_node=ch_node,
            charger_return_soc=ch_soc,
            reachable_within_reserve=reachable,
            congestion_penalty=cong_sum,
            algorithm=algorithm,
        )

    def energy_aware_path(
        self,
        start: str,
        goal: str,
        *,
        carrying: bool = False,
        payload_kg: float = 0.0,
        current_soc: float | None = None,
        charger_nodes: Iterable[str] = (),
        edge_congestion: Mapping[str, float] | None = None,
        blocked_nodes: Iterable[str] = (),
        blocked_edges: Iterable[str] = (),
    ) -> EnergyRouteResult:
        """Dijkstra minimizing deterministic energy cost (load + congestion + turns)."""
        bn = set(blocked_nodes) | self.facility.routing_blocked_nodes()
        be = set(blocked_edges)
        if (
            start not in self.facility.nodes
            or goal not in self.facility.nodes
            or start in bn
            or goal in bn
        ):
            return self._evaluate_route(
                None,
                carrying=carrying,
                payload_kg=payload_kg,
                edge_congestion=edge_congestion,
                current_soc=current_soc,
                charger_nodes=charger_nodes,
                blocked_nodes=bn,
                blocked_edges=be,
                algorithm="energy_aware_dijkstra",
            )
        if start == goal:
            return self._evaluate_route(
                Route((start,), (), 0.0, 0.0),
                carrying=carrying,
                payload_kg=payload_kg,
                edge_congestion=edge_congestion,
                current_soc=current_soc,
                charger_nodes=charger_nodes,
                blocked_nodes=bn,
                blocked_edges=be,
                algorithm="energy_aware_dijkstra",
            )

        pq: list[tuple[float, str, tuple[str, ...], tuple[str, ...]]] = [(0.0, start, (start,), ())]
        best_cost: dict[str, float] = {start: 0.0}
        found: Route | None = None

        while pq:
            cost, node, path_nodes, path_edges = heapq.heappop(pq)
            if cost > best_cost.get(node, math.inf) + 1e-12:
                continue
            if node == goal:
                length = sum(self.facility.edge_length(self.facility.edges[e]) for e in path_edges)
                dur = sum(
                    self.facility.edge_length(self.facility.edges[e]) / self.facility.effective_speed(self.facility.edges[e])
                    for e in path_edges
                )
                found = Route(path_nodes, path_edges, length, dur)
                break
            for edge in self.facility.edges.values():
                if edge.start_node == node:
                    nxt = edge.end_node
                elif edge.bidirectional and edge.end_node == node:
                    nxt = edge.start_node
                else:
                    continue
                if edge.id in be or nxt in bn:
                    continue
                if not self.facility.is_traversable(edge):
                    continue
                if self.facility.effective_speed(edge) <= 0.0:
                    continue
                step = self.estimate_edge_energy_soc(
                    edge.id, carrying=carrying, payload_kg=payload_kg, edge_congestion=edge_congestion
                )
                ncost = cost + step
                if ncost + 1e-12 < best_cost.get(nxt, math.inf):
                    best_cost[nxt] = ncost
                    heapq.heappush(pq, (ncost, nxt, path_nodes + (nxt,), path_edges + (edge.id,)))

        return self._evaluate_route(
            found,
            carrying=carrying,
            payload_kg=payload_kg,
            edge_congestion=edge_congestion,
            current_soc=current_soc,
            charger_nodes=charger_nodes,
            blocked_nodes=bn,
            blocked_edges=be,
            algorithm="energy_aware_dijkstra",
        )

    def compare_routes(
        self,
        start: str,
        goal: str,
        *,
        carrying: bool = False,
        payload_kg: float = 0.0,
        current_soc: float | None = None,
        charger_nodes: Iterable[str] = (),
        edge_congestion: Mapping[str, float] | None = None,
        blocked_nodes: Iterable[str] = (),
        blocked_edges: Iterable[str] = (),
    ) -> dict[str, Any]:
        """Compare shortest-path baseline against energy-aware Dijkstra."""
        bn = set(blocked_nodes)
        be = set(blocked_edges)
        chargers = tuple(charger_nodes)
        shortest = self.facility.shortest_path(start, goal, blocked_nodes=bn, blocked_edges=be)
        base_res = self._evaluate_route(
            shortest,
            carrying=carrying,
            payload_kg=payload_kg,
            edge_congestion=edge_congestion,
            current_soc=current_soc,
            charger_nodes=chargers,
            blocked_nodes=bn,
            blocked_edges=be,
            algorithm="shortest_path_baseline",
        )
        opt_res = self.energy_aware_path(
            start,
            goal,
            carrying=carrying,
            payload_kg=payload_kg,
            current_soc=current_soc,
            charger_nodes=chargers,
            edge_congestion=edge_congestion,
            blocked_nodes=bn,
            blocked_edges=be,
        )
        energy_delta_wh = opt_res.energy_wh - base_res.energy_wh
        savings_pct = (
            round(((base_res.energy_wh - opt_res.energy_wh) / base_res.energy_wh) * 100.0, 2)
            if base_res.energy_wh > 1e-9
            else 0.0
        )
        return {
            "start": start,
            "goal": goal,
            "baseline": base_res.to_dict(),
            "energy_aware": opt_res.to_dict(),
            "energy_delta_wh": round(energy_delta_wh, 2),
            "energy_savings_pct": savings_pct,
            "route_changed": base_res.to_dict()["node_ids"] != opt_res.to_dict()["node_ids"],
        }


def compare_coordinator_energy_route(
    coordinator: Any,
    start: str,
    goal: str,
    *,
    carrying: bool = False,
    payload_kg: float = 0.0,
    current_soc: float | None = None,
    edge_congestion: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Compare shortest-path vs energy-aware route using live coordinator topology."""
    planner = EnergyRoutePlanner(coordinator.facility, coordinator.battery_config)
    return planner.compare_routes(
        start,
        goal,
        carrying=carrying,
        payload_kg=payload_kg,
        current_soc=current_soc,
        charger_nodes=coordinator.charging_scheduler.healthy_charger_nodes(),
        edge_congestion=edge_congestion,
    )
