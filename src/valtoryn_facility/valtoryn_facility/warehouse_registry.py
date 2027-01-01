#!/usr/bin/env python3
"""Multi-warehouse registry and cross-warehouse intelligence analytics.

Each registered warehouse owns an independent ``FacilityMap``,
``FleetCoordinator``, ``InventoryManager``, ``OrderService``, and
``TwinEngine`` so operational data, robot rosters, tasks, and inventory never
leak across warehouse boundaries.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator
from .dispatch import RobotState
from .facility_model import load_facility

ROOT = Path(__file__).resolve().parents[3]
WAREHOUSE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{1,47}$")


class WarehouseRegistry:
    """Thread-safe registry managing isolated warehouse twin instances."""

    def __init__(self, primary_warehouse_id: str, primary_service: Any) -> None:
        self._lock = threading.RLock()
        self._warehouses: dict[str, dict[str, Any]] = {}
        self.active_warehouse_id = primary_warehouse_id
        self._warehouses[primary_warehouse_id] = {
            "warehouse_id": primary_warehouse_id,
            "name": f"Primary ({primary_service.facility.name})",
            "facility_ref": primary_service.facility.name,
            "data_origin": "simulated",
            "service": primary_service,
            "is_primary": True,
        }

    def register_warehouse(
        self,
        *,
        warehouse_id: str,
        name: str = "",
        facility_path: str | Path,
        robot_count: int = 4,
    ) -> dict[str, Any]:
        """Register a new isolated warehouse backed by its own coordinator and inventory."""
        wid = warehouse_id.strip()
        if not WAREHOUSE_ID_RE.match(wid):
            raise ValueError(f"invalid warehouse_id {warehouse_id!r}")
        path = Path(facility_path)
        if not path.is_absolute():
            path = ROOT / path
        if not path.is_file():
            raise ValueError(f"facility file not found: {facility_path}")

        with self._lock:
            if wid in self._warehouses:
                raise ValueError(f"warehouse {wid!r} is already registered")
            from .order_service import OrderService
            from .sim import LiveSimController
            from .twin_core import DEFAULT_ROBOT_CAPS

            facility = load_facility(path)
            spawns = sorted(
                facility.nodes.values(),
                key=lambda n: (0 if n.node_type == "charging" else 1, n.id),
            )
            robots = {
                f"{wid}-amr-{i + 1:02d}": RobotState(
                    robot_id=f"{wid}-amr-{i + 1:02d}",
                    at_node=spawns[i % len(spawns)].id,
                    capabilities=dict(DEFAULT_ROBOT_CAPS),
                    available=True,
                    battery=round(0.75 + 0.2 * ((i % 4) / 3.0), 2),
                )
                for i in range(max(1, min(24, int(robot_count))))
            }
            coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
            sim = LiveSimController(coord, dt=0.25, speed=1.0, resolve_deadlocks=True)
            svc = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
            sim.attach_service(svc)
            entry = {
                "warehouse_id": wid,
                "name": (name or wid).strip(),
                "facility_ref": str(facility_path),
                "data_origin": "simulated",
                "service": svc,
                "is_primary": False,
            }
            self._warehouses[wid] = entry
            return self.warehouse_summary(wid)

    def get_service(self, warehouse_id: str) -> Any:
        with self._lock:
            entry = self._warehouses.get(warehouse_id)
            if entry is None:
                raise KeyError(f"unknown warehouse {warehouse_id!r}")
            return entry["service"]

    def warehouse_state(self, warehouse_id: str) -> dict[str, Any]:
        svc = self.get_service(warehouse_id)
        st = svc.twin.v2_state()
        return {
            "warehouse_id": warehouse_id,
            "data_origin": "simulated",
            "state": st,
        }

    def warehouse_summary(self, warehouse_id: str) -> dict[str, Any]:
        with self._lock:
            entry = self._warehouses.get(warehouse_id)
            if entry is None:
                raise KeyError(f"unknown warehouse {warehouse_id!r}")
            svc = entry["service"]
            twin = svc.twin
            an = twin.v2_analytics()
            ov = twin.v2_state()["overview"]
            cong_aisles = an.get("congestion_by_aisle") or []
            top_cong = cong_aisles[0] if cong_aisles else {"aisle": "", "score": 0.0}
            return {
                "warehouse_id": warehouse_id,
                "name": entry["name"],
                "facility_ref": entry["facility_ref"],
                "data_origin": entry["data_origin"],
                "is_primary": entry["is_primary"],
                "robot_count": ov["total_robots"],
                "active_robots": ov["active_robots"],
                "idle_robots": ov["idle_robots"],
                "tasks_completed": an["tasks_completed"],
                "tasks_pending": an["tasks_pending"],
                "throughput_per_hour": an["throughput_per_hour"],
                "fleet_utilization_pct": an["fleet_utilization_pct"],
                "avg_delivery_time_s": an["avg_delivery_time_s"],
                "total_energy_wh": an["total_energy_wh"],
                "avg_uptime_pct": an["avg_uptime_pct"],
                "top_congestion_zone": top_cong["aisle"],
                "top_congestion_score": top_cong["score"],
                "inventory_units": twin.inventory.summary()["total_units"],
                "low_stock_count": twin.inventory.summary()["low_stock_count"],
                "sim_time_s": an["sim_time"],
            }

    def list_warehouses(self) -> list[dict[str, Any]]:
        with self._lock:
            ids = sorted(self._warehouses)
        return [self.warehouse_summary(wid) for wid in ids]

    def cross_warehouse_report(self) -> dict[str, Any]:
        """Compare all registered warehouses using consistent metric definitions."""
        rows = self.list_warehouses()
        total_robots = sum(r["robot_count"] for r in rows)
        total_completed = sum(r["tasks_completed"] for r in rows)
        avg_util = round(sum(r["fleet_utilization_pct"] for r in rows) / max(1, len(rows)), 1)
        avg_uptime = round(sum(r["avg_uptime_pct"] for r in rows) / max(1, len(rows)), 1)

        recommendations: list[str] = []
        if rows:
            worst_cong = max(rows, key=lambda r: r["top_congestion_score"])
            if worst_cong["top_congestion_score"] >= 35.0:
                recommendations.append(
                    f"{worst_cong['warehouse_id']}: zone '{worst_cong['top_congestion_zone']}' shows congestion score {worst_cong['top_congestion_score']:.1f}; switch planner to congestion_astar."
                )
            for r in rows:
                if r["low_stock_count"] > 0:
                    recommendations.append(
                        f"{r['warehouse_id']}: {r['low_stock_count']} SKU(s) below min threshold."
                    )
            if len(rows) >= 2:
                best_tp = max(rows, key=lambda r: r["throughput_per_hour"])
                low_tp = min(rows, key=lambda r: r["throughput_per_hour"])
                if best_tp["warehouse_id"] != low_tp["warehouse_id"] and best_tp["throughput_per_hour"] > 0:
                    recommendations.append(
                        f"Throughput gap: {best_tp['warehouse_id']} ({best_tp['throughput_per_hour']}/hr) vs {low_tp['warehouse_id']} ({low_tp['throughput_per_hour']}/hr)."
                    )
        if not recommendations:
            recommendations.append("All warehouses are operating within nominal simulated thresholds.")

        return {
            "evidence": "simulated",
            "warehouse_count": len(rows),
            "totals": {
                "total_robots": total_robots,
                "total_tasks_completed": total_completed,
                "avg_fleet_utilization_pct": avg_util,
                "avg_equipment_availability_pct": avg_uptime,
                "total_energy_wh": round(sum(r["total_energy_wh"] for r in rows), 2),
            },
            "warehouses": rows,
            "recommendations": recommendations,
        }
