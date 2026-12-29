#!/usr/bin/env python3
"""Reproducible distributed multi-agent coordination benchmark.

Exercises Contract Net Protocol allocation across multiple warehouse zones,
duplicate and expired message filtering, temporary agent network partitions,
primary coordinator failover, task release/reassignment on failure, and
safety-first conflict resolution. Exports JSON, CSV, and Markdown reports.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import time
from pathlib import Path
from typing import Any

from valtoryn_facility.multi_agent import (
    AgentMessage,
    AgentRole,
    MultiAgentPlatform,
    TaskBid,
)

REPO = Path(__file__).resolve().parents[1]


def run_benchmark(*, seed: int = 42, tasks_n: int = 24) -> dict[str, Any]:
    rng = random.Random(seed)
    plat = MultiAgentPlatform(heartbeat_timeout_s=10.0)
    plat.register_agent("coord_primary", AgentRole.FLEET_COORDINATOR, priority=10, t=0.0)
    plat.register_agent("coord_standby", AgentRole.FLEET_COORDINATOR, priority=5, t=0.0)
    for zid in ("zone_a", "zone_b", "zone_c"):
        plat.zone_coordinator.register_zone(zid, capacity=12)
        for n in (1, 2):
            aid = f"agent_{zid}_{n}"
            plat.register_agent(aid, AgentRole.ZONE, zone_id=zid, t=0.0)
            plat.bus.subscribe(aid, lambda _msg: None)

    t0 = time.perf_counter()
    awarded = 0
    dup_prevented = 0
    zone_ids = ("zone_a", "zone_b", "zone_c")
    for idx in range(tasks_n):
        zid = zone_ids[idx % len(zone_ids)]
        tid = f"ma-task-{idx + 1:03d}"
        bids = [
            TaskBid(
                agent_id=f"agent_{z}_{n}",
                task_id=tid,
                estimated_cost=round(rng.uniform(5.0, 25.0), 2),
                battery_soc=round(rng.uniform(0.35, 0.95), 2),
                zone_id=z,
            )
            for z in zone_ids
            for n in (1, 2)
        ]
        res = plat.allocator.allocate(
            tid,
            zone_id=zid,
            bids=bids,
            healthy_agents=plat.healthy_agent_ids(),
            t=float(idx),
        )
        if res["status"] == "AWARDED":
            awarded += 1
        # Verify duplicate assignment guard.
        dup = plat.allocator.allocate(
            tid,
            zone_id=zid,
            bids=bids,
            healthy_agents=plat.healthy_agent_ids(),
            t=float(idx),
        )
        if dup["status"] == "ALREADY_ASSIGNED":
            dup_prevented += 1

    # Duplicate and expired messages.
    dup_msg = AgentMessage("dup-1", "agent_zone_a_1", "*", "STATUS", timestamp=10.0)
    plat.bus.publish(dup_msg, now=10.0)
    plat.bus.publish(dup_msg, now=10.0)
    exp_msg = AgentMessage("exp-1", "agent_zone_a_1", "*", "STATUS", timestamp=0.0, ttl_s=5.0)
    plat.bus.publish(exp_msg, now=20.0)

    # Simulate network partition and heal.
    plat.bus.partition_agent("agent_zone_c_2")
    plat.bus.publish(
        AgentMessage("part-1", "coord_primary", "agent_zone_c_2", "STATUS", timestamp=20.0),
        now=20.0,
    )
    flushed = plat.bus.heal_partition("agent_zone_c_2", now=21.0)

    # Simulate primary coordinator failure & failover.
    for aid in plat.agents:
        if aid != "coord_primary":
            plat.heartbeat(aid, 25.0)
    fail_res = plat.detect_failures(25.0)

    # Safety-first conflict resolution check.
    conflict = plat.zone_coordinator.resolve_conflict(
        "intersection_1",
        [
            {"agent_id": "agent_zone_a_1", "priority": 3, "requested_at": 1.0},
            {"agent_id": "safety_agent", "priority": 0, "safety_critical": True, "requested_at": 2.0},
        ],
        t=26.0,
    )
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    snap = plat.snapshot()
    bus_stats = snap["bus"]["stats"]
    return {
        "disclaimer": "Deterministic in-process software simulation; not multi-host network evidence.",
        "seed": seed,
        "tasks_submitted": tasks_n,
        "tasks_awarded": awarded,
        "duplicate_assignments_prevented": dup_prevented,
        "allocation_wall_ms": wall_ms,
        "avg_allocation_latency_ms": round(wall_ms / max(1, tasks_n), 4),
        "messages_sent": bus_stats.get("sent", 0),
        "messages_delivered": bus_stats.get("delivered", 0),
        "duplicates_dropped": bus_stats.get("duplicates_dropped", 0),
        "expired_dropped": bus_stats.get("expired_dropped", 0),
        "partition_retries_flushed": flushed,
        "coordinator_failover_to": fail_res["coordinator_failover_to"],
        "safety_override_verified": bool(conflict["safety_override"]),
        "agent_availability_pct": snap["agent_availability_pct"],
    }


def _render_md(r: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Multi-Agent Warehouse Coordination Benchmark Report",
            "",
            r["disclaimer"],
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Tasks awarded | {r['tasks_awarded']} / {r['tasks_submitted']} |",
            f"| Duplicate assignments prevented | {r['duplicate_assignments_prevented']} |",
            f"| Total wall time (ms) | {r['allocation_wall_ms']:.2f} |",
            f"| Avg allocation latency (ms) | {r['avg_allocation_latency_ms']:.4f} |",
            f"| Messages sent / delivered | {r['messages_sent']} / {r['messages_delivered']} |",
            f"| Duplicate / expired msgs dropped | {r['duplicates_dropped']} / {r['expired_dropped']} |",
            f"| Partition retries flushed | {r['partition_retries_flushed']} |",
            f"| Coordinator failover target | `{r['coordinator_failover_to']}` |",
            f"| Safety override verified | {r['safety_override_verified']} |",
            f"| Agent availability (%) | {r['agent_availability_pct']:.1f} |",
            "",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out-json", type=Path, default=REPO / "generated" / "multi_agent_benchmark.json")
    parser.add_argument("--out-csv", type=Path, default=REPO / "generated" / "multi_agent_benchmark.csv")
    parser.add_argument("--out-md", type=Path, default=REPO / "generated" / "multi_agent_benchmark.md")
    args = parser.parse_args()

    res = run_benchmark(seed=args.seed, tasks_n=8 if args.quick else 24)
    for p in (args.out_json, args.out_csv, args.out_md):
        p.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(res, indent=2), encoding="utf-8")
    with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(res.keys()))
        writer.writeheader()
        writer.writerow(res)
    md = _render_md(res)
    args.out_md.write_text(md, encoding="utf-8")
    print(md)
    ok = (
        res["tasks_awarded"] == res["tasks_submitted"]
        and res["duplicate_assignments_prevented"] == res["tasks_submitted"]
        and res["coordinator_failover_to"] == "coord_standby"
        and res["safety_override_verified"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
