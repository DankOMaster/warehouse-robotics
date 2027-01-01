"""Intelligent inventory replenishment, demand forecasting, and audit engine.

Layers cleanly on top of the repository's existing ``InventoryManager``,
``ReservationLedger``, and ``slotting.optimize_slotting`` without duplicating
catalog CRUD or reservation logic. Tracks damaged and in-transit stock buckets,
computes moving-average demand forecasts with trend detection and error metrics,
generates duplicate-free replenishment and relocation tasks, and runs inventory
consistency audits.
"""
from __future__ import annotations

import enum
import math
import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .facility_model import FacilityMap
from .inventory import InventoryManager
from .inventory_ops import ReservationLedger
from .slotting import optimize_slotting


class ReplenishmentStatus(str, enum.Enum):
    """Lifecycle states for an autonomous replenishment or relocation task."""

    RECOMMENDED = "RECOMMENDED"
    QUEUED = "QUEUED"
    IN_TRANSIT = "IN_TRANSIT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class ReplenishmentConfig:
    """Configurable safety stock, reorder, and forecasting parameters."""

    safety_stock_factor: float = 1.25
    forecast_window: int = 5
    forecast_horizon: int = 3
    urgent_stock_ratio: float = 0.50
    target_fill_ratio: float = 0.85
    default_source_node: str = "drop_1"

    def __post_init__(self) -> None:
        if not math.isfinite(self.safety_stock_factor) or self.safety_stock_factor < 1.0:
            raise ValueError("safety_stock_factor must be finite and >= 1.0")
        if self.forecast_window < 1:
            raise ValueError("forecast_window must be >= 1")
        if self.forecast_horizon < 1:
            raise ValueError("forecast_horizon must be >= 1")
        if not 0.0 < self.urgent_stock_ratio <= 1.0:
            raise ValueError("urgent_stock_ratio must be in (0, 1]")
        if not 0.0 < self.target_fill_ratio <= 1.0:
            raise ValueError("target_fill_ratio must be in (0, 1]")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DemandForecast:
    """Moving-average demand forecast and trend classification for one SKU."""

    sku: str
    window: int
    horizon: int
    avg_demand_per_period: float
    predicted_horizon_demand: float
    trend: str  # RISING | STABLE | FALLING | INSUFFICIENT_DATA
    samples: int
    mae: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DemandForecaster:
    """Deterministic moving-average demand forecaster with trend and MAE metrics."""

    def __init__(self, *, default_window: int = 5, default_horizon: int = 3) -> None:
        self.default_window = max(1, int(default_window))
        self.default_horizon = max(1, int(default_horizon))
        self._history: dict[str, list[float]] = {}

    def record_demand(self, sku: str, quantity: float) -> None:
        sku_u = sku.strip().upper()
        val = float(quantity)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError(f"demand quantity must be finite and >= 0, got {quantity!r}")
        self._history.setdefault(sku_u, []).append(val)

    def forecast(
        self,
        sku: str,
        *,
        window: int | None = None,
        horizon: int | None = None,
    ) -> DemandForecast:
        sku_u = sku.strip().upper()
        w = self.default_window if window is None else max(1, int(window))
        h = self.default_horizon if horizon is None else max(1, int(horizon))
        series = self._history.get(sku_u, [])
        if not series:
            return DemandForecast(
                sku=sku_u,
                window=w,
                horizon=h,
                avg_demand_per_period=0.0,
                predicted_horizon_demand=0.0,
                trend="INSUFFICIENT_DATA",
                samples=0,
                mae=None,
            )
        tail = series[-w:]
        avg = sum(tail) / len(tail)
        # Trend compares first half vs second half of the active window.
        if len(tail) >= 4:
            mid = len(tail) // 2
            first_avg = sum(tail[:mid]) / mid
            second_avg = sum(tail[mid:]) / (len(tail) - mid)
            if first_avg > 1e-6 and second_avg >= first_avg * 1.15:
                trend = "RISING"
            elif first_avg > 1e-6 and second_avg <= first_avg * 0.85:
                trend = "FALLING"
            else:
                trend = "STABLE"
        else:
            trend = "INSUFFICIENT_DATA" if len(series) < 2 else "STABLE"

        # One-step-ahead rolling MAE over available historical points.
        errors: list[float] = []
        for idx in range(1, len(series)):
            prev_win = series[max(0, idx - w) : idx]
            pred = sum(prev_win) / len(prev_win)
            errors.append(abs(series[idx] - pred))
        mae = round(sum(errors) / len(errors), 3) if errors else None

        return DemandForecast(
            sku=sku_u,
            window=w,
            horizon=h,
            avg_demand_per_period=round(avg, 3),
            predicted_horizon_demand=round(avg * h, 2),
            trend=trend,
            samples=len(series),
            mae=mae,
        )

    def forecast_all(self, skus: Sequence[str] | None = None) -> list[DemandForecast]:
        keys = sorted({s.strip().upper() for s in skus}) if skus is not None else sorted(self._history)
        return [self.forecast(s) for s in keys]


@dataclass
class ReplenishmentTask:
    """One autonomous stock replenishment or relocation task."""

    task_id: str
    sku: str
    task_kind: str  # REPLENISH | RELOCATE
    quantity: int
    source_node: str
    target_node: str
    priority: str = "NORMAL"  # LOW | NORMAL | HIGH | URGENT
    status: ReplenishmentStatus = ReplenishmentStatus.QUEUED
    assigned_robot: str | None = None
    created_at: float = 0.0
    updated_at: float = 0.0
    completed_at: float | None = None
    added_quantity: int | None = None
    unplaced_quantity: int = 0
    reason: str = ""
    history: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


class ReplenishmentEngine:
    """Thread-safe autonomous stock replenishment, relocation, and audit coordinator."""

    def __init__(
        self,
        facility: FacilityMap,
        inventory: InventoryManager,
        reservations: ReservationLedger | None = None,
        forecaster: DemandForecaster | None = None,
        config: ReplenishmentConfig | None = None,
    ) -> None:
        self.facility = facility
        self.inventory = inventory
        self.reservations = reservations or ReservationLedger(inventory)
        self.forecaster = forecaster or DemandForecaster(
            default_window=(config.forecast_window if config else 5),
            default_horizon=(config.forecast_horizon if config else 3),
        )
        self.config = config or ReplenishmentConfig()
        self._lock = threading.RLock()
        self.damaged_stock: dict[str, int] = {}
        self.in_transit_stock: dict[str, int] = {}
        self.tasks: dict[str, ReplenishmentTask] = {}
        self._seq = 0
        self.last_audit: dict[str, Any] | None = None

    def mark_damaged(self, sku: str, quantity: int, *, note: str = "damage reported") -> int:
        sku_u = sku.strip().upper()
        if quantity <= 0:
            raise ValueError("damaged quantity must be positive")
        with self._lock:
            item = self.inventory.items.get(sku_u)
            if item is None:
                raise KeyError(f"unknown sku {sku_u!r}")
            self.damaged_stock[sku_u] = self.damaged_stock.get(sku_u, 0) + int(quantity)
            return self.damaged_stock[sku_u]

    def stock_buckets(self, sku: str) -> dict[str, Any]:
        """Return consistent physical, available, reserved, damaged, and in-transit stock."""
        sku_u = sku.strip().upper()
        with self._lock:
            item = self.inventory.items.get(sku_u)
            if item is None:
                raise KeyError(f"unknown sku {sku_u!r}")
            physical = int(item.quantity)
            reserved = int(self.reservations.reserved_for_sku(sku_u))
            damaged = int(self.damaged_stock.get(sku_u, 0))
            in_transit = int(self.in_transit_stock.get(sku_u, 0))
            available = max(0, physical - reserved - damaged)
            return {
                "sku": sku_u,
                "physical_qty": physical,
                "reserved_qty": reserved,
                "damaged_qty": damaged,
                "in_transit_qty": in_transit,
                "available_qty": available,
                "effective_position_qty": available + in_transit,
                "min_threshold": item.min_threshold,
                "max_capacity": item.max_capacity,
                "location_node": item.location_node,
            }

    def _has_open_task(self, sku: str, task_kind: str) -> bool:
        return any(
            t.sku == sku
            and t.task_kind == task_kind
            and t.status in (ReplenishmentStatus.QUEUED, ReplenishmentStatus.IN_TRANSIT)
            for t in self.tasks.values()
        )

    def _source_node(self) -> str:
        if self.config.default_source_node in self.facility.nodes:
            return self.config.default_source_node
        drops = [a.parent_node for a in self.facility.assets_of_type("drop_station") if a.parent_node in self.facility.nodes]
        if drops:
            return drops[0]
        return sorted(self.facility.nodes)[0]

    def evaluate_replenishment(
        self,
        *,
        t: float = 0.0,
        create_tasks: bool = True,
    ) -> list[ReplenishmentTask]:
        """Detect low/projected-short SKUs and create duplicate-free replenishment tasks."""
        cfg = self.config
        created: list[ReplenishmentTask] = []
        src = self._source_node()
        with self._lock:
            for sku in sorted(self.inventory.items):
                item = self.inventory.items[sku]
                buckets = self.stock_buckets(sku)
                fc = self.forecaster.forecast(sku)
                safety = math.ceil(item.min_threshold * cfg.safety_stock_factor)
                reorder_point = max(item.min_threshold, safety + math.ceil(fc.predicted_horizon_demand * 0.5))
                effective = buckets["effective_position_qty"]
                if effective > reorder_point:
                    continue
                if self._has_open_task(sku, "REPLENISH"):
                    continue
                target_level = max(
                    reorder_point,
                    int(math.floor(item.max_capacity * cfg.target_fill_ratio)),
                )
                free_cap = max(0, item.max_capacity - buckets["physical_qty"] - buckets["in_transit_qty"])
                qty = min(max(0, target_level - effective), free_cap)
                if qty <= 0:
                    continue
                ratio = buckets["available_qty"] / max(1, item.min_threshold)
                if buckets["available_qty"] == 0 or ratio <= cfg.urgent_stock_ratio:
                    prio = "URGENT"
                elif fc.trend == "RISING":
                    prio = "HIGH"
                else:
                    prio = "NORMAL"

                self._seq += 1
                task = ReplenishmentTask(
                    task_id=f"RPL-{self._seq:04d}",
                    sku=sku,
                    task_kind="REPLENISH",
                    quantity=qty,
                    source_node=src,
                    target_node=item.location_node,
                    priority=prio,
                    status=ReplenishmentStatus.QUEUED if create_tasks else ReplenishmentStatus.RECOMMENDED,
                    created_at=round(t, 2),
                    updated_at=round(t, 2),
                    reason=(
                        f"effective={effective} <= reorder_point={reorder_point} "
                        f"(available={buckets['available_qty']}, forecast={fc.predicted_horizon_demand:.1f}, trend={fc.trend})"
                    ),
                    history=[f"t={t:.1f}s: created {prio} replenishment for {qty}x {sku}"],
                )
                # Drop stale RECOMMENDED placeholders for this SKU so repeated previews/creation don't accumulate.
                stale_ids = [
                    tid for tid, existing in self.tasks.items()
                    if existing.sku == sku
                    and existing.task_kind == "REPLENISH"
                    and existing.status == ReplenishmentStatus.RECOMMENDED
                ]
                for tid in stale_ids:
                    del self.tasks[tid]
                self.tasks[task.task_id] = task
                if create_tasks:
                    self.in_transit_stock[sku] = self.in_transit_stock.get(sku, 0) + qty
                created.append(task)
        return created

    def assign_task(self, task_id: str, robot_id: str, t: float) -> ReplenishmentTask:
        with self._lock:
            task = self.tasks[task_id]
            if task.status not in (ReplenishmentStatus.QUEUED, ReplenishmentStatus.RECOMMENDED):
                raise ValueError(f"task {task_id!r} cannot be assigned from {task.status.value}")
            if task.status == ReplenishmentStatus.RECOMMENDED and task.task_kind == "REPLENISH":
                self.in_transit_stock[task.sku] = self.in_transit_stock.get(task.sku, 0) + task.quantity
            task.assigned_robot = robot_id
            task.status = ReplenishmentStatus.IN_TRANSIT
            task.updated_at = round(t, 2)
            task.history.append(f"t={t:.1f}s: assigned to {robot_id}")
            return task

    def complete_task(self, task_id: str, t: float) -> ReplenishmentTask:
        """Complete a replenishment/relocation task and update inventory atomically."""
        with self._lock:
            task = self.tasks[task_id]
            if task.status == ReplenishmentStatus.COMPLETED:
                return task  # idempotent
            if task.status != ReplenishmentStatus.IN_TRANSIT:
                raise ValueError(f"task {task_id!r} must be IN_TRANSIT to complete (got {task.status.value})")
            if task.task_kind == "REPLENISH":
                self.in_transit_stock[task.sku] = max(0, self.in_transit_stock.get(task.sku, 0) - task.quantity)
                res = self.inventory.replenish(
                    task.sku,
                    task.quantity,
                    note=f"autonomous replenishment {task.task_id}",
                )
                added = int(res.get("added", task.quantity))
                task.added_quantity = added
                task.unplaced_quantity = max(0, task.quantity - added)
            elif task.task_kind == "RELOCATE":
                item = self.inventory.items[task.sku]
                item.location_node = task.target_node
            task.status = ReplenishmentStatus.COMPLETED
            task.updated_at = round(t, 2)
            task.completed_at = round(t, 2)
            detail = f"t={t:.1f}s: completed by {task.assigned_robot or 'system'}"
            if task.unplaced_quantity:
                detail += f" (added={task.added_quantity}, unplaced={task.unplaced_quantity})"
            task.history.append(detail)
            return task

    def fail_task(self, task_id: str, t: float, reason: str = "robot unavailable") -> ReplenishmentTask:
        """Fail a task cleanly without corrupting physical stock."""
        with self._lock:
            task = self.tasks[task_id]
            if task.status in (ReplenishmentStatus.COMPLETED, ReplenishmentStatus.CANCELLED):
                return task
            if (
                task.task_kind == "REPLENISH"
                and task.status in (ReplenishmentStatus.QUEUED, ReplenishmentStatus.IN_TRANSIT)
            ):
                self.in_transit_stock[task.sku] = max(0, self.in_transit_stock.get(task.sku, 0) - task.quantity)
            task.status = ReplenishmentStatus.FAILED
            task.assigned_robot = None
            task.updated_at = round(t, 2)
            task.history.append(f"t={t:.1f}s: failed ({reason})")
            return task

    def reassign_task(self, task_id: str, new_robot_id: str, t: float, reason: str = "reassigned") -> ReplenishmentTask:
        with self._lock:
            task = self.tasks[task_id]
            if task.status not in (ReplenishmentStatus.QUEUED, ReplenishmentStatus.IN_TRANSIT):
                raise ValueError(f"task {task_id!r} cannot be reassigned from {task.status.value}")
            old = task.assigned_robot
            task.assigned_robot = new_robot_id
            task.status = ReplenishmentStatus.IN_TRANSIT
            task.updated_at = round(t, 2)
            task.history.append(f"t={t:.1f}s: reassigned {old} -> {new_robot_id} ({reason})")
            return task

    def recommend_relocations(self, *, extra_demand: Mapping[str, int] | None = None) -> dict[str, Any]:
        """Reuse ``slotting.optimize_slotting`` to propose safe relocation tasks."""
        report = optimize_slotting(self.facility, self.inventory, extra_demand=dict(extra_demand or {}))
        recs = report.get("recommendations", [])
        reloc_tasks: list[dict[str, Any]] = []
        for rec in recs:
            sku = str(rec["sku"])
            if rec.get("from_node") == rec.get("to_node"):
                continue
            reloc_tasks.append(
                {
                    "sku": sku,
                    "from_node": rec["from_node"],
                    "to_node": rec["to_node"],
                    "abc_class": rec.get("abc_class", "C"),
                    "distance_saving_m": rec.get("distance_saving_m", 0.0),
                }
            )
        return {
            "distance_reduction_pct": report.get("distance_reduction_pct", 0.0),
            "relocations": reloc_tasks,
            "total_recommendations": len(reloc_tasks),
        }

    def run_audit(self, physical_counts: Mapping[str, int], *, t: float = 0.0) -> dict[str, Any]:
        """Compare physical counts to book quantities and report inventory accuracy."""
        discrepancies: list[dict[str, Any]] = []
        checked = 0
        matched = 0
        with self._lock:
            for sku, counted in sorted(physical_counts.items()):
                sku_u = sku.strip().upper()
                item = self.inventory.items.get(sku_u)
                if item is None:
                    discrepancies.append({"sku": sku_u, "kind": "UNKNOWN_SKU", "counted": int(counted), "book": None, "delta": None})
                    continue
                checked += 1
                book = int(item.quantity)
                delta = int(counted) - book
                if delta == 0:
                    matched += 1
                else:
                    discrepancies.append(
                        {
                            "sku": sku_u,
                            "kind": "SHORTAGE" if delta < 0 else "SURPLUS",
                            "counted": int(counted),
                            "book": book,
                            "delta": delta,
                            "location_node": item.location_node,
                        }
                    )
            accuracy = round((matched / checked) * 100.0, 2) if checked > 0 else 100.0
            result = {
                "timestamp": round(t, 2),
                "checked_skus": checked,
                "matched_skus": matched,
                "discrepancy_count": len(discrepancies),
                "inventory_accuracy_pct": accuracy,
                "discrepancies": discrepancies,
            }
            self.last_audit = result
            return result

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            buckets = [self.stock_buckets(s) for s in sorted(self.inventory.items)]
            open_tasks = [
                t.to_dict()
                for t in self.tasks.values()
                if t.status in (ReplenishmentStatus.RECOMMENDED, ReplenishmentStatus.QUEUED, ReplenishmentStatus.IN_TRANSIT)
            ]
            done_tasks = [t for t in self.tasks.values() if t.status == ReplenishmentStatus.COMPLETED]
            failed_tasks = [t for t in self.tasks.values() if t.status == ReplenishmentStatus.FAILED]
            total_cap = sum(b["max_capacity"] for b in buckets)
            total_phys = sum(b["physical_qty"] for b in buckets)
            return {
                "config": self.config.to_dict(),
                "summary": {
                    "sku_count": len(buckets),
                    "low_stock_count": sum(1 for b in buckets if b["available_qty"] <= b["min_threshold"]),
                    "open_replenishment_tasks": len(open_tasks),
                    "completed_replenishment_tasks": len(done_tasks),
                    "failed_replenishment_tasks": len(failed_tasks),
                    "storage_utilization_pct": round((total_phys / total_cap * 100.0), 1) if total_cap > 0 else 0.0,
                    "last_audit_accuracy_pct": None if self.last_audit is None else self.last_audit["inventory_accuracy_pct"],
                },
                "buckets": buckets,
                "open_tasks": open_tasks,
                "forecasts": [f.to_dict() for f in self.forecaster.forecast_all(list(self.inventory.items))],
                "last_audit": self.last_audit,
            }
