"""Views over the coordinator shared by the read and command sides of ``OrderService``.

The dashboard state, a robot as the API shows it, and the shift-frame sampler. Split out of ``api.py``
(roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from .dispatch import RobotState


if TYPE_CHECKING:
    from .order_service import OrderServiceBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class OrderViewsMixin(_Host):
    """How the service shows its robots and the fleet, mixed into ``OrderService``."""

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
                "reassignment": self.coordinator.reassignment_snapshot(now),
                "traffic": self.coordinator.traffic_snapshot(now),
                "health": self.coordinator.health_snapshot(now),
                "charging": self.coordinator.charging_snapshot(now),
                "events": list(self.coordinator.events[-200:]),
            }

    def _robot_view(self, robot: RobotState) -> dict[str, Any]:
        failure = self.coordinator.failure_records.get(robot.robot_id)
        last_hb = self.coordinator.last_heartbeat.get(robot.robot_id)
        assessment = self.coordinator.health_engine.assessments.get(robot.robot_id)
        batt_rec = self.coordinator.battery_monitor.records.get(robot.robot_id)
        return {
            "robot_id": robot.robot_id,
            "at_node": robot.at_node,
            "available": robot.available,
            "lifecycle_state": self.coordinator.robot_lifecycle_state(robot.robot_id).value,
            "health_score": None if assessment is None else assessment.score,
            "health_status": (
                self.coordinator.robot_health_status(robot.robot_id).value
            ),
            "health_simulated": True if assessment is None else assessment.simulated_data,
            "in_maintenance": self.coordinator.health_engine.is_in_maintenance(robot.robot_id),
            "battery_state": None if batt_rec is None else batt_rec.charge_state.value,
            "battery_soh_pct": None if batt_rec is None else batt_rec.soh_pct,
            "eta_full_s": None if batt_rec is None else (None if batt_rec.eta_full_s is None else round(batt_rec.eta_full_s, 1)),
            "battery_stale": False if batt_rec is None else batt_rec.stale,
            "failure": None if failure is None else failure.to_dict(),
            "last_heartbeat": None if last_hb is None else round(last_hb, 3),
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

    def record_shift_frame(self, force: bool = False) -> bool:
        """Sample current coordinator telemetry into the SQLite shift log."""
        with self._lock:
            dash = self.dashboard_state()
            return self.recorder.record_snapshot(
                t=float(dash["coordinator_time"]),
                robots=dash["robots"],
                reservations=dash["reservations"],
                orders=dash["orders"],
                analytics=dash["analytics"],
                holds=dash["holds"],
                coordinator_events=list(self.coordinator.events),
                events_logged=self.coordinator.events_logged,
                force=force,
            )
