"""Deadlock resolution, starvation prevention, and intelligent traffic management.

Coordinates wait-for deadlock detection (``traffic_deadlock``), time-aware
reservations (``traffic_reservations``), congestion-aware route planning
(``pathfinding.find_path``), intersection scheduling, narrow-aisle access control,
adaptive waiting backoff, and starvation escalation on top of ``FleetCoordinator``.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import asdict, dataclass
from typing import Any

from .coordinator_models import OrderState
from .facility_model import FacilityMap, Route
from .pathfinding import aisle_label_for_node, find_path
from .robot_lifecycle import RobotLifecycleState
from .traffic_deadlock import DeadlockFinding, WaitForGraph, build_wait_for_graph
from .traffic_reservations import TrafficReservationManager


def _check_non_negative(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number >= 0")
    num = float(value)
    if not math.isfinite(num) or num < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    return num


@dataclass(frozen=True)
class TrafficPolicyConfig:
    """Configurable weights and guardrails for deadlock recovery and scheduling."""

    w_priority: float = 0.35
    w_wait_time: float = 0.25
    w_distance: float = 0.15
    w_state: float = 0.15
    w_route_feasibility: float = 0.10
    starvation_threshold_s: float = 30.0
    starvation_escalation_per_s: float = 0.25
    max_recovery_attempts: int = 3
    recovery_cooldown_s: float = 2.0
    adaptive_wait_base_s: float = 1.0
    adaptive_wait_cap_s: float = 12.0
    congestion_weight: float = 2.5

    def __post_init__(self) -> None:
        for field_name in (
            "w_priority", "w_wait_time", "w_distance", "w_state",
            "w_route_feasibility", "starvation_threshold_s",
            "starvation_escalation_per_s", "recovery_cooldown_s",
            "adaptive_wait_base_s", "adaptive_wait_cap_s", "congestion_weight",
        ):
            _check_non_negative(getattr(self, field_name), field_name)
        if self.max_recovery_attempts < 1:
            raise ValueError("max_recovery_attempts must be >= 1")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> TrafficPolicyConfig:
        if not data:
            return cls()
        def _f(k: str, d: float) -> float:
            return float(data.get(k, d))
        return cls(
            w_priority=_f("w_priority", 0.35), w_wait_time=_f("w_wait_time", 0.25),
            w_distance=_f("w_distance", 0.15), w_state=_f("w_state", 0.15),
            w_route_feasibility=_f("w_route_feasibility", 0.10),
            starvation_threshold_s=_f("starvation_threshold_s", 30.0),
            starvation_escalation_per_s=_f("starvation_escalation_per_s", 0.25),
            max_recovery_attempts=int(data.get("max_recovery_attempts", 3)),
            recovery_cooldown_s=_f("recovery_cooldown_s", 2.0),
            adaptive_wait_base_s=_f("adaptive_wait_base_s", 1.0),
            adaptive_wait_cap_s=_f("adaptive_wait_cap_s", 12.0),
            congestion_weight=_f("congestion_weight", 2.5),
        )


def compute_effective_priority(
    base_priority: int, wait_duration_s: float, policy: TrafficPolicyConfig
) -> tuple[float, bool]:
    """Return ``(effective_priority, is_starved)`` with waiting-time escalation."""
    wait = max(0.0, float(wait_duration_s))
    starved = wait >= policy.starvation_threshold_s
    if not starved:
        return float(base_priority), False
    overdue = wait - policy.starvation_threshold_s
    boost = 1.0 + overdue * policy.starvation_escalation_per_s
    return float(base_priority) + boost, True


def score_yield_candidates(
    coord: Any,
    robot_ids: tuple[str, ...],
    *,
    now: float,
    policy: TrafficPolicyConfig,
    wait_started: dict[str, float],
) -> list[dict[str, Any]]:
    """Score robots in a conflict: lowest ``keep_score`` is the preferred yield victim."""
    ranked: list[dict[str, Any]] = []
    for rid in sorted(set(robot_ids)):
        robot = coord.robots.get(rid)
        if robot is None:
            continue
        lc = coord.robot_lifecycle_state(rid)
        if (
            rid in coord.holds
            or rid in coord.paused
            or rid in coord.offline
            or lc in (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.RECOVERING)
        ):
            # Cannot safely command this robot to move; exclude as a moving yield victim.
            continue
        active = coord.active_order(rid)
        if active is not None:
            base_prio = active.request.priority
            wait_ref = wait_started.get(rid, active.started_at if active.started_at is not None else active.created_at)
            state_score = 1.0
        else:
            pending_mine = [o for o in coord.pending_orders() if o.request.robot_id == rid]
            base_prio = max((o.request.priority for o in pending_mine), default=0)
            wait_ref = wait_started.get(
                rid,
                min((o.created_at for o in pending_mine), default=now),
            )
            state_score = 0.0 if rid not in coord.charge_tasks else 0.6

        wait_s = max(0.0, now - wait_ref)
        eff_prio, starved = compute_effective_priority(base_prio, wait_s, policy)
        route = coord.routes.get(rid, ())
        idx = coord.route_index.get(rid, 0)
        remaining_steps = max(0, len(route) - idx - 1)
        # Shorter remaining distance scores slightly higher so it finishes and clears faster.
        dist_score = 1.0 / (1.0 + remaining_steps)
        feas_score = 1.0 if coord._find_siding_route(rid, set()) is not None else 0.0
        # Higher keep_score = keep moving; lower keep_score = yield first.
        keep_score = (
            policy.w_priority * eff_prio
            + policy.w_wait_time * min(20.0, wait_s / max(1.0, policy.starvation_threshold_s) * 4.0)
            + policy.w_distance * dist_score
            + policy.w_state * state_score
            - policy.w_route_feasibility * feas_score
        )
        ranked.append({
            "robot_id": rid,
            "keep_score": round(keep_score, 4),
            "base_priority": base_prio,
            "effective_priority": round(eff_prio, 3),
            "wait_duration_s": round(wait_s, 3),
            "starved": starved,
            "remaining_steps": remaining_steps,
            "state": lc.value,
            "has_siding": feas_score > 0.0,
        })
    ranked.sort(key=lambda item: (item["keep_score"], item["robot_id"]))
    return ranked


class TrafficManager:
    """Stateful intelligent traffic coordinator attached to ``FleetCoordinator``."""

    MAX_HISTORY = 120

    def __init__(
        self, facility: FacilityMap, policy: TrafficPolicyConfig | None = None
    ) -> None:
        self.facility = facility
        self.policy = policy or TrafficPolicyConfig()
        self.reservations = TrafficReservationManager(facility)
        self._wait_started: dict[str, float] = {}
        self._conflict_first_seen: dict[str, float] = {}
        self._last_resolved: dict[str, float] = {}
        self._attempt_counts: dict[str, int] = {}
        self._intersection_queues: dict[str, list[str]] = {}
        self._narrow_direction_lease: dict[str, str] = {}
        self._last_graph: WaitForGraph | None = None
        self._history: deque[dict[str, Any]] = deque(maxlen=self.MAX_HISTORY)
        self._detection_latencies_s: list[float] = []
        self._resolution_latencies_s: list[float] = []
        self._resolution_wall_us: list[float] = []
        self._deadlocks_detected = 0
        self._deadlocks_resolved = 0

    def set_policy(self, policy: TrafficPolicyConfig) -> None:
        self.policy = policy

    def adaptive_wait_delay(self, conflict_key: str) -> float:
        """Bounded exponential waiting backoff for repeated contention."""
        attempts = self._attempt_counts.get(conflict_key, 0)
        delay = self.policy.adaptive_wait_base_s * (2 ** min(4, attempts))
        return min(self.policy.adaptive_wait_cap_s, delay)

    def congestion_maps(self, coord: Any) -> tuple[dict[str, float], dict[str, float]]:
        """Compute live edge and node congestion costs for congestion-aware routing."""
        edge_cost: dict[str, float] = {}
        node_cost: dict[str, float] = {}
        for eid, owner in coord.edge_owner.items():
            if owner:
                edge_cost[eid] = edge_cost.get(eid, 0.0) + 1.5
        for nid, owner in coord.node_owner.items():
            if owner:
                node_cost[nid] = node_cost.get(nid, 0.0) + 1.5
        for res in self.reservations.active_reservations():
            if res.resource_kind in ("edge", "narrow_aisle"):
                edge_cost[res.resource_id] = edge_cost.get(res.resource_id, 0.0) + 1.0
            else:
                node_cost[res.resource_id] = node_cost.get(res.resource_id, 0.0) + 1.0
        for nid, wait_cnt in coord._node_wait_count.items():
            if wait_cnt > 0:
                node_cost[nid] = node_cost.get(nid, 0.0) + min(5.0, wait_cnt * 0.5)
        for eid, wait_cnt in coord._edge_wait_count.items():
            if wait_cnt > 0:
                edge_cost[eid] = edge_cost.get(eid, 0.0) + min(5.0, wait_cnt * 0.5)
        return edge_cost, node_cost

    def plan_congestion_aware_route(
        self,
        coord: Any,
        start: str,
        goal: str,
        *,
        exclude_robot: str | None = None,
        congestion_weight: float | None = None,
    ) -> Route | None:
        """Plan a route adjusting edge/node costs dynamically for live congestion."""
        e_cost, n_cost = self.congestion_maps(coord)
        blocked_n = coord._all_blocked_nodes(exclude_robot=exclude_robot)
        blocked_e = coord._all_blocked_edges(exclude_robot=exclude_robot)
        blocked_n.discard(start)
        result = find_path(
            self.facility, start, goal, algorithm="congestion_astar",
            blocked_nodes=blocked_n, blocked_edges=blocked_e,
            edge_congestion=e_cost, node_congestion=n_cost,
            congestion_weight=self.policy.congestion_weight if congestion_weight is None else congestion_weight,
        )
        return result.route

    def schedule_intersection_queues(self, coord: Any, now: float) -> dict[str, list[str]]:
        """Order robots waiting for each intersection by starvation-escalated priority."""
        queues: dict[str, list[tuple[float, str]]] = {}
        for rid, route in sorted(coord.routes.items()):
            idx = coord.route_index.get(rid, 0)
            for offset in range(1, min(4, len(route) - idx)):
                nid = route[idx + offset]
                if nid not in self.reservations.intersections:
                    continue
                owner = coord.node_owner.get(nid)
                if owner is not None and owner != rid:
                    active = coord.active_order(rid)
                    prio = active.request.priority if active is not None else 0
                    wait_s = max(0.0, now - self._wait_started.get(rid, now))
                    eff, _ = compute_effective_priority(prio, wait_s, self.policy)
                    queues.setdefault(nid, []).append((-eff, rid))
        self._intersection_queues = {
            nid: [rid for _, rid in sorted(set(entries))]
            for nid, entries in sorted(queues.items())
        }
        return dict(self._intersection_queues)

    def _update_wait_timers(self, graph: WaitForGraph, now: float) -> None:
        waiters = {e.waiter for e in graph.edges}
        for rid in list(self._wait_started):
            if rid not in waiters:
                self._wait_started.pop(rid, None)
        for rid in waiters:
            self._wait_started.setdefault(rid, now)

    def detect(self, coord: Any, now: float) -> WaitForGraph:
        """Build the live wait-for graph and track detection timestamps."""
        graph = build_wait_for_graph(
            self.facility, robots=coord.robots, routes=coord.routes,
            route_edges=coord.route_edges, route_index=coord.route_index,
            node_owner=coord.node_owner, edge_owner=coord.edge_owner,
            pending_orders=coord.pending_orders(), holds=coord.holds,
            paused=coord.paused, offline=coord.offline, charge_tasks=coord.charge_tasks,
            now=now, intersections=self.reservations.intersections,
            narrow_edges=self.reservations.narrow_aisles,
        )
        self._last_graph = graph
        self._update_wait_timers(graph, now)
        live_sigs = {f.signature for f in graph.findings}
        for sig in list(self._conflict_first_seen):
            if sig not in live_sigs:
                self._conflict_first_seen.pop(sig, None)
        for f in graph.findings:
            if f.signature not in self._conflict_first_seen:
                self._conflict_first_seen[f.signature] = now
                self._deadlocks_detected += 1
                self._detection_latencies_s.append(0.0)
        self.schedule_intersection_queues(coord, now)
        return graph

    def _record_resolution(
        self,
        finding: DeadlockFinding,
        now: float,
        *,
        status: str,
        victim: str | None = None,
        alternative_route: tuple[str, ...] = (),
        detail: str = "",
        wall_us: float = 0.0,
    ) -> dict[str, Any]:
        first_seen = self._conflict_first_seen.get(finding.signature, now)
        res_lat = max(0.0, now - first_seen)
        entry = {
            "t": round(now, 3),
            "signature": finding.signature,
            "kind": finding.kind.value,
            "robots": list(finding.robots),
            "resources": list(finding.resources),
            "status": status,
            "victim_robot": victim,
            "alternative_route": list(alternative_route),
            "resolution_latency_s": round(res_lat, 4),
            "wall_us": round(wall_us, 2),
            "detail": detail,
        }
        self._history.appendleft(entry)
        self._last_resolved[finding.signature] = now
        if status in ("REROUTED", "YIELDED", "REASSIGNED"):
            self._deadlocks_resolved += 1
            self._resolution_latencies_s.append(res_lat)
            self._resolution_wall_us.append(wall_us)
            self._attempt_counts.pop(finding.signature, None)
        else:
            self._attempt_counts[finding.signature] = self._attempt_counts.get(finding.signature, 0) + 1
        return entry

    def resolve(self, coord: Any, now: float) -> list[dict[str, Any]]:
        """Run idempotent, loop-bounded deadlock resolution over active findings."""
        self.reservations.reconcile_with_coordinator(coord, now)
        graph = self.detect(coord, now)
        actions: list[dict[str, Any]] = []

        for finding in graph.findings:
            last_t = self._last_resolved.get(finding.signature, -999.0)
            if (now - last_t) < self.policy.recovery_cooldown_s:
                continue
            if self._attempt_counts.get(finding.signature, 0) >= self.policy.max_recovery_attempts:
                actions.append(
                    self._record_resolution(
                        finding, now, status="WAIT_BACKOFF",
                        detail=f"max recovery attempts ({self.policy.max_recovery_attempts}) reached; holding safely",
                    )
                )
                continue

            t0 = time.perf_counter()
            candidates = score_yield_candidates(
                coord, finding.robots, now=now, policy=self.policy, wait_started=self._wait_started
            )
            if not candidates:
                actions.append(
                    self._record_resolution(
                        finding, now, status="WAITING_ON_UNAVAILABLE",
                        detail="all involved robots are held, paused, offline, or unavailable",
                        wall_us=(time.perf_counter() - t0) * 1e6,
                    )
                )
                continue

            resolved = False
            for cand in candidates:
                victim = cand["robot_id"]
                if victim in coord.yield_tasks:
                    continue
                if victim in coord.routes and coord.active_order(victim) is not None:
                    # Step 4/5: try a congestion-aware bypass before yielding to a siding.
                    if coord.reroute_robot(
                        victim,
                        t=now,
                        reason=f"deadlock {finding.kind.value}",
                        congestion_aware=True,
                    ):
                        alt = coord.routes.get(victim, ())
                        self.reservations.cancel_robot(victim, reason="replanned bypass")
                        order = coord.active_order(victim)
                        self.reservations.reserve_route(
                            victim, alt, coord.route_edges.get(victim, ()), now,
                            order_id=order.order_id if order else "",
                            priority=order.request.priority if order else 0,
                        )
                        actions.append(
                            self._record_resolution(
                                finding, now, status="REROUTED", victim=victim,
                                alternative_route=alt,
                                detail=f"congestion-aware bypass for {victim}",
                                wall_us=(time.perf_counter() - t0) * 1e6,
                            )
                        )
                        resolved = True
                        break
                # Skip yielding if the conflict involves no active route holding a path.
                if not any(r in coord.routes for r in finding.robots):
                    continue
                siding = coord.yield_to_siding(
                    victim, avoid_nodes={n for n in finding.resources if n in self.facility.nodes},
                    t=now, reason=f"{finding.kind.value} resolution",
                )
                if siding is not None:
                    alt = coord.routes.get(victim, ())
                    self.reservations.cancel_robot(victim, reason="yielding to siding")
                    self.reservations.reserve_route(
                        victim, alt, coord.route_edges.get(victim, ()), now,
                    )
                    actions.append(
                        self._record_resolution(
                            finding, now, status="YIELDED", victim=victim,
                            alternative_route=alt,
                            detail=f"{victim} yielding to siding {siding}",
                            wall_us=(time.perf_counter() - t0) * 1e6,
                        )
                    )
                    resolved = True
                    break

            if not resolved:
                actions.append(
                    self._record_resolution(
                        finding, now, status="NO_ALTERNATIVE_ROUTE",
                        victim=candidates[0]["robot_id"],
                        detail="no conflict-free bypass or siding exists; maintaining safe hold",
                        wall_us=(time.perf_counter() - t0) * 1e6,
                    )
                )
        # Track starvation escalation state for long-waiting pending orders.
        for order in coord.pending_orders():
            wait_s = max(0.0, now - order.created_at)
            if wait_s >= self.policy.starvation_threshold_s:
                self._wait_started.setdefault(order.order_id, order.created_at)
        return actions

    def dispatch_congestion_aware(self, coord: Any, now: float) -> list[Any]:
        """Dispatch pending orders using starvation-escalated priority and bypass routing."""
        started: list[Any] = []
        pending = list(coord.pending_orders())
        pending.sort(
            key=lambda o: (
                -compute_effective_priority(
                    o.request.priority, now - o.created_at, self.policy
                )[0],
                o.created_at,
                o.order_id,
            )
        )
        occupied = coord._occupied_node_owners()
        e_cost, n_cost = self.congestion_maps(coord)
        blocked_n = coord._all_blocked_nodes()
        blocked_e = coord._all_blocked_edges()
        non_disp = coord._non_dispatchable_lifecycle_robots() | set(coord.charge_tasks) | set(coord.holds) | set(coord.paused) | set(coord.yield_tasks) | set(coord.offline)

        for order in pending:
            if order.state is not OrderState.PENDING or not order.request.required_capabilities:
                continue
            candidates = (
                [order.request.robot_id]
                if order.request.robot_id and order.order_id not in coord._unpinned_orders
                else sorted(coord.robots)
            )
            best_choice: tuple[float, str, Any, Any] | None = None
            for rid in candidates:
                robot = coord.robots.get(rid)
                if robot is None or not robot.available or rid in non_disp:
                    continue
                if robot.battery < coord.min_battery or robot.at_node not in self.facility.nodes:
                    continue
                if any(
                    (cap := robot.capabilities.get(name)) is None
                    or (order.request.require_verified and not cap.verified)
                    for name in order.request.required_capabilities
                ):
                    continue
                r_blocked_n = set(blocked_n)
                if coord.avoid_occupied_nodes:
                    r_blocked_n.update(n for n, o_rid in occupied.items() if o_rid != rid)
                r_blocked_n.discard(robot.at_node)
                leg1 = find_path(
                    self.facility, robot.at_node, order.request.pickup_node,
                    algorithm="congestion_astar", blocked_nodes=r_blocked_n,
                    blocked_edges=blocked_e, edge_congestion=e_cost, node_congestion=n_cost,
                    congestion_weight=self.policy.congestion_weight,
                ).route
                if leg1 is None:
                    continue
                leg2 = find_path(
                    self.facility, order.request.pickup_node, order.request.dropoff_node,
                    algorithm="congestion_astar", blocked_nodes=r_blocked_n,
                    blocked_edges=blocked_e, edge_congestion=e_cost, node_congestion=n_cost,
                    congestion_weight=self.policy.congestion_weight,
                ).route
                if leg2 is None:
                    continue
                cost = leg1.duration + leg2.duration
                if best_choice is None or (cost, rid) < (best_choice[0], best_choice[1]):
                    best_choice = (cost, rid, leg1, leg2)
            if best_choice is None:
                continue
            from .dispatch import Assignment

            _, rid, leg1, leg2 = best_choice
            coord._try_start(order, Assignment(order.order_id, rid, leg1, leg2), now, started, occupied)
            if order.state is OrderState.IN_PROGRESS:
                for nid in order.route_nodes:
                    blocked_n.add(nid)
                for eid in order.route_edges:
                    blocked_e.add(eid)
        coord._pending = [o for o in pending if o.state is OrderState.PENDING]
        return started

    def snapshot(self, coord: Any, now: float) -> dict[str, Any]:
        graph = self._last_graph or self.detect(coord, now)
        edge_cost, node_cost = self.congestion_maps(coord)
        zone_scores: dict[str, float] = {}
        for nid, val in node_cost.items():
            label = aisle_label_for_node(nid)
            zone_scores[label] = zone_scores.get(label, 0.0) + val
        starved = [
            {"robot_id": rid, "wait_duration_s": round(max(0.0, now - t0), 2)}
            for rid, t0 in sorted(self._wait_started.items())
            if (now - t0) >= self.policy.starvation_threshold_s
        ]
        wait_durations = {
            rid: round(max(0.0, now - t0), 2) for rid, t0 in sorted(self._wait_started.items())
        }
        return {
            "policy": self.policy.to_dict(),
            "deadlocks_detected": self._deadlocks_detected,
            "deadlocks_resolved": self._deadlocks_resolved,
            "avg_detection_latency_s": (
                round(sum(self._detection_latencies_s) / len(self._detection_latencies_s), 4)
                if self._detection_latencies_s else None
            ),
            "avg_resolution_latency_s": (
                round(sum(self._resolution_latencies_s) / len(self._resolution_latencies_s), 4)
                if self._resolution_latencies_s else None
            ),
            "avg_resolution_wall_us": (
                round(sum(self._resolution_wall_us) / len(self._resolution_wall_us), 2)
                if self._resolution_wall_us else None
            ),
            "wait_for_graph": graph.to_dict(),
            "deadlock_alerts": [f.to_dict() for f in graph.findings],
            "wait_durations": wait_durations,
            "starved_robots": starved,
            "intersection_queues": dict(self._intersection_queues),
            "congested_zones": [
                {"zone": z, "score": round(s, 2)}
                for z, s in sorted(zone_scores.items(), key=lambda item: (-item[1], item[0]))[:10]
                if s > 0
            ],
            "congested_edges": {k: round(v, 2) for k, v in sorted(edge_cost.items(), key=lambda x: -x[1])[:20]},
            "reservations": self.reservations.snapshot(),
            "resolution_history": list(self._history)[:25],
            "as_of": round(now, 3),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy": self.policy.to_dict(),
            "reservations": self.reservations.to_dict(),
            "wait_started": {k: float(v) for k, v in sorted(self._wait_started.items())},
            "conflict_first_seen": {k: float(v) for k, v in sorted(self._conflict_first_seen.items())},
            "last_resolved": {k: float(v) for k, v in sorted(self._last_resolved.items())},
            "attempt_counts": {k: int(v) for k, v in sorted(self._attempt_counts.items())},
            "history": list(self._history),
            "deadlocks_detected": self._deadlocks_detected,
            "deadlocks_resolved": self._deadlocks_resolved,
        }

    def load_dict(self, data: dict[str, Any] | None) -> None:
        if not data:
            return
        self.policy = TrafficPolicyConfig.from_dict(data.get("policy"))
        self.reservations.load_dict(data.get("reservations"))
        self._wait_started = {str(k): float(v) for k, v in data.get("wait_started", {}).items()}
        self._conflict_first_seen = {str(k): float(v) for k, v in data.get("conflict_first_seen", {}).items()}
        self._last_resolved = {str(k): float(v) for k, v in data.get("last_resolved", {}).items()}
        self._attempt_counts = {str(k): int(v) for k, v in data.get("attempt_counts", {}).items()}
        self._history = deque(list(data.get("history", []))[: self.MAX_HISTORY], maxlen=self.MAX_HISTORY)
        self._deadlocks_detected = int(data.get("deadlocks_detected", 0))
        self._deadlocks_resolved = int(data.get("deadlocks_resolved", 0))
