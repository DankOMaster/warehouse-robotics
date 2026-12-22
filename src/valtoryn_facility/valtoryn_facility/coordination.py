#!/usr/bin/env python3
"""Horizon conflict monitor and simulated robot-to-robot message log.

Implements:
  - Intersection coordination (junction nodes with degree >= 3)
  - Multi-robot congestion prediction (3-step forward horizon scan)
  - Priority-based movement arbitration
  - Simulated robot-to-robot message log (no real V2X or radio link)
  - Dynamic task reassignment tracking
  - Shared navigation map version tracking

Note: Deterministic software coordination algorithms (not ML-trained).
"""
from __future__ import annotations

import threading
import time
from collections import Counter, deque
from typing import Any

from .facility_model import FacilityMap


class FleetCoordinationEngine:
    """Tracks cooperative path horizons, intersections, and simulated robot comms."""

    def __init__(self, facility: FacilityMap) -> None:
        self._lock = threading.RLock()
        self.facility = facility
        self.map_version = int(facility.facility_map_version)
        self._intersections: set[str] = self._compute_intersections(facility)
        self._intersection_tokens: dict[str, str] = {}
        self._intersection_waits: Counter[str] = Counter()
        self._predicted_conflicts: list[dict[str, Any]] = []
        self._comms_log: deque[dict[str, Any]] = deque(maxlen=80)
        self._reassignments: deque[dict[str, Any]] = deque(maxlen=40)
        self._last_msg_ts: dict[tuple[str, str], float] = {}

    @staticmethod
    def _compute_intersections(facility: FacilityMap) -> set[str]:
        degree: Counter[str] = Counter()
        for e in facility.edges.values():
            degree[e.start_node] += 1
            degree[e.end_node] += 1
        return {nid for nid, deg in degree.items() if deg >= 3}

    def update_facility(self, facility: FacilityMap) -> None:
        with self._lock:
            self.facility = facility
            self.map_version = int(facility.facility_map_version) + 1
            self._intersections = self._compute_intersections(facility)
            self._intersection_tokens.clear()

    def _emit_msg(
        self,
        t: float,
        sender: str,
        recipient: str,
        msg_type: str,
        summary: str,
        dedup_s: float = 4.0,
    ) -> None:
        key = (sender, msg_type)
        if t - self._last_msg_ts.get(key, -99.0) < dedup_s:
            return
        self._last_msg_ts[key] = t
        self._comms_log.appendleft(
            {
                "t": round(t, 2),
                "ts": round(time.time(), 2),
                "from": sender,
                "to": recipient,
                "type": msg_type,
                "summary": summary,
            }
        )

    def record_reassignment(self, t: float, order_id: str, old_robot: str, new_robot: str, reason: str) -> None:
        with self._lock:
            self._reassignments.appendleft(
                {
                    "t": round(t, 2),
                    "order_id": order_id,
                    "from_robot": old_robot,
                    "to_robot": new_robot,
                    "reason": reason,
                }
            )
            self._emit_msg(t, "FLEET_CTRL", new_robot, "REASSIGN_ACK", f"Order {order_id} reassigned from {old_robot}: {reason}", dedup_s=0.5)

    def step(
        self,
        t: float,
        routes: dict[str, tuple[str, ...]],
        route_index: dict[str, int],
        priorities: dict[str, int],
        node_owner: dict[str, str],
    ) -> None:
        """Analyze cooperative 3-step horizons, intersections, and priority yields."""
        with self._lock:
            # Horizon map: node_id -> list of (robot_id, step_ahead, priority)
            horizon: dict[str, list[tuple[str, int, int]]] = {}
            new_tokens: dict[str, str] = {}

            for rid in sorted(routes):
                route = routes[rid]
                idx = route_index.get(rid, 0)
                prio = priorities.get(rid, 1)
                for offset in range(1, 4):
                    if idx + offset < len(route):
                        nid = route[idx + offset]
                        horizon.setdefault(nid, []).append((rid, offset, prio))

            conflicts: list[dict[str, Any]] = []
            for nid, contenders in sorted(horizon.items()):
                # Intersection arbitration (highest priority, then closest step, then ID)
                contenders_sorted = sorted(contenders, key=lambda x: (-x[2], x[1], x[0]))
                winner = contenders_sorted[0][0]
                if nid in self._intersections:
                    new_tokens[nid] = winner
                    if len(contenders_sorted) > 1:
                        self._intersection_waits[nid] += 1
                        loser = contenders_sorted[1][0]
                        self._emit_msg(
                            t,
                            winner,
                            loser,
                            "YIELD_GRANT",
                            f"Priority pass at intersection {nid} (P{contenders_sorted[0][2]} vs P{contenders_sorted[1][2]})",
                        )

                if len(contenders_sorted) >= 2:
                    conflicts.append(
                        {
                            "node_id": nid,
                            "is_intersection": nid in self._intersections,
                            "winner": winner,
                            "contenders": [
                                {"robot_id": r, "steps_ahead": st, "priority": pr}
                                for r, st, pr in contenders_sorted
                            ],
                            "risk": "high" if any(c[1] == 1 for c in contenders_sorted[1:]) else "medium",
                        }
                    )
                    self._emit_msg(
                        t,
                        "FLEET_CTRL",
                        contenders_sorted[1][0],
                        "CONGESTION_WARN",
                        f"Predicted conflict at {nid} in {contenders_sorted[1][1]} step(s) with {winner}",
                        dedup_s=5.0,
                    )

            # Emit reserve-intent heartbeat for active robots entering junctions
            for rid, route in sorted(routes.items()):
                idx = route_index.get(rid, 0)
                if idx + 1 < len(route) and route[idx + 1] in self._intersections:
                    nxt = route[idx + 1]
                    owner = node_owner.get(nxt)
                    if owner and owner != rid:
                        self._emit_msg(t, rid, owner, "RESERVE_INTENT", f"Requesting clearance for {nxt}", dedup_s=6.0)

            self._intersection_tokens = new_tokens
            self._predicted_conflicts = conflicts[:15]

    def emit_maintenance_alert(self, t: float, robot_id: str, summary: str) -> None:
        with self._lock:
            self._emit_msg(t, robot_id, "FLEET_CTRL", "MAINT_ALERT", summary, dedup_s=10.0)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "shared_map_version": self.map_version,
                "intersection_count": len(self._intersections),
                "active_intersection_tokens": [
                    {"node_id": nid, "holder": rid, "wait_events": self._intersection_waits.get(nid, 0)}
                    for nid, rid in sorted(self._intersection_tokens.items())
                ][:20],
                "predicted_conflicts": list(self._predicted_conflicts),
                "recent_reassignments": list(self._reassignments)[:12],
                "comms_log": list(self._comms_log)[:35],
            }

    def reset(self) -> None:
        with self._lock:
            self._intersection_tokens.clear()
            self._intersection_waits.clear()
            self._predicted_conflicts.clear()
            self._comms_log.clear()
            self._reassignments.clear()
            self._last_msg_ts.clear()
