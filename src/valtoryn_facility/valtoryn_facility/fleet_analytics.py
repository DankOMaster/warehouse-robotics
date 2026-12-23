"""Fleet analytics: throughput, utilization and lane/node bottlenecks.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator_models import (
    OrderState,
)


if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class AnalyticsMixin(_Host):
    """KPI and bottleneck analytics, mixed into ``FleetCoordinator``."""

    def analytics(self, now: float | None = None) -> dict[str, Any]:
        """Compute live fleet KPIs and lane/node contention analytics."""
        cur_now = self._touch_time(now)
        t0 = cur_now if self._analytics_t0 is None else self._analytics_t0
        window_s = max(0.0, cur_now - t0)

        completed_orders = [o for o in self.orders if o.state is OrderState.COMPLETED]
        cycle_times: list[float] = []
        cycle_samples: list[dict[str, Any]] = []
        queue_waits: list[float] = []

        for o in self.orders:
            if o.started_at is not None:
                queue_waits.append(max(0.0, o.started_at - o.created_at))
            if (
                o.state is OrderState.COMPLETED
                and o.started_at is not None
                and o.completed_at is not None
            ):
                ct = max(0.0, o.completed_at - o.started_at)
                qw = max(0.0, o.started_at - o.created_at)
                cycle_times.append(ct)
                cycle_samples.append(
                    {
                        "order_id": o.order_id,
                        "robot_id": o.robot_id,
                        "cycle_time_s": round(ct, 3),
                        "queue_wait_s": round(qw, 3),
                        "completed_at": round(o.completed_at, 3),
                    }
                )
        cycle_samples.sort(key=lambda item: (item["completed_at"], item["order_id"]))

        pending_waits = [
            max(0.0, cur_now - o.created_at)
            for o in self.orders
            if o.state is OrderState.PENDING
        ]
        all_waits = queue_waits + pending_waits
        avg_cycle = sum(cycle_times) / len(cycle_times) if cycle_times else 0.0
        max_cycle = max(cycle_times) if cycle_times else 0.0
        avg_wait = sum(all_waits) / len(all_waits) if all_waits else 0.0
        max_active_wait = max(pending_waits) if pending_waits else 0.0

        counts = {state.value: 0 for state in OrderState}
        for o in self.orders:
            counts[o.state.value] += 1

        robots_kpi: dict[str, dict[str, Any]] = {}
        util_values: list[float] = []
        effective_horizon = window_s if window_s > 0.0 else 0.0
        for rid, robot in sorted(self.robots.items()):
            busy_s = self._robot_busy_s.get(rid, 0.0)
            active = self._active.get(rid)
            if active is not None and active.started_at is not None:
                busy_s += max(0.0, cur_now - active.started_at)
            charging_s = self._robot_charging_s.get(rid, 0.0)
            charge_task = self.charge_tasks.get(rid)
            if charge_task is not None:
                charging_s += max(0.0, cur_now - charge_task.started_at)
            denom = max(effective_horizon, busy_s, charging_s, 1.0)
            util_pct = (
                min(100.0, (busy_s / denom) * 100.0)
                if (effective_horizon > 0.0 or busy_s > 0.0)
                else 0.0
            )
            util_values.append(util_pct)
            robots_kpi[rid] = {
                "at_node": robot.at_node,
                "available": robot.available,
                "battery": round(robot.battery, 4),
                "executing": rid in self._active,
                "charging": rid in self.charge_tasks,
                "paused": rid in self.paused,
                "yielding": rid in self.yield_tasks,
                "held": rid in self.holds,
                "offline": rid in self.offline,
                "busy_s": round(busy_s, 3),
                "charging_s": round(charging_s, 3),
                "utilization_pct": round(util_pct, 2),
                "charge_cycles": self._charge_cycles.get(rid, 0),
                "orders_completed": self._robot_orders_completed.get(rid, 0),
            }

        # Combine historical waits/reservations with ongoing active waits/reservations.
        live_node_wait_s = dict(self._node_wait_s)
        live_edge_wait_s = dict(self._edge_wait_s)
        for prev_t, prev_nodes, prev_edges in self._order_blocked_since.values():
            dt_live = max(0.0, cur_now - prev_t)
            if dt_live <= 0.0:
                continue
            for node_id in prev_nodes:
                live_node_wait_s[node_id] = live_node_wait_s.get(node_id, 0.0) + dt_live
            for edge_id in prev_edges:
                live_edge_wait_s[edge_id] = live_edge_wait_s.get(edge_id, 0.0) + dt_live

        node_rows: list[dict[str, Any]] = []
        for node_id, node in sorted(self.facility.nodes.items()):
            res_s = self._node_reserved_s.get(node_id, 0.0)
            if node_id in self._node_reserved_at:
                res_s += max(0.0, cur_now - self._node_reserved_at[node_id])
            wait_s = live_node_wait_s.get(node_id, 0.0)
            wait_cnt = self._node_wait_count.get(node_id, 0)
            res_cnt = self._node_res_count.get(node_id, 0)
            node_rows.append(
                {
                    "node_id": node_id,
                    "node_type": node.node_type,
                    "wait_events": wait_cnt,
                    "wait_time_s": round(wait_s, 3),
                    "reserved_count": res_cnt,
                    "reserved_time_s": round(res_s, 3),
                    "currently_owned_by": self.node_owner.get(node_id),
                }
            )
        node_rows.sort(
            key=lambda r: (
                -r["wait_time_s"],
                -r["wait_events"],
                -r["reserved_time_s"],
                r["node_id"],
            )
        )

        edge_rows: list[dict[str, Any]] = []
        for edge_id, edge in sorted(self.facility.edges.items()):
            res_s = self._edge_reserved_s.get(edge_id, 0.0)
            if edge_id in self._edge_reserved_at:
                res_s += max(0.0, cur_now - self._edge_reserved_at[edge_id])
            wait_s = live_edge_wait_s.get(edge_id, 0.0)
            wait_cnt = self._edge_wait_count.get(edge_id, 0)
            res_cnt = self._edge_res_count.get(edge_id, 0)
            edge_rows.append(
                {
                    "edge_id": edge_id,
                    "start": edge.start_node,
                    "end": edge.end_node,
                    "wait_events": wait_cnt,
                    "wait_time_s": round(wait_s, 3),
                    "reserved_count": res_cnt,
                    "reserved_time_s": round(res_s, 3),
                    "currently_owned_by": self.edge_owner.get(edge_id),
                }
            )
        edge_rows.sort(
            key=lambda r: (
                -r["wait_time_s"],
                -r["wait_events"],
                -r["reserved_time_s"],
                r["edge_id"],
            )
        )

        deadlocks = self.detect_deadlocks()
        total_contention = sum(self._node_wait_count.values()) + sum(
            self._edge_wait_count.values()
        )
        total_wait_s = sum(live_node_wait_s.values()) + sum(live_edge_wait_s.values())
        completed_per_hour = (
            (len(completed_orders) / (window_s / 3600.0)) if window_s > 0.0 else 0.0
        )
        active_robots = sum(
            1
            for rid in self.robots
            if rid in self._active or rid in self.charge_tasks or rid in self.yield_tasks
        )
        executing_robots = len(self._active)
        charging_robots = len(self.charge_tasks)
        idle_robots = sum(
            1
            for rid, robot in self.robots.items()
            if robot.available and rid not in self.offline and rid not in self.holds
        )
        total_robots = len(self.robots)
        active_pct = (executing_robots / total_robots * 100.0) if total_robots else 0.0
        idle_pct = (idle_robots / total_robots * 100.0) if total_robots else 0.0
        charging_pct = (charging_robots / total_robots * 100.0) if total_robots else 0.0
        top_conflict_node = (
            node_rows[0]["node_id"]
            if node_rows and (node_rows[0]["wait_events"] > 0 or node_rows[0]["wait_time_s"] > 0)
            else (node_rows[0]["node_id"] if node_rows and node_rows[0]["reserved_count"] > 0 else None)
        )

        return {
            "now": round(cur_now, 3),
            "window_s": round(window_s, 3),
            "orders": {
                "total": len(self.orders),
                "pending": counts[OrderState.PENDING.value],
                "active": counts[OrderState.IN_PROGRESS.value],
                "completed": len(completed_orders),
                "completed_per_hour": round(completed_per_hour, 2),
                "failed": counts[OrderState.FAILED.value],
                "cancelled": counts[OrderState.CANCELLED.value],
                "rejected": counts[OrderState.REJECTED.value],
                "needs_verification": counts[OrderState.NEEDS_VERIFICATION.value],
                "avg_cycle_time_s": round(avg_cycle, 3),
                "max_cycle_time_s": round(max_cycle, 3),
                "avg_queue_wait_s": round(avg_wait, 3),
                "max_active_queue_wait_s": round(max_active_wait, 3),
                "cycle_time_samples": cycle_samples[-25:],
            },
            "fleet": {
                "utilization_pct": round(
                    sum(util_values) / len(util_values) if util_values else 0.0, 2
                ),
                "idle_robots": idle_robots,
                "active_robots": active_robots,
                "executing_robots": executing_robots,
                "charging_robots": charging_robots,
                "total_robots": total_robots,
                "active_pct": round(active_pct, 1),
                "idle_pct": round(idle_pct, 1),
                "charging_pct": round(charging_pct, 1),
                "total_charge_cycles": sum(self._charge_cycles.values()),
                "total_contention_events": total_contention,
                "total_wait_s": round(total_wait_s, 3),
                "top_conflict_node": top_conflict_node,
                "active_deadlocks": len(deadlocks),
                "wait_for_cycles": sum(
                    1 for f in deadlocks if f.get("kind") == "wait_for_cycle"
                ),
            },
            "robots": robots_kpi,
            "bottlenecks": {
                "nodes": node_rows,
                "edges": edge_rows,
            },
        }
