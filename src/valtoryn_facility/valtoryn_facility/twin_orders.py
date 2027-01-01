"""Customer order management (OMS) in the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator import OrderState
from .orders_oms import PRIORITY_MAP, OrderLineItem, normalize_priority


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class CustomerOrderMixin(_Host):
    """Customer orders, mixed into ``TwinEngine``."""

    def create_customer_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        customer = str(payload.get("customer_name") or "Customer")
        raw_priority = payload["priority"] if "priority" in payload else "NORMAL"
        prio_str = normalize_priority(raw_priority)
        prio_int = PRIORITY_MAP[prio_str]
        default_drop = str(payload.get("dropoff_node") or ("drop_1" if "drop_1" in self.facility.nodes else sorted(self.facility.nodes)[-1]))
        raw_items = payload.get("items") or []
        if not isinstance(raw_items, list) or not raw_items:
            raise ValueError("order must include at least one item")
        # First pass: validate every line item before creating anything, so a bad later item
        # cannot leave tasks running for an order that is then rejected.
        planned: list[tuple[str, Any, str, str, int]] = []
        for position, entry in enumerate(raw_items, start=1):
            if not isinstance(entry, dict):
                raise ValueError(f"item {position} must be an object")
            sku = str(entry.get("sku") or "").strip().upper()
            if not sku:
                raise ValueError(f"item {position}: sku is required")
            inv = self.inventory.items.get(sku)
            if inv is None:
                raise ValueError(f"item {position}: unknown sku {sku!r}")
            pickup = str(entry.get("pickup_node") or (inv.location_node if inv else "pick_1"))
            drop = str(entry.get("dropoff_node") or default_drop)
            for label, node in (("pickup_node", pickup), ("dropoff_node", drop)):
                if node not in self.facility.nodes:
                    raise ValueError(f"item {position}: unknown {label} {node!r}")
            try:
                qty = max(1, int(entry.get("quantity", 1)))
            except (TypeError, ValueError):
                raise ValueError(f"item {position}: quantity must be a whole number") from None
            planned.append((sku, inv, pickup, drop, qty))
        # Second pass: create the tasks; undo the ones already created if one of them fails.
        line_items: list[OrderLineItem] = []
        try:
            for sku, inv, pickup, drop, qty in planned:
                task = self.create_v2_task(
                    pickup_node=pickup,
                    dropoff_node=drop,
                    priority=prio_int,
                    sku=sku,
                    task_type="customer_order",
                )
                line_items.append(
                    OrderLineItem(
                        sku=sku,
                        name=inv.name if inv else sku,
                        quantity=qty,
                        pickup_node=pickup,
                        dropoff_node=drop,
                        task_id=task["order_id"],
                    )
                )
        except Exception:
            for made in line_items:
                try:
                    self.service.coordinator.cancel_order(
                        made.task_id, self.now(), reason="customer order rejected"
                    )
                except (KeyError, ValueError):
                    pass
            raise
        co = self.oms.create_order(
            customer_name=customer,
            priority=prio_str,
            dropoff_node=default_drop,
            items=line_items,
            sim_time=self.now(),
            notes=str(payload.get("notes") or ""),
        )
        self._log("oms", f"Customer order {co.customer_order_id} created for {co.customer_name} ({len(line_items)} item(s))")
        return co.to_dict()

    def cancel_customer_order(self, coid: str) -> dict[str, Any]:
        """Cancel the order. A line that a robot has already started runs to its end."""
        with self.service._lock:
            order = self.oms.orders.get(coid)
            if order is None:
                raise KeyError(f"unknown customer order {coid!r}")
            if order.status == "FULFILLED":
                return order.to_dict()  # everything was delivered; there is nothing to cancel
            coord = self.service.coordinator
            tasks = {t.order_id: t for t in coord.orders}
            for item in order.items:
                task = tasks.get(item.task_id)
                if task is None:
                    if item.status == "PENDING":
                        item.status = "CANCELLED"
                elif task.state == OrderState.PENDING:
                    coord.cancel_order(task.order_id, self.now(), reason="customer order cancelled")
                    item.status = "CANCELLED"
                elif task.state == OrderState.IN_PROGRESS:
                    item.status = "IN_PROGRESS"
            order.status = "CANCELLED"
            order.history.append(f"t={self.now():.1f}s: Cancelled by operator")
            self._log("oms", f"Cancelled customer order {coid}")
            return order.to_dict()

    def retry_customer_order(self, coid: str) -> dict[str, Any]:
        order = self.oms.orders.get(coid)
        if order is None:
            raise KeyError(f"unknown customer order {coid!r}")
        retried = 0
        for item in order.items:
            if item.status in ("FAILED", "CANCELLED"):
                new_task = self.create_v2_task(
                    pickup_node=item.pickup_node,
                    dropoff_node=item.dropoff_node,
                    priority=min(3, PRIORITY_MAP.get(order.priority, 1) + 1),
                    sku=item.sku,
                    task_type="customer_order_retry",
                )
                item.task_id = new_task["order_id"]
                item.status = "PENDING"
                retried += 1
        order.retry_count += 1
        order.status = "CREATED" if retried else order.status
        order.history.append(f"t={self.now():.1f}s: Recovered/retried {retried} item(s)")
        self._log("oms", f"Retried {retried} failed/cancelled item(s) for {coid}")
        return order.to_dict()
