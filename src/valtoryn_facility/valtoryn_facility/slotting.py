#!/usr/bin/env python3
"""Deterministic warehouse slotting and storage optimization baseline.

Computes ABC velocity classes from real stock movement history and active orders,
evaluates configurable zone/weight constraints, and recommends multi-slot SKU
reassignments that reduce expected weighted travel distance to outbound packing
stations. Supports an optional custom scorer callable for future learned models;
the default path is strictly deterministic and algorithmic.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any, Callable

from .facility_model import FacilityMap
from .inventory import InventoryItem, InventoryManager

CustomSlotScorer = Callable[[InventoryItem, str, int, float], float]


@dataclass(frozen=True)
class ZonePolicy:
    """Configurable storage zone constraints."""

    zone_id: str
    nodes: tuple[str, ...]
    max_unit_weight_kg: float = 50.0
    max_skus_per_node: int = 4
    allowed_categories: tuple[str, ...] = ()

    def accepts(self, item: InventoryItem) -> bool:
        if item.unit_weight_kg > self.max_unit_weight_kg:
            return False
        if self.allowed_categories and item.category not in self.allowed_categories:
            return False
        return True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_zones_for_facility(facility: FacilityMap) -> list[ZonePolicy]:
    """Derive deterministic storage zones ranked by proximity to drop stations."""
    drop_nodes = [
        a.parent_node for a in facility.assets_of_type("drop_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[-2:]
    pick_nodes = sorted(
        {
            a.parent_node
            for a in facility.assets_of_type("pick_station")
            if a.parent_node in facility.nodes
        }
    )
    if not pick_nodes:
        pick_nodes = sorted(facility.nodes)[:4]

    scored: list[tuple[float, str]] = []
    for pn in pick_nodes:
        d = _nearest_dock_distance(facility, pn, drop_nodes)
        scored.append((d, pn))
    scored.sort(key=lambda x: (x[0], x[1]))

    n = len(scored)
    fast_cut = max(1, (n + 2) // 3)
    mid_cut = max(fast_cut + 1, (2 * n + 2) // 3) if n >= 3 else n
    fast_nodes = tuple(nid for _, nid in scored[:fast_cut])
    mid_nodes = tuple(nid for _, nid in scored[fast_cut:mid_cut])
    rear_nodes = tuple(nid for _, nid in scored[mid_cut:])

    zones = [
        ZonePolicy("zone_fast_pick", fast_nodes, max_unit_weight_kg=20.0, max_skus_per_node=3),
    ]
    if mid_nodes:
        zones.append(ZonePolicy("zone_mid_aisle", mid_nodes, max_unit_weight_kg=35.0, max_skus_per_node=4))
    if rear_nodes:
        zones.append(ZonePolicy("zone_bulk_reserve", rear_nodes, max_unit_weight_kg=100.0, max_skus_per_node=6))
    return zones


def _nearest_dock_distance(facility: FacilityMap, node_id: str, drop_nodes: list[str]) -> float:
    best = float("inf")
    for dn in drop_nodes:
        route = facility.shortest_path(node_id, dn)
        if route is not None and route.length < best:
            best = route.length
    if best == float("inf"):
        return 0.0
    return best


def compute_abc_classes(sku_demand: dict[str, int], all_skus: list[str]) -> dict[str, str]:
    """Assign A (top 20% of cumulative demand), B (next 30%), C (remaining)."""
    ranked = sorted(all_skus, key=lambda s: (-sku_demand.get(s, 0), s))
    total = sum(sku_demand.get(s, 0) for s in ranked)
    if total <= 0:
        return {s: "C" for s in ranked}
    classes: dict[str, str] = {}
    cum = 0
    for idx, sku in enumerate(ranked):
        d = sku_demand.get(sku, 0)
        if d <= 0:
            classes[sku] = "C"
            continue
        prev_share = cum / total
        cum += d
        if idx == 0 or prev_share < 0.50:
            classes[sku] = "A"
        elif prev_share < 0.80:
            classes[sku] = "B"
        else:
            classes[sku] = "C"
    return classes


def optimize_slotting(
    facility: FacilityMap,
    inventory: InventoryManager,
    *,
    zones: list[ZonePolicy] | None = None,
    extra_demand: dict[str, int] | None = None,
    custom_scorer: CustomSlotScorer | None = None,
) -> dict[str, Any]:
    """Produce a deterministic storage slotting report comparing current vs recommended layout."""
    drop_nodes = [
        a.parent_node for a in facility.assets_of_type("drop_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[-2:]
    active_zones = zones or default_zones_for_facility(facility)
    node_zone: dict[str, ZonePolicy] = {}
    for z in active_zones:
        for nid in z.nodes:
            if nid in facility.nodes:
                node_zone[nid] = z

    if not node_zone:
        return {
            "mode": "deterministic_abc_slotting",
            "recommendations": [],
            "zones": [],
            "baseline_weighted_distance_m": 0.0,
            "optimized_weighted_distance_m": 0.0,
            "distance_reduction_pct": 0.0,
            "abc_counts": {"A": 0, "B": 0, "C": 0},
            "note": "No valid storage nodes configured.",
        }

    # Aggregate actual pick movement demand + any queued/active order demand.
    demand: Counter[str] = Counter()
    for mov in inventory.movements:
        if mov.movement_type in ("VERIFY_PICK", "PICK"):
            demand[mov.sku] += max(1, abs(mov.delta))
    if extra_demand:
        for sku, cnt in extra_demand.items():
            demand[sku.upper()] += max(0, int(cnt))

    items = sorted(inventory.items.values(), key=lambda i: i.sku)
    abc = compute_abc_classes(dict(demand), [i.sku for i in items])
    node_dists = {nid: _nearest_dock_distance(facility, nid, drop_nodes) for nid in node_zone}

    # Baseline weighted distance: sum(weight * dist(current_location, nearest_dock)).
    # When no picks occurred yet, weight=1 per SKU so geometric improvement is still clear.
    def _weight(sku: str) -> int:
        return demand[sku] if demand[sku] > 0 else 0

    total_picks = sum(_weight(i.sku) for i in items)
    baseline_weighted = sum(
        (_weight(i.sku) if total_picks > 0 else 1)
        * _nearest_dock_distance(facility, i.location_node, drop_nodes)
        for i in items
    )

    # Greedy assignment: place highest-demand SKUs in lowest-cost feasible slots.
    slot_usage: Counter[str] = Counter()
    assigned_node: dict[str, str] = {}
    ranked_items = sorted(items, key=lambda i: (-_weight(i.sku), -i.unit_weight_kg, i.sku))

    for item in ranked_items:
        w = _weight(item.sku)
        best_choice: tuple[float, str] | None = None
        for nid in sorted(node_zone):
            zp = node_zone[nid]
            if slot_usage[nid] >= zp.max_skus_per_node:
                continue
            if not zp.accepts(item):
                continue
            dist = node_dists[nid]
            score = (
                custom_scorer(item, nid, w, dist)
                if custom_scorer is not None
                else dist * (w if total_picks > 0 else 1)
            )
            if best_choice is None or (score, nid) < (best_choice[0], best_choice[1]):
                best_choice = (score, nid)
        chosen = best_choice[1] if best_choice is not None else item.location_node
        assigned_node[item.sku] = chosen
        slot_usage[chosen] += 1

    optimized_weighted = sum(
        (_weight(i.sku) if total_picks > 0 else 1)
        * _nearest_dock_distance(facility, assigned_node[i.sku], drop_nodes)
        for i in items
    )
    denom = max(1, total_picks) if total_picks > 0 else max(1, len(items))
    baseline_avg = baseline_weighted / denom
    optimized_avg = optimized_weighted / denom
    reduction_pct = (
        round(max(0.0, ((baseline_weighted - optimized_weighted) / baseline_weighted) * 100.0), 1)
        if baseline_weighted > 0
        else 0.0
    )

    recs: list[dict[str, Any]] = []
    for item in ranked_items:
        rec_node = assigned_node[item.sku]
        if rec_node == item.location_node:
            continue
        cur_d = _nearest_dock_distance(facility, item.location_node, drop_nodes)
        new_d = _nearest_dock_distance(facility, rec_node, drop_nodes)
        saving = round(cur_d - new_d, 2)
        if saving <= 0:
            continue
        recs.append(
            {
                "sku": item.sku,
                "name": item.name,
                "abc_class": abc[item.sku],
                "demand_picks": demand[item.sku],
                "unit_weight_kg": item.unit_weight_kg,
                "current_node": item.location_node,
                "recommended_node": rec_node,
                "recommended_zone": node_zone[rec_node].zone_id if rec_node in node_zone else "",
                "saving_per_trip_m": saving,
                "estimated_total_saving_m": round(saving * max(1, demand[item.sku]), 2),
            }
        )

    abc_counts = Counter(abc.values())
    return {
        "mode": "custom_scorer" if custom_scorer is not None else "deterministic_abc_slotting",
        "demand_basis": "verified_pick_ledger" if total_picks > 0 else "uniform_geometry_only",
        "total_pick_units_observed": total_picks,
        "zones": [z.to_dict() for z in active_zones],
        "node_distances_to_dock_m": {nid: round(d, 2) for nid, d in sorted(node_dists.items())},
        "baseline_avg_distance_m": round(baseline_avg, 2),
        "optimized_avg_distance_m": round(optimized_avg, 2),
        "baseline_weighted_distance_m": round(baseline_weighted, 2),
        "optimized_weighted_distance_m": round(optimized_weighted, 2),
        "distance_reduction_pct": reduction_pct,
        "abc_counts": {"A": abc_counts["A"], "B": abc_counts["B"], "C": abc_counts["C"]},
        "recommendations": recs,
        "note": "Deterministic shortest-path ABC slotting; no ML model used.",
    }
