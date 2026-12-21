#!/usr/bin/env python3
"""Local rule-based Warehouse Assistant for Warehouse Robotics AI 2.0.

Transparency notice:
  By default this assistant uses a deterministic local rule-based intent parser
  and executes real actions against ``OrderService``, ``FleetCoordinator``,
  ``InventoryManager``, and ``ObstacleManager``. It does NOT fabricate LLM
  responses or claim to be a trained neural model.
"""
from __future__ import annotations

import os
import re
from typing import Any

from .pathfinding import aisle_label_for_node

SHELF_ALIASES: dict[str, str] = {
    "shelf a": "pick_1",
    "shelf b": "pick_2",
    "shelf c": "pick_3",
    "shelf d": "pick_4",
    "shelf e": "b_mid",
    "shelf f": "c_mid",
    "dock 1": "drop_1",
    "dock 2": "drop_2",
    "dock 3": "drop_3",
    "dock 4": "drop_4",
}


class WarehouseAssistant:
    """Safe natural-language command parser backed by live simulation state."""

    def __init__(self, service: Any) -> None:
        self.service = service

    @property
    def mode(self) -> str:
        # Honest mode reporting: no external LLM call is made unless configured.
        if os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY"):
            return "local_rule_parser"
        return "local_rule_parser"

    def _resolve_node(self, text: str, default_type: str = "pick") -> str | None:
        low = text.lower()
        nodes = self.service.facility.nodes
        for alias, target in SHELF_ALIASES.items():
            if alias in low and target in nodes:
                return target
        for nid in sorted(nodes, key=len, reverse=True):
            if nid.lower() in low:
                return nid
        if default_type == "pick":
            for cand in ("pick_1", "pick_2", "a_w"):
                if cand in nodes:
                    return cand
        else:
            for cand in ("drop_1", "drop_2", "a_e"):
                if cand in nodes:
                    return cand
        return None

    def handle(self, prompt: str) -> dict[str, Any]:
        raw = (prompt or "").strip()
        if not raw:
            return {
                "ok": False,
                "mode": self.mode,
                "intent": "empty",
                "message": "Enter a warehouse command (e.g. 'Which robot is currently idle?').",
                "actions": [],
                "data": None,
            }

        low = raw.lower()
        state = self.service.v2_state()
        robots: list[dict[str, Any]] = state["robots"]
        tasks: list[dict[str, Any]] = state["orders"]

        # 1. Emergency stop / resume
        if any(k in low for k in ("emergency stop", "e-stop", "estop", "halt all")):
            if "release" in low or "clear" in low or "resume" in low:
                res = self.service.release_estop()
                return self._reply("release_estop", "Emergency stop released. Fleet resumed normal operation.", res, ["estop.release"])
            res = self.service.trigger_estop(reason="Assistant command")
            return self._reply("trigger_estop", f"Emergency stop engaged for {len(robots)} robots.", res, ["estop.engage"])

        # 2. Simulation controls
        if re.search(r"\b(pause|freeze|stop sim)\b", low):
            res = self.service.service.sim_control({"action": "pause"})
            return self._reply("sim_pause", "Simulation paused.", res, ["sim.pause"])
        if re.search(r"\b(resume|start sim|play|unpause)\b", low):
            res = self.service.service.sim_control({"action": "resume"})
            return self._reply("sim_resume", "Simulation resumed.", res, ["sim.resume"])
        if re.search(r"\breset sim", low):
            res = self.service.reset_simulation()
            return self._reply("sim_reset", "Simulation reset to initial state.", res, ["sim.reset"])

        # 3. Assign nearest robot to shelf/node
        if "assign" in low and ("nearest" in low or "closest" in low):
            pickup = self._resolve_node(low, "pick") or "pick_1"
            drop = "drop_1" if "drop_1" in self.service.facility.nodes else next(iter(self.service.facility.nodes))
            for dk in ("drop_1", "drop_2", "drop_3", "drop_4", "dock 1", "dock 2", "dock 3", "dock 4"):
                if dk in low:
                    drop = SHELF_ALIASES.get(dk, dk)
                    break
            idle_robots = [r for r in robots if r["status"] == "IDLE" and not r["estop"]]
            if not idle_robots:
                return self._reply(
                    "assign_nearest_robot",
                    "No idle robots are currently available; the task cannot be assigned immediately.",
                    {"pickup_node": pickup, "available_idle": 0},
                    [],
                )
            target_pose = self.service.facility.nodes[pickup].pose
            nearest = min(
                idle_robots,
                key=lambda r: (
                    (r["pose"]["x"] - target_pose.x) ** 2
                    + (r["pose"]["y"] - target_pose.y) ** 2
                )
                ** 0.5,
            )
            order = self.service.create_v2_task(
                pickup_node=pickup,
                dropoff_node=drop,
                priority=2,
                robot_id=nearest["robot_id"],
                task_type="move_pallet",
            )
            return self._reply(
                "assign_nearest_robot",
                f"Assigned nearest idle robot {nearest['robot_id']} (battery {nearest['battery_pct']}%) to {pickup} → {drop} (order {order['order_id']}).",
                {"robot": nearest["robot_id"], "order": order},
                ["task.create", "dispatch.auto"],
            )

        # 4. Low battery query
        if "low battery" in low or "battery" in low and any(w in low for w in ("show", "list", "which", "low", "critical")):
            low_bots = [r for r in robots if r["battery"] < 0.40]
            if not low_bots:
                return self._reply(
                    "query_low_battery",
                    f"All {len(robots)} robots have healthy battery levels (≥ 40%). Lowest is {min(robots, key=lambda x: x['battery'])['robot_id']} at {min(r['battery_pct'] for r in robots)}%." if robots else "No robots in fleet.",
                    {"low_battery_robots": []},
                    ["fleet.query"],
                )
            summary = ", ".join(f"{r['robot_id']} ({r['battery_pct']}%, {r['status']})" for r in sorted(low_bots, key=lambda x: x["battery"]))
            return self._reply(
                "query_low_battery",
                f"Found {len(low_bots)} robot(s) below 40% battery: {summary}.",
                {"low_battery_robots": low_bots},
                ["fleet.query"],
            )

        # 5. Idle robots query
        if "idle" in low:
            idle_bots = [r for r in robots if r["status"] == "IDLE"]
            if not idle_bots:
                return self._reply(
                    "query_idle_robots",
                    "No robots are currently idle — all units are busy, charging, or held.",
                    {"idle_robots": []},
                    ["fleet.query"],
                )
            names = ", ".join(f"{r['robot_id']} at {r['at_node']} ({r['battery_pct']}%)" for r in idle_bots)
            return self._reply(
                "query_idle_robots",
                f"{len(idle_bots)} robot(s) currently idle: {names}.",
                {"idle_robots": [r["robot_id"] for r in idle_bots]},
                ["fleet.query"],
            )

        # 6. Create delivery task for package/SKU
        if any(w in low for w in ("create", "new task", "deliver", "delivery task", "dispatch")):
            sku_match = re.search(r"(sku[- ]?\d+|package\s*\d+|pkg[- ]?\d+)", low)
            item = None
            if sku_match:
                token = sku_match.group(1)
                digits = re.findall(r"\d+", token)
                if digits:
                    item = self.service.inventory.find_by_query(f"SKU-{digits[0]}") or self.service.inventory.find_by_query(digits[0])
            pickup = item.location_node if item else (self._resolve_node(low, "pick") or "pick_1")
            drop = "drop_1" if "drop_1" in self.service.facility.nodes else next(iter(self.service.facility.nodes))
            for dk in ("drop_1", "drop_2", "drop_3", "drop_4", "dock 1", "dock 2", "dock 3", "dock 4"):
                if dk in low:
                    drop = SHELF_ALIASES.get(dk, dk)
                    break
            prio = 3 if any(w in low for w in ("urgent", "high", "priority")) else 1
            order = self.service.create_v2_task(
                pickup_node=pickup,
                dropoff_node=drop,
                priority=prio,
                sku=item.sku if item else None,
                task_type="move_pallet",
            )
            label = f"{item.sku} ({item.name})" if item else f"cargo at {pickup}"
            assigned = order.get("robot_id") or "pending queue"
            return self._reply(
                "create_task",
                f"Created delivery task {order['order_id']} for {label}: {pickup} → {drop} (priority P{prio}, assigned: {assigned}).",
                {"order": order, "sku": item.sku if item else None},
                ["task.create", "dispatch.auto"],
            )

        # 7. Optimize warehouse routes
        if "optimize" in low and "route" in low:
            self.service.set_routing_algorithm("congestion_astar")
            nodes = sorted(self.service.facility.nodes)
            start = "pick_1" if "pick_1" in self.service.facility.nodes else nodes[0]
            goal = "drop_4" if "drop_4" in self.service.facility.nodes else nodes[-1]
            cmp_res = self.service.compare_routes(start, goal)
            red = cmp_res["summary"]["astar_node_reduction_pct"]
            rerouted = cmp_res["summary"]["congestion_rerouted"]
            return self._reply(
                "optimize_routes",
                f"Switched fleet planner to Congestion-Aware A*. Benchmark ({start} → {goal}): A* expands {red}% fewer nodes than Dijkstra; congestion reroute active: {rerouted}.",
                cmp_res,
                ["routing.set_algorithm:congestion_astar"],
            )

        # 8. Completed tasks query
        if "completed" in low and ("task" in low or "order" in low):
            done = [o for o in tasks if o["state"] == "COMPLETED"]
            if not done:
                return self._reply(
                    "query_completed_tasks",
                    "No tasks have completed yet in this simulation session.",
                    {"count": 0, "orders": []},
                    ["orders.query"],
                )
            avg_d = sum((o["duration"] or 0.0) for o in done) / len(done)
            return self._reply(
                "query_completed_tasks",
                f"{len(done)} task(s) completed so far (avg cycle time {avg_d:.1f}s). Latest: {done[-1]['order_id']} by {done[-1]['robot_id'] or '-'}.",
                {"count": len(done), "avg_duration_s": round(avg_d, 2), "latest": done[-5:]},
                ["orders.query"],
            )

        # 9. Highest congestion aisle query
        if "congest" in low or "bottleneck" in low or "busy aisle" in low:
            aisles = state["analytics"].get("congestion_by_aisle", [])
            if not aisles or all(a["score"] == 0 for a in aisles):
                return self._reply(
                    "query_congestion",
                    "No aisle congestion recorded yet — traffic is flowing freely across all corridors.",
                    {"aisles": aisles},
                    ["analytics.query"],
                )
            top = aisles[0]
            return self._reply(
                "query_congestion",
                f"Highest congestion is in {top['aisle']} (score {top['score']:.1f}, {top['active_robots']} robot(s) active, {top['wait_events']} wait event(s)).",
                {"top_aisle": top, "aisles": aisles[:5]},
                ["analytics.query"],
            )

        # 10. Low stock / inventory query / replenish
        if "replenish" in low or "restock" in low:
            sku_match = re.search(r"(sku[- ]?\d+|\d{3})", low)
            item = self.service.inventory.find_by_query(sku_match.group(1)) if sku_match else None
            if item is None:
                alerts = self.service.inventory.low_stock_alerts()
                if alerts:
                    item = self.service.inventory.items[alerts[0]["sku"]]
            if item is None:
                return self._reply("inventory_replenish", "Could not find a matching SKU to replenish.", {}, [])
            res = self.service.inventory.replenish(item.sku, 20, timestamp=self.service.now(), note="Assistant replenishment")
            return self._reply(
                "inventory_replenish",
                f"Replenished {item.sku} ({item.name}) by +{res['added']} units (new stock: {res['item']['quantity']}).",
                res,
                ["inventory.replenish"],
            )

        if "stock" in low or "inventory" in low:
            alerts = self.service.inventory.low_stock_alerts()
            inv = self.service.inventory.summary()
            if alerts:
                names = ", ".join(f"{a['sku']} ({a['quantity']}/{a['min_threshold']})" for a in alerts[:5])
                return self._reply(
                    "query_inventory",
                    f"Inventory has {inv['sku_count']} SKUs ({inv['total_units']} units). {len(alerts)} low-stock alert(s): {names}.",
                    {"summary": inv, "low_stock": alerts},
                    ["inventory.query"],
                )
            return self._reply(
                "query_inventory",
                f"Inventory healthy: {inv['sku_count']} SKUs, {inv['total_units']} total units, 0 low-stock alerts.",
                {"summary": inv, "low_stock": []},
                ["inventory.query"],
            )

        # 11. Scenario trigger
        if "scenario" in low:
            for sid in ("high_demand", "low_battery", "congested", "dynamic_obstacle", "emergency_stop", "multi_robot_coordination", "normal"):
                if sid.replace("_", " ") in low or sid in low:
                    res = self.service.run_scenario(sid)
                    return self._reply("run_scenario", f"Launched scenario '{res['scenario']['name']}'.", res, [f"scenario.run:{sid}"])

        # 12. Add robot
        if "add robot" in low or "spawn robot" in low:
            res = self.service.add_v2_robot()
            return self._reply("add_robot", f"Added robot {res['robot_id']} at {res['at_node']}.", res, ["fleet.add_robot"])

        # Fallback help message (honest, never pretends to understand arbitrary requests)
        return self._reply(
            "help",
            "Local rule-based assistant ready. Try: 'Which robot is currently idle?', "
            "'Show all robots with low battery', 'Assign the nearest robot to Shelf A', "
            "'Create a delivery task for Package 102', 'Optimize the warehouse routes', "
            "'Show completed tasks', 'Which aisle has the highest congestion?', or 'Show low stock alerts'.",
            {
                "available_aisles": sorted({aisle_label_for_node(n) for n in self.service.facility.nodes}),
                "fleet_size": len(robots),
            },
            [],
        )

    def _reply(self, intent: str, message: str, data: Any, actions: list[str]) -> dict[str, Any]:
        return {
            "ok": True,
            "mode": self.mode,
            "intent": intent,
            "message": message,
            "actions": actions,
            "data": data,
        }
