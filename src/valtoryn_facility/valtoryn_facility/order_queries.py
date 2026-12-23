"""Read side of ``OrderService``: health, dashboards, history, listings and snapshots.

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

import json
import time
from typing import Any

from .coordinator import OrderState
from .dispatch import RobotState
from .api_common import API_VERSION, ApiError


class OrderQueriesMixin:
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

    def _robot_pose_view(self, robot: RobotState) -> tuple[dict[str, float], float]:
        """Return (pose_dict, edge_progress) using simulator interpolation when active."""
        if self._sim_controller is not None:
            pose_info = self._sim_controller.robot_pose(robot.robot_id)
            if pose_info is not None:
                return pose_info
        node = self.facility.nodes[robot.at_node]
        return (
            {
                "x": round(node.pose.x, 4),
                "y": round(node.pose.y, 4),
                "theta": round(node.pose.theta, 4),
            },
            0.0,
        )

    def dashboard_state(self) -> dict[str, Any]:
        """Combined runtime snapshot tailored for the fleet dashboard."""
        with self._lock:
            now = self.now()
            robots = []
            for robot_id in sorted(self.coordinator.robots):
                robot = self.coordinator.robots[robot_id]
                view = self._robot_view(robot)
                pose, edge_progress = self._robot_pose_view(robot)
                yaw = float(pose.get("theta", 0.0))
                pose = {**pose, "yaw": round(yaw, 4)}
                active = self.coordinator.active_order(robot_id)
                charge = self.coordinator.charge_tasks.get(robot_id)
                yielding_to = self.coordinator.yield_tasks.get(robot_id)
                if yielding_to is not None:
                    robot_status = "YIELDING"
                elif charge is not None:
                    robot_status = "CHARGING"
                elif not robot.available or active is not None:
                    robot_status = "ACTIVE"
                else:
                    robot_status = "IDLE"
                view["pose"] = pose
                view["status"] = robot_status
                view["yield_target"] = yielding_to
                view["edge_progress"] = round(edge_progress, 4)
                view["route_nodes"] = list(self.coordinator.routes.get(robot_id, ()))
                view["route_edges"] = list(self.coordinator.route_edges.get(robot_id, ()))
                view["route_index"] = self.coordinator.route_index.get(robot_id)
                view["active_order_id"] = None if active is None else active.order_id
                view["charge_task"] = (
                    None
                    if charge is None
                    else {
                        "charge_node": charge.charge_node,
                        "docked": charge.docked,
                        "started_at": round(charge.started_at, 3),
                        "docked_at": (
                            None if charge.docked_at is None else round(charge.docked_at, 3)
                        ),
                    }
                )
                robots.append(view)

            orders = []
            for order in self.coordinator.orders:
                snap = self.coordinator.order_snapshot(order, now)
                snap["priority"] = order.request.priority
                snap["history"] = list(order.history[-12:])
                orders.append(snap)

            holds = {
                robot_id: self._hold_view(robot_id)
                for robot_id in sorted(self.coordinator.holds)
            }
            sim_status = (
                self._sim_controller.status()
                if self._sim_controller is not None
                else {"enabled": False, "running": False, "sim_time": None, "speed": 1.0}
            )
            return {
                "facility": {
                    "name": self.facility.name,
                    "frame": self.facility.frame,
                    "facility_map_version": self.facility.facility_map_version,
                },
                "coordinator_time": round(float(now), 3),
                "server_time": round(time.time(), 3),
                "sim": sim_status,
                "robots": robots,
                "orders": orders,
                "reservations": {
                    "nodes": dict(sorted(self.coordinator.node_owner.items())),
                    "edges": dict(sorted(self.coordinator.edge_owner.items())),
                },
                "holds": holds,
                "analytics": self.coordinator.analytics(now),
                "events": list(self.coordinator.events[-200:]),
            }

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

    def _robot_view(self, robot: RobotState) -> dict[str, Any]:
        return {
            "robot_id": robot.robot_id,
            "at_node": robot.at_node,
            "available": robot.available,
            "battery": round(robot.battery, 4),
            "offline": robot.robot_id in self.coordinator.offline,
            "paused": robot.robot_id in self.coordinator.paused,
            "charging": robot.robot_id in self.coordinator.charge_tasks,
            "charge_docked": (
                self.coordinator.charge_tasks[robot.robot_id].docked
                if robot.robot_id in self.coordinator.charge_tasks
                else False
            ),
            "hold": self._hold_view(robot.robot_id),
            "progress": self.coordinator.progress_view(robot.robot_id),
            "capabilities": [
                {
                    "name": capability.name,
                    "kind": capability.kind,
                    "verified": capability.verified,
                    "verification_ref": capability.verification_ref,
                }
                for capability in sorted(
                    robot.capabilities.values(), key=lambda c: c.name
                )
            ],
        }

    def _hold_view(self, robot_id: str) -> dict[str, Any] | None:
        hold = self.coordinator.holds.get(robot_id)
        if hold is None:
            return None
        return {
            "reason": hold.reason,
            "since": round(hold.since, 3),
            "order_id": hold.order_id,
            "held_nodes": list(hold.node_ids),
            "held_edges": list(hold.edge_ids),
        }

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
