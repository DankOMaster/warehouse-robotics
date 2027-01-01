"""Wait-for graph construction and deadlock classification for fleet traffic.

Reuses :func:`valtoryn_facility.pathfinding.detect_deadlock_cycles` as the single
canonical cycle detector. Builds an explicit directed wait-for graph of robots
and resource dependencies, classifies two-robot deadlocks, multi-robot cycles,
intersection blocking, narrow-aisle head-on conflicts, and shared-resource
conflicts, and filters transient single-direction waits to avoid false positives.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .facility_model import FacilityMap
from .pathfinding import detect_deadlock_cycles


class DeadlockKind(str, Enum):
    """Classified conflict types reported by the traffic deadlock detector."""

    TWO_ROBOT_DEADLOCK = "TWO_ROBOT_DEADLOCK"
    MULTI_ROBOT_CYCLE = "MULTI_ROBOT_CYCLE"
    INTERSECTION_BLOCKING = "INTERSECTION_BLOCKING"
    NARROW_AISLE_DEADLOCK = "NARROW_AISLE_DEADLOCK"
    SHARED_RESOURCE_CONFLICT = "SHARED_RESOURCE_CONFLICT"


@dataclass(frozen=True)
class WaitForEdge:
    """One directed dependency edge: ``waiter`` waits on ``holder`` for ``resource_id``."""

    waiter: str
    holder: str
    resource_kind: str  # node | edge | intersection | narrow_aisle | shared_resource
    resource_id: str
    detail: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class DeadlockFinding:
    """One classified deadlock or persistent blocking conflict."""

    signature: str
    kind: DeadlockKind
    robots: tuple[str, ...]
    resources: tuple[str, ...]
    cycle: tuple[str, ...] = ()
    detail: str = ""
    detected_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "signature": self.signature,
            "kind": self.kind.value,
            "robots": list(self.robots),
            "resources": list(self.resources),
            "cycle": list(self.cycle),
            "detail": self.detail,
            "detected_at": round(self.detected_at, 4),
        }


@dataclass(frozen=True)
class WaitForGraph:
    """Directed robot wait-for graph and classified deadlock findings."""

    nodes: tuple[str, ...]
    edges: tuple[WaitForEdge, ...]
    findings: tuple[DeadlockFinding, ...] = field(default_factory=tuple)

    def adjacency(self) -> dict[str, set[str]]:
        adj: dict[str, set[str]] = {}
        for edge in self.edges:
            if edge.waiter != edge.holder:
                adj.setdefault(edge.waiter, set()).add(edge.holder)
        return adj

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": list(self.nodes),
            "edges": [e.to_dict() for e in self.edges],
            "findings": [f.to_dict() for f in self.findings],
        }


def compute_intersections(facility: FacilityMap) -> frozenset[str]:
    """Return facility node IDs with degree >= 3 (junctions/hubs)."""
    degree: Counter[str] = Counter()
    for edge in facility.edges.values():
        degree[edge.start_node] += 1
        degree[edge.end_node] += 1
    return frozenset(nid for nid, deg in degree.items() if deg >= 3)


def compute_narrow_aisle_edges(facility: FacilityMap) -> frozenset[str]:
    """Return bidirectional lane edges considered narrow/single-occupancy corridors.

    Every bidirectional lane edge whose corridor has no parallel lane between the
    same endpoints or lies inside a speed-limit zone is treated as narrow.
    """
    pair_counts: Counter[tuple[str, str]] = Counter()
    for edge in facility.edges.values():
        key = (min(edge.start_node, edge.end_node), max(edge.start_node, edge.end_node))
        pair_counts[key] += 1
    narrow: set[str] = set()
    for edge in facility.edges.values():
        key = (min(edge.start_node, edge.end_node), max(edge.start_node, edge.end_node))
        if edge.bidirectional and pair_counts[key] == 1:
            narrow.add(edge.id)
    return frozenset(narrow)


def _shared_resource_nodes(facility: FacilityMap) -> frozenset[str]:
    """Nodes hosting single-occupancy assets (charging, pick, or drop bays)."""
    return frozenset(
        asset.parent_node
        for asset in facility.assets.values()
        if asset.parent_node in facility.nodes
        and asset.asset_type in ("charging_station", "pick_station", "drop_station")
    )


def _route_direction(
    route: tuple[str, ...], index: int, edge_a: str, edge_b: str
) -> tuple[str, str] | None:
    """Return ``(from_node, to_node)`` if the remaining route traverses ``(edge_a, edge_b)``."""
    rem = route[index:]
    for i in range(len(rem) - 1):
        u, v = rem[i], rem[i + 1]
        if (u == edge_a and v == edge_b) or (u == edge_b and v == edge_a):
            return u, v
    return None


def _resource_signature(kind: DeadlockKind, robots: tuple[str, ...], resources: tuple[str, ...]) -> str:
    return f"{kind.value}:{'-'.join(sorted(robots))}:{'-'.join(sorted(resources))}"


def build_wait_for_graph(
    facility: FacilityMap,
    *,
    robots: dict[str, Any],
    routes: dict[str, tuple[str, ...]],
    route_edges: dict[str, tuple[str, ...]],
    route_index: dict[str, int],
    node_owner: dict[str, str],
    edge_owner: dict[str, str],
    pending_orders: list[Any],
    holds: dict[str, Any],
    paused: set[str],
    offline: set[str],
    charge_tasks: dict[str, Any],
    now: float,
    intersections: frozenset[str] | None = None,
    narrow_edges: frozenset[str] | None = None,
    pending_wait_threshold_s: float = 0.0,
) -> WaitForGraph:
    """Construct the wait-for graph and classify real deadlocks without false positives.

    Transient single-direction waits (one robot following another or a pending
    order that has an unblocked alternative robot) produce no deadlock finding.
    """
    junctions = intersections if intersections is not None else compute_intersections(facility)
    narrow = narrow_edges if narrow_edges is not None else compute_narrow_aisle_edges(facility)
    shared = _shared_resource_nodes(facility)
    robot_at = {rid: r.at_node for rid, r in robots.items() if getattr(r, "at_node", "")}
    stationary = set(holds) | set(paused) | set(offline)

    edges: list[WaitForEdge] = []
    seen_edges: set[tuple[str, str, str]] = set()

    def add_edge(waiter: str, holder: str, kind: str, res_id: str, detail: str = "") -> None:
        if waiter == holder or waiter not in robots or holder not in robots:
            return
        key = (waiter, holder, res_id)
        if key not in seen_edges:
            seen_edges.add(key)
            edges.append(WaitForEdge(waiter, holder, kind, res_id, detail))

    # 1. Active routes blocked by another robot's physical pose or reservation.
    for rid in sorted(routes):
        route = routes[rid]
        idx = route_index.get(rid, 0)
        rem_nodes = route[idx:]
        rem_edges = route_edges.get(rid, ())[idx:]
        for nid in rem_nodes[1:]:
            owner = node_owner.get(nid)
            res_kind = (
                "intersection"
                if nid in junctions
                else ("shared_resource" if nid in shared else "node")
            )
            if owner is not None and owner != rid:
                add_edge(rid, owner, res_kind, nid, f"{rid} waits for {res_kind} {nid}")
            for other_id, other_node in sorted(robot_at.items()):
                if other_id != rid and other_node == nid:
                    add_edge(rid, other_id, res_kind, nid, f"{other_id} occupies {nid}")
        for eid in rem_edges:
            owner = edge_owner.get(eid)
            if owner is not None and owner != rid:
                res_kind = "narrow_aisle" if eid in narrow else "edge"
                add_edge(rid, owner, res_kind, eid, f"{rid} waits for {res_kind} {eid}")

    # 2. Pending orders whose EVERY eligible robot is blocked by reservations/positions.
    #    To avoid false-positive deadlocks on merely queued orders, only emit pending
    #    wait-for edges when the blocker is stationary (held/paused/offline) or already
    #    holds reservations AND the order waited at least ``pending_wait_threshold_s``.
    for order in pending_orders:
        if pending_wait_threshold_s > 0.0 and (now - order.created_at) < pending_wait_threshold_s:
            continue
        candidates = [order.request.robot_id] if order.request.robot_id else sorted(robots)
        eligible: list[tuple[float, str, list[tuple[str, str, str]]]] = []
        has_clear_candidate = False
        for rid in candidates:
            robot = robots.get(rid)
            if robot is None or not robot.at_node or rid in holds or rid in offline:
                continue
            leg1 = facility.shortest_path(robot.at_node, order.request.pickup_node)
            leg2 = facility.shortest_path(order.request.pickup_node, order.request.dropoff_node)
            if leg1 is None or leg2 is None:
                continue
            path_nodes = set(leg1.node_ids) | set(leg2.node_ids)
            path_edges = set(leg1.edge_ids) | set(leg2.edge_ids)
            blockers: list[tuple[str, str, str]] = []
            for nid in sorted(path_nodes):
                owner = node_owner.get(nid)
                rk = "intersection" if nid in junctions else ("shared_resource" if nid in shared else "node")
                if owner is not None and owner != rid and owner in stationary:
                    blockers.append((owner, rk, nid))
                for other_id, onode in sorted(robot_at.items()):
                    if other_id != rid and onode == nid and other_id in stationary:
                        blockers.append((other_id, rk, nid))
            for eid in sorted(path_edges):
                owner = edge_owner.get(eid)
                if owner is not None and owner != rid and owner in stationary:
                    blockers.append((owner, "narrow_aisle" if eid in narrow else "edge", eid))
            if not blockers:
                has_clear_candidate = True
                break
            eligible.append((leg1.duration + leg2.duration, rid, blockers))
        if has_clear_candidate or not eligible:
            continue
        eligible.sort(key=lambda item: (item[0], item[1]))
        _, waiter, blockers = eligible[0]
        for holder, rk, res_id in blockers:
            add_edge(waiter, holder, rk, res_id, f"pending order {order.order_id} blocked by stationary {holder}")

    adj: dict[str, set[str]] = {}
    for e in edges:
        adj.setdefault(e.waiter, set()).add(e.holder)

    findings: list[DeadlockFinding] = []
    seen_sigs: set[str] = set()

    def push_finding(
        kind: DeadlockKind,
        involved: tuple[str, ...],
        resources: tuple[str, ...],
        detail: str,
        cycle: tuple[str, ...] = (),
    ) -> None:
        sig = _resource_signature(kind, involved, resources)
        if sig in seen_sigs:
            return
        seen_sigs.add(sig)
        findings.append(
            DeadlockFinding(
                signature=sig,
                kind=kind,
                robots=tuple(sorted(set(involved))),
                resources=tuple(sorted(set(resources))),
                cycle=cycle,
                detail=detail,
                detected_at=now,
            )
        )

    # A. Directed wait-for cycles (2-robot and multi-robot circular waits).
    cycles = detect_deadlock_cycles(adj)
    for cyc in cycles:
        cyc_set = set(cyc)
        cyc_res = tuple(
            sorted(
                {
                    e.resource_id
                    for e in edges
                    if e.waiter in cyc_set and e.holder in cyc_set
                }
            )
        )
        kind = DeadlockKind.TWO_ROBOT_DEADLOCK if len(cyc) == 2 else DeadlockKind.MULTI_ROBOT_CYCLE
        push_finding(
            kind,
            tuple(cyc),
            cyc_res,
            f"wait-for cycle: {' -> '.join(cyc + [cyc[0]])}",
            cycle=tuple(cyc),
        )

    # B. Opposite-direction narrow-aisle deadlocks on remaining routes.
    active_rids = sorted(routes)
    for i in range(len(active_rids)):
        ra = active_rids[i]
        for j in range(i + 1, len(active_rids)):
            rb = active_rids[j]
            rem_a = set(route_edges.get(ra, ())[route_index.get(ra, 0) :])
            rem_b = set(route_edges.get(rb, ())[route_index.get(rb, 0) :])
            for eid in sorted((rem_a & rem_b) & narrow):
                edge = facility.edges[eid]
                dir_a = _route_direction(routes[ra], route_index.get(ra, 0), edge.start_node, edge.end_node)
                dir_b = _route_direction(routes[rb], route_index.get(rb, 0), edge.start_node, edge.end_node)
                if dir_a is not None and dir_b is not None and dir_a == (dir_b[1], dir_b[0]):
                    push_finding(
                        DeadlockKind.NARROW_AISLE_DEADLOCK,
                        (ra, rb),
                        (eid,),
                        f"opposite-direction contention on narrow aisle {eid}",
                    )

    # C. Intersection blocking: degree >= 3 junction held by a stationary/blocked robot
    #    while another robot waits specifically for that junction.
    for e in edges:
        if e.resource_kind == "intersection" and (
            e.holder in stationary or e.holder in adj
        ):
            push_finding(
                DeadlockKind.INTERSECTION_BLOCKING,
                (e.waiter, e.holder),
                (e.resource_id,),
                f"intersection {e.resource_id} blocked by {e.holder} for {e.waiter}",
            )
        elif e.resource_kind == "shared_resource" and (
            e.holder in stationary or e.holder in charge_tasks or e.holder in adj
        ):
            # Only flag shared resource conflict when holder is not cleanly moving out.
            if e.holder in stationary or (
                e.holder in adj and e.holder in routes and route_index.get(e.holder, 0) < len(routes[e.holder]) - 1
            ):
                push_finding(
                    DeadlockKind.SHARED_RESOURCE_CONFLICT,
                    (e.waiter, e.holder),
                    (e.resource_id,),
                    f"shared resource {e.resource_id} contended by {e.waiter} and {e.holder}",
                )

    return WaitForGraph(
        nodes=tuple(sorted(robots)),
        edges=tuple(edges),
        findings=tuple(findings),
    )
