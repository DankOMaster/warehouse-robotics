#!/usr/bin/env python3
"""Unified fleet intelligence controller attached to ``TwinEngine``.

Composes:
  - ``CongestionPredictor`` (EWMA + route-inflow forecasting & severity levels)
  - ``IntelligentTaskAllocator`` (multi-factor scoring, dedup, explanations)
  - ``DynamicRouteOptimizer`` (conflict detection & congestion-aware rerouting)
  - ``IntelligenceQueryAssistant`` (read-only grounded operational Q&A)

All algorithms are deterministic and safety-preserving: they never bypass
e-stop, holds, paused flags, or ``FleetCoordinator`` lane reservations.
"""
from __future__ import annotations

import threading
from collections import Counter
from typing import Any

from .congestion_predictor import CongestionPredictor, load_intelligence_yaml
from .coordinator import FleetCoordinator, OrderState
from .dispatch import OrderRequest
from .dynamic_router import DynamicRouteOptimizer
from .intelligence_assistant import IntelligenceQueryAssistant
from .pathfinding import aisle_label_for_node
from .task_allocator import IntelligentTaskAllocator


class FleetIntelligence:
    """Thread-safe intelligence layer attached to ``TwinEngine``."""

    def __init__(self, twin: Any) -> None:
        self.twin = twin
        self._lock = threading.RLock()
        raw_alloc = load_intelligence_yaml().get("task_allocator") or {}
        self.delayed_threshold_s = float(raw_alloc.get("delayed_task_threshold_s", 45.0))
        self.battery_warning_threshold = float(raw_alloc.get("battery_warning_threshold", 0.35))
        self.predictor = CongestionPredictor(twin.facility)
        self.allocator = IntelligentTaskAllocator(twin.facility)
        self.router = DynamicRouteOptimizer(twin.facility)
        self.assistant = IntelligenceQueryAssistant(self)
        self._last_forecast: dict[str, Any] = self.predictor.snapshot()
        self._sample_step = 0
        self._enable_dynamic_reroute = True

    def _unavailable_robots(self) -> set[str]:
        coord: FleetCoordinator = self.twin.service.coordinator
        out = set(coord.offline) | set(coord.paused) | set(coord.holds) | set(self.twin.robot_estops)
        if self.twin.global_estop:
            out.update(coord.robots.keys())
        for rid in coord.robots:
            if self.twin.maintenance.ensure_robot(rid).in_maintenance:
                out.add(rid)
        return out

    def on_tick(self, dt: float) -> None:
        """Update congestion forecasts, detect route conflicts, and run safe optimizations."""
        del dt
        coord: FleetCoordinator = self.twin.service.coordinator
        sim = self.twin.service._sim_controller
        now = self.twin.now()
        with self._lock:
            self._sample_step += 1
            if self._sample_step % 4 != 1 and self._sample_step > 1:
                return

        robot_nodes = {rid: r.at_node for rid, r in coord.robots.items()}
        robot_speeds: dict[str, float] = {}
        for rid in coord.robots:
            mover = sim.simulator.movers.get(rid) if sim is not None else None
            spd = 0.0
            if mover is not None and not mover.finished and rid not in coord.paused and mover.index < len(mover.edge_ids):
                edge = self.twin.facility.edges[mover.edge_ids[mover.index]]
                spd = self.twin.facility.effective_speed(edge)
            robot_speeds[rid] = spd

        blocked_n = self.twin.obstacles.active_blocked_nodes()
        blocked_e = self.twin.obstacles.active_blocked_edges()
        forecast = self.predictor.update(
            now,
            robot_nodes=robot_nodes,
            robot_speeds=robot_speeds,
            routes=coord.routes,
            route_edges=coord.route_edges,
            route_index=coord.route_index,
            aisle_waits=dict(self.twin._aisle_waits),
            blocked_nodes=blocked_n,
            blocked_edges=blocked_e,
        )
        self.router.detect_route_conflicts(coord)

        if self._enable_dynamic_reroute and self.twin.algorithm == "congestion_astar":
            self.router.evaluate_reroutes(
                coord,
                now,
                edge_penalties=self.predictor.predicted_edge_penalties(),
                blocked_nodes=blocked_n,
                blocked_edges=blocked_e,
                robot_estops=self.twin.robot_estops,
                global_estop=self.twin.global_estop,
            )

        # Dynamically reassign pending tasks pinned to unavailable robots.
        if any(o.request.robot_id for o in coord.pending_orders()):
            self.reassign_unavailable(now)

        with self._lock:
            self._last_forecast = forecast

    def allocate_and_create_task(
        self,
        *,
        pickup_node: str,
        dropoff_node: str,
        priority: int = 1,
        payload_kg: float = 0.0,
        deadline_s: float | None = None,
        sku: str | None = None,
        task_type: str = "move_pallet",
        strategy: str | None = None,
        require_candidate: bool = False,
    ) -> dict[str, Any]:
        """Score eligible robots via ``IntelligentTaskAllocator`` and submit a task."""
        if strategy is not None:
            self.allocator.set_strategy(strategy)
        coord: FleetCoordinator = self.twin.service.coordinator
        now = self.twin.now()
        workloads = Counter(
            o.robot_id for o in coord.orders if o.state is OrderState.IN_PROGRESS and o.robot_id
        )
        deadline_slack_s = (deadline_s - now) if deadline_s is not None else None
        dec = self.allocator.choose_robot(
            f"pre-{self.twin._task_seq + 1:04d}",
            coord.robots,
            pickup_node=pickup_node,
            dropoff_node=dropoff_node,
            priority=priority,
            sim_time=now,
            payload_kg=payload_kg,
            deadline_slack_s=deadline_slack_s,
            workloads=dict(workloads),
            zone_congestion=self.predictor.predicted_zone_scores(),
            unavailable_robots=self._unavailable_robots(),
            blocked_nodes=self.twin.obstacles.active_blocked_nodes() | set(coord.node_owner),
            blocked_edges=self.twin.obstacles.active_blocked_edges() | set(coord.edge_owner),
            allow_reassign=True,
        )
        if dec is None and require_candidate:
            return {"order": None, "allocation": None}
        robot_hint = dec.robot_id if dec is not None else None
        task = self.twin.create_v2_task(
            pickup_node=pickup_node,
            dropoff_node=dropoff_node,
            priority=priority,
            robot_id=robot_hint,
            sku=sku,
            task_type=task_type,
            auto_dispatch=bool(robot_hint) and not self.twin.global_estop,
        )
        if dec is not None:
            with self.allocator._lock:
                self.allocator._decisions[task["order_id"]] = type(dec)(
                    **{**dec.to_dict(), "order_id": task["order_id"]}
                )
        return {"order": task, "allocation": dec.to_dict() if dec is not None else None}

    def reassign_unavailable(self, sim_time: float | None = None) -> list[dict[str, Any]]:
        """Reassign pending tasks whose assigned robot became unavailable."""
        coord: FleetCoordinator = self.twin.service.coordinator
        now = self.twin.now() if sim_time is None else sim_time
        unavail = self._unavailable_robots()
        moved: list[dict[str, Any]] = []
        with self.twin.service._lock:
            for order in list(coord.orders):
                if order.state is not OrderState.PENDING or not order.request.robot_id:
                    continue
                old_rid = order.request.robot_id
                if old_rid not in unavail:
                    continue
                if not self.allocator.can_reassign(order.order_id, now):
                    continue
                workloads = Counter(
                    o.robot_id for o in coord.orders if o.state is OrderState.IN_PROGRESS and o.robot_id
                )
                dec = self.allocator.choose_robot(
                    order.order_id,
                    coord.robots,
                    pickup_node=order.request.pickup_node,
                    dropoff_node=order.request.dropoff_node,
                    priority=order.request.priority,
                    sim_time=now,
                    workloads=dict(workloads),
                    zone_congestion=self.predictor.predicted_zone_scores(),
                    unavailable_robots=unavail | {old_rid},
                    blocked_nodes=self.twin.obstacles.active_blocked_nodes() | set(coord.node_owner),
                    blocked_edges=self.twin.obstacles.active_blocked_edges() | set(coord.edge_owner),
                    allow_reassign=True,
                )
                if dec is None:
                    continue
                order.request = OrderRequest(
                    order_id=order.order_id,
                    idempotency_key=order.idempotency_key,
                    task_type=order.request.task_type,
                    required_capabilities=order.request.required_capabilities,
                    pickup_node=order.request.pickup_node,
                    dropoff_node=order.request.dropoff_node,
                    require_verified=order.request.require_verified,
                    priority=order.request.priority,
                    robot_id=dec.robot_id,
                )
                self.allocator.record_reassignment(order.order_id, old_rid, dec.robot_id, "robot unavailable", now)
                self.twin.coordination.record_reassignment(now, order.order_id, old_rid, dec.robot_id, "robot unavailable")
                moved.append({"order_id": order.order_id, "from": old_rid, "to": dec.robot_id})
        return moved

    def delayed_tasks(self) -> list[dict[str, Any]]:
        now = self.twin.now()
        coord: FleetCoordinator = self.twin.service.coordinator
        out: list[dict[str, Any]] = []
        for o in coord.orders:
            if o.state in (OrderState.PENDING, OrderState.IN_PROGRESS):
                wait_s = now - (o.started_at if o.started_at is not None else o.created_at)
                if wait_s >= self.delayed_threshold_s:
                    out.append(
                        {
                            "order_id": o.order_id,
                            "state": o.state.value,
                            "robot_id": o.robot_id,
                            "priority": o.request.priority,
                            "wait_s": round(wait_s, 1),
                        }
                    )
        out.sort(key=lambda x: -x["wait_s"])
        return out

    def battery_analytics(self) -> dict[str, Any]:
        coord: FleetCoordinator = self.twin.service.coordinator
        levels = [r.battery * 100.0 for r in coord.robots.values()]
        if not levels:
            return {"avg_pct": 0.0, "min_pct": 0.0, "max_pct": 0.0, "below_35_count": 0, "below_25_count": 0}
        return {
            "avg_pct": round(sum(levels) / len(levels), 1),
            "min_pct": round(min(levels), 1),
            "max_pct": round(max(levels), 1),
            "below_35_count": sum(1 for v in levels if v < self.battery_warning_threshold * 100.0),
            "below_25_count": sum(1 for v in levels if v < coord.min_battery * 100.0),
        }

    def recommend_route(self, start: str, goal: str) -> dict[str, Any]:
        return self.router.recommend_route(
            start,
            goal,
            edge_penalties=self.predictor.predicted_edge_penalties(),
            blocked_nodes=self.twin.obstacles.active_blocked_nodes(),
            blocked_edges=self.twin.obstacles.active_blocked_edges(),
        )

    def throughput_recommendations(self, state: dict[str, Any], snap: dict[str, Any]) -> list[str]:
        tips: list[str] = []
        zones = snap["congestion"]["zones"]
        hot = [z for z in zones if z["severity"] in ("HIGH", "CRITICAL")]
        if hot:
            tips.append(
                f"Zone {hot[0]['zone']} is predicted {hot[0]['severity']} (score {hot[0]['predicted_score']}); enable congestion_astar to divert traffic."
            )
        if state["overview"]["idle_robots"] > 0 and state["overview"]["pending_tasks"] > 0:
            tips.append(
                f"{state['overview']['idle_robots']} idle robot(s) available while {state['overview']['pending_tasks']} task(s) wait; verify holds, pauses, or route reservations."
            )
        batt = snap["battery"]
        if batt["below_35_count"] > 0:
            tips.append(
                f"{batt['below_35_count']} robot(s) are below 35% battery; pre-staging charging rotations reduces dispatch latency."
            )
        if state["analytics"]["deadlock_events_count"] > 0:
            tips.append(
                f"{state['analytics']['deadlock_events_count']} deadlock cycle(s) occurred; reduce simultaneous traffic through central cross-aisles."
            )
        if not tips:
            tips.append("Fleet is balanced: no high congestion, stalled tasks, or battery bottlenecks detected.")
        return tips

    def snapshot(
        self,
        *,
        zone_filter: str = "",
        robot_filter: str = "",
        include_routes: bool = True,
    ) -> dict[str, Any]:
        coord: FleetCoordinator = self.twin.service.coordinator
        cong = self.predictor.snapshot(
            blocked_nodes=self.twin.obstacles.active_blocked_nodes(),
            blocked_edges=self.twin.obstacles.active_blocked_edges(),
            include_routes=include_routes,
        )
        zf = zone_filter.strip().lower()
        rf = robot_filter.strip().lower()
        zones = [z for z in cong["zones"] if not zf or zf in z["zone"].lower()]
        zone_occupancy = [
            {
                "zone": z["zone"],
                "robots_present": z["robots_present"],
                "severity": z["severity"],
                "predicted_score": z["predicted_score"],
            }
            for z in zones
        ]
        delayed = [t for t in self.delayed_tasks() if not rf or (t["robot_id"] or "").lower() == rf]
        return {
            "congestion": {**cong, "zones": zones},
            "allocator": self.allocator.snapshot(),
            "routing": self.router.snapshot(),
            "battery": self.battery_analytics(),
            "offline_robots": sum(1 for rid in coord.robots if rid in coord.offline),
            "failed_tasks": sum(1 for o in coord.orders if o.state in (OrderState.FAILED, OrderState.REJECTED)),
            "delayed_tasks": delayed,
            "zone_occupancy": zone_occupancy,
            "zone_labels": sorted({aisle_label_for_node(nid) for nid in self.twin.facility.nodes}),
            "assistant_mode": self.assistant.mode,
        }

    def reset(self) -> None:
        with self._lock:
            self.predictor.reset()
            self.allocator.reset()
            self.router.reset()
            self._last_forecast = self.predictor.snapshot()
            self._sample_step = 0
