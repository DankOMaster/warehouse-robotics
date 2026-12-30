#!/usr/bin/env python3
"""Simulated packing stations integrated with the warehouse facility model.

Each ``drop_station`` asset on the active facility map hosts a packing station
with configurable concurrent capacity, per-unit packing duration, priority arrival
queue, barcode/order verification, availability toggling (for failover recovery),
and live utilization metrics.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from typing import Any

from .facility_model import FacilityMap


@dataclass
class PackingJob:
    """One inbound delivery awaiting verification and packing at a station."""

    job_id: str
    customer_order_id: str
    task_id: str
    station_id: str
    sku: str
    expected_quantity: int
    barcode_expected: str
    barcode_scanned: str
    priority: int
    queued_at: float
    pack_duration_s: float
    remaining_s: float
    status: str = "QUEUED"  # QUEUED | PACKING | VERIFIED | FAILED
    started_at: float | None = None
    completed_at: float | None = None
    verified_ok: bool = False
    failure_reason: str = ""
    rerouted_from: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PackingStation:
    """One simulated outbound packing station."""

    station_id: str
    node_id: str
    capacity: int = 2
    pack_time_per_unit_s: float = 2.0
    available: bool = True
    queue: list[PackingJob] = field(default_factory=list)
    active: list[PackingJob] = field(default_factory=list)
    completed_count: int = 0
    failed_count: int = 0
    busy_time_s: float = 0.0
    total_wait_s: float = 0.0
    total_pack_s: float = 0.0
    downtime_s: float = 0.0

    def to_dict(self, sim_time: float) -> dict[str, Any]:
        horizon = max(1.0, sim_time)
        util_pct = round(min(100.0, (self.busy_time_s / (horizon * max(1, self.capacity))) * 100.0), 1)
        processed = self.completed_count + self.failed_count
        return {
            "station_id": self.station_id,
            "node_id": self.node_id,
            "capacity": self.capacity,
            "pack_time_per_unit_s": self.pack_time_per_unit_s,
            "available": self.available,
            "queue_depth": len(self.queue),
            "active_count": len(self.active),
            "completed_count": self.completed_count,
            "failed_count": self.failed_count,
            "utilization_pct": util_pct,
            "avg_wait_s": round(self.total_wait_s / processed, 2) if processed else 0.0,
            "avg_pack_s": round(self.total_pack_s / self.completed_count, 2) if self.completed_count else 0.0,
            "downtime_s": round(self.downtime_s, 2),
            "queue": [j.to_dict() for j in self.queue[:12]],
            "active": [j.to_dict() for j in self.active],
        }


class PackingStationManager:
    """Thread-safe queue, verification, failover, and metrics manager for packing stations."""

    def __init__(
        self,
        facility: FacilityMap,
        *,
        default_capacity: int = 2,
        pack_time_per_unit_s: float = 2.0,
    ) -> None:
        self._lock = threading.RLock()
        self.facility = facility
        self.default_capacity = max(1, int(default_capacity))
        self.pack_time_per_unit_s = max(0.5, float(pack_time_per_unit_s))
        self.stations: dict[str, PackingStation] = {}
        self.node_to_station: dict[str, str] = {}
        self.completed_jobs: list[PackingJob] = []
        self._jobs_by_task: dict[str, PackingJob] = {}
        self._seq = 0
        self._build_from_facility(facility)

    def _build_from_facility(self, facility: FacilityMap) -> None:
        self.stations.clear()
        self.node_to_station.clear()
        drop_assets = [
            a for a in sorted(facility.assets_of_type("drop_station"), key=lambda x: x.parent_node)
            if a.parent_node in facility.nodes
        ]
        if drop_assets:
            for asset in drop_assets:
                st = PackingStation(
                    station_id=asset.id,
                    node_id=asset.parent_node,
                    capacity=self.default_capacity,
                    pack_time_per_unit_s=self.pack_time_per_unit_s,
                )
                self.stations[st.station_id] = st
                self.node_to_station[st.node_id] = st.station_id
        else:
            fallback_nodes = sorted(facility.nodes)[-2:]
            for idx, nid in enumerate(fallback_nodes, start=1):
                sid = f"pack_station_{idx}"
                st = PackingStation(
                    station_id=sid,
                    node_id=nid,
                    capacity=self.default_capacity,
                    pack_time_per_unit_s=self.pack_time_per_unit_s,
                )
                self.stations[sid] = st
                self.node_to_station[nid] = sid

    def resolve_station_for_node(self, node_id: str) -> PackingStation | None:
        sid = self.node_to_station.get(node_id)
        if sid is not None:
            return self.stations.get(sid)
        return None

    def select_failover_station(self, origin_node: str, exclude_station: str = "") -> PackingStation | None:
        """Choose the healthiest available station (lowest load, then shortest graph distance)."""
        with self._lock:
            candidates: list[tuple[int, float, str, PackingStation]] = []
            for st in self.stations.values():
                if not st.available or st.station_id == exclude_station:
                    continue
                load = len(st.active) + len(st.queue)
                route = self.facility.shortest_path(origin_node, st.node_id) if origin_node in self.facility.nodes else None
                dist = route.length if route is not None else float("inf")
                candidates.append((load, dist, st.station_id, st))
            if not candidates:
                return None
            candidates.sort(key=lambda item: (item[0], item[1], item[2]))
            return candidates[0][3]

    def enqueue_delivery(
        self,
        *,
        customer_order_id: str,
        task_id: str,
        target_node: str,
        sku: str,
        quantity: int,
        barcode_expected: str,
        barcode_scanned: str,
        priority: int,
        sim_time: float,
    ) -> tuple[PackingJob, str]:
        """Enqueue a delivered order item; returns ``(job, failover_from_station_id)``.

        Idempotent per ``task_id`` so duplicate arrival events cannot queue twice.
        """
        with self._lock:
            existing = self._jobs_by_task.get(task_id)
            if existing is not None:
                return existing, existing.rerouted_from

            preferred = self.resolve_station_for_node(target_node)
            if preferred is None:
                preferred = next(iter(self.stations.values()), None)
            if preferred is None:
                raise ValueError("no packing stations configured on facility")

            rerouted_from = ""
            chosen = preferred
            if not preferred.available:
                alt = self.select_failover_station(target_node, exclude_station=preferred.station_id)
                if alt is not None:
                    chosen = alt
                    rerouted_from = preferred.station_id

            self._seq += 1
            qty = max(1, int(quantity))
            dur = round(self.pack_time_per_unit_s * qty, 2)
            job = PackingJob(
                job_id=f"PK-{self._seq:05d}",
                customer_order_id=customer_order_id,
                task_id=task_id,
                station_id=chosen.station_id,
                sku=sku,
                expected_quantity=qty,
                barcode_expected=barcode_expected,
                barcode_scanned=barcode_scanned,
                priority=int(priority),
                queued_at=round(sim_time, 3),
                pack_duration_s=dur,
                remaining_s=dur,
                status="QUEUED",
                rerouted_from=rerouted_from,
            )
            chosen.queue.append(job)
            chosen.queue.sort(key=lambda j: (-j.priority, j.queued_at, j.job_id))
            self._jobs_by_task[task_id] = job
            return job, rerouted_from

    def set_station_available(
        self,
        station_id: str,
        available: bool,
        sim_time: float,
    ) -> dict[str, Any]:
        """Toggle a packing station online/offline and reroute queued jobs if offline."""
        with self._lock:
            st = self.stations.get(station_id)
            if st is None:
                raise KeyError(f"unknown packing station {station_id!r}")
            st.available = bool(available)
            rerouted: list[dict[str, str]] = []
            if not st.available and st.queue:
                remaining: list[PackingJob] = []
                for job in st.queue:
                    alt = self.select_failover_station(st.node_id, exclude_station=st.station_id)
                    if alt is None:
                        remaining.append(job)
                        continue
                    job.rerouted_from = st.station_id
                    job.station_id = alt.station_id
                    alt.queue.append(job)
                    alt.queue.sort(key=lambda j: (-j.priority, j.queued_at, j.job_id))
                    rerouted.append(
                        {"job_id": job.job_id, "from": st.station_id, "to": alt.station_id}
                    )
                st.queue = remaining
            return {
                "station": st.to_dict(sim_time),
                "rerouted_jobs": rerouted,
            }

    def step(self, dt: float, sim_time: float) -> list[PackingJob]:
        """Advance station timers and return jobs finished (verified or failed) this tick."""
        finished: list[PackingJob] = []
        if dt <= 0:
            return finished
        with self._lock:
            for st in self.stations.values():
                if not st.available:
                    st.downtime_s += dt
                    continue
                # Promote queued jobs up to capacity.
                while len(st.active) < st.capacity and st.queue:
                    job = st.queue.pop(0)
                    job.status = "PACKING"
                    job.started_at = round(sim_time, 3)
                    st.total_wait_s += max(0.0, sim_time - job.queued_at)
                    st.active.append(job)

                if st.active:
                    st.busy_time_s += dt * len(st.active)

                still_active: list[PackingJob] = []
                for job in st.active:
                    job.remaining_s = max(0.0, job.remaining_s - dt)
                    if job.remaining_s <= 1e-6:
                        job.completed_at = round(sim_time, 3)
                        if (
                            job.barcode_expected
                            and job.barcode_scanned
                            and job.barcode_expected.strip().upper()
                            != job.barcode_scanned.strip().upper()
                        ):
                            job.status = "FAILED"
                            job.verified_ok = False
                            job.failure_reason = (
                                f"barcode mismatch: expected {job.barcode_expected}, got {job.barcode_scanned}"
                            )
                            st.failed_count += 1
                        else:
                            job.status = "VERIFIED"
                            job.verified_ok = True
                            st.completed_count += 1
                            st.total_pack_s += job.pack_duration_s
                        self.completed_jobs.append(job)
                        if len(self.completed_jobs) > 300:
                            self.completed_jobs = self.completed_jobs[-300:]
                        finished.append(job)
                    else:
                        still_active.append(job)
                st.active = still_active
        return finished

    def snapshot(self, sim_time: float) -> dict[str, Any]:
        with self._lock:
            rows = [st.to_dict(sim_time) for st in sorted(self.stations.values(), key=lambda s: s.node_id)]
            total_cap = sum(s["capacity"] for s in rows)
            horizon = max(1.0, sim_time)
            busy_sum = sum(st.busy_time_s for st in self.stations.values())
            fleet_util = round(min(100.0, (busy_sum / (horizon * max(1, total_cap))) * 100.0), 1)
            return {
                "station_count": len(rows),
                "online_count": sum(1 for r in rows if r["available"]),
                "total_queue_depth": sum(r["queue_depth"] for r in rows),
                "total_active": sum(r["active_count"] for r in rows),
                "total_completed": sum(r["completed_count"] for r in rows),
                "total_failed": sum(r["failed_count"] for r in rows),
                "utilization_pct": fleet_util,
                "stations": rows,
            }

    def reset(self) -> None:
        with self._lock:
            self.completed_jobs.clear()
            self._jobs_by_task.clear()
            self._seq = 0
            self._build_from_facility(self.facility)
