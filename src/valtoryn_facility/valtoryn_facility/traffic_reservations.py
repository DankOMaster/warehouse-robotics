"""Time-aware traffic reservations for intersections, narrow aisles, and lanes.

Layers time-window reservations, conflict checks, expiration, cancellation, and
safe release on top of ``FleetCoordinator``'s existing ``node_owner`` and
``edge_owner`` maps without replacing them. Expired reservations are never
dropped for a resource still physically held in ``coordinator.holds`` or owned
by an active route.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass
from typing import Any

from .facility_model import FacilityMap
from .traffic_deadlock import compute_intersections, compute_narrow_aisle_edges

RES_ACTIVE = "ACTIVE"
RES_RELEASED = "RELEASED"
RES_EXPIRED = "EXPIRED"
RES_CANCELLED = "CANCELLED"
RES_QUEUED = "QUEUED"


@dataclass
class TimeWindowReservation:
    """One time-bounded reservation on a node, lane, intersection, or narrow aisle."""

    reservation_id: str
    robot_id: str
    resource_kind: str  # node | edge | intersection | narrow_aisle
    resource_id: str
    start_t: float
    end_t: float
    expires_at: float
    order_id: str = ""
    priority: int = 0
    direction: str = ""  # e.g. "u->v" for narrow-aisle directional leasing
    state: str = RES_ACTIVE
    created_at: float = 0.0
    reason: str = ""
    generation: int = 1
    idempotency_key: str = ""

    def overlaps(self, start_t: float, end_t: float) -> bool:
        """True when ``[self.start_t, self.end_t)`` overlaps ``[start_t, end_t)``."""
        return self.start_t < end_t and start_t < self.end_t

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for field_name in ("start_t", "end_t", "expires_at", "created_at"):
            data[field_name] = round(float(data[field_name]), 4)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TimeWindowReservation:
        return cls(
            reservation_id=str(data["reservation_id"]),
            robot_id=str(data["robot_id"]),
            resource_kind=str(data.get("resource_kind", "node")),
            resource_id=str(data["resource_id"]),
            start_t=float(data.get("start_t", 0.0)),
            end_t=float(data.get("end_t", 0.0)),
            expires_at=float(data.get("expires_at", 0.0)),
            order_id=str(data.get("order_id", "")),
            priority=int(data.get("priority", 0)),
            direction=str(data.get("direction", "")),
            state=str(data.get("state", RES_ACTIVE)),
            created_at=float(data.get("created_at", 0.0)),
            reason=str(data.get("reason", "")),
            generation=int(data.get("generation", 1)),
            idempotency_key=str(data.get("idempotency_key", "")),
        )


class TrafficReservationManager:
    """Manages time-aware reservations alongside coordinator ownership maps."""

    MAX_HISTORY = 250

    def __init__(self, facility: FacilityMap, *, default_grace_s: float = 30.0) -> None:
        if default_grace_s < 0:
            raise ValueError("default_grace_s must be >= 0")
        self.facility = facility
        self.default_grace_s = float(default_grace_s)
        self.intersections: frozenset[str] = compute_intersections(facility)
        self.narrow_aisles: frozenset[str] = compute_narrow_aisle_edges(facility)
        self._active: dict[str, TimeWindowReservation] = {}
        self._history: list[TimeWindowReservation] = []
        self._queues: dict[str, list[dict[str, Any]]] = {}
        self._generations: dict[str, int] = {}
        self._by_idempotency_key: dict[str, str] = {}
        self._lock = threading.RLock()
        self._seq = 0

    def _next_id(self) -> str:
        self._seq += 1
        return f"tres-{self._seq:05d}"

    def _next_generation(self, resource_id: str) -> int:
        gen = self._generations.get(resource_id, 0) + 1
        self._generations[resource_id] = gen
        return gen

    def current_generation(self, resource_id: str) -> int:
        """Return the latest reservation generation issued for ``resource_id``."""
        with self._lock:
            return self._generations.get(resource_id, 0)

    def _archive(self, res: TimeWindowReservation, new_state: str, reason: str = "") -> None:
        res.state = new_state
        if reason:
            res.reason = reason
        self._active.pop(res.reservation_id, None)
        self._history.append(res)
        excess = len(self._history) - self.MAX_HISTORY
        if excess > 0:
            del self._history[:excess]

    def classify_resource(self, resource_id: str, is_edge: bool = False) -> str:
        if is_edge:
            return "narrow_aisle" if resource_id in self.narrow_aisles else "edge"
        return "intersection" if resource_id in self.intersections else "node"

    def find_conflicts(
        self,
        robot_id: str,
        resource_id: str,
        start_t: float,
        end_t: float,
        *,
        direction: str = "",
    ) -> list[TimeWindowReservation]:
        """Return active reservations conflicting with the requested window."""
        conflicts: list[TimeWindowReservation] = []
        for res in self._active.values():
            if res.state != RES_ACTIVE or res.robot_id == robot_id:
                continue
            if res.resource_id != resource_id:
                continue
            if res.overlaps(start_t, end_t):
                # Narrow aisles allow same-direction queueing only outside overlapping windows;
                # overlapping time on any resource is always a conflict.
                conflicts.append(res)
            elif (
                direction
                and res.resource_kind == "narrow_aisle"
                and res.direction
                and res.direction != direction
                and res.start_t <= start_t < res.end_t
            ):
                conflicts.append(res)
        return conflicts

    def reserve(
        self,
        robot_id: str,
        resource_id: str,
        start_t: float,
        end_t: float,
        *,
        is_edge: bool = False,
        order_id: str = "",
        priority: int = 0,
        direction: str = "",
        grace_s: float | None = None,
        now: float | None = None,
        idempotency_key: str = "",
    ) -> TimeWindowReservation | None:
        """Atomically reserve one resource window; returns ``None`` on conflict.

        When ``idempotency_key`` matches an existing active reservation, that
        reservation is returned unchanged instead of creating a duplicate.
        """
        if end_t <= start_t:
            raise ValueError(f"end_t ({end_t}) must be > start_t ({start_t})")
        with self._lock:
            if idempotency_key:
                existing_id = self._by_idempotency_key.get(idempotency_key)
                if existing_id is not None and existing_id in self._active:
                    return self._active[existing_id]
            if self.find_conflicts(robot_id, resource_id, start_t, end_t, direction=direction):
                return None
            grace = self.default_grace_s if grace_s is None else float(grace_s)
            gen = self._next_generation(resource_id)
            res = TimeWindowReservation(
                reservation_id=self._next_id(),
                robot_id=robot_id,
                resource_kind=self.classify_resource(resource_id, is_edge=is_edge),
                resource_id=resource_id,
                start_t=float(start_t),
                end_t=float(end_t),
                expires_at=float(end_t) + max(0.0, grace),
                order_id=order_id,
                priority=int(priority),
                direction=direction,
                state=RES_ACTIVE,
                created_at=float(start_t if now is None else now),
                generation=gen,
                idempotency_key=idempotency_key,
            )
            self._active[res.reservation_id] = res
            if idempotency_key:
                self._by_idempotency_key[idempotency_key] = res.reservation_id
            return res

    def enqueue_request(
        self,
        robot_id: str,
        resource_id: str,
        *,
        priority: int = 0,
        requested_at: float = 0.0,
        order_id: str = "",
    ) -> dict[str, Any]:
        """Queue a waiting robot for ``resource_id`` in deterministic priority order."""
        with self._lock:
            queue = self._queues.setdefault(resource_id, [])
            for entry in queue:
                if entry["robot_id"] == robot_id and entry["order_id"] == order_id:
                    return dict(entry)
            item = {
                "robot_id": robot_id,
                "resource_id": resource_id,
                "priority": int(priority),
                "requested_at": round(float(requested_at), 4),
                "order_id": order_id,
                "state": RES_QUEUED,
            }
            queue.append(item)
            queue.sort(key=lambda e: (-e["priority"], e["requested_at"], e["robot_id"]))
            return dict(item)

    def queued_requests(self, resource_id: str | None = None) -> dict[str, list[dict[str, Any]]]:
        with self._lock:
            if resource_id is not None:
                return {resource_id: [dict(e) for e in self._queues.get(resource_id, [])]}
            return {k: [dict(e) for e in v] for k, v in sorted(self._queues.items()) if v}

    def safe_release(
        self,
        robot_id: str,
        resource_id: str,
        *,
        expected_generation: int | None = None,
        reason: str = "released",
    ) -> int:
        """Release active reservations owned by ``robot_id``, rejecting stale generations."""
        with self._lock:
            targets = [
                r
                for r in self._active.values()
                if r.robot_id == robot_id and r.resource_id == resource_id
            ]
            if not targets:
                return 0
            if expected_generation is not None:
                targets = [r for r in targets if r.generation == expected_generation]
                if not targets:
                    raise ValueError(
                        f"stale reservation generation for {robot_id!r} on {resource_id!r}: "
                        f"expected {expected_generation}"
                    )
            for res in targets:
                self._archive(res, RES_RELEASED, reason)
                if res.idempotency_key:
                    self._by_idempotency_key.pop(res.idempotency_key, None)
            q = self._queues.get(resource_id)
            if q:
                self._queues[resource_id] = [e for e in q if e["robot_id"] != robot_id]
            return len(targets)

    def reserve_route(
        self,
        robot_id: str,
        node_ids: tuple[str, ...],
        edge_ids: tuple[str, ...],
        start_t: float,
        *,
        order_id: str = "",
        priority: int = 0,
        dwell_s: float = 1.0,
        grace_s: float | None = None,
    ) -> list[TimeWindowReservation] | None:
        """Atomically reserve time windows for every node and lane on a route."""
        planned: list[tuple[str, bool, float, float, str]] = []
        cursor = float(start_t)
        if node_ids:
            planned.append((node_ids[0], False, cursor, cursor + dwell_s, ""))
        for i, eid in enumerate(edge_ids):
            edge = self.facility.edges.get(eid)
            if edge is None:
                continue
            speed = max(0.1, self.facility.effective_speed(edge))
            dur = max(0.5, self.facility.edge_length(edge) / speed)
            direction = (
                f"{node_ids[i]}->{node_ids[i + 1]}" if i + 1 < len(node_ids) else ""
            )
            planned.append((eid, True, cursor, cursor + dur, direction))
            cursor += dur
            if i + 1 < len(node_ids):
                planned.append((node_ids[i + 1], False, cursor - 0.1, cursor + dwell_s, ""))

        # Check all windows first so reservation is strictly all-or-nothing.
        for res_id, _is_edge, s_t, e_t, direction in planned:
            if self.find_conflicts(robot_id, res_id, s_t, e_t, direction=direction):
                return None

        created: list[TimeWindowReservation] = []
        for res_id, is_edge, s_t, e_t, direction in planned:
            entry = self.reserve(
                robot_id,
                res_id,
                s_t,
                e_t,
                is_edge=is_edge,
                order_id=order_id,
                priority=priority,
                direction=direction,
                grace_s=grace_s,
                now=start_t,
            )
            if entry is None:
                for made in created:
                    self._archive(made, RES_CANCELLED, "atomic rollback")
                return None
            created.append(entry)
        return created

    def earliest_free_window(
        self, resource_id: str, start_t: float, duration_s: float, *, robot_id: str = ""
    ) -> tuple[float, float]:
        """Find the earliest conflict-free ``[s, s + duration_s)`` for ``resource_id``."""
        s = float(start_t)
        dur = max(0.1, float(duration_s))
        blocking = sorted(
            (
                r
                for r in self._active.values()
                if r.state == RES_ACTIVE and r.resource_id == resource_id and r.robot_id != robot_id
            ),
            key=lambda r: (r.start_t, r.end_t),
        )
        for res in blocking:
            if res.end_t <= s:
                continue
            if s + dur <= res.start_t:
                break
            s = max(s, res.end_t)
        return s, s + dur

    def release_resource(
        self, robot_id: str, resource_id: str, reason: str = "released"
    ) -> int:
        """Release active reservations held by ``robot_id`` on ``resource_id``."""
        targets = [
            r
            for r in self._active.values()
            if r.robot_id == robot_id and r.resource_id == resource_id
        ]
        for res in targets:
            self._archive(res, RES_RELEASED, reason)
        return len(targets)

    def cancel_robot(self, robot_id: str, reason: str = "cancelled") -> int:
        """Cancel all active time-window reservations belonging to ``robot_id``."""
        targets = [r for r in self._active.values() if r.robot_id == robot_id]
        for res in targets:
            self._archive(res, RES_CANCELLED, reason)
        return len(targets)

    def expire_stale(
        self,
        now: float,
        *,
        protected_nodes: dict[str, str] | None = None,
        protected_edges: dict[str, str] | None = None,
    ) -> list[TimeWindowReservation]:
        """Expire overdue reservations unless still physically protected/owned."""
        p_nodes = protected_nodes or {}
        p_edges = protected_edges or {}
        expired: list[TimeWindowReservation] = []
        for res in list(self._active.values()):
            if res.expires_at > now:
                continue
            if res.resource_kind in ("node", "intersection") and p_nodes.get(res.resource_id) == res.robot_id:
                continue
            if res.resource_kind in ("edge", "narrow_aisle") and p_edges.get(res.resource_id) == res.robot_id:
                continue
            self._archive(res, RES_EXPIRED, f"expired at t={now:.2f}")
            expired.append(res)
        return expired

    def reconcile_with_coordinator(self, coord: Any, now: float) -> dict[str, int]:
        """Keep time-window reservations consistent with coordinator ownership."""
        released = 0
        for res in list(self._active.values()):
            still_held = res.robot_id in coord.holds and (
                res.resource_id in coord.holds[res.robot_id].node_ids
                or res.resource_id in coord.holds[res.robot_id].edge_ids
            )
            owned_node = coord.node_owner.get(res.resource_id) == res.robot_id
            owned_edge = coord.edge_owner.get(res.resource_id) == res.robot_id
            if not (still_held or owned_node or owned_edge) and res.end_t <= now:
                self._archive(res, RES_RELEASED, "reconciled with coordinator")
                released += 1
        expired = self.expire_stale(
            now,
            protected_nodes=coord.node_owner,
            protected_edges=coord.edge_owner,
        )
        return {"released": released, "expired": len(expired)}

    def verify_no_conflicts(self) -> list[str]:
        """Return conflict descriptions if any two active reservations overlap."""
        issues: list[str] = []
        active = list(self._active.values())
        for i in range(len(active)):
            a = active[i]
            for j in range(i + 1, len(active)):
                b = active[j]
                if a.robot_id == b.robot_id or a.resource_id != b.resource_id:
                    continue
                if a.overlaps(b.start_t, b.end_t):
                    issues.append(
                        f"conflicting active reservations on {a.resource_id}: "
                        f"{a.reservation_id} ({a.robot_id}) vs {b.reservation_id} ({b.robot_id})"
                    )
        return issues

    def active_reservations(self) -> list[TimeWindowReservation]:
        return sorted(
            self._active.values(),
            key=lambda r: (r.start_t, r.resource_id, r.robot_id),
        )

    def snapshot(self) -> dict[str, Any]:
        active = self.active_reservations()
        return {
            "active_count": len(active),
            "intersection_count": len(self.intersections),
            "narrow_aisle_count": len(self.narrow_aisles),
            "conflicts": self.verify_no_conflicts(),
            "active": [r.to_dict() for r in active[:50]],
            "recent_history": [r.to_dict() for r in reversed(self._history[-30:])],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "default_grace_s": self.default_grace_s,
            "seq": self._seq,
            "active": [r.to_dict() for r in self.active_reservations()],
            "history": [r.to_dict() for r in self._history[-self.MAX_HISTORY :]],
        }

    def load_dict(self, data: dict[str, Any] | None) -> None:
        if not data:
            return
        self.default_grace_s = float(data.get("default_grace_s", self.default_grace_s))
        self._seq = int(data.get("seq", 0))
        self._active = {}
        for raw in data.get("active", []):
            res = TimeWindowReservation.from_dict(raw)
            if res.state == RES_ACTIVE:
                self._active[res.reservation_id] = res
        self._history = [
            TimeWindowReservation.from_dict(raw) for raw in data.get("history", [])
        ][-self.MAX_HISTORY :]
