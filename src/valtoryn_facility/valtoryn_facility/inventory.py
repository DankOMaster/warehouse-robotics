#!/usr/bin/env python3
"""Inventory engine for the 3D fleet view.

Provides:
  - SKU catalog with rack/shelf locations, barcodes, unit weights, thresholds
  - Search & low-stock alerts
  - Replenishment & manual SKU creation
  - Pickup/delivery verification tied to robot orders
  - Immutable stock movement ledger
  - Optional stdlib SQLite persistence
"""
from __future__ import annotations

import math
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class DuplicateSkuError(ValueError):
    """Raised when a SKU that is already in the inventory is registered again."""


@dataclass
class InventoryItem:
    sku: str
    name: str
    category: str
    location_node: str
    shelf_code: str
    quantity: int
    min_threshold: int
    max_capacity: int
    unit_weight_kg: float
    barcode: str
    updated_at: float = 0.0

    @property
    def low_stock(self) -> bool:
        return self.quantity <= self.min_threshold

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["low_stock"] = self.low_stock
        d["utilization_pct"] = (
            round(min(100.0, (self.quantity / self.max_capacity) * 100.0), 1)
            if self.max_capacity > 0
            else 0.0
        )
        return d


@dataclass
class StockMovement:
    movement_id: str
    timestamp: float
    sku: str
    movement_type: str  # PICK | DELIVER | REPLENISH | ADD | ADJUST | VERIFY_PICK | VERIFY_DELIVER
    delta: int
    quantity_after: int
    robot_id: str = ""
    order_id: str = ""
    location_node: str = ""
    barcode_scanned: str = ""
    verified: bool = True
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_catalog_for_nodes(available_nodes: set[str]) -> list[InventoryItem]:
    """Build a realistic default SKU catalog mapped onto the active facility."""
    def _pick(*candidates: str) -> str:
        for c in candidates:
            if c in available_nodes:
                return c
        return sorted(available_nodes)[0] if available_nodes else "pick_1"

    p1 = _pick("pick_1")
    p2 = _pick("pick_2", p1)
    p3 = _pick("pick_3", p1)
    p4 = _pick("pick_4", p2)
    bm = _pick("b_mid", "aisle_n_mid", p1)
    cm = _pick("c_mid", "aisle_s_mid", p2)
    now = round(time.time(), 3)

    return [
        InventoryItem("SKU-101", "LiDAR Sensor Module", "Electronics", p1, "Shelf A1", 42, 12, 80, 1.4, "BC-101-LIDAR", now),
        InventoryItem("SKU-102", "Package 102 — Servo Drive Kit", "Robotics Parts", p1, "Shelf A2", 18, 10, 60, 4.8, "BC-102-SERVO", now),
        InventoryItem("SKU-103", "48V LiFePO4 Battery Pack", "Power Systems", p2, "Shelf B1", 9, 10, 40, 14.5, "BC-103-BATT", now),
        InventoryItem("SKU-104", "Industrial Wheel Hub", "Hardware", p2, "Shelf B2", 64, 15, 100, 6.2, "BC-104-WHEEL", now),
        InventoryItem("SKU-105", "Edge AI Compute Box", "Electronics", p3, "Shelf C1", 7, 8, 35, 2.3, "BC-105-EDGE", now),
        InventoryItem("SKU-106", "Safety Scanner Array", "Safety", p3, "Shelf C2", 26, 8, 50, 3.1, "BC-106-SCAN", now),
        InventoryItem("SKU-107", "Pallet Stretch Wrap Case", "Packaging", p4, "Shelf D1", 85, 20, 120, 8.0, "BC-107-WRAP", now),
        InventoryItem("SKU-108", "Pneumatic Gripper Set", "Robotics Parts", p4, "Shelf D2", 14, 10, 50, 5.4, "BC-108-GRIP", now),
        InventoryItem("SKU-109", "Optical Encoder Pair", "Electronics", bm, "Shelf E1", 53, 12, 90, 0.8, "BC-109-ENC", now),
        InventoryItem("SKU-110", "Heavy-Duty Steel Bracket", "Hardware", bm, "Shelf E2", 110, 25, 160, 3.7, "BC-110-BRKT", now),
        InventoryItem("SKU-111", "Thermal Barcode Printer", "Operations", cm, "Shelf F1", 6, 8, 25, 4.1, "BC-111-PRNT", now),
        InventoryItem("SKU-112", "CAN Bus Cable Harness", "Electronics", cm, "Shelf F2", 74, 18, 120, 1.2, "BC-112-CAN", now),
    ]


class InventoryManager:
    """Thread-safe inventory engine with optional SQLite persistence."""

    def __init__(
        self,
        available_nodes: set[str] | None = None,
        db_path: Path | str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._db_path = str(db_path) if db_path else None
        self._conn: sqlite3.Connection | None = None
        self.items: dict[str, InventoryItem] = {}
        self.movements: list[StockMovement] = []
        self._mov_seq = 0
        self._verified_pickups: dict[str, str] = {}
        self._verified_deliveries: dict[str, str] = {}

        if self._db_path:
            self._init_db()
        if not self.items:
            for item in default_catalog_for_nodes(available_nodes or {"pick_1", "pick_2"}):
                self.items[item.sku] = item
                self._persist_item(item)

    def _init_db(self) -> None:
        assert self._db_path is not None
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory_items (
                sku TEXT PRIMARY KEY,
                name TEXT, category TEXT, location_node TEXT, shelf_code TEXT,
                quantity INTEGER, min_threshold INTEGER, max_capacity INTEGER,
                unit_weight_kg REAL, barcode TEXT, updated_at REAL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory_movements (
                movement_id TEXT PRIMARY KEY,
                timestamp REAL, sku TEXT, movement_type TEXT,
                delta INTEGER, quantity_after INTEGER, robot_id TEXT,
                order_id TEXT, location_node TEXT, barcode_scanned TEXT,
                verified INTEGER, note TEXT
            )
            """
        )
        self._conn.commit()
        for row in self._conn.execute("SELECT * FROM inventory_items").fetchall():
            item = InventoryItem(*row)
            self.items[item.sku] = item
        for row in self._conn.execute(
            "SELECT * FROM inventory_movements ORDER BY timestamp DESC LIMIT 200"
        ).fetchall():
            self.movements.append(
                StockMovement(
                    movement_id=row[0],
                    timestamp=row[1],
                    sku=row[2],
                    movement_type=row[3],
                    delta=row[4],
                    quantity_after=row[5],
                    robot_id=row[6],
                    order_id=row[7],
                    location_node=row[8],
                    barcode_scanned=row[9],
                    verified=bool(row[10]),
                    note=row[11],
                )
            )
        self.movements.reverse()
        self._mov_seq = len(self.movements)

    def _persist_item(self, item: InventoryItem) -> None:
        if self._conn is None:
            return
        self._conn.execute(
            """
            INSERT OR REPLACE INTO inventory_items
            (sku, name, category, location_node, shelf_code, quantity, min_threshold,
             max_capacity, unit_weight_kg, barcode, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.sku, item.name, item.category, item.location_node, item.shelf_code,
                item.quantity, item.min_threshold, item.max_capacity,
                item.unit_weight_kg, item.barcode, item.updated_at,
            ),
        )
        self._conn.commit()

    def _record_movement(self, mov: StockMovement) -> None:
        self.movements.append(mov)
        if len(self.movements) > 500:
            self.movements = self.movements[-500:]
        if self._conn is not None:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO inventory_movements
                (movement_id, timestamp, sku, movement_type, delta, quantity_after,
                 robot_id, order_id, location_node, barcode_scanned, verified, note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mov.movement_id, mov.timestamp, mov.sku, mov.movement_type,
                    mov.delta, mov.quantity_after, mov.robot_id, mov.order_id,
                    mov.location_node, mov.barcode_scanned, int(mov.verified), mov.note,
                ),
            )
            self._conn.commit()

    def _next_mov_id(self) -> str:
        self._mov_seq += 1
        return f"MOV-{self._mov_seq:05d}"

    def list_items(
        self,
        *,
        search: str = "",
        category: str = "",
        low_stock_only: bool = False,
    ) -> list[dict[str, Any]]:
        q = search.strip().lower()
        cat = category.strip().lower()
        with self._lock:
            out: list[dict[str, Any]] = []
            for item in sorted(self.items.values(), key=lambda i: i.sku):
                if low_stock_only and not item.low_stock:
                    continue
                if cat and item.category.lower() != cat:
                    continue
                if q and not (
                    q in item.sku.lower()
                    or q in item.name.lower()
                    or q in item.shelf_code.lower()
                    or q in item.location_node.lower()
                    or q in item.barcode.lower()
                ):
                    continue
                out.append(item.to_dict())
            return out

    def find_by_node(self, node_id: str) -> InventoryItem | None:
        with self._lock:
            matches = [i for i in self.items.values() if i.location_node == node_id and i.quantity > 0]
            if not matches:
                matches = [i for i in self.items.values() if i.location_node == node_id]
            return sorted(matches, key=lambda i: i.sku)[0] if matches else None

    def find_by_query(self, text: str) -> InventoryItem | None:
        q = text.strip().lower()
        with self._lock:
            for item in self.items.values():
                if (
                    item.sku.lower() == q
                    or item.barcode.lower() == q
                    or q in item.sku.lower()
                    or q in item.name.lower()
                    or q in item.shelf_code.lower()
                ):
                    return item
            return None

    def add_item(
        self,
        *,
        sku: str,
        name: str,
        category: str = "General",
        location_node: str = "pick_1",
        shelf_code: str = "Shelf A1",
        quantity: int | None = None,
        min_threshold: int | None = None,
        max_capacity: int = 100,
        unit_weight_kg: float = 2.5,
        barcode: str | None = None,
        timestamp: float | None = None,
    ) -> dict[str, Any]:
        sku_clean = sku.strip().upper()
        if not sku_clean:
            raise ValueError("SKU is required")
        max_cap = int(max_capacity)
        if max_cap < 1:
            raise ValueError("max_capacity must be at least 1")
        qty = min(20, max_cap) if quantity is None else int(quantity)
        if qty < 0:
            raise ValueError("quantity must be non-negative")
        if qty > max_cap:
            raise ValueError("quantity must not exceed max_capacity")
        threshold = min(8, max_cap - 1) if min_threshold is None else int(min_threshold)
        if threshold < 0:
            raise ValueError("min_threshold must be non-negative")
        if threshold >= max_cap:
            raise ValueError("min_threshold must be less than max_capacity")
        weight = float(unit_weight_kg)
        if not math.isfinite(weight) or weight <= 0:
            raise ValueError("unit_weight_kg must be greater than 0")
        ts = round(time.time() if timestamp is None else timestamp, 3)
        with self._lock:
            if sku_clean in self.items:
                raise DuplicateSkuError(
                    f"SKU {sku_clean!r} already exists; use replenish to change its quantity"
                )
            if barcode is not None:
                bc = barcode.strip().upper()
                if not bc:
                    raise ValueError("barcode must be a non-empty string")
            else:
                bc = f"BC-{sku_clean.replace('SKU-', '')}"
            for existing in self.items.values():
                if existing.sku != sku_clean and existing.barcode.strip().upper() == bc:
                    raise ValueError(f"barcode {bc!r} is already used by SKU {existing.sku}")
            item = InventoryItem(
                sku=sku_clean,
                name=name.strip() or sku_clean,
                category=category.strip() or "General",
                location_node=location_node.strip(),
                shelf_code=shelf_code.strip() or location_node.strip(),
                quantity=qty,
                min_threshold=threshold,
                max_capacity=max_cap,
                unit_weight_kg=weight,
                barcode=bc,
                updated_at=ts,
            )
            self.items[sku_clean] = item
            self._persist_item(item)
            self._record_movement(
                StockMovement(
                    movement_id=self._next_mov_id(),
                    timestamp=ts,
                    sku=sku_clean,
                    movement_type="ADD",
                    delta=item.quantity,
                    quantity_after=item.quantity,
                    location_node=item.location_node,
                    barcode_scanned=item.barcode,
                    verified=True,
                    note=f"Registered SKU {sku_clean}",
                )
            )
            return item.to_dict()

    def replenish(
        self,
        sku: str,
        quantity: int,
        *,
        timestamp: float | None = None,
        note: str = "Manual replenishment",
    ) -> dict[str, Any]:
        if quantity <= 0:
            raise ValueError("replenish quantity must be positive")
        ts = round(time.time() if timestamp is None else timestamp, 3)
        with self._lock:
            item = self.items.get(sku.strip().upper())
            if item is None:
                raise KeyError(f"unknown SKU {sku!r}")
            added = min(int(quantity), max(0, item.max_capacity - item.quantity))
            item.quantity += added
            item.updated_at = ts
            self._persist_item(item)
            mov = StockMovement(
                movement_id=self._next_mov_id(),
                timestamp=ts,
                sku=item.sku,
                movement_type="REPLENISH",
                delta=added,
                quantity_after=item.quantity,
                location_node=item.location_node,
                barcode_scanned=item.barcode,
                verified=True,
                note=note,
            )
            self._record_movement(mov)
            return {"item": item.to_dict(), "movement": mov.to_dict(), "added": added}

    def record_pickup_verification(
        self,
        *,
        order_id: str,
        robot_id: str,
        pickup_node: str,
        sku: str | None = None,
        quantity: int = 1,
        timestamp: float = 0.0,
    ) -> StockMovement | None:
        """Deduct picked stock and record barcode verification (idempotent per order)."""
        with self._lock:
            if order_id in self._verified_pickups:
                return None
            item = self.items.get(sku.upper()) if sku else self.find_by_node(pickup_node)
            if item is None:
                return None
            qty = max(1, int(quantity))
            delta = -min(qty, item.quantity) if item.quantity > 0 else 0
            item.quantity = max(0, item.quantity + delta)
            item.updated_at = round(timestamp, 3)
            self._persist_item(item)
            self._verified_pickups[order_id] = item.sku
            mov = StockMovement(
                movement_id=self._next_mov_id(),
                timestamp=round(timestamp, 3),
                sku=item.sku,
                movement_type="VERIFY_PICK",
                delta=delta,
                quantity_after=item.quantity,
                robot_id=robot_id,
                order_id=order_id,
                location_node=pickup_node,
                barcode_scanned=item.barcode,
                verified=True,
                note=f"Barcode {item.barcode} verified at {pickup_node}",
            )
            self._record_movement(mov)
            return mov

    def record_delivery_verification(
        self,
        *,
        order_id: str,
        robot_id: str,
        dropoff_node: str,
        sku: str | None = None,
        quantity: int = 1,
        timestamp: float = 0.0,
    ) -> StockMovement | None:
        """Confirm package delivery barcode scan (idempotent per order)."""
        with self._lock:
            if order_id in self._verified_deliveries:
                return None
            resolved_sku = sku or self._verified_pickups.get(order_id)
            item = self.items.get(resolved_sku.upper()) if resolved_sku else self.find_by_node(dropoff_node)
            if item is None:
                return None
            self._verified_deliveries[order_id] = item.sku
            mov = StockMovement(
                movement_id=self._next_mov_id(),
                timestamp=round(timestamp, 3),
                sku=item.sku,
                movement_type="VERIFY_DELIVER",
                delta=0,
                quantity_after=item.quantity,
                robot_id=robot_id,
                order_id=order_id,
                location_node=dropoff_node,
                barcode_scanned=item.barcode,
                verified=True,
                note=f"Delivered {quantity}x {item.sku} ({item.barcode}) to {dropoff_node}",
            )
            self._record_movement(mov)
            return mov

    def verification_status(self, order_id: str) -> dict[str, Any]:
        with self._lock:
            return {
                "pickup_verified": order_id in self._verified_pickups,
                "delivery_verified": order_id in self._verified_deliveries,
                "sku": self._verified_pickups.get(order_id) or self._verified_deliveries.get(order_id),
            }

    def low_stock_alerts(self) -> list[dict[str, Any]]:
        with self._lock:
            return [i.to_dict() for i in sorted(self.items.values(), key=lambda x: x.sku) if i.low_stock]

    def recent_movements(self, limit: int = 60) -> list[dict[str, Any]]:
        with self._lock:
            return [m.to_dict() for m in reversed(self.movements[-limit:])]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            total_units = sum(i.quantity for i in self.items.values())
            low = sum(1 for i in self.items.values() if i.low_stock)
            categories = sorted({i.category for i in self.items.values()})
            return {
                "sku_count": len(self.items),
                "total_units": total_units,
                "low_stock_count": low,
                "categories": categories,
                "verified_pickups": len(self._verified_pickups),
                "verified_deliveries": len(self._verified_deliveries),
                "movements_count": len(self.movements),
            }

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def reset_tracking(self, available_nodes: set[str] | None = None) -> None:
        with self._lock:
            self._verified_pickups.clear()
            self._verified_deliveries.clear()
            self.movements.clear()
            self._mov_seq = 0
            if available_nodes:
                self.items = {i.sku: i for i in default_catalog_for_nodes(available_nodes)}
                if self._conn is not None:
                    self._conn.execute("DELETE FROM inventory_items")
                    self._conn.execute("DELETE FROM inventory_movements")
                    self._conn.commit()
                    for item in self.items.values():
                        self._persist_item(item)
