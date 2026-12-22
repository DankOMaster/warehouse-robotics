#!/usr/bin/env python3
"""Warehouse optimization hints (shelf placement, batching, priority).

Computes data-driven recommendations directly from live simulation telemetry,
inventory movement history, pending task queues, and facility graph distances:
  - Optimal shelf placement for high-demand SKUs
  - Order batching candidates sharing pickup/dropoff corridors
  - Task priority optimization
  - Travel distance & congestion reduction opportunities
  - Weighted warehouse efficiency score breakdown
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

from .coordinator import Order, OrderState
from .facility_model import FacilityMap
from .inventory import InventoryManager


def _dist(facility: FacilityMap, a: str, b: str) -> float:
    if a not in facility.nodes or b not in facility.nodes:
        return 0.0
    pa, pb = facility.nodes[a].pose, facility.nodes[b].pose
    return math.hypot(pb.x - pa.x, pb.y - pa.y)


def analyze_warehouse(
    facility: FacilityMap,
    inventory: InventoryManager,
    orders: list[Order],
    analytics: dict[str, Any],
    avg_health_score: float = 95.0,
) -> dict[str, Any]:
    """Generate actionable optimization recommendations from actual simulation data."""
    drop_nodes = [
        a.parent_node for a in facility.assets_of_type("drop_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[-2:]
    pick_nodes = [
        a.parent_node for a in facility.assets_of_type("pick_station") if a.parent_node in facility.nodes
    ] or sorted(facility.nodes)[:2]

    # Pick velocity per SKU from actual verified pick movements + active orders
    sku_picks: Counter[str] = Counter()
    for mov in inventory.recent_movements(200):
        if mov["movement_type"] in ("VERIFY_PICK", "PICK"):
            sku_picks[mov["sku"]] += max(1, abs(mov["delta"]))
    for o in orders:
        if o.state in (OrderState.PENDING, OrderState.IN_PROGRESS, OrderState.COMPLETED):
            found = inventory.find_by_node(o.request.pickup_node)
            if found:
                sku_picks[found.sku] += 1

    # Shelf placement recommendations: rank SKUs by velocity * distance to nearest dock
    placement_recs: list[dict[str, Any]] = []
    # Find closest available pickup node to docks
    best_pick_node = min(
        pick_nodes,
        key=lambda pn: min(_dist(facility, pn, dn) for dn in drop_nodes),
    )
    best_pick_dist = min(_dist(facility, best_pick_node, dn) for dn in drop_nodes)

    for sku, demand in sku_picks.most_common(6):
        item = inventory.items.get(sku)
        if item is None:
            continue
        cur_dist = min((_dist(facility, item.location_node, dn) for dn in drop_nodes), default=0.0)
        saving_m = max(0.0, cur_dist - best_pick_dist)
        if saving_m >= 1.5 and item.location_node != best_pick_node:
            placement_recs.append(
                {
                    "sku": sku,
                    "name": item.name,
                    "demand_score": demand,
                    "current_node": item.location_node,
                    "recommended_node": best_pick_node,
                    "distance_saving_per_trip_m": round(saving_m, 2),
                    "estimated_total_saving_m": round(saving_m * demand, 2),
                    "reason": f"High-demand SKU ({demand} picks) sits {saving_m:.1f}m farther from outbound docks than {best_pick_node}.",
                }
            )

    # Order batching: group pending orders sharing the same pickup or dropoff node
    pending = [o for o in orders if o.state == OrderState.PENDING]
    by_pick: dict[str, list[Order]] = {}
    for o in pending:
        by_pick.setdefault(o.request.pickup_node, []).append(o)

    batches: list[dict[str, Any]] = []
    est_batch_saving = 0.0
    for pn, group in sorted(by_pick.items()):
        if len(group) >= 2:
            saving = round((len(group) - 1) * 4.5, 1)
            est_batch_saving += saving
            batches.append(
                {
                    "batch_id": f"BATCH-{pn.upper()}",
                    "pickup_node": pn,
                    "order_ids": [o.order_id for o in group],
                    "dropoff_nodes": [o.request.dropoff_node for o in group],
                    "size": len(group),
                    "estimated_saving_m": saving,
                }
            )

    # Congestion reduction recommendation
    aisles = analytics.get("congestion_by_aisle", [])
    congested = [a for a in aisles if a["score"] >= 35.0]
    cong_recs = [
        {
            "aisle": a["aisle"],
            "score": a["score"],
            "recommendation": "Switch planner to congestion_astar and route low-priority tasks via parallel cross-aisles.",
        }
        for a in congested[:3]
    ]

    # Composite warehouse efficiency score breakdown
    # None when nothing has completed yet: there is no route-efficiency measurement to score.
    route_raw = analytics.get("route_efficiency_pct")
    route_eff = None if route_raw is None else float(route_raw)
    util = float(analytics.get("fleet_utilization_pct", 0.0))
    completed = int(analytics.get("tasks_completed", 0))
    total_orders = max(1, len(orders))
    fulfill_rate = round(min(100.0, (completed / total_orders) * 100.0), 1) if orders else None
    max_cong = max((a["score"] for a in aisles), default=0.0)
    flow_score = round(max(0.0, 100.0 - max_cong * 0.6), 1)

    composite = None
    if route_eff is not None and fulfill_rate is not None:
        composite = round(
            0.30 * route_eff
            + 0.20 * flow_score
            + 0.20 * min(100.0, util * 1.15 + 20.0)
            + 0.15 * avg_health_score
            + 0.15 * max(fulfill_rate, 30.0 if pending else 100.0),
            1,
        )

    return {
        "efficiency_score": composite,
        "breakdown": {
            "route_efficiency_pct": route_eff,
            "traffic_flow_score": flow_score,
            "fleet_utilization_pct": util,
            "fleet_health_score": avg_health_score,
            "fulfillment_rate_pct": fulfill_rate,
        },
        "shelf_placement_recommendations": placement_recs,
        "high_demand_skus": [
            {"sku": s, "picks": c, "location": inventory.items[s].location_node if s in inventory.items else ""}
            for s, c in sku_picks.most_common(5)
        ],
        "order_batches": batches,
        "estimated_batch_distance_saving_m": round(est_batch_saving, 1),
        "congestion_recommendations": cong_recs,
        "pending_optimizable_count": len(pending),
        "data_source": "Calculated live from active orders, verified pick ledger, and facility graph geometry.",
    }
