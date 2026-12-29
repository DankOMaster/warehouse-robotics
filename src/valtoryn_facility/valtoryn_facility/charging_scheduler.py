"""Charging station registry, queueing, reservation expiry, and weighted scheduler.

Coordinates limited charging bays across the fleet without double-booking a
single station. Stations are discovered from ``FacilityMap`` assets of type
``charging_station`` and may be registered, limited, failed, or recovered
dynamically at runtime.
"""
from __future__ import annotations

import enum
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .facility_model import FacilityMap, Route


class ChargingStationStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    OCCUPIED = "OCCUPIED"
    FAULTED = "FAULTED"
    OFFLINE = "OFFLINE"


class QueuePolicy(str, enum.Enum):
    """Configurable charging queue scheduling policies."""

    FCFS = "fcfs"
    LOWEST_BATTERY = "lowest_battery"
    URGENCY = "urgency"
    PRIORITY_AWARE = "priority_aware"
    ENERGY_AWARE = "energy_aware"


@dataclass(frozen=True)
class ChargingSchedulerConfig:
    """Configurable weights and timeouts for multi-robot charging scheduling."""

    max_stations: int | None = None
    reservation_ttl_s: float = 90.0
    default_charge_rate: float = 0.01
    distance_weight: float = 0.35
    battery_weight: float = 0.25
    queue_weight: float = 0.25
    priority_weight: float = 0.15
    distance_scale_s: float = 30.0
    max_queue_per_station: int = 8
    queue_policy: str = QueuePolicy.URGENCY.value
    starvation_age_s: float = 120.0

    def __post_init__(self) -> None:
        if self.max_stations is not None and self.max_stations < 0:
            raise ValueError("max_stations must be >= 0 or None")
        if not math.isfinite(self.reservation_ttl_s) or self.reservation_ttl_s <= 0.0:
            raise ValueError("reservation_ttl_s must be finite and > 0")
        if not math.isfinite(self.default_charge_rate) or self.default_charge_rate <= 0.0:
            raise ValueError("default_charge_rate must be finite and > 0")
        if self.max_queue_per_station < 0:
            raise ValueError("max_queue_per_station must be >= 0")
        valid_policies = {p.value for p in QueuePolicy}
        if self.queue_policy not in valid_policies:
            raise ValueError(f"queue_policy must be one of {sorted(valid_policies)}, got {self.queue_policy!r}")
        if not math.isfinite(self.starvation_age_s) or self.starvation_age_s < 0.0:
            raise ValueError("starvation_age_s must be finite and >= 0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> ChargingSchedulerConfig:
        if not data:
            return cls()
        known = {f.name: data[f.name] for f in cls.__dataclass_fields__.values() if f.name in data}
        return cls(**known)


@dataclass
class QueueEntry:
    robot_id: str
    enqueued_at: float
    battery_soc: float
    priority: int = 0
    critical: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> QueueEntry:
        return cls(
            robot_id=str(data["robot_id"]),
            enqueued_at=float(data.get("enqueued_at", 0.0)),
            battery_soc=float(data.get("battery_soc", 0.0)),
            priority=int(data.get("priority", 0)),
            critical=bool(data.get("critical", False)),
        )


@dataclass
class ChargingStation:
    station_id: str
    node_id: str
    status: ChargingStationStatus = ChargingStationStatus.AVAILABLE
    charge_rate: float = 0.01
    reserved_by: str | None = None
    reserved_at: float | None = None
    reservation_expires_at: float | None = None
    occupied_by: str | None = None
    failure_reason: str = ""
    queue: list[QueueEntry] = field(default_factory=list)
    sessions_completed: int = 0
    energy_delivered_soc: float = 0.0
    compatible_robots: tuple[str, ...] = ()
    max_capacity: int = 1

    def is_compatible(self, robot_id: str) -> bool:
        return not self.compatible_robots or robot_id in self.compatible_robots

    @property
    def is_healthy(self) -> bool:
        return self.status not in (ChargingStationStatus.FAULTED, ChargingStationStatus.OFFLINE)

    @property
    def is_free(self) -> bool:
        return (
            self.status is ChargingStationStatus.AVAILABLE
            and self.reserved_by is None
            and self.occupied_by is None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "station_id": self.station_id,
            "node_id": self.node_id,
            "status": self.status.value,
            "charge_rate": self.charge_rate,
            "reserved_by": self.reserved_by,
            "reserved_at": None if self.reserved_at is None else round(self.reserved_at, 3),
            "reservation_expires_at": (
                None if self.reservation_expires_at is None else round(self.reservation_expires_at, 3)
            ),
            "occupied_by": self.occupied_by,
            "failure_reason": self.failure_reason,
            "queue": [q.to_dict() for q in self.queue],
            "queue_length": len(self.queue),
            "sessions_completed": self.sessions_completed,
            "energy_delivered_soc": round(self.energy_delivered_soc, 4),
            "compatible_robots": list(self.compatible_robots),
            "max_capacity": self.max_capacity,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ChargingStation:
        return cls(
            station_id=str(data["station_id"]),
            node_id=str(data["node_id"]),
            status=ChargingStationStatus(str(data.get("status", "AVAILABLE"))),
            charge_rate=float(data.get("charge_rate", 0.01)),
            reserved_by=data.get("reserved_by"),
            reserved_at=None if data.get("reserved_at") is None else float(data["reserved_at"]),
            reservation_expires_at=(
                None if data.get("reservation_expires_at") is None else float(data["reservation_expires_at"])
            ),
            occupied_by=data.get("occupied_by"),
            failure_reason=str(data.get("failure_reason", "")),
            queue=[QueueEntry.from_dict(q) for q in (data.get("queue") or [])],
            sessions_completed=int(data.get("sessions_completed", 0)),
            energy_delivered_soc=float(data.get("energy_delivered_soc", 0.0)),
            compatible_robots=tuple(str(r) for r in (data.get("compatible_robots") or ())),
            max_capacity=int(data.get("max_capacity", 1)),
        )


@dataclass(frozen=True)
class StationSelection:
    station: ChargingStation
    route: Route
    score: float
    wait_required: bool


class ChargingScheduler:
    """Manages charging stations, exclusive reservations, queues, and failover."""

    def __init__(
        self,
        facility: FacilityMap,
        config: ChargingSchedulerConfig | None = None,
        *,
        default_charge_rate: float | None = None,
    ) -> None:
        self.facility = facility
        self.config = config or ChargingSchedulerConfig()
        if default_charge_rate is not None and default_charge_rate > 0:
            self.config = ChargingSchedulerConfig(
                **{**self.config.to_dict(), "default_charge_rate": float(default_charge_rate)}
            )
        self.stations: dict[str, ChargingStation] = {}
        self.waiting_queue: list[QueueEntry] = []
        self.events: list[dict[str, Any]] = []
        self.queue_wait_times_s: list[float] = []
        self.sync_from_facility()

    def _record_event(self, t: float, kind: str, detail: str, **extra: Any) -> None:
        self.events.append({"t": round(float(t), 3), "kind": kind, "detail": detail, **extra})
        if len(self.events) > 200:
            del self.events[:-200]

    def sync_from_facility(self) -> None:
        """Populate stations from ``charging_station`` assets in ``facility``."""
        assets = list(self.facility.assets_of_type("charging_station"))
        limit = self.config.max_stations
        count = 0
        for asset in assets:
            if asset.parent_node not in self.facility.nodes:
                continue
            if asset.id in self.stations:
                continue
            if limit is not None and count >= limit:
                break
            status = ChargingStationStatus.AVAILABLE if asset.available else ChargingStationStatus.OFFLINE
            self.stations[asset.id] = ChargingStation(
                station_id=asset.id,
                node_id=asset.parent_node,
                status=status,
                charge_rate=self.config.default_charge_rate,
                failure_reason="" if asset.available else "marked unavailable in facility map",
            )
            count += 1

    def register_station(
        self,
        station_id: str,
        node_id: str,
        *,
        charge_rate: float | None = None,
        available: bool = True,
    ) -> ChargingStation:
        if node_id not in self.facility.nodes:
            raise KeyError(f"unknown facility node {node_id!r}")
        if station_id in self.stations:
            raise ValueError(f"charging station {station_id!r} is already registered")
        taken = self.station_for_node(node_id)
        if taken is not None:
            raise ValueError(f"node {node_id!r} already belongs to charging station {taken.station_id!r}")
        if self.config.max_stations is not None and len(self.stations) >= self.config.max_stations:
            raise ValueError(f"charging station limit ({self.config.max_stations}) reached")
        rate = self.config.default_charge_rate if charge_rate is None else float(charge_rate)
        if not math.isfinite(rate) or rate <= 0.0:
            raise ValueError("charge_rate must be finite and > 0")
        station = ChargingStation(
            station_id=station_id,
            node_id=node_id,
            status=ChargingStationStatus.AVAILABLE if available else ChargingStationStatus.OFFLINE,
            charge_rate=rate,
        )
        self.stations[station_id] = station
        return station

    def station_for_node(self, node_id: str) -> ChargingStation | None:
        for st in self.stations.values():
            if st.node_id == node_id:
                return st
        return None

    def healthy_charger_nodes(self) -> list[str]:
        return sorted({st.node_id for st in self.stations.values() if st.is_healthy})

    def has_healthy_stations(self) -> bool:
        return any(st.is_healthy for st in self.stations.values())

    def station_for_robot(self, robot_id: str) -> ChargingStation | None:
        for st in self.stations.values():
            if st.reserved_by == robot_id or st.occupied_by == robot_id:
                return st
        return None

    def select_station(
        self,
        robot_id: str,
        at_node: str,
        battery_soc: float,
        *,
        priority: int = 0,
        blocked_nodes: Mapping[str, str] | set[str] | None = None,
        blocked_edges: Mapping[str, str] | set[str] | None = None,
        allow_busy: bool = False,
    ) -> StationSelection | None:
        """Select the best healthy reachable charging station by weighted score."""
        if at_node not in self.facility.nodes:
            return None
        cfg = self.config
        best: StationSelection | None = None
        for st in sorted(self.stations.values(), key=lambda s: s.station_id):
            if not st.is_healthy or not st.is_compatible(robot_id):
                continue
            if not allow_busy and not st.is_free and st.reserved_by != robot_id:
                continue
            if allow_busy and not st.is_free and len(st.queue) >= cfg.max_queue_per_station:
                continue
            route = self.facility.shortest_path(
                at_node,
                st.node_id,
                blocked_nodes=blocked_nodes or (),
                blocked_edges=blocked_edges or (),
            )
            if route is None:
                continue
            dist_cost = min(4.0, route.duration / max(1e-6, cfg.distance_scale_s))
            queue_cost = float(len(st.queue)) + (0.0 if st.is_free else 1.0)
            batt_bonus = (1.0 - max(0.0, min(1.0, battery_soc))) * cfg.battery_weight
            prio_bonus = max(0, min(10, int(priority))) * 0.03 * cfg.priority_weight
            score = cfg.distance_weight * dist_cost + cfg.queue_weight * queue_cost - batt_bonus - prio_bonus
            cand = StationSelection(
                station=st,
                route=route,
                score=score,
                wait_required=not st.is_free,
            )
            if best is None or (cand.score, cand.route.duration, cand.station.station_id) < (
                best.score, best.route.duration, best.station.station_id
            ):
                best = cand
        return best

    def _record_queue_wait(self, robot_id: str, t: float) -> None:
        for pool in (self.waiting_queue, *(st.queue for st in self.stations.values())):
            for q in pool:
                if q.robot_id == robot_id:
                    self.queue_wait_times_s.append(max(0.0, float(t) - q.enqueued_at))
                    if len(self.queue_wait_times_s) > 200:
                        del self.queue_wait_times_s[:-200]
                    return

    def reserve_station(self, station_id: str, robot_id: str, t: float) -> ChargingStation:
        """Atomically reserve one free station for ``robot_id``."""
        st = self.stations[station_id]
        if not st.is_healthy:
            raise ValueError(f"charging station {station_id!r} is {st.status.value}")
        if not st.is_compatible(robot_id):
            raise ValueError(f"charging station {station_id!r} is incompatible with {robot_id!r}")
        if st.occupied_by is not None and st.occupied_by != robot_id:
            raise ValueError(f"charging station {station_id!r} is occupied by {st.occupied_by!r}")
        if st.reserved_by is not None and st.reserved_by != robot_id:
            raise ValueError(f"charging station {station_id!r} is reserved by {st.reserved_by!r}")
        # Prevent one robot from holding two stations simultaneously.
        existing = self.station_for_robot(robot_id)
        if existing is not None and existing.station_id != station_id:
            self.release_robot(robot_id, t, completed=False)
        self._record_queue_wait(robot_id, t)
        st.status = ChargingStationStatus.RESERVED
        st.reserved_by = robot_id
        st.reserved_at = float(t)
        st.reservation_expires_at = float(t) + self.config.reservation_ttl_s
        self.dequeue_robot(robot_id)
        self._record_event(t, "STATION_RESERVED", f"{robot_id} reserved {station_id}", station_id=station_id, robot_id=robot_id)
        return st

    def mark_occupied(self, station_id: str, robot_id: str, t: float) -> ChargingStation:
        st = self.stations[station_id]
        if not st.is_healthy:
            raise ValueError(f"charging station {station_id!r} is {st.status.value}")
        if st.occupied_by not in (None, robot_id):
            raise ValueError(f"charging station {station_id!r} already occupied by {st.occupied_by!r}")
        st.status = ChargingStationStatus.OCCUPIED
        st.reserved_by = None
        st.reserved_at = None
        st.reservation_expires_at = None
        st.occupied_by = robot_id
        self.dequeue_robot(robot_id)
        self._record_event(t, "STATION_OCCUPIED", f"{robot_id} docked at {station_id}", station_id=station_id, robot_id=robot_id)
        return st

    def release_robot(
        self, robot_id: str, t: float, *, completed: bool = False
    ) -> ChargingStation | None:
        st = self.station_for_robot(robot_id)
        if st is None:
            return None
        st.reserved_by = None
        st.reserved_at = None
        st.reservation_expires_at = None
        st.occupied_by = None
        if completed:
            st.sessions_completed += 1
        if st.is_healthy:
            st.status = ChargingStationStatus.AVAILABLE
        self._record_event(t, "STATION_RELEASED", f"{robot_id} released {st.station_id}", station_id=st.station_id, robot_id=robot_id)
        return st

    def renew_reservation(self, robot_id: str, t: float) -> None:
        """Restart the time limit of the station ``robot_id`` is still driving to."""
        st = self.station_for_robot(robot_id)
        if st is not None and st.reserved_by == robot_id:
            st.reservation_expires_at = float(t) + self.config.reservation_ttl_s

    def expire_reservations(self, t: float) -> list[tuple[str, str]]:
        """Release expired ``RESERVED`` slots whose robots have not docked yet."""
        expired: list[tuple[str, str]] = []
        for st in self.stations.values():
            if (
                st.status is ChargingStationStatus.RESERVED
                and st.reserved_by is not None
                and st.reservation_expires_at is not None
                and t >= st.reservation_expires_at
            ):
                rid = st.reserved_by
                st.reserved_by = None
                st.reserved_at = None
                st.reservation_expires_at = None
                st.status = ChargingStationStatus.AVAILABLE
                expired.append((st.station_id, rid))
                self._record_event(t, "RESERVATION_EXPIRED", f"{rid} reservation expired on {st.station_id}", station_id=st.station_id, robot_id=rid)
        return expired

    def enqueue_robot(
        self,
        robot_id: str,
        t: float,
        battery_soc: float,
        *,
        priority: int = 0,
        critical: bool = False,
        station_id: str | None = None,
    ) -> QueueEntry:
        target_sid = station_id if (station_id is not None and station_id in self.stations) else None
        existing_pool = self.stations[target_sid].queue if target_sid is not None else self.waiting_queue
        for q in existing_pool:
            if q.robot_id == robot_id:
                q.battery_soc = max(0.0, min(1.0, float(battery_soc)))
                q.priority = int(priority)
                q.critical = bool(critical)
                self._sort_queue(existing_pool)
                return q
        self.dequeue_robot(robot_id)
        entry = QueueEntry(
            robot_id=robot_id,
            enqueued_at=float(t),
            battery_soc=max(0.0, min(1.0, float(battery_soc))),
            priority=int(priority),
            critical=bool(critical),
        )
        if target_sid is not None:
            self.stations[target_sid].queue.append(entry)
            self._sort_queue(self.stations[target_sid].queue)
        else:
            self.waiting_queue.append(entry)
            self._sort_queue(self.waiting_queue)
        self._record_event(t, "CHARGING_QUEUED", f"{robot_id} queued (soc={entry.battery_soc:.0%})", robot_id=robot_id, station_id=target_sid or "")
        return entry

    def _sort_queue(self, queue: list[QueueEntry], now: float | None = None) -> None:
        policy = self.config.queue_policy
        ref_t = now if now is not None else max((q.enqueued_at for q in queue), default=0.0)
        starve = self.config.starvation_age_s

        def _starved(q: QueueEntry) -> int:
            return 0 if (starve > 0.0 and (ref_t - q.enqueued_at) >= starve) else 1

        if policy == QueuePolicy.FCFS.value:
            queue.sort(key=lambda q: (0 if q.critical else 1, q.enqueued_at, q.robot_id))
        elif policy == QueuePolicy.LOWEST_BATTERY.value:
            queue.sort(key=lambda q: (0 if q.critical else 1, _starved(q), q.battery_soc, q.enqueued_at, q.robot_id))
        elif policy == QueuePolicy.PRIORITY_AWARE.value:
            queue.sort(key=lambda q: (0 if q.critical else 1, _starved(q), -q.priority, q.enqueued_at, q.robot_id))
        elif policy == QueuePolicy.ENERGY_AWARE.value:
            queue.sort(
                key=lambda q: (
                    0 if q.critical else 1,
                    _starved(q),
                    round(q.battery_soc - 0.05 * q.priority, 4),
                    q.enqueued_at,
                    q.robot_id,
                )
            )
        else:
            # Default 'urgency': critical first, then aged/starving, priority, lowest SoC, FIFO.
            queue.sort(
                key=lambda q: (0 if q.critical else 1, _starved(q), -q.priority, q.battery_soc, q.enqueued_at, q.robot_id)
            )

    def dequeue_robot(self, robot_id: str) -> None:
        self.waiting_queue = [q for q in self.waiting_queue if q.robot_id != robot_id]
        for st in self.stations.values():
            st.queue = [q for q in st.queue if q.robot_id != robot_id]

    def all_queued(self, now: float | None = None) -> list[QueueEntry]:
        items = list(self.waiting_queue)
        for st in self.stations.values():
            items.extend(st.queue)
        self._sort_queue(items, now=now)
        return items

    def set_station_failed(self, station_id: str, t: float, reason: str = "station fault") -> list[str]:
        """Mark station ``FAULTED`` and return displaced/queued robot IDs for re-routing."""
        st = self.stations[station_id]
        affected: list[str] = []
        if st.occupied_by:
            affected.append(st.occupied_by)
        if st.reserved_by:
            affected.append(st.reserved_by)
        queued = list(st.queue)
        st.queue.clear()
        for q in queued:
            affected.append(q.robot_id)
            self.waiting_queue.append(q)
        self._sort_queue(self.waiting_queue)
        st.reserved_by = None
        st.reserved_at = None
        st.reservation_expires_at = None
        st.occupied_by = None
        st.status = ChargingStationStatus.FAULTED
        st.failure_reason = reason
        self._record_event(t, "STATION_FAILED", f"{station_id} faulted: {reason}", station_id=station_id)
        return affected

    def recover_station(self, station_id: str, t: float) -> ChargingStation:
        st = self.stations[station_id]
        if st.is_healthy:
            return st  # nothing to recover; keep its reservation and occupant
        st.status = ChargingStationStatus.AVAILABLE
        st.failure_reason = ""
        st.reserved_by = None
        st.reserved_at = None
        st.reservation_expires_at = None
        st.occupied_by = None
        self._record_event(t, "STATION_RECOVERED", f"{station_id} restored", station_id=station_id)
        return st

    def snapshot(self) -> dict[str, Any]:
        sts = [st.to_dict() for st in sorted(self.stations.values(), key=lambda s: s.station_id)]
        return {
            "config": self.config.to_dict(),
            "summary": {
                "total_stations": len(sts),
                "available_stations": sum(1 for st in self.stations.values() if st.is_free),
                "occupied_stations": sum(1 for st in self.stations.values() if st.status is ChargingStationStatus.OCCUPIED),
                "reserved_stations": sum(1 for st in self.stations.values() if st.status is ChargingStationStatus.RESERVED),
                "faulted_stations": sum(1 for st in self.stations.values() if not st.is_healthy),
                "queued_robots": len(self.all_queued()),
            },
            "stations": sts,
            "waiting_queue": [q.to_dict() for q in self.all_queued()],
            "events": list(self.events[-40:]),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": self.config.to_dict(),
            "stations": {sid: st.to_dict() for sid, st in sorted(self.stations.items())},
            "waiting_queue": [q.to_dict() for q in self.waiting_queue],
            "events": list(self.events[-100:]),
        }

    def load_dict(self, data: Mapping[str, Any] | None) -> None:
        if not data:
            return
        if "config" in data:
            self.config = ChargingSchedulerConfig.from_dict(data.get("config"))
        self.stations.clear()
        for sid, raw in (data.get("stations") or {}).items():
            if isinstance(raw, Mapping):
                self.stations[str(sid)] = ChargingStation.from_dict(raw)
        self.waiting_queue = [QueueEntry.from_dict(q) for q in (data.get("waiting_queue") or [])]
        self.events = list(data.get("events") or [])
