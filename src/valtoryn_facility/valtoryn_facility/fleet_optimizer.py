#!/usr/bin/env python3
"""Extensible fleet optimization engine with explainable scoring policies.

Provides a pluggable policy interface (``OptimizationPolicy``) so deterministic
heuristics and future ML-based scorers can be evaluated side by side without
changing ``IntelligentTaskAllocator`` or ``FleetCoordinator`` invariants.

Built-in strategies:
  - ``shortest_distance`` (alias ``baseline_nearest``): shortest ETA to pickup
  - ``battery_aware``: favors high battery headroom to avoid mid-task depletion
  - ``priority_aware``: amplifies speed/clear-path preference for urgent/deadline tasks
  - ``congestion_aware``: avoids congested zones and high-inflow corridors
  - ``multi_objective`` (alias ``weighted_intelligent``): balanced multi-criteria scoring
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


CANONICAL_STRATEGIES = (
    "shortest_distance",
    "battery_aware",
    "energy_aware",
    "priority_aware",
    "congestion_aware",
    "multi_objective",
)

STRATEGY_ALIASES: dict[str, str] = {
    "baseline_nearest": "shortest_distance",
    "weighted_intelligent": "multi_objective",
}


@dataclass(frozen=True)
class CandidateContext:
    """Normalized candidate features passed to an ``OptimizationPolicy``."""

    robot_id: str
    eta_to_pickup_s: float
    trip_duration_s: float
    battery: float
    min_battery: float
    payload_capacity_kg: float
    payload_kg: float
    workload: int
    zone_congestion: float
    priority: int
    deadline_slack_s: float | None = None
    w_distance: float = 0.38
    w_battery: float = 0.22
    w_workload: float = 0.18
    w_congestion: float = 0.14
    w_payload: float = 0.08
    w_priority_bonus: float = 0.08


class OptimizationPolicy(Protocol):
    """Protocol for pluggable task-allocation scoring policies (lower = better)."""

    name: str
    description: str

    def score(self, ctx: CandidateContext) -> float: ...


def _normalized_features(ctx: CandidateContext) -> tuple[float, float, float, float, float, float]:
    dist_norm = min(2.0, ctx.eta_to_pickup_s / 30.0)
    batt_headroom = max(
        0.0,
        min(1.0, (ctx.battery - ctx.min_battery) / max(0.1, 1.0 - ctx.min_battery)),
    )
    # Non-linear battery cost: healthy batteries (>50% headroom) incur minimal penalty,
    # while low batteries near min_battery are strongly penalized.
    batt_cost = (1.0 - batt_headroom) ** 2
    load_norm = min(2.0, ctx.workload / 4.0)
    cong_norm = min(1.0, max(0.0, ctx.zone_congestion) / 100.0)
    if ctx.payload_kg > 0.0 and ctx.payload_capacity_kg > 0.0:
        # Prefer tight-but-safe capacity fit while preserving headroom.
        ratio = min(1.0, ctx.payload_kg / ctx.payload_capacity_kg)
        payload_cost = 0.4 * (1.0 - ratio) + 0.2 * (1.0 if ratio > 0.9 else 0.0)
    else:
        payload_cost = 0.0
    urgency = max(0.0, min(1.0, ctx.priority / 3.0))
    if ctx.deadline_slack_s is not None:
        if ctx.deadline_slack_s <= ctx.trip_duration_s:
            urgency = 1.0
        elif ctx.deadline_slack_s < ctx.trip_duration_s * 1.5:
            urgency = max(urgency, 0.75)
    return dist_norm, batt_cost, load_norm, cong_norm, payload_cost, urgency


class ShortestDistancePolicy:
    name = "shortest_distance"
    description = "Assigns the eligible robot with shortest ETA to pickup."

    def score(self, ctx: CandidateContext) -> float:
        return ctx.eta_to_pickup_s


class BatteryAwarePolicy:
    name = "battery_aware"
    description = "Prioritizes battery headroom alongside travel distance."

    def score(self, ctx: CandidateContext) -> float:
        dist_norm, batt_cost, load_norm, cong_norm, _, _ = _normalized_features(ctx)
        return 0.28 * dist_norm + 0.52 * batt_cost + 0.12 * load_norm + 0.08 * cong_norm


class EnergyAwarePolicy:
    name = "energy_aware"
    description = "Minimizes estimated energy use per task while protecting battery reserve."

    def score(self, ctx: CandidateContext) -> float:
        dist_norm, batt_cost, load_norm, cong_norm, payload_cost, _ = _normalized_features(ctx)
        trip_energy_norm = min(2.0, ctx.trip_duration_s / 60.0) * (1.0 + 0.25 * (1.0 if ctx.payload_kg > 0 else 0.0))
        return 0.22 * dist_norm + 0.28 * trip_energy_norm + 0.30 * batt_cost + 0.10 * cong_norm + 0.05 * load_norm + 0.05 * payload_cost


class PriorityAwarePolicy:
    name = "priority_aware"
    description = "Scales ETA and congestion sensitivity with task urgency and deadline slack."

    def score(self, ctx: CandidateContext) -> float:
        dist_norm, batt_cost, load_norm, cong_norm, payload_cost, urgency = _normalized_features(ctx)
        speed_boost = 1.0 + 0.85 * urgency
        cong_boost = 1.0 + 0.50 * urgency
        return (
            (ctx.w_distance * speed_boost) * dist_norm
            + (ctx.w_congestion * cong_boost) * cong_norm
            + (ctx.w_battery * (1.0 - 0.35 * urgency)) * batt_cost
            + ctx.w_workload * load_norm
            + ctx.w_payload * payload_cost
        )


class CongestionAwarePolicy:
    name = "congestion_aware"
    description = "Penalizes robots in or heading toward congested zones."

    def score(self, ctx: CandidateContext) -> float:
        dist_norm, batt_cost, load_norm, cong_norm, _, _ = _normalized_features(ctx)
        return 0.30 * dist_norm + 0.45 * cong_norm + 0.15 * load_norm + 0.10 * batt_cost


class MultiObjectivePolicy:
    name = "multi_objective"
    description = "Balances distance, battery headroom, workload, congestion, payload fit, and urgency."

    def score(self, ctx: CandidateContext) -> float:
        dist_norm, batt_cost, load_norm, cong_norm, payload_cost, urgency = _normalized_features(ctx)
        # Urgency shifts weight toward faster ETA (scaled by w_priority_bonus) and away from workload spreading.
        w_dist = ctx.w_distance * (1.0 + 0.40 * urgency) + ctx.w_priority_bonus * urgency
        w_load = ctx.w_workload * (1.0 - 0.30 * urgency)
        return (
            w_dist * dist_norm
            + ctx.w_battery * batt_cost
            + w_load * load_norm
            + ctx.w_congestion * cong_norm
            + ctx.w_payload * payload_cost
        )


class FleetOptimizationEngine:
    """Registry and evaluator for extensible fleet optimization policies."""

    def __init__(self) -> None:
        self._policies: dict[str, OptimizationPolicy] = {}
        for policy in (
            ShortestDistancePolicy(),
            BatteryAwarePolicy(),
            EnergyAwarePolicy(),
            PriorityAwarePolicy(),
            CongestionAwarePolicy(),
            MultiObjectivePolicy(),
        ):
            self.register_policy(policy)

    def register_policy(self, policy: OptimizationPolicy) -> None:
        self._policies[policy.name] = policy

    @staticmethod
    def canonical_name(strategy: str) -> str:
        key = strategy.strip().lower()
        return STRATEGY_ALIASES.get(key, key)

    def supported_strategies(self) -> tuple[str, ...]:
        return tuple(self._policies.keys()) + tuple(STRATEGY_ALIASES.keys())

    def get_policy(self, strategy: str) -> OptimizationPolicy:
        canon = self.canonical_name(strategy)
        if canon not in self._policies:
            raise ValueError(
                f"unknown strategy {strategy!r}; expected one of {self.supported_strategies()}"
            )
        return self._policies[canon]

    def score(self, strategy: str, ctx: CandidateContext) -> float:
        return self.get_policy(strategy).score(ctx)

    def evaluate_all(self, contexts: list[CandidateContext]) -> dict[str, list[dict[str, Any]]]:
        """Compare all registered policies on the same candidate set."""
        results: dict[str, list[dict[str, Any]]] = {}
        for name, policy in self._policies.items():
            ranked = [
                {
                    "robot_id": ctx.robot_id,
                    "score": round(policy.score(ctx), 4),
                    "eta_to_pickup_s": round(ctx.eta_to_pickup_s, 2),
                    "battery_pct": round(ctx.battery * 100.0, 1),
                }
                for ctx in contexts
            ]
            ranked.sort(key=lambda r: (r["score"], r["eta_to_pickup_s"], r["robot_id"]))
            results[name] = ranked
        return results
