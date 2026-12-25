#!/usr/bin/env python3
"""Multi-Item Customer Order Management System (OMS).

Supports customer orders containing multiple SKU line items, priority levels,
automatic child robot task generation, live fulfillment progress synced from
robot execution, cancellation, and failed-order recovery/retry.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from typing import Any

PRIORITY_MAP = {"LOW": 0, "NORMAL": 1, "HIGH": 2, "URGENT": 3}


@dataclass
class OrderLineItem:
    sku: str
    name: str
    quantity: int
    pickup_node: str
    dropoff_node: str
    task_id: str | None = None
    status: str = "PENDING"  # PENDING | IN_PROGRESS | COMPLETED | FAILED | CANCELLED

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CustomerOrder:
    customer_order_id: str
    customer_name: str
    priority: str
    dropoff_node: str
    items: list[OrderLineItem]
    status: str = "CREATED"  # CREATED | PICKING | IN_TRANSIT | FULFILLED | PARTIAL | FAILED | CANCELLED
    created_at: float = 0.0
    updated_at: float = 0.0
    completed_at: float | None = None
    retry_count: int = 0
    notes: str = ""
    history: list[str] = field(default_factory=list)

    @property
    def progress_pct(self) -> float:
        if not self.items:
            return 0.0
        done = sum(1 for i in self.items if i.status == "COMPLETED")
        in_prog = sum(0.5 for i in self.items if i.status == "IN_PROGRESS")
        return round(min(100.0, ((done + in_prog) / len(self.items)) * 100.0), 1)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["progress_pct"] = self.progress_pct
        d["item_count"] = len(self.items)
        d["completed_items"] = sum(1 for i in self.items if i.status == "COMPLETED")
        return d


class OrderManagementSystem:
    """Thread-safe OMS layered cleanly on top of TwinEngine robot tasks."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.orders: dict[str, CustomerOrder] = {}
        self._seq = 0

    def create_order(
        self,
        *,
        customer_name: str,
        priority: str,
        dropoff_node: str,
        items: list[OrderLineItem],
        sim_time: float,
        notes: str = "",
    ) -> CustomerOrder:
        prio = priority.strip().upper()
        if prio not in PRIORITY_MAP:
            prio = "NORMAL"
        if not items:
            raise ValueError("customer order must contain at least one item")
        with self._lock:
            self._seq += 1
            coid = f"CO-{self._seq:04d}"
            order = CustomerOrder(
                customer_order_id=coid,
                customer_name=(customer_name or "Walk-in Fulfillment").strip(),
                priority=prio,
                dropoff_node=dropoff_node,
                items=items,
                status="CREATED",
                created_at=round(sim_time, 2),
                updated_at=round(sim_time, 2),
                notes=notes.strip(),
                history=[f"t={sim_time:.1f}s: Order created ({len(items)} item(s), {prio})"],
            )
            self.orders[coid] = order
            return order

    def sync_with_tasks(self, task_states: dict[str, str], sim_time: float) -> None:
        """Update line-item and parent order fulfillment states from real robot tasks."""
        with self._lock:
            for order in self.orders.values():
                if order.status == "FULFILLED":
                    continue
                changed = False
                for item in order.items:
                    if not item.task_id:
                        continue
                    t_state = task_states.get(item.task_id)
                    if not t_state:
                        continue
                    mapped = (
                        "COMPLETED" if t_state == "COMPLETED"
                        else "IN_PROGRESS" if t_state == "IN_PROGRESS"
                        else "FAILED" if t_state in ("FAILED", "REJECTED")
                        else "CANCELLED" if t_state == "CANCELLED"
                        else "PENDING"
                    )
                    if mapped != item.status:
                        item.status = mapped
                        changed = True
                if order.status == "CANCELLED":
                    continue  # its started lines still report progress; the order stays cancelled
                if not changed and order.status != "CREATED":
                    continue
                statuses = {i.status for i in order.items}
                prev = order.status
                if statuses == {"COMPLETED"}:
                    order.status = "FULFILLED"
                    order.completed_at = round(sim_time, 2)
                elif statuses == {"CANCELLED"}:
                    order.status = "CANCELLED"
                elif "FAILED" in statuses and not ({"PENDING", "IN_PROGRESS"} & statuses):
                    order.status = "PARTIAL" if "COMPLETED" in statuses else "FAILED"
                elif "IN_PROGRESS" in statuses:
                    order.status = "PICKING" if "COMPLETED" not in statuses else "IN_TRANSIT"
                elif "COMPLETED" in statuses:
                    order.status = "IN_TRANSIT"
                if order.status != prev:
                    order.updated_at = round(sim_time, 2)
                    order.history.append(f"t={sim_time:.1f}s: Status {prev} → {order.status}")

    def list_orders(self, status_filter: str = "") -> list[dict[str, Any]]:
        sf = status_filter.strip().upper()
        with self._lock:
            items = [o.to_dict() for o in reversed(list(self.orders.values()))]
            if sf:
                items = [o for o in items if o["status"] == sf]
            return items

    def summary(self) -> dict[str, Any]:
        with self._lock:
            vals = list(self.orders.values())
            total = len(vals)
            fulfilled = sum(1 for o in vals if o.status == "FULFILLED")
            failed = sum(1 for o in vals if o.status in ("FAILED", "PARTIAL"))
            cancelled = sum(1 for o in vals if o.status == "CANCELLED")
            active = sum(1 for o in vals if o.status in ("CREATED", "PICKING", "IN_TRANSIT"))
            return {
                "total": total,
                "active": active,
                "fulfilled": fulfilled,
                "failed": failed,
                "cancelled": cancelled,
                "fulfillment_rate_pct": round((fulfilled / total) * 100.0, 1) if total else None,
                "delivery_success_rate_pct": round((fulfilled / max(1, fulfilled + failed)) * 100.0, 1)
                if (fulfilled + failed)
                else None,
            }

    def reset(self) -> None:
        with self._lock:
            self.orders.clear()
            self._seq = 0
