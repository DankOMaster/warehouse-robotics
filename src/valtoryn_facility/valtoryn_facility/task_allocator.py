#!/usr/bin/env python3
"""Modular multi-robot task allocator with explainable scoring and reassignment.

Strategies:
  - ``baseline_nearest``: picks the eligible robot with shortest ETA to pickup
  - ``weighted_intelligent``: balances travel distance, battery headroom, active
    workload, predicted zone congestion, and task priority

Records structured explanations for every allocation decision so the operations
assistant and dashboard can honestly report *why* a task was assigned to a robot.
"""
from __future__ import annotations

import threading
from collections import deque
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .congestion_predictor import load_intelligence_yaml
from .dispatch import RobotState
from .facility_model import FacilityMap
from .fleet_optimizer import (
    CANONICAL_STRATEGIES,
    STRATEGY_ALIASES,
    CandidateContext,
    FleetOptimizationEngine,
)
from .pathfinding import aisle_label_for_node

VALID_STRATEGIES = CANONICAL_STRATEGIES + tuple(STRATEGY_ALIASES.keys())


@dataclass(frozen=True)
class AllocatorConfig:
    strategy: str = "weighted_intelligent"
    w_distance: float = 0.38
    w_battery: float = 0.22
    w_workload: float = 0.18
    w_congestion: float = 0.14
    w_payload: float = 0.08
    w_priority_bonus: float = 0.08
    min_battery: float = 0.25
    reassignment_cooldown_s: float = 2.0


def load_allocator_config() -> AllocatorConfig:
    raw = load_intelligence_yaml().get("task_allocator") or {}
    w = raw.get("weights") or {}
    strat = str(raw.get("strategy", "weighted_intelligent"))
    if strat not in VALID_STRATEGIES:
        strat = "weighted_intelligent"
    return AllocatorConfig(
        strategy=strat,
        w_distance=float(w.get("distance", 0.38)),
        w_battery=float(w.get("battery", 0.22)),
        w_workload=float(w.get("workload", 0.18)),
        w_congestion=float(w.get("congestion", 0.14)),
        w_payload=float(w.get("payload", 0.08)),
        w_priority_bonus=float(w.get("priority_bonus", 0.08)),
        min_battery=float(raw.get("min_battery", 0.25)),
        reassignment_cooldown_s=float(raw.get("reassignment_cooldown_s", 2.0)),
    )


@dataclass(frozen=True)
class AllocationDecision:
    order_id: str
    robot_id: str
    strategy: str
    score: float
    eta_to_pickup_s: float
    trip_duration_s: float
    battery_pct: float
    workload: int
    zone_congestion: float
    priority: int
    timestamp: float
    reason: str
    alternatives_considered: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class IntelligentTaskAllocator:
    """Thread-safe task allocator preventing duplicate assignments and logging rationale."""

    def __init__(
        self,
        facility: FacilityMap,
        config: AllocatorConfig | None = None,
        optimizer: FleetOptimizationEngine | None = None,
    ) -> None:
        self.facility = facility
        self.config = config or load_allocator_config()
        self.optimizer = optimizer or FleetOptimizationEngine()
        self._lock = threading.RLock()
        self._decisions: dict[str, AllocationDecision] = {}
        self._history: deque[AllocationDecision] = deque(maxlen=150)
        self._reassignments: deque[dict[str, Any]] = deque(maxlen=80)
        self._last_reassign_t: dict[str, float] = {}
        self._active_order_owners: dict[str, str] = {}

    def set_strategy(self, strategy: str) -> str:
        strat = strategy.strip().lower()
        if strat not in VALID_STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}; expected {VALID_STRATEGIES}")
        with self._lock:
            self.config = AllocatorConfig(
                strategy=strat,
                w_distance=self.config.w_distance,
                w_battery=self.config.w_battery,
                w_workload=self.config.w_workload,
                w_congestion=self.config.w_congestion,
                w_payload=self.config.w_payload,
                w_priority_bonus=self.config.w_priority_bonus,
                min_battery=self.config.min_battery,
                reassignment_cooldown_s=self.config.reassignment_cooldown_s,
            )
            return strat

    def score_candidates(
        self,
        robots: dict[str, RobotState],
        *,
        pickup_node: str,
        dropoff_node: str,
        priority: int = 1,
        payload_kg: float = 0.0,
        deadline_slack_s: float | None = None,
        workloads: dict[str, int] | None = None,
        zone_congestion: dict[str, float] | None = None,
        unavailable_robots: Iterable[str] = (),
        blocked_nodes: Iterable[str] = (),
        blocked_edges: Iterable[str] = (),
        required_capabilities: tuple[str, ...] = ("navigation.autonomous", "traffic.route_following"),
    ) -> list[dict[str, Any]]:
        """Score eligible robots (lower total cost = better)."""
        cfg = self.config
        wl = workloads or {}
        zc = zone_congestion or {}
        unavail = set(unavailable_robots)
        bn = set(blocked_nodes)
        be = set(blocked_edges)
        pick_zone = aisle_label_for_node(pickup_node)
        zone_score = min(100.0, float(zc.get(pick_zone, 0.0)))

        ranked: list[dict[str, Any]] = []
        for rid in sorted(robots):
            r = robots[rid]
            if rid in unavail or not r.available or r.battery < cfg.min_battery:
                continue
            if payload_kg > 0.0 and r.payload_capacity_kg < payload_kg:
                continue
            if any((cap := r.capabilities.get(name)) is None or not cap.verified for name in required_capabilities):
                continue
            if r.at_node not in self.facility.nodes:
                continue
            leg1 = self.facility.shortest_path(r.at_node, pickup_node, blocked_nodes=bn, blocked_edges=be)
            leg2 = self.facility.shortest_path(pickup_node, dropoff_node, blocked_nodes=bn, blocked_edges=be)
            if leg1 is None or leg2 is None:
                continue
            robot_zone = aisle_label_for_node(r.at_node)
            eff_cong = max(zone_score, min(100.0, float(zc.get(robot_zone, 0.0))))

            ctx = CandidateContext(
                robot_id=rid,
                eta_to_pickup_s=leg1.duration,
                trip_duration_s=leg1.duration + leg2.duration,
                battery=r.battery,
                min_battery=cfg.min_battery,
                payload_capacity_kg=r.payload_capacity_kg,
                payload_kg=payload_kg,
                workload=wl.get(rid, 0),
                zone_congestion=eff_cong,
                priority=priority,
                deadline_slack_s=deadline_slack_s,
                w_distance=cfg.w_distance,
                w_battery=cfg.w_battery,
                w_workload=cfg.w_workload,
                w_congestion=cfg.w_congestion,
                w_payload=cfg.w_payload,
                w_priority_bonus=cfg.w_priority_bonus,
            )
            total_cost = self.optimizer.score(cfg.strategy, ctx)
            ranked.append(
                {
                    "robot_id": rid,
                    "score": round(total_cost, 4),
                    "eta_to_pickup_s": round(leg1.duration, 2),
                    "trip_duration_s": round(leg1.duration + leg2.duration, 2),
                    "battery_pct": round(r.battery * 100.0, 1),
                    "payload_capacity_kg": round(r.payload_capacity_kg, 1),
                    "workload": wl.get(rid, 0),
                    "zone_congestion": round(eff_cong, 1),
                }
            )
        ranked.sort(key=lambda c: (c["score"], c["eta_to_pickup_s"], c["robot_id"]))
        return ranked

    def choose_robot(
        self,
        order_id: str,
        robots: dict[str, RobotState],
        *,
        pickup_node: str,
        dropoff_node: str,
        priority: int,
        sim_time: float,
        payload_kg: float = 0.0,
        deadline_slack_s: float | None = None,
        workloads: dict[str, int] | None = None,
        zone_congestion: dict[str, float] | None = None,
        unavailable_robots: Iterable[str] = (),
        blocked_nodes: Iterable[str] = (),
        blocked_edges: Iterable[str] = (),
        allow_reassign: bool = False,
    ) -> AllocationDecision | None:
        """Select the best eligible robot and record an explainable decision."""
        with self._lock:
            existing = self._decisions.get(order_id)
            if existing is not None and not allow_reassign:
                return existing  # duplicate assignment guard
            ranked = self.score_candidates(
                robots,
                pickup_node=pickup_node,
                dropoff_node=dropoff_node,
                priority=priority,
                payload_kg=payload_kg,
                deadline_slack_s=deadline_slack_s,
                workloads=workloads,
                zone_congestion=zone_congestion,
                unavailable_robots=unavailable_robots,
                blocked_nodes=blocked_nodes,
                blocked_edges=blocked_edges,
            )
            if not ranked:
                return None
            best = ranked[0]
            if self.optimizer.canonical_name(self.config.strategy) == "shortest_distance":
                reason = f"Shortest ETA to {pickup_node} ({best['eta_to_pickup_s']:.1f}s)."
            else:
                reason = (
                    f"Best {self.config.strategy} score {best['score']:.3f} "
                    f"(ETA {best['eta_to_pickup_s']:.1f}s, battery {best['battery_pct']:.0f}%, "
                    f"payload cap {best['payload_capacity_kg']:.0f}kg, workload {best['workload']}, "
                    f"zone congestion {best['zone_congestion']:.1f}, P{priority})."
                )
            dec = AllocationDecision(
                order_id=order_id,
                robot_id=best["robot_id"],
                strategy=self.config.strategy,
                score=best["score"],
                eta_to_pickup_s=best["eta_to_pickup_s"],
                trip_duration_s=best["trip_duration_s"],
                battery_pct=best["battery_pct"],
                workload=best["workload"],
                zone_congestion=best["zone_congestion"],
                priority=priority,
                timestamp=round(sim_time, 2),
                reason=reason,
                alternatives_considered=len(ranked),
            )
            self._decisions[order_id] = dec
            self._active_order_owners[order_id] = dec.robot_id
            self._history.appendleft(dec)
            return dec

    def record_reassignment(
        self,
        order_id: str,
        old_robot: str,
        new_robot: str,
        reason: str,
        sim_time: float,
    ) -> None:
        with self._lock:
            self._last_reassign_t[order_id] = sim_time
            self._active_order_owners[order_id] = new_robot
            self._reassignments.appendleft(
                {
                    "t": round(sim_time, 2),
                    "order_id": order_id,
                    "from_robot": old_robot,
                    "to_robot": new_robot,
                    "reason": reason,
                }
            )

    def can_reassign(self, order_id: str, sim_time: float) -> bool:
        with self._lock:
            last_t = self._last_reassign_t.get(order_id, -999.0)
            return (sim_time - last_t) >= self.config.reassignment_cooldown_s

    def explain(self, order_id: str) -> dict[str, Any] | None:
        with self._lock:
            dec = self._decisions.get(order_id)
            return dec.to_dict() if dec is not None else None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "strategy": self.config.strategy,
                "decisions_count": len(self._decisions),
                "reassignment_count": len(self._reassignments),
                "recent_decisions": [d.to_dict() for d in list(self._history)[:15]],
                "recent_reassignments": list(self._reassignments)[:12],
            }

    def reset(self) -> None:
        with self._lock:
            self._decisions.clear()
            self._history.clear()
            self._reassignments.clear()
            self._last_reassign_t.clear()
            self._active_order_owners.clear()
