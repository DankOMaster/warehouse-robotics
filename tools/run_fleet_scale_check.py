#!/usr/bin/env python3
"""Deterministic software fleet-scale, contention, charging, and degraded checks.

Exercises ``FleetCoordinator`` and ``FleetSimulator`` (``E1`` software simulation
only — NOT Gazebo physics, NOT ROS 2 Nav2, and NOT physical robot validation).

Four scenario classes:
1. ``fleet_scale`` — runs ``facilities/warehouse_ai2.yaml`` at configurable
   fleet sizes (default 6, 12, 18 robots). Mirrors ``LiveSimController`` by
   running ``resolve_deadlocks`` every 4 ticks when ``fleet_size > 6`` (every
   tick otherwise). Measures coordinator step latency percentiles against the
   proposed ``SLO-FC-01`` target (20 ms, ``[REC]``).
   Pass criteria: zero reservation/occupancy violations, zero overlapping
   active route owners, and 100% order completion within the simulated-time budget.
2. ``reservation_contention`` — 4 robots submit competing opposing orders
   on ``facilities/warehouse_ref.yaml``.
   Pass criteria: zero reservation/occupancy violations, zero overlapping
   active reservations, and 100% completion.
3. ``charging_at_scale`` — 8 robots start near ``charge_threshold`` (0.30) on
   ``facilities/warehouse_ai2.yaml`` (4 charging bays).
   Pass criteria: charging triggers for multiple robots, no two robots claim
   the same charger node simultaneously, no dispatch occurs below
   ``min_battery`` (0.25), zero violations, and 100% order completion.
4. ``degraded_coordinator`` — verifies soft-fail behavior across paused robot
   exclusion, offline store-and-forward completion/reconciliation, held-robot
   lane retention, and honest ``unreported_robots`` wait estimates.

Exit status: 0 all scenarios pass, 1 one or more criteria failed.

Usage::

    python tools/run_fleet_scale_check.py
    python tools/run_fleet_scale_check.py --fleet-sizes 6,12 --orders-per-robot 2
    python tools/run_fleet_scale_check.py --out generated/fleet_scale_report.json
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import FacilityMap, load_facility
from valtoryn_facility.sim import FleetSimulator

ROOT = Path(__file__).resolve().parent.parent
REF_FACILITY = ROOT / "facilities" / "warehouse_ref.yaml"
AI2_FACILITY = ROOT / "facilities" / "warehouse_ai2.yaml"
MOVE_CAPS = ("navigation.autonomous", "traffic.route_following")
SLO_FC_01_TARGET_MS = 20.0


def _caps() -> dict[str, Capability]:
    nav = Capability("navigation.autonomous", "navigation", verified=True, verification_ref="sim:fleet_scale")
    trf = Capability("traffic.route_following", "traffic", verified=True, verification_ref="sim:fleet_scale")
    return {"navigation.autonomous": nav, "traffic.route_following": trf}


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, int(round(fraction * len(ordered) + 0.5)) - 1))
    return ordered[rank]


def _spawn_robots(
    facility: FacilityMap,
    count: int,
    *,
    prefix: str = "amr",
    battery: float = 0.95,
) -> dict[str, RobotState]:
    candidates = [
        nid
        for nid, node in sorted(facility.nodes.items())
        if node.node_type in ("waypoint", "junction", "station")
    ]
    if count > len(candidates):
        raise ValueError(f"requested {count} robots but facility has only {len(candidates)} spawn nodes")
    robots: dict[str, RobotState] = {}
    for idx in range(count):
        rid = f"{prefix}_{idx + 1:02d}"
        robots[rid] = RobotState(
            robot_id=rid,
            capabilities=_caps(),
            at_node=candidates[idx],
            battery=battery,
        )
    return robots


def _station_pairs(facility: FacilityMap) -> list[tuple[str, str]]:
    picks = sorted(nid for nid in facility.nodes if nid.startswith("pick_"))
    drops = sorted(nid for nid in facility.nodes if nid.startswith("drop_"))
    if not picks or not drops:
        stations = sorted(nid for nid, n in facility.nodes.items() if n.node_type == "station")
        picks = stations[: len(stations) // 2]
        drops = stations[len(stations) // 2 :]
    return [(p, d) for p in picks for d in drops]


def _check_exclusive_reservations(coord: FleetCoordinator) -> tuple[list[str], int]:
    """Return (hard_violations, transient_yield_egress_overlaps).

    Hard violations cover any shared remaining edge, any non-egress shared node,
    or any active route whose remaining nodes/edges are not owned by that robot.
    ``_try_reserve_yield`` intentionally lets a yielding robot keep its current
    start node ``node_ids[0]`` while vacating an incoming reservation; those are
    counted separately as ``transient_yield_egress_overlaps`` rather than hidden.
    """
    violations: list[str] = []
    yield_egress = 0
    seen_nodes: dict[str, tuple[str, bool]] = {}
    seen_edges: dict[str, str] = {}
    for rid, nodes in sorted(coord.routes.items()):
        idx = coord.route_index.get(rid, 0)
        yielding = rid in coord.yield_tasks
        rem_nodes = nodes[idx:]
        for pos, node_id in enumerate(dict.fromkeys(rem_nodes)):
            is_egress_start = yielding and pos == 0
            if not is_egress_start and coord.node_owner.get(node_id) != rid:
                violations.append(
                    f"node {node_id!r} on {rid} route owned by {coord.node_owner.get(node_id)!r}"
                )
            prev = seen_nodes.get(node_id)
            if prev is not None and prev[0] != rid:
                if is_egress_start or prev[1]:
                    yield_egress += 1
                else:
                    violations.append(f"node {node_id!r} claimed by {prev[0]} and {rid}")
            elif prev is None:
                seen_nodes[node_id] = (rid, is_egress_start)
        edges = coord.route_edges.get(rid, ())
        for edge_id in dict.fromkeys(edges[idx:]):
            if coord.edge_owner.get(edge_id) != rid:
                violations.append(
                    f"edge {edge_id!r} on {rid} route owned by {coord.edge_owner.get(edge_id)!r}"
                )
            prev_e = seen_edges.get(edge_id)
            if prev_e is not None and prev_e != rid:
                violations.append(f"edge {edge_id!r} claimed by {prev_e} and {rid}")
            seen_edges[edge_id] = rid
    return violations, yield_egress


def run_fleet_scale(
    fleet_size: int,
    orders_per_robot: int = 2,
    max_seconds: float = 1500.0,
    dt: float = 0.5,
) -> dict[str, Any]:
    facility = load_facility(AI2_FACILITY)
    robots = _spawn_robots(facility, fleet_size)
    coord = FleetCoordinator(facility, robots)
    pairs = _station_pairs(facility)

    total_orders = fleet_size * orders_per_robot
    for i in range(total_orders):
        pickup, dropoff = pairs[i % len(pairs)]
        coord.submit(
            OrderRequest(
                order_id=f"scale-{fleet_size}-{i:04d}",
                idempotency_key=f"scale:{fleet_size}:{i:04d}:v1",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPS,
                pickup_node=pickup,
                dropoff_node=dropoff,
            ),
            t=0.0,
        )

    sim = FleetSimulator(coord, dt=dt, resolve_deadlocks=True)
    peak_active = 0
    tick_count = 0
    tick_ms: list[float] = []
    overlaps: list[str] = []
    yield_egress_total = 0
    dl_interval = 4 if fleet_size > 6 else 1
    t0 = time.monotonic()
    while coord.unfinished_orders() and sim.time < max_seconds:
        tick_count += 1
        sim.resolve_deadlocks = (tick_count % dl_interval == 1) if dl_interval > 1 else True
        ts = time.perf_counter()
        sim.step()
        tick_ms.append((time.perf_counter() - ts) * 1000.0)
        peak_active = max(peak_active, len(coord.routes))
        step_ov, step_egress = _check_exclusive_reservations(coord)
        yield_egress_total += step_egress
        if not overlaps and step_ov:
            overlaps = step_ov
    wall_s = time.monotonic() - t0

    completed = sum(1 for o in coord.orders if o.state == OrderState.COMPLETED)
    violations = list(sim.violations) + overlaps
    tick_p99_ms = round(_percentile(tick_ms, 0.99), 3)
    passed = (completed == total_orders) and (not violations)
    return {
        "scenario": "fleet_scale",
        "facility": "warehouse_ai2.yaml",
        "fleet_size": fleet_size,
        "dt_s": dt,
        "deadlock_interval_ticks": dl_interval,
        "orders_submitted": total_orders,
        "orders_completed": completed,
        "peak_active_robots": peak_active,
        "yield_egress_overlap_ticks": yield_egress_total,
        "sim_time_s": round(sim.time, 2),
        "wall_time_s": round(wall_s, 4),
        "tick_p50_ms": round(_percentile(tick_ms, 0.50), 3),
        "tick_p95_ms": round(_percentile(tick_ms, 0.95), 3),
        "tick_p99_ms": tick_p99_ms,
        "slo_fc_01_target_ms": SLO_FC_01_TARGET_MS,
        "slo_fc_01_within_target": tick_p99_ms <= SLO_FC_01_TARGET_MS,
        "violations": violations,
        "passed": passed,
    }


def run_reservation_contention(max_seconds: float = 400.0) -> dict[str, Any]:
    facility = load_facility(REF_FACILITY)
    robots = {
        "c_01": RobotState("c_01", _caps(), at_node="pick_1", battery=0.95),
        "c_02": RobotState("c_02", _caps(), at_node="drop_1", battery=0.95),
        "c_03": RobotState("c_03", _caps(), at_node="pick_2", battery=0.95),
        "c_04": RobotState("c_04", _caps(), at_node="drop_2", battery=0.95),
    }
    coord = FleetCoordinator(facility, robots)
    requests = [
        ("cnt-1", "pick_1", "drop_1"),
        ("cnt-2", "drop_1", "pick_1"),
        ("cnt-3", "pick_2", "drop_2"),
        ("cnt-4", "drop_2", "pick_2"),
    ]
    for oid, pickup, dropoff in requests:
        coord.submit(
            OrderRequest(
                order_id=oid,
                idempotency_key=f"cnt:{oid}:v1",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPS,
                pickup_node=pickup,
                dropoff_node=dropoff,
            ),
            t=0.0,
        )
    sim = FleetSimulator(coord, dt=0.25, resolve_deadlocks=True)
    peak_active = 0
    overlaps: list[str] = []
    yield_egress_total = 0
    while (coord.unfinished_orders() or coord.charge_tasks) and sim.time < max_seconds:
        sim.step()
        peak_active = max(peak_active, len(coord.routes))
        step_ov, step_egress = _check_exclusive_reservations(coord)
        yield_egress_total += step_egress
        if not overlaps and step_ov:
            overlaps = step_ov
    completed = sum(1 for o in coord.orders if o.state == OrderState.COMPLETED)
    queued_history_seen = any(
        any("queued:" in entry for entry in o.history) for o in coord.orders
    )
    violations = list(sim.violations) + overlaps
    passed = (completed == len(requests)) and (not violations) and queued_history_seen
    return {
        "scenario": "reservation_contention",
        "facility": "warehouse_ref.yaml",
        "fleet_size": 4,
        "orders_submitted": len(requests),
        "orders_completed": completed,
        "peak_active_robots": peak_active,
        "yield_egress_overlap_ticks": yield_egress_total,
        "queued_history_seen": queued_history_seen,
        "sim_time_s": round(sim.time, 2),
        "violations": violations,
        "passed": passed,
    }


def run_charging_at_scale(
    fleet_size: int = 8,
    max_seconds: float = 1200.0,
    dt: float = 0.5,
) -> dict[str, Any]:
    facility = load_facility(AI2_FACILITY)
    robots = _spawn_robots(facility, fleet_size, prefix="chg", battery=0.29)
    # Give two robots healthy charge so work proceeds while low-battery peers charge.
    robots["chg_01"].battery = 0.90
    robots["chg_02"].battery = 0.90
    coord = FleetCoordinator(
        facility,
        robots,
        min_battery=0.25,
        charge_threshold=0.30,
        charge_resume=0.80,
        charge_rate=0.02,
    )
    pairs = _station_pairs(facility)
    total_orders = 6
    for i in range(total_orders):
        pickup, dropoff = pairs[i % len(pairs)]
        coord.submit(
            OrderRequest(
                order_id=f"chg-ord-{i:02d}",
                idempotency_key=f"chg:{i:02d}:v1",
                task_type="move_pallet",
                required_capabilities=MOVE_CAPS,
                pickup_node=pickup,
                dropoff_node=dropoff,
            ),
            t=0.0,
        )

    sim = FleetSimulator(coord, dt=dt, resolve_deadlocks=True)
    bay_conflicts: list[str] = []
    low_battery_dispatches: list[str] = []
    seen_started: set[str] = set()
    overlaps: list[str] = []
    yield_egress_total = 0
    peak_charging = 0
    tick_count = 0

    while (coord.unfinished_orders() or coord.charge_tasks) and sim.time < max_seconds:
        tick_count += 1
        sim.resolve_deadlocks = tick_count % 4 == 1
        sim.step()
        peak_charging = max(peak_charging, len(coord.charge_tasks))
        claimed_nodes: dict[str, str] = {}
        for rid, task in coord.charge_tasks.items():
            prev = claimed_nodes.get(task.charge_node)
            if prev is not None and prev != rid:
                bay_conflicts.append(f"charger {task.charge_node!r} claimed by {prev} and {rid}")
            claimed_nodes[task.charge_node] = rid
        for order in coord.orders:
            if order.order_id not in seen_started and order.state is OrderState.IN_PROGRESS and order.robot_id:
                seen_started.add(order.order_id)
                if coord.robots[order.robot_id].battery < coord.min_battery:
                    low_battery_dispatches.append(order.order_id)
        step_ov, step_egress = _check_exclusive_reservations(coord)
        yield_egress_total += step_egress
        if not overlaps and step_ov:
            overlaps = step_ov

    completed = sum(1 for o in coord.orders if o.state == OrderState.COMPLETED)
    total_charge_cycles = sum(coord._charge_cycles.values())
    violations = list(sim.violations) + bay_conflicts + low_battery_dispatches + overlaps
    passed = (
        completed == total_orders
        and total_charge_cycles >= 4
        and not violations
    )
    return {
        "scenario": "charging_at_scale",
        "facility": "warehouse_ai2.yaml",
        "fleet_size": fleet_size,
        "orders_submitted": total_orders,
        "orders_completed": completed,
        "total_charge_cycles": total_charge_cycles,
        "peak_concurrent_charging": peak_charging,
        "bay_conflicts": len(bay_conflicts),
        "low_battery_dispatches": len(low_battery_dispatches),
        "yield_egress_overlap_ticks": yield_egress_total,
        "sim_time_s": round(sim.time, 2),
        "violations": violations,
        "passed": passed,
    }


def run_degraded_coordinator() -> dict[str, Any]:
    facility = load_facility(REF_FACILITY)
    robots = {
        "d_01": RobotState("d_01", _caps(), at_node="pick_1", battery=0.95),
        "d_02": RobotState("d_02", _caps(), at_node="pick_2", battery=0.95),
    }
    coord = FleetCoordinator(facility, robots)

    # Pause d_02: it must not receive dispatched orders while paused.
    coord.pause_robot("d_02", t=0.0)
    o1 = coord.submit(
        OrderRequest("deg-1", "deg:1:v1", "move_pallet", MOVE_CAPS, "pick_1", "drop_1"),
        t=0.0,
    )
    coord.assign_pending(t=0.0)
    d01_got_o1 = o1.robot_id == "d_01"

    # Without a progress report, queue_wait_estimate must report d_01 as unreported.
    wait_est = coord.queue_wait_estimate(now=0.5)
    unreported_honest = (
        wait_est["estimate_seconds"] is None and "d_01" in wait_est["unreported_robots"]
    )

    # Drop d_01 offline after its route is released (FR-F3 store-and-forward).
    coord.go_offline("d_01", t=1.0)
    o2 = coord.submit(
        OrderRequest("deg-2", "deg:2:v1", "move_pallet", MOVE_CAPS, "pick_2", "drop_2"),
        t=1.0,
    )
    coord.assign_pending(t=1.0)
    no_dispatch_while_offline_or_paused = (o2.state == OrderState.PENDING and o2.robot_id is None)

    # d_01 finishes its released base while offline; awaits reconciliation.
    route = list(coord.routes["d_01"])
    for node in route[1:]:
        coord.advance_to("d_01", node, t=2.0)
    coord.complete_route("d_01", t=3.0)
    still_awaiting_reconcile = o1.state != OrderState.COMPLETED

    # Reconnect d_01 and resume d_02; reconciliation completes o1 and o2 dispatches cleanly.
    coord.go_online("d_01", t=4.0)
    coord.resume_robot("d_02", t=4.0)
    coord.assign_pending(t=4.0)
    reconciled = o1.state == OrderState.COMPLETED
    o2_assigned_after_recovery = o2.robot_id is not None

    # Ambiguous mid-route outcome holds the robot and retains its corridor reservation.
    held_robot = o2.robot_id
    held_ok = False
    if held_robot is not None:
        held_route = list(coord.routes[held_robot])
        if len(held_route) >= 2:
            coord.advance_to(held_robot, held_route[1], t=5.0)
        coord.report_outcome(o2.order_id, confirmed=None, t=5.5)
        held_ok = (
            held_robot in coord.holds
            and not coord.robots[held_robot].available
            and o2.state == OrderState.NEEDS_VERIFICATION
        )

    checks = {
        "d01_assigned_when_d02_paused": d01_got_o1,
        "unreported_robot_wait_estimate_honest": unreported_honest,
        "no_dispatch_while_offline_or_paused": no_dispatch_while_offline_or_paused,
        "offline_completion_waits_for_reconnect": still_awaiting_reconcile,
        "reconciled_on_reconnect": reconciled,
        "queued_order_dispatched_after_recovery": o2_assigned_after_recovery,
        "ambiguous_outcome_holds_robot_and_lane": held_ok,
    }
    return {
        "scenario": "degraded_coordinator",
        "facility": "warehouse_ref.yaml",
        "fleet_size": 2,
        "checks": checks,
        "passed": all(checks.values()),
    }


def run_all(fleet_sizes: list[int], orders_per_robot: int = 2) -> tuple[dict[str, Any], int]:
    results: list[dict[str, Any]] = []
    for size in fleet_sizes:
        results.append(run_fleet_scale(size, orders_per_robot=orders_per_robot))
    results.append(run_reservation_contention())
    results.append(run_charging_at_scale())
    results.append(run_degraded_coordinator())

    all_passed = all(r["passed"] for r in results)
    report: dict[str, Any] = {
        "tool": "run_fleet_scale_check",
        "evidence": "E1",
        "evidence_note": (
            "Deterministic Python software simulation only (FleetCoordinator / "
            "FleetSimulator). Not Gazebo physics, not ROS 2, not physical validation."
        ),
        "fleet_sizes_tested": fleet_sizes,
        "orders_per_robot": orders_per_robot,
        "all_passed": all_passed,
        "scenarios": results,
    }
    return report, (0 if all_passed else 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fleet-sizes",
        default="6,12",
        help="comma-separated fleet sizes to simulate (default 6,12)",
    )
    parser.add_argument(
        "--orders-per-robot",
        type=int,
        default=2,
        help="orders submitted per robot in scale scenario (default 2)",
    )
    parser.add_argument("--out", type=Path, help="write JSON report here (default stdout)")
    args = parser.parse_args(argv)

    sizes = [int(x.strip()) for x in args.fleet_sizes.split(",") if x.strip()]
    if not sizes or any(s <= 0 for s in sizes):
        raise SystemExit("--fleet-sizes must contain positive integers")
    if args.orders_per_robot <= 0:
        raise SystemExit("--orders-per-robot must be positive")

    report, code = run_all(sizes, orders_per_robot=args.orders_per_robot)
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
