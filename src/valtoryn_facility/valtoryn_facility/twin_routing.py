"""Routing algorithm, congestion maps and obstacles of the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator
from .pathfinding import (
    VALID_ALGORITHMS,
    compare_algorithms,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class RoutingMixin(_Host):
    """Routing and obstacles, mixed into ``TwinEngine``."""

    def set_routing_algorithm(self, algorithm: str) -> dict[str, Any]:
        alg = algorithm.strip().lower()
        if alg not in VALID_ALGORITHMS:
            raise ValueError(f"unknown algorithm {algorithm!r}; expected {VALID_ALGORITHMS}")
        with self._lock:
            self.algorithm = alg  # type: ignore[assignment]
            self._log("routing", f"Routing planner switched to {alg}")
            return {"algorithm": self.algorithm}

    def edge_congestion_map(self) -> dict[str, float]:
        coord: FleetCoordinator = self.service.coordinator
        cong: dict[str, float] = {}
        for eid, count in self._edge_traversals.items():
            cong[eid] = min(3.0, count * 0.08)
        for eid in coord.edge_owner:
            cong[eid] = cong.get(eid, 0.0) + 1.5
        return cong

    def node_congestion_map(self) -> dict[str, float]:
        coord: FleetCoordinator = self.service.coordinator
        cong: dict[str, float] = {}
        for nid in coord.node_owner:
            cong[nid] = cong.get(nid, 0.0) + 1.0
        for rid, robot in coord.robots.items():
            if robot.at_node:
                cong[robot.at_node] = cong.get(robot.at_node, 0.0) + 0.5
        return cong

    def compare_routes(self, start: str, goal: str) -> dict[str, Any]:
        with self._lock:
            return compare_algorithms(
                self.facility,
                start,
                goal,
                blocked_nodes=self.obstacles.active_blocked_nodes(),
                blocked_edges=self.obstacles.active_blocked_edges(),
                edge_congestion=self.edge_congestion_map(),
                node_congestion=self.node_congestion_map(),
            )

    @staticmethod
    def _obstacle_ids(payload: dict[str, Any], name: str) -> list[str]:
        if name not in payload:
            return []
        value = payload[name]
        if isinstance(value, str):
            return [value]
        # A restored snapshot passes tuples.
        if isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
            return list(value)
        raise ValueError(f"'{name}' must be a string or a list of strings")

    def add_obstacle(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            edge_ids = self._obstacle_ids(payload, "edge_ids")
            node_ids = self._obstacle_ids(payload, "node_ids")
            for eid in edge_ids:
                if eid not in self.facility.edges:
                    raise ValueError(f"'edge_ids' unknown edge {eid!r}")
            for nid in node_ids:
                if nid not in self.facility.nodes:
                    raise ValueError(f"'node_ids' unknown node {nid!r}")
            if not edge_ids and not node_ids:
                # Default to a prominent central lane that exists in this facility
                for cand in ("e_bmid_bme", "e_bmw_bmid", "e_cmid_cme", "e_aislewc_cmid"):
                    if cand in self.facility.edges:
                        edge_ids = [cand]
                        break
            self.obstacles.add(
                label=str(payload.get("label") or "Dynamic Hazard"),
                kind=str(payload.get("kind") or "pallet_spill"),
                edge_ids=edge_ids,
                node_ids=node_ids,
                radius=float(payload.get("radius", 0.9)),
                active=bool(payload.get("active", True)),
                created_at=self.now(),
            )
            self._sync_obstacles_to_coordinator()
            obs = list(self.obstacles._obstacles.values())[-1]
            self._log("obstacle", f"Added obstacle '{obs.label}' ({', '.join(obs.edge_ids or obs.node_ids)})")
            return obs.to_dict()

    def remove_obstacle(self, obstacle_id: str) -> bool:
        with self._lock:
            ok = self.obstacles.remove(obstacle_id)
            if ok:
                self._sync_obstacles_to_coordinator()
                self._log("obstacle", f"Removed obstacle {obstacle_id}")
            return ok

    def _sync_obstacles_to_coordinator(self) -> None:
        coord: FleetCoordinator = self.service.coordinator
        targets = {"edges": coord.dynamic_blocked_edges, "nodes": coord.dynamic_blocked_nodes}
        wanted: dict[str, dict[str, str]] = {"edges": {}, "nodes": {}}
        for obs in self.obstacles._obstacles.values():
            if not obs.active:
                continue
            for eid in obs.edge_ids:
                wanted["edges"][eid] = obs.obstacle_id
            for nid in obs.node_ids:
                wanted["nodes"][nid] = obs.obstacle_id
        for kind, blocks in targets.items():
            written = self._synced_blocks[kind]
            # Take back only what this engine wrote, restoring an entry it had shadowed.
            for key, shadowed in list(written.items()):
                if key in wanted[kind]:
                    continue
                del written[key]
                if shadowed is None:
                    blocks.pop(key, None)
                else:
                    blocks[key] = shadowed
            for key, reason in wanted[kind].items():
                if key not in written:
                    written[key] = blocks.get(key)  # None when nothing was there
                blocks[key] = reason
        if coord.dynamic_blocked_edges or coord.dynamic_blocked_nodes:
            rerouted = coord.reroute_impacted(self.now())
            for rid in rerouted:
                self._robot_avoiding_until[rid] = self.now() + 3.0
                self._log("obstacle", f"{rid} dynamically rerouted around active obstacle", rid)
