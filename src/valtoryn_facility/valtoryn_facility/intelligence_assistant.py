#!/usr/bin/env python3
"""Grounded read-only warehouse intelligence query engine.

Answers operational questions directly from live fleet, allocator, congestion
predictor, and routing data without modifying safety constraints (e-stop, holds,
paused states, or reservation locks). An optional modular LLM provider callable
may be passed in by integrators, but by default no external API call is made and
``mode`` always reports ``deterministic_query_engine``.
"""
from __future__ import annotations

import re
from typing import Any, Callable

LlmAdapter = Callable[[str, dict[str, Any]], str]


class IntelligenceQueryAssistant:
    """Read-only grounded operations assistant layered over ``FleetIntelligence``."""

    def __init__(self, intelligence: Any, *, llm_adapter: LlmAdapter | None = None) -> None:
        self.intelligence = intelligence
        self._llm_adapter = llm_adapter

    @property
    def mode(self) -> str:
        return "custom_llm_adapter" if self._llm_adapter is not None else "deterministic_query_engine"

    def ask(self, prompt: str) -> dict[str, Any]:
        raw = (prompt or "").strip()
        if not raw:
            return self._reply("empty", "Ask a warehouse intelligence question (e.g. 'Which zone has the highest congestion?').", None)
        low = raw.lower()
        # Never bypass safety mechanisms through natural-language instructions.
        if any(p in low for p in ("bypass safety", "disable estop", "ignore hold", "override safety", "skip collision")):
            return self._reply(
                "safety_refused",
                "Refused: the intelligence assistant is read-only and cannot bypass e-stop, holds, or safety gates.",
                {"safety_bypass_allowed": False},
            )

        snap = self.intelligence.snapshot()
        state = self.intelligence.twin.v2_state()
        robots = state["robots"]
        orders = state["orders"]

        if "why" in low and ("assign" in low or "task" in low or "order" in low):
            m = re.search(r"(task-\d+|co-\d+|bench-\d+)", low)
            oid = m.group(1) if m else ""
            if oid:
                exp = self.intelligence.allocator.explain(oid)
                if exp:
                    return self._reply("explain_assignment", f"Task {oid} was assigned to {exp['robot_id']}: {exp['reason']}", exp)
            recent = snap["allocator"]["recent_decisions"]
            if recent:
                d = recent[0]
                return self._reply("explain_assignment", f"Latest assignment: {d['order_id']} → {d['robot_id']}. {d['reason']}", d)
            return self._reply("explain_assignment", "No allocator decisions have been recorded yet.", {"decisions": []})

        if "delay" in low or "late" in low or "stuck" in low or "waiting" in low:
            delayed = self.intelligence.delayed_tasks()
            if not delayed:
                return self._reply("query_delayed_tasks", "No tasks are currently exceeding the delay threshold.", {"delayed_tasks": []})
            top = ", ".join(f"{t['order_id']} ({t['wait_s']:.1f}s)" for t in delayed[:5])
            return self._reply("query_delayed_tasks", f"{len(delayed)} delayed task(s): {top}.", {"delayed_tasks": delayed})

        if "idle" in low:
            idle = [r for r in robots if r["status"] == "IDLE"]
            if not idle:
                return self._reply("query_idle_robots", "No robots are currently idle.", {"idle_robots": []})
            desc = ", ".join(f"{r['robot_id']} at {r['at_node']} ({r['battery_pct']}%)" for r in idle)
            return self._reply("query_idle_robots", f"{len(idle)} idle robot(s): {desc}.", {"idle_robots": [r["robot_id"] for r in idle]})

        if "lowest battery" in low or "battery" in low:
            if not robots:
                return self._reply("query_battery", "No robots registered in the fleet.", {"robots": []})
            low_bot = min(robots, key=lambda r: r["battery"])
            below = [r["robot_id"] for r in robots if r["battery"] < 0.35]
            return self._reply(
                "query_battery",
                f"Lowest battery is {low_bot['robot_id']} at {low_bot['battery_pct']}% ({low_bot['status']}); {len(below)} robot(s) below 35%.",
                {"lowest": low_bot["robot_id"], "lowest_pct": low_bot["battery_pct"], "below_35": below},
            )

        if "congest" in low or "zone" in low or "hot" in low:
            zones = snap["congestion"]["zones"]
            if not zones or zones[0]["predicted_score"] == 0:
                return self._reply("query_congestion", "No congestion predicted across warehouse zones yet.", {"zones": zones})
            top = zones[0]
            return self._reply(
                "query_congestion",
                f"Highest predicted congestion: {top['zone']} — {top['severity']} (current {top['current_score']}, predicted {top['predicted_score']}, {top['incoming_robots']} incoming robot(s)).",
                {"top_zone": top, "zones": zones[:5]},
            )

        if "optimal" in low or "route" in low:
            nodes = sorted(self.intelligence.twin.facility.nodes)
            start = "pick_1" if "pick_1" in nodes else nodes[0]
            goal = "drop_4" if "drop_4" in nodes else nodes[-1]
            for nid in nodes:
                if nid in low:
                    if nid.startswith("pick") or nid.startswith("a_") or nid.startswith("b_"):
                        start = nid
                    elif nid.startswith("drop"):
                        goal = nid
            rec = self.intelligence.recommend_route(start, goal)
            r_opt = rec["recommended"]
            return self._reply(
                "query_optimal_route",
                f"Optimal route {start} → {goal}: {' → '.join(r_opt['node_ids'])} ({r_opt['distance_m']}m, ETA {r_opt['estimated_time_s']}s, rerouted={rec['rerouted']}).",
                rec,
            )

        if "throughput" in low or "improve" in low or "recommend" in low:
            tips = self.intelligence.throughput_recommendations(state, snap)
            return self._reply("query_throughput", " ".join(tips), {"recommendations": tips})

        summary = {
            "robots": len(robots),
            "orders": len(orders),
            "top_zone": snap["congestion"]["zones"][0] if snap["congestion"]["zones"] else None,
        }
        if self._llm_adapter is not None:
            return self._reply("custom_llm", self._llm_adapter(raw, summary), summary)
        return self._reply(
            "help",
            "Ask about idle robots, lowest battery, highest congestion zone, delayed tasks, task assignment rationale, optimal routes, or throughput improvements.",
            summary,
        )

    def _reply(self, intent: str, message: str, data: Any) -> dict[str, Any]:
        return {
            "ok": True,
            "mode": self.mode,
            "intent": intent,
            "message": message,
            "safety_note": "Read-only query; never bypasses robot safety constraints.",
            "data": data,
        }
