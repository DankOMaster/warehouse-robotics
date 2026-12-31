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

from .warehouse_events import validate_order_transition

PRIORITY_MAP = {"LOW": 0, "NORMAL": 1, "HIGH": 2, "URGENT": 3}

# Canonical status groupings shared by summary metrics and filtering.
ACTIVE_STATUSES = frozenset({"CREATED", "QUEUED", "VALIDATED", "PICKING", "IN_TRANSIT", "PACKING"})
TERMINAL_ORDER_STATUSES = frozenset({"FULFILLED", "COMPLETED", "CANCELLED"})
CUSTOMER_ORDER_STATUSES = ACTIVE_STATUSES | TERMINAL_ORDER_STATUSES | frozenset({"FAILED", "PARTIAL"})


def normalize_priority(priority: Any) -> str:
    """Validate and normalize an order priority name against ``PRIORITY_MAP``."""
    allowed = ", ".join(PRIORITY_MAP)
    if not isinstance(priority, str):
        raise ValueError(f"priority must be a string (allowed: {allowed})")
    prio = priority.strip().upper()
    if prio not in PRIORITY_MAP:
        raise ValueError(f"unknown priority {priority!r} (allowed: {allowed})")
    return prio


@dataclass
class OrderLineItem:
    sku: str
    name: str
    quantity: int
    pickup_node: str
    dropoff_node: str
    task_id: str | None = None
    status: str = "PENDING"  # PENDING | IN_PROGRESS | COMPLETED | FAILED | CANCELLED
    reserved_qty: int = 0
    zone: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CustomerOrder:
    customer_order_id: str
    customer_name: str
    priority: str
    dropoff_node: str
    items: list[OrderLineItem]
    status: str = "CREATED"  # CREATED | QUEUED | VALIDATED | PICKING | IN_TRANSIT | PACKING | FULFILLED | COMPLETED | PARTIAL | FAILED | CANCELLED
    created_at: float = 0.0
    updated_at: float = 0.0
    completed_at: float | None = None
    retry_count: int = 0
    notes: str = ""
    history: list[str] = field(default_factory=list)
    idempotency_key: str = ""
    validated_at: float | None = None
    packing_started_at: float | None = None
    packing_station: str = ""
    zone: str = ""
    failure_reason: str = ""

    @property
    def progress_pct(self) -> float:
        if not self.items:
            return 0.0
        done = sum(1 for i in self.items if i.status == "COMPLETED")
        in_prog = sum(0.5 for i in self.items if i.status == "IN_PROGRESS")
        base = ((done + in_prog) / len(self.items)) * 100.0
        if self.status == "PACKING":
            base = max(base, 90.0)
        elif self.status in ("FULFILLED", "COMPLETED"):
            base = 100.0
        return round(min(100.0, base), 1)

    @property
    def fulfillment_time_s(self) -> float | None:
        if self.completed_at is None:
            return None
        return round(max(0.0, self.completed_at - self.created_at), 2)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["progress_pct"] = self.progress_pct
        d["item_count"] = len(self.items)
        d["completed_items"] = sum(1 for i in self.items if i.status == "COMPLETED")
        d["fulfillment_time_s"] = self.fulfillment_time_s
        return d


class OrderManagementSystem:
    """Thread-safe OMS layered cleanly on top of TwinEngine robot tasks."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.orders: dict[str, CustomerOrder] = {}
        self._by_key: dict[str, str] = {}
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
        idempotency_key: str = "",
        zone: str = "",
    ) -> CustomerOrder:
        prio = normalize_priority(priority)
        if not items:
            raise ValueError("customer order must contain at least one item")
        idem = idempotency_key.strip()
        with self._lock:
            if idem and idem in self._by_key:
                existing = self.orders[self._by_key[idem]]
                if existing.priority != prio or existing.dropoff_node != dropoff_node:
                    raise ValueError(
                        f"idempotency_key {idem!r} was already used for {existing.customer_order_id} with different parameters"
                    )
                return existing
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
                idempotency_key=idem,
                zone=zone or (items[0].zone if items else ""),
            )
            self.orders[coid] = order
            if idem:
                self._by_key[idem] = coid
            return order

    def transition_order(
        self,
        coid: str,
        target_status: str,
        sim_time: float,
        note: str = "",
    ) -> CustomerOrder:
        """Validate and apply an order status transition."""
        nxt = target_status.strip().upper()
        with self._lock:
            order = self.orders.get(coid)
            if order is None:
                raise KeyError(f"unknown customer order {coid!r}")
            if not validate_order_transition(order.status, nxt):
                raise ValueError(f"invalid order transition {order.status} -> {nxt} for {coid}")
            prev = order.status
            if prev != nxt:
                order.status = nxt
                order.updated_at = round(sim_time, 2)
                if nxt == "VALIDATED" and order.validated_at is None:
                    order.validated_at = round(sim_time, 2)
                if nxt == "PACKING" and order.packing_started_at is None:
                    order.packing_started_at = round(sim_time, 2)
                if nxt in ("FULFILLED", "COMPLETED") and order.completed_at is None:
                    order.completed_at = round(sim_time, 2)
                suffix = f" ({note})" if note else ""
                order.history.append(f"t={sim_time:.1f}s: Status {prev} → {nxt}{suffix}")
            elif note:
                order.history.append(f"t={sim_time:.1f}s: {note}")
            return order

    def sync_with_tasks(
        self,
        task_states: dict[str, str],
        sim_time: float,
        *,
        hold_for_packing: bool = False,
        hold_order_ids: set[str] | None = None,
    ) -> None:
        """Update line-item and parent order fulfillment states from real robot tasks."""
        with self._lock:
            for order in self.orders.values():
                if order.status in ("FULFILLED", "COMPLETED"):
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
                if order.status == "PACKING":
                    continue  # packing station completion finalizes the order
                if not changed and order.status not in ("CREATED", "QUEUED", "VALIDATED"):
                    continue
                statuses = {i.status for i in order.items}
                prev = order.status
                target = prev
                if statuses == {"COMPLETED"}:
                    must_pack = hold_for_packing or (
                        hold_order_ids is not None and order.customer_order_id in hold_order_ids
                    )
                    if must_pack:
                        target = "PACKING"
                        if order.packing_started_at is None:
                            order.packing_started_at = round(sim_time, 2)
                    else:
                        target = "FULFILLED"
                        order.completed_at = round(sim_time, 2)
                elif statuses == {"CANCELLED"}:
                    target = "CANCELLED"
                elif "FAILED" in statuses and not ({"PENDING", "IN_PROGRESS"} & statuses):
                    target = "PARTIAL" if "COMPLETED" in statuses else "FAILED"
                elif "IN_PROGRESS" in statuses:
                    target = "PICKING" if "COMPLETED" not in statuses else "IN_TRANSIT"
                elif "COMPLETED" in statuses:
                    target = "IN_TRANSIT"
                if target != prev and validate_order_transition(prev, target):
                    order.status = target
                    order.updated_at = round(sim_time, 2)
                    order.history.append(f"t={sim_time:.1f}s: Status {prev} → {target}")

    def list_orders(
        self,
        status_filter: str = "",
        *,
        priority_filter: str = "",
        sku_filter: str = "",
        zone_filter: str = "",
        min_time: float | None = None,
        max_time: float | None = None,
    ) -> list[dict[str, Any]]:
        sf = status_filter.strip().upper()
        pf = priority_filter.strip().upper()
        sk = sku_filter.strip().upper()
        zf = zone_filter.strip().lower()
        with self._lock:
            out: list[dict[str, Any]] = []
            for o in reversed(list(self.orders.values())):
                if sf and o.status != sf:
                    if not (sf == "COMPLETED" and o.status == "FULFILLED"):
                        continue
                if pf and o.priority != pf:
                    continue
                if sk and not any(it.sku.upper() == sk for it in o.items):
                    continue
                if zf and zf not in o.zone.lower() and not any(zf in it.zone.lower() for it in o.items):
                    continue
                if min_time is not None and o.created_at < min_time:
                    continue
                if max_time is not None and o.created_at > max_time:
                    continue
                out.append(o.to_dict())
            return out

    def summary(self) -> dict[str, Any]:
        with self._lock:
            vals = list(self.orders.values())
            total = len(vals)
            fulfilled = sum(1 for o in vals if o.status in ("FULFILLED", "COMPLETED"))
            failed = sum(1 for o in vals if o.status in ("FAILED", "PARTIAL"))
            cancelled = sum(1 for o in vals if o.status == "CANCELLED")
            active = sum(1 for o in vals if o.status in ACTIVE_STATUSES)
            queued = sum(1 for o in vals if o.status in ("CREATED", "QUEUED", "VALIDATED"))
            picking = sum(1 for o in vals if o.status in ("PICKING", "IN_TRANSIT"))
            packing = sum(1 for o in vals if o.status == "PACKING")
            times = [o.fulfillment_time_s for o in vals if o.fulfillment_time_s is not None]
            avg_ft = round(sum(times) / len(times), 2) if times else None
            return {
                "total": total,
                "active": active,
                "queued": queued,
                "picking": picking,
                "packing": packing,
                "fulfilled": fulfilled,
                "failed": failed,
                "cancelled": cancelled,
                "avg_fulfillment_time_s": avg_ft,
                "fulfillment_rate_pct": round((fulfilled / total) * 100.0, 1) if total else None,
                "failed_rate_pct": round((failed / total) * 100.0, 1) if total else 0.0,
                "delivery_success_rate_pct": round((fulfilled / max(1, fulfilled + failed)) * 100.0, 1)
                if (fulfilled + failed)
                else None,
            }

    def reset(self) -> None:
        with self._lock:
            self.orders.clear()
            self._by_key.clear()
            self._seq = 0
