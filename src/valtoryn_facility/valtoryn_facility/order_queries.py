"""Read side of ``OrderService``: health, dashboards, history, listings and snapshots.

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

import json
from typing import Any

from .coordinator import OrderState
from .order_views import OrderViewsMixin
from .api_common import API_VERSION, ApiError


class OrderQueriesMixin(OrderViewsMixin):
    """Read-only views over the coordinator, mixed into ``OrderService``."""

    # ---- read-only ----------------------------------------------------
    def health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "api_version": API_VERSION,
            "facility_map_version": self.facility.facility_map_version,
            "orders": len(self.coordinator.orders),
        }

    def facility_summary(self) -> dict[str, Any]:
        return {
            "name": self.facility.name,
            "frame": self.facility.frame,
            "facility_map_version": self.facility.facility_map_version,
            "schema_version": self.facility.schema_version,
            "default_speed": self.facility.default_speed,
            "counts": {
                "nodes": len(self.facility.nodes),
                "edges": len(self.facility.edges),
                "zones": len(self.facility.zones),
                "assets": len(self.facility.assets),
            },
            "nodes": sorted(self.facility.nodes),
        }

    def facility_map(self) -> dict[str, Any]:
        """Full facility topology, zones and assets for visualization."""
        return self.facility.to_dict()

    def analytics(self) -> dict[str, Any]:
        """Return live fleet KPIs and lane/node bottleneck metrics."""
        with self._lock:
            return self.coordinator.analytics(self.now())

    def history_frames(
        self,
        *,
        limit: int = 400,
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        """Return recorded shift replay frames and discrete event markers."""
        with self._lock:
            if self.recorder.get_history(limit=1)["count"] == 0:
                self.record_shift_frame(force=True)
            return self.recorder.get_history(limit=limit, from_t=from_t, to_t=to_t)

    def history_export(self, fmt: str = "json") -> tuple[bytes, str, str]:
        """Export full shift KPIs, orders, bottlenecks, and events as JSON or CSV."""
        with self._lock:
            if self.recorder.get_history(limit=1)["count"] == 0:
                self.record_shift_frame(force=True)
            now = self.now()
            analytics = self.coordinator.analytics(now)
            orders = []
            for o in self.coordinator.orders:
                snap = self.coordinator.order_snapshot(o, now)
                snap["priority"] = o.request.priority
                orders.append(snap)
            if fmt == "csv":
                csv_text = self.recorder.export_csv(
                    facility_name=self.facility.name,
                    analytics=analytics,
                    orders=orders,
                )
                return (
                    csv_text.encode("utf-8"),
                    "text/csv; charset=utf-8",
                    "valtoryn-shift-report.csv",
                )
            doc = self.recorder.export_report(
                facility_name=self.facility.name,
                analytics=analytics,
                orders=orders,
            )
            return (
                (json.dumps(doc, indent=2, default=str) + "\n").encode("utf-8"),
                "application/json; charset=utf-8",
                "valtoryn-shift-report.json",
            )

    def robots(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                self._robot_view(self.coordinator.robots[robot_id])
                for robot_id in sorted(self.coordinator.robots)
            ]

    def robot(self, robot_id: str) -> dict[str, Any]:
        with self._lock:
            return self._robot_view(self._robot(robot_id))

    def orders(self, state: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if state is not None:
                if state not in {value.value for value in OrderState}:
                    raise ApiError(
                        400,
                        "INVALID_REQUEST",
                        f"unknown order state {state!r}; expected one of "
                        f"{sorted(value.value for value in OrderState)}",
                    )
                return [
                    self.coordinator.order_snapshot(order)
                    for order in self.coordinator.orders
                    if order.state.value == state
                ]
            return [
                self.coordinator.order_snapshot(order)
                for order in self.coordinator.orders
            ]

    def order(self, order_id: str) -> dict[str, Any]:
        with self._lock:
            return self.coordinator.order_snapshot(self._order(order_id))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "facility": {
                    "name": self.facility.name,
                    "facility_map_version": self.facility.facility_map_version,
                },
                **self.coordinator.snapshot(),
            }
