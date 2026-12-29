"""The state, analytics and CSV export that the 3D fleet view reads from the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


import csv
import io
from collections import Counter
from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator, Order, OrderState
from .pathfinding import (
    aisle_label_for_node,
)
from .scenarios import list_scenarios


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class StateMixin(_Host):
    """State and analytics snapshots, mixed into ``TwinEngine``."""

    def v2_analytics(self) -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            t = max(1.0, self.now())
            orders = coord.orders
            completed = [o for o in orders if o.state == OrderState.COMPLETED]
            durations = [o.duration for o in completed if o.duration is not None]
            avg_delivery_s = round(sum(durations) / len(durations), 2) if durations else 0.0
            throughput_per_hr = round((len(completed) / t) * 3600.0, 1) if len(completed) else 0.0

            total_dist = round(sum(self._total_dist.values()), 2)
            avg_dist = round(total_dist / max(1, len(coord.robots)), 2)
            total_energy_wh = round(sum(self._energy_wh.values()), 2)
            idle_energy_wh = round(sum(self._idle_energy_wh.values()), 2)
            traction_energy_wh = round(max(0.0, total_energy_wh - idle_energy_wh), 2)
            total_charged_wh = round(sum(self._charged_wh.values()), 2)

            eff_samples = []
            for o in completed:
                pd = self._order_planned_dist.get(o.order_id, 0.0)
                ad = self._order_actual_dist.get(o.order_id, pd)
                if pd > 0 and ad > 0:
                    eff_samples.append(min(100.0, (pd / ad) * 100.0))
            # No completed trip means no measurement: report None, never a default 100%.
            route_efficiency = round(sum(eff_samples) / len(eff_samples), 1) if eff_samples else None

            active_count = sum(1 for o in orders if o.state == OrderState.IN_PROGRESS)
            charging_count = len(coord.charge_tasks)
            utilization = round(
                min(100.0, ((active_count + charging_count * 0.25) / max(1, len(coord.robots))) * 100.0),
                1,
            )

            # Congestion by aisle
            aisle_active: Counter[str] = Counter()
            for r in coord.robots.values():
                if not r.available and r.at_node:
                    aisle_active[aisle_label_for_node(r.at_node)] += 1
            aisle_traversals: Counter[str] = Counter()
            for eid, cnt in self._edge_traversals.items():
                edge = self.facility.edges.get(eid)
                if edge:
                    aisle_traversals[aisle_label_for_node(edge.start_node)] += cnt

            all_aisles = sorted(
                set(aisle_active) | set(aisle_traversals) | set(self._aisle_waits)
                | {aisle_label_for_node(n) for n in self.facility.nodes}
            )
            congestion_by_aisle: list[dict[str, Any]] = []
            for a in all_aisles:
                act = aisle_active[a]
                waits = self._aisle_waits[a]
                trav = aisle_traversals[a]
                score = round(min(100.0, act * 14.0 + waits * 2.5 + trav * 0.8), 1)
                congestion_by_aisle.append(
                    {
                        "aisle": a,
                        "active_robots": act,
                        "wait_events": waits,
                        "traversals": trav,
                        "score": score,
                    }
                )
            congestion_by_aisle.sort(key=lambda x: x["score"], reverse=True)

            # Throughput timeline (last 10 minute-buckets)
            max_bucket = int(t // 60)
            timeline = [
                {"label": f"m{b}", "completed": self._throughput_buckets.get(b, 0)}
                for b in range(max(0, max_bucket - 9), max_bucket + 1)
            ]

            # Per-robot performance comparison and uptime %
            maint_snap = self.maintenance.snapshot(sorted(coord.robots))
            maint_by_id = {p["robot_id"]: p for p in maint_snap["profiles"]}
            robot_comparison = []
            for rid in sorted(coord.robots):
                mp = maint_by_id[rid]
                uptime = round(max(0.0, min(100.0, ((t - mp["downtime_s"]) / t) * 100.0)), 1)
                done_count = sum(1 for o in completed if o.robot_id == rid)
                dist_m = round(self._total_dist.get(rid, 0.0), 2)
                robot_comparison.append(
                    {
                        "robot_id": rid,
                        "completed_tasks": done_count,
                        "distance_m": dist_m,
                        "energy_wh": round(self._energy_wh.get(rid, 0.0), 2),
                        "avg_speed_mps": round(dist_m / t, 2),
                        "health_score": mp["health_score"],
                        "battery_pct": round(coord.robots[rid].battery * 100.0, 1),
                        "downtime_s": round(mp["downtime_s"], 1),
                        "uptime_pct": uptime,
                    }
                )
            avg_uptime = round(
                sum(r["uptime_pct"] for r in robot_comparison) / max(1, len(robot_comparison)),
                1,
            )
            failed_count = sum(1 for o in orders if o.state in (OrderState.FAILED, OrderState.REJECTED))
            delivery_success_pct = round(
                (len(completed) / max(1, len(completed) + failed_count)) * 100.0, 1
            ) if (completed or failed_count) else None
            oms_sum = self.oms.summary()

            # Historical trend from recorded frames
            frames = self.snapshots.get_frames(limit=24)
            historical_trends = [
                {
                    "sim_time": f["sim_time"],
                    "efficiency_pct": f["analytics"]["warehouse_efficiency_pct"],
                    "utilization_pct": f["analytics"]["fleet_utilization_pct"],
                    "energy_wh": f["analytics"]["total_energy_wh"],
                    "throughput_per_hr": f["analytics"]["throughput_per_hour"],
                }
                for f in frames
            ]

            return {
                "sim_time": round(self.now(), 2),
                "tasks_completed": len(completed),
                "tasks_pending": sum(1 for o in orders if o.state == OrderState.PENDING),
                "tasks_active": active_count,
                "throughput_per_hour": throughput_per_hr,
                "avg_delivery_time_s": avg_delivery_s,
                "fleet_utilization_pct": utilization,
                "avg_uptime_pct": avg_uptime,
                "delivery_success_rate_pct": delivery_success_pct,
                "order_fulfillment_efficiency_pct": oms_sum["fulfillment_rate_pct"],
                "total_distance_m": total_dist,
                "avg_distance_m": avg_dist,
                "total_energy_wh": total_energy_wh,
                "traction_energy_wh": traction_energy_wh,
                "idle_energy_wh": idle_energy_wh,
                "total_charged_wh": total_charged_wh,
                "route_efficiency_pct": route_efficiency,
                "warehouse_efficiency_pct": (
                    None
                    if route_efficiency is None
                    else round(
                        min(100.0, 0.5 * route_efficiency + 0.3 * max(0.0, 100.0 - len(self._collision_events) * 2.0) + 0.2 * max(0.0, 100.0 - len(self._deadlock_events) * 5.0)),
                        1,
                    )
                ),
                "collision_events_count": len(self._collision_events),
                "deadlock_events_count": len(self._deadlock_events),
                "charging_queue_size": sum(1 for ct in coord.charge_tasks.values() if not ct.docked),
                "congestion_by_aisle": congestion_by_aisle,
                "throughput_timeline": timeline,
                "robot_comparison": robot_comparison,
                "historical_trends": historical_trends,
                "edge_heat": {eid: cnt for eid, cnt in self._edge_traversals.most_common(40)},
            }

    def v2_state(self) -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            sim = self.service._sim_controller
            active_by_robot: dict[str, Order] = {
                o.robot_id: o
                for o in coord.orders
                if o.state == OrderState.IN_PROGRESS and o.robot_id
            }

            robots_out: list[dict[str, Any]] = []
            status_counts: Counter[str] = Counter()
            for rid in sorted(coord.robots):
                robot = coord.robots[rid]
                self._ensure_robot_meta(rid, robot.battery)
                pose = self._current_pose(rid)
                order = active_by_robot.get(rid)
                ct = coord.charge_tasks.get(rid)
                mover = sim.simulator.movers.get(rid) if sim is not None else None
                speed = 0.0
                if (
                    mover is not None
                    and not mover.finished
                    and rid not in coord.paused
                    and mover.index < len(mover.edge_ids)
                ):
                    edge = self.facility.edges[mover.edge_ids[mover.index]]
                    speed = round(self.facility.effective_speed(edge), 2)
                status = self._derive_robot_status(rid, robot, order, ct, speed)
                status_counts[status] += 1

                carried_sku = ""
                load_kg = 0.0
                destination = ""
                if order is not None:
                    carried_sku = self._order_sku.get(order.order_id, "")
                    if order.order_id in self._order_pickup_node_done and carried_sku in self.inventory.items:
                        load_kg = self.inventory.items[carried_sku].unit_weight_kg * 4.0
                    destination = order.request.dropoff_node
                elif ct is not None:
                    destination = ct.charge_node

                route_nodes = list(coord.routes.get(rid, ()))
                planned_points = [
                    [self.facility.nodes[nid].pose.x, self.facility.nodes[nid].pose.y]
                    for nid in route_nodes
                    if nid in self.facility.nodes
                ]
                prog = coord.progress.get(rid)
                eta = prog.eta_seconds if prog and prog.eta_seconds is not None else None

                robots_out.append(
                    {
                        "robot_id": rid,
                        "status": status,
                        "at_node": robot.at_node,
                        "pose": pose,
                        "speed_mps": speed,
                        "battery": round(robot.battery, 4),
                        "battery_pct": round(robot.battery * 100.0, 1),
                        "low_battery": robot.battery < coord.charge_threshold,
                        "available": robot.available,
                        "estop": self.global_estop or rid in self.robot_estops,
                        "load_kg": round(load_kg, 1),
                        "load_capacity_kg": self._robot_load_cap.get(rid, 100.0),
                        "carried_sku": carried_sku,
                        "destination": destination,
                        "current_order_id": order.order_id if order else None,
                        "charging": ct is not None,
                        "charging_docked": bool(ct and ct.docked),
                        "distance_traveled_m": round(self._total_dist.get(rid, 0.0), 2),
                        "energy_consumed_wh": round(self._energy_wh.get(rid, 0.0), 2),
                        "eta_seconds": eta,
                        "route_nodes": route_nodes,
                        "planned_points": planned_points,
                        "actual_trail": [[p[0], p[1]] for p in self._trails.get(rid, ())],
                        "task_history": list(self._robot_history.get(rid, ()))[:8],
                    }
                )

            orders_out: list[dict[str, Any]] = []
            for o in reversed(coord.orders[-80:]):
                snap = o.snapshot()
                snap["priority"] = o.request.priority
                snap["sku"] = self._order_sku.get(o.order_id, "")
                snap["verification"] = self.inventory.verification_status(o.order_id)
                orders_out.append(snap)

            analytics = self.v2_analytics()
            inv_summary = self.inventory.summary()
            active_scenarios = list_scenarios()

            return {
                "sim": sim.status() if sim is not None else {"enabled": False, "running": False, "sim_time": round(self.now(), 2), "speed": 1.0, "dt": 0.25},
                "facility": self.facility.to_dict(),
                "algorithm": self.algorithm,
                "auto_assign": self.auto_assign,
                "global_estop": self.global_estop,
                "estop_reason": self.estop_reason,
                "active_scenario": self.active_scenario,
                "scenarios": active_scenarios,
                "robots": robots_out,
                "orders": orders_out,
                "obstacles": self.obstacles.list(),
                "inventory_summary": inv_summary,
                "analytics": analytics,
                "overview": {
                    "total_robots": len(robots_out),
                    "active_robots": sum(
                        status_counts[s]
                        for s in ("ASSIGNED", "NAVIGATING", "PICKING", "TRANSPORTING", "DELIVERING", "OBSTACLE_AVOIDANCE")
                    ),
                    "idle_robots": status_counts["IDLE"],
                    "charging_robots": status_counts["CHARGING"],
                    "estop_robots": status_counts["EMERGENCY_STOP"],
                    "waiting_robots": status_counts["WAITING"],
                    "pending_tasks": analytics["tasks_pending"],
                    "completed_tasks": analytics["tasks_completed"],
                    "total_packages_transported": inv_summary["verified_deliveries"],
                    "warehouse_efficiency_pct": analytics["warehouse_efficiency_pct"],
                },
                "events": {
                    "collisions": list(self._collision_events)[:20],
                    "deadlocks": list(self._deadlock_events)[:20],
                    "activity": list(self._activity_log)[:30],
                },
                "custom_shelves": list(self.custom_shelves),
                "warehouse_dims": dict(self.warehouse_dims),
                "coordination": self.coordination.snapshot(),
                "maintenance_summary": self.maintenance.snapshot(sorted(coord.robots))["summary"],
                "oms_summary": self.oms.summary(),
                "platform_sync": self.platform.sync.health(),
                "intelligence": self.intelligence.snapshot(include_routes=False),
                "fulfillment_metrics": self.fulfillment.metrics(),
                "packing_stations": self.fulfillment.packing.snapshot(self.now()),
                "inventory_heatmap": self.fulfillment.reservations.heatmap_by_node(),
                "zone_occupancy": self.fulfillment.zone_occupancy(),
                "snapshots_count": len(self.snapshots.list_snapshots()),
                "replay_frames_count": len(self.snapshots.get_frames(limit=360)),
                "assistant_mode": self.assistant.mode,
                "disclaimer": "Deterministic software simulation — not physical hardware validation or ML-trained control.",
            }

    def export_analytics_csv(self) -> bytes:
        an = self.v2_analytics()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["section", "metric_or_robot", "value_1", "value_2", "value_3", "value_4"])
        for key in (
            "sim_time", "tasks_completed", "tasks_pending", "throughput_per_hour",
            "avg_delivery_time_s", "fleet_utilization_pct", "avg_uptime_pct",
            "delivery_success_rate_pct", "order_fulfillment_efficiency_pct",
            "total_distance_m", "total_energy_wh", "traction_energy_wh", "idle_energy_wh", "route_efficiency_pct",
            "warehouse_efficiency_pct",
        ):
            writer.writerow(["kpi", key, an.get(key, ""), "", "", ""])
        for rc in an.get("robot_comparison", []):
            writer.writerow([
                "robot", rc["robot_id"], f"tasks={rc['completed_tasks']}",
                f"dist_m={rc['distance_m']}", f"energy_wh={rc['energy_wh']}",
                f"uptime_pct={rc['uptime_pct']}",
            ])
        for a in an.get("congestion_by_aisle", []):
            writer.writerow([
                "aisle", a["aisle"], f"score={a['score']}",
                f"active={a['active_robots']}", f"traversals={a['traversals']}",
                f"waits={a['wait_events']}",
            ])
        return buf.getvalue().encode("utf-8")
