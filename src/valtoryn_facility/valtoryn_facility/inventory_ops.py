#!/usr/bin/env python3
"""Transactional stock reservations, consistency verification, and heatmap queries.

Layers atomic reservation semantics on top of ``InventoryManager`` without
duplicating catalog CRUD or SQLite table initialization. Uses ``BEGIN IMMEDIATE``
when a SQLite connection is attached so concurrent writers cannot oversell stock.
"""
from __future__ import annotations

import threading
import time
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from .inventory import InventoryManager, StockMovement
from .pathfinding import aisle_label_for_node


@dataclass
class StockReservation:
    """Reservation binding a customer order line to reserved SKU units."""

    reservation_id: str
    order_id: str
    sku: str
    quantity: int
    location_node: str
    status: str = "ACTIVE"  # ACTIVE | COMMITTED | RELEASED
    committed_qty: int = 0
    created_at: float = 0.0
    updated_at: float = 0.0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class InsufficientStockError(ValueError):
    """Raised when an atomic reservation cannot satisfy all requested SKUs."""

    def __init__(self, shortages: list[dict[str, Any]]) -> None:
        self.shortages = shortages
        summary = ", ".join(
            f"{s['sku']} (need {s['requested']}, avail {s['available']})" for s in shortages
        )
        super().__init__(f"insufficient stock: {summary}")


class ReservationLedger:
    """Thread-safe, atomic stock reservation ledger attached to ``InventoryManager``."""

    def __init__(self, inventory: InventoryManager) -> None:
        self.inventory = inventory
        self._lock = threading.RLock()
        self.reservations: dict[str, StockReservation] = {}
        self._by_order: dict[str, list[str]] = {}
        self._seq = 0
        self._init_db_table()

    def _init_db_table(self) -> None:
        conn = self.inventory._conn
        if conn is None:
            return
        with self.inventory._lock:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS inventory_reservations (
                    reservation_id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    sku TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    location_node TEXT NOT NULL,
                    status TEXT NOT NULL,
                    committed_qty INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    note TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.commit()
            for row in conn.execute("SELECT * FROM inventory_reservations").fetchall():
                res = StockReservation(
                    reservation_id=row[0],
                    order_id=row[1],
                    sku=row[2],
                    quantity=int(row[3]),
                    location_node=row[4],
                    status=row[5],
                    committed_qty=int(row[6]),
                    created_at=float(row[7]),
                    updated_at=float(row[8]),
                    note=row[9],
                )
                self.reservations[res.reservation_id] = res
                self._by_order.setdefault(res.order_id, []).append(res.reservation_id)
                digits = "".join(ch for ch in res.reservation_id if ch.isdigit())
                if digits:
                    self._seq = max(self._seq, int(digits))

    def _persist_reservation(self, res: StockReservation, *, commit: bool = True) -> None:
        conn = self.inventory._conn
        if conn is None:
            return
        conn.execute(
            """
            INSERT OR REPLACE INTO inventory_reservations
            (reservation_id, order_id, sku, quantity, location_node, status,
             committed_qty, created_at, updated_at, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                res.reservation_id,
                res.order_id,
                res.sku,
                res.quantity,
                res.location_node,
                res.status,
                res.committed_qty,
                res.created_at,
                res.updated_at,
                res.note,
            ),
        )
        if commit:
            conn.commit()

    def reserved_for_sku(self, sku: str) -> int:
        sku_clean = sku.strip().upper()
        with self._lock:
            return sum(
                max(0, r.quantity - r.committed_qty)
                for r in self.reservations.values()
                if r.sku == sku_clean and r.status == "ACTIVE"
            )

    def available_for_sku(self, sku: str) -> int:
        sku_clean = sku.strip().upper()
        with self.inventory._lock, self._lock:
            item = self.inventory.items.get(sku_clean)
            if item is None:
                return 0
            return max(0, item.quantity - self.reserved_for_sku(sku_clean))

    def reserve_order(
        self,
        order_id: str,
        lines: list[tuple[str, int, str]],
        *,
        timestamp: float | None = None,
        allow_re_reserve: bool = False,
    ) -> list[StockReservation]:
        """Atomically reserve all ``(sku, qty, location_node)`` lines for ``order_id``.

        Idempotent per ``order_id``: repeating the call returns existing reservations
        unless ``allow_re_reserve=True`` after previous ones were released.
        All-or-nothing: if any line lacks available stock, zero reservations are saved.
        """
        ts = round(time.time() if timestamp is None else timestamp, 3)
        with self.inventory._lock, self._lock:
            existing_ids = self._by_order.get(order_id)
            if existing_ids:
                active = [self.reservations[rid] for rid in existing_ids if rid in self.reservations and self.reservations[rid].status == "ACTIVE"]
                if active or not allow_re_reserve:
                    return [self.reservations[rid] for rid in existing_ids if rid in self.reservations]

            # Aggregate demand per SKU so multi-line duplicates cannot oversell stock.
            demand: Counter[str] = Counter()
            cleaned: list[tuple[str, int, str]] = []
            for raw_sku, raw_qty, loc in lines:
                sku = raw_sku.strip().upper()
                qty = int(raw_qty)
                if qty <= 0:
                    raise ValueError(f"reservation quantity for {sku} must be positive")
                demand[sku] += qty
                cleaned.append((sku, qty, loc))

            conn = self.inventory._conn
            in_tx = False
            try:
                if conn is not None:
                    conn.execute("BEGIN IMMEDIATE")
                    in_tx = True

                shortages: list[dict[str, Any]] = []
                for sku, needed in sorted(demand.items()):
                    item = self.inventory.items.get(sku)
                    if item is None:
                        shortages.append({"sku": sku, "requested": needed, "available": 0, "reason": "UNKNOWN_SKU"})
                        continue
                    avail = max(0, item.quantity - self.reserved_for_sku(sku))
                    if avail < needed:
                        shortages.append(
                            {
                                "sku": sku,
                                "requested": needed,
                                "available": avail,
                                "reason": "INSUFFICIENT_STOCK",
                            }
                        )
                if shortages:
                    if in_tx and conn is not None:
                        conn.rollback()
                    raise InsufficientStockError(shortages)

                created: list[StockReservation] = []
                for sku, qty, loc in cleaned:
                    self._seq += 1
                    rid = f"RSV-{self._seq:05d}"
                    item = self.inventory.items[sku]
                    res = StockReservation(
                        reservation_id=rid,
                        order_id=order_id,
                        sku=sku,
                        quantity=qty,
                        location_node=loc or item.location_node,
                        status="ACTIVE",
                        committed_qty=0,
                        created_at=ts,
                        updated_at=ts,
                        note=f"Reserved {qty}x {sku} for {order_id}",
                    )
                    self.reservations[rid] = res
                    self._by_order.setdefault(order_id, []).append(rid)
                    self._persist_reservation(res, commit=False)
                    self.inventory._record_movement(
                        StockMovement(
                            movement_id=self.inventory._next_mov_id(),
                            timestamp=ts,
                            sku=sku,
                            movement_type="RESERVE",
                            delta=0,
                            quantity_after=item.quantity,
                            order_id=order_id,
                            location_node=res.location_node,
                            barcode_scanned=item.barcode,
                            verified=True,
                            note=f"Reserved {qty}x {sku} ({rid})",
                        )
                    )
                    created.append(res)
                if in_tx and conn is not None:
                    conn.commit()
                return created
            except Exception:
                if in_tx and conn is not None:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                raise

    def commit_pick(
        self,
        *,
        order_id: str,
        sku: str,
        quantity: int,
        task_id: str,
        robot_id: str,
        location_node: str,
        timestamp: float,
    ) -> StockMovement | None:
        """Deduct reserved + physical stock once for a picked customer-order line."""
        sku_clean = sku.strip().upper()
        qty = max(1, int(quantity))
        ts = round(timestamp, 3)
        with self.inventory._lock, self._lock:
            if task_id and task_id in self.inventory._verified_pickups:
                return None
            rids = self._by_order.get(order_id, [])
            target: StockReservation | None = None
            for rid in rids:
                cand = self.reservations.get(rid)
                if cand and cand.sku == sku_clean and cand.status == "ACTIVE":
                    target = cand
                    break
            item = self.inventory.items.get(sku_clean)
            if item is None:
                return None
            if target is not None:
                remaining = max(0, target.quantity - target.committed_qty)
                deduct = min(qty, remaining, item.quantity)
                target.committed_qty += deduct
                target.updated_at = ts
                if target.committed_qty >= target.quantity:
                    target.status = "COMMITTED"
                self._persist_reservation(target)
            else:
                deduct = min(qty, item.quantity)
            item.quantity = max(0, item.quantity - deduct)
            item.updated_at = ts
            self.inventory._persist_item(item)
            if task_id:
                self.inventory._verified_pickups[task_id] = sku_clean
            mov = StockMovement(
                movement_id=self.inventory._next_mov_id(),
                timestamp=ts,
                sku=sku_clean,
                movement_type="VERIFY_PICK",
                delta=-deduct,
                quantity_after=item.quantity,
                robot_id=robot_id,
                order_id=task_id or order_id,
                location_node=location_node,
                barcode_scanned=item.barcode,
                verified=True,
                note=f"Committed {deduct}x {sku_clean} for {order_id}",
            )
            self.inventory._record_movement(mov)
            return mov

    def release_order(
        self,
        order_id: str,
        *,
        timestamp: float | None = None,
        reason: str = "order released",
    ) -> list[StockReservation]:
        """Idempotently release all active unpicked reservations for ``order_id``."""
        ts = round(time.time() if timestamp is None else timestamp, 3)
        released: list[StockReservation] = []
        with self.inventory._lock, self._lock:
            for rid in self._by_order.get(order_id, []):
                res = self.reservations.get(rid)
                if res is None or res.status != "ACTIVE":
                    continue
                unpicked = max(0, res.quantity - res.committed_qty)
                res.status = "RELEASED"
                res.updated_at = ts
                res.note = reason
                self._persist_reservation(res)
                item = self.inventory.items.get(res.sku)
                if item is not None:
                    self.inventory._record_movement(
                        StockMovement(
                            movement_id=self.inventory._next_mov_id(),
                            timestamp=ts,
                            sku=res.sku,
                            movement_type="RELEASE",
                            delta=0,
                            quantity_after=item.quantity,
                            order_id=order_id,
                            location_node=res.location_node,
                            barcode_scanned=item.barcode,
                            verified=True,
                            note=f"Released {unpicked}x {res.sku} ({reason})",
                        )
                    )
                released.append(res)
        return released

    def list_reservations(self, *, status: str = "", sku: str = "") -> list[dict[str, Any]]:
        st = status.strip().upper()
        sk = sku.strip().upper()
        with self._lock:
            out: list[dict[str, Any]] = []
            for res in reversed(list(self.reservations.values())):
                if st and res.status != st:
                    continue
                if sk and res.sku != sk:
                    continue
                out.append(res.to_dict())
            return out

    def check_consistency(self, valid_nodes: set[str] | None = None) -> dict[str, Any]:
        """Verify non-negative stock, reservation bounds, barcodes, and location mappings."""
        issues: list[dict[str, Any]] = []
        barcodes: dict[str, str] = {}
        with self.inventory._lock, self._lock:
            reserved_by_sku: Counter[str] = Counter()
            for res in self.reservations.values():
                if res.status == "ACTIVE":
                    if res.sku not in self.inventory.items:
                        issues.append({"code": "ORPHAN_RESERVATION", "reservation_id": res.reservation_id, "sku": res.sku})
                    else:
                        reserved_by_sku[res.sku] += max(0, res.quantity - res.committed_qty)
                if res.committed_qty > res.quantity or res.committed_qty < 0:
                    issues.append({"code": "BAD_RESERVATION_QTY", "reservation_id": res.reservation_id})

            total_qty = 0
            total_cap = 0
            total_reserved = 0
            for sku, item in sorted(self.inventory.items.items()):
                res_qty = reserved_by_sku.get(sku, 0)
                total_qty += item.quantity
                total_cap += item.max_capacity
                total_reserved += res_qty
                if item.quantity < 0:
                    issues.append({"code": "NEGATIVE_STOCK", "sku": sku, "quantity": item.quantity})
                if item.quantity > item.max_capacity:
                    issues.append({"code": "OVER_CAPACITY", "sku": sku, "quantity": item.quantity, "max_capacity": item.max_capacity})
                if res_qty > item.quantity:
                    issues.append({"code": "OVER_RESERVED", "sku": sku, "reserved": res_qty, "quantity": item.quantity})
                bc = item.barcode.strip().upper()
                if bc in barcodes:
                    issues.append({"code": "DUPLICATE_BARCODE", "sku": sku, "other_sku": barcodes[bc], "barcode": bc})
                else:
                    barcodes[bc] = sku
                if valid_nodes is not None and item.location_node not in valid_nodes:
                    issues.append({"code": "INVALID_LOCATION", "sku": sku, "location_node": item.location_node})

            utilization = round((total_qty / total_cap) * 100.0, 1) if total_cap > 0 else 0.0
            return {
                "ok": len(issues) == 0,
                "issues": issues,
                "sku_count": len(self.inventory.items),
                "total_quantity": total_qty,
                "total_reserved": total_reserved,
                "total_available": max(0, total_qty - total_reserved),
                "total_capacity": total_cap,
                "inventory_utilization_pct": utilization,
                "accuracy_pct": 100.0 if not issues else round(max(0.0, (1.0 - len(issues) / max(1, len(self.inventory.items))) * 100.0), 1),
            }

    def heatmap_by_node(self) -> list[dict[str, Any]]:
        """Aggregate live stock fill, reserved units, and pick velocity by storage node."""
        pick_counts: Counter[str] = Counter()
        with self.inventory._lock, self._lock:
            for mov in self.inventory.movements:
                if mov.movement_type in ("VERIFY_PICK", "PICK") and mov.location_node:
                    pick_counts[mov.location_node] += max(1, abs(mov.delta))
            buckets: dict[str, dict[str, Any]] = {}
            for item in sorted(self.inventory.items.values(), key=lambda i: i.sku):
                b = buckets.setdefault(
                    item.location_node,
                    {
                        "node_id": item.location_node,
                        "zone": aisle_label_for_node(item.location_node),
                        "sku_count": 0,
                        "total_qty": 0,
                        "reserved_qty": 0,
                        "max_capacity": 0,
                        "low_stock_skus": [],
                        "pick_events": pick_counts.get(item.location_node, 0),
                    },
                )
                b["sku_count"] += 1
                b["total_qty"] += item.quantity
                b["reserved_qty"] += self.reserved_for_sku(item.sku)
                b["max_capacity"] += item.max_capacity
                if item.low_stock:
                    b["low_stock_skus"].append(item.sku)
            out: list[dict[str, Any]] = []
            for b in buckets.values():
                cap = max(1, b["max_capacity"])
                b["available_qty"] = max(0, b["total_qty"] - b["reserved_qty"])
                b["fill_pct"] = round(min(100.0, (b["total_qty"] / cap) * 100.0), 1)
                out.append(b)
            out.sort(key=lambda x: x["node_id"])
            return out

    def reset(self) -> None:
        with self.inventory._lock, self._lock:
            self.reservations.clear()
            self._by_order.clear()
            self._seq = 0
            conn = self.inventory._conn
            if conn is not None:
                conn.execute("DELETE FROM inventory_reservations")
                conn.commit()
