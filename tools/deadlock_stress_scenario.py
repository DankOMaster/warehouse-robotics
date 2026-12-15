#!/usr/bin/env python3
"""Dynamic obstacle & head-on deadlock stress-test scenario.

Two modes:
  1. Default (offline software verification): exercises ``FleetCoordinator`` and
     ``FleetSimulator`` over ``facilities/warehouse_ref.yaml`` with three AMRs
     (``amr_01``, ``amr_02``, ``amr_03``) and dynamic bypass blocks across
     three phases:
       * Phase 1: Head-on orders on the north aisle with bypass open -> automatic
         bypass routing.
       * Phase 2: Head-on standoff in the north aisle while ``amr_03`` and a
         dynamic obstacle block the central and south bypasses -> deadlock
         detected, yielding robot safely clears to a siding without occupancy
         violations, primary robot transits, yielded robot completes.
       * Phase 3: Mid-route dynamic obstacle blocks ``aisle_n_mid`` ahead of an
         ``IN_PROGRESS`` robot while the bypass opens -> live atomic re-routing.
     Writes ``generated/deadlock_stress_report.json``.

  2. ``--ros`` mode (for ``deadlock_stress_test.launch.py`` in ROS 2 / Gazebo
     Harmonic): drives ``/model/dynamic_obstacle_bypass/cmd_vel`` and
     ``/model/moving_obstacle/cmd_vel`` onto the bypass routes and submits
     competing 3-robot head-on orders to ``fleet_ros_bridge``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_facility.coordinator import FleetCoordinator, OrderState  # noqa: E402
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState  # noqa: E402
from valtoryn_facility.facility_model import load_facility  # noqa: E402
from valtoryn_facility.occupancy import occupancy_violations  # noqa: E402
from valtoryn_facility.sim import FleetSimulator  # noqa: E402

MOVE_CAPABILITIES = ("navigation.autonomous", "traffic.route_following")


def build_three_robot_fleet(
    positions: dict[str, str] | None = None,
) -> dict[str, RobotState]:
    """Three verified AMRs matching the 3-robot Gazebo/Nav2 fleet configuration."""
    pos = positions or {
        "amr_01": "west_n",
        "amr_02": "east_n",
        "amr_03": "aisle_s_mid",
    }
    navigation = Capability(
        "navigation.autonomous",
        "navigation",
        verified=True,
        verification_ref="sim:deadlock_stress_scenario",
    )
    traffic = Capability(
        "traffic.route_following",
        "traffic",
        verified=True,
        verification_ref="sim:deadlock_stress_scenario",
    )
    caps = {"navigation.autonomous": navigation, "traffic.route_following": traffic}
    return {
        rid: RobotState(
            robot_id=rid,
            capabilities=dict(caps),
            at_node=node,
            battery=0.95,
        )
        for rid, node in pos.items()
    }


def _check_occupancy(coordinator: FleetCoordinator) -> list[str]:
    found: list[str] = []
    for rid, robot in coordinator.robots.items():
        if robot.at_node not in coordinator.facility.nodes:
            continue
        pose = coordinator.facility.nodes[robot.at_node].pose
        for v in occupancy_violations(
            coordinator.facility, coordinator, rid, pose.x, pose.y
        ):
            found.append(f"{rid}@{robot.at_node}: {v}")
    return found


def run_offline_stress_test(max_seconds: float = 300.0) -> dict[str, Any]:
    facility = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
    phases: list[dict[str, Any]] = []
    all_violations: list[str] = []

    # ---- Phase 1: Head-on with open bypass -> automatic bypass routing ----
    c1 = FleetCoordinator(
        facility,
        build_three_robot_fleet(
            {"amr_01": "west_n", "amr_02": "east_n", "amr_03": "charge_west"}
        ),
    )
    c1.submit(
        OrderRequest(
            "p1-east", "p1-east-k", "move_pallet", MOVE_CAPABILITIES,
            "west_n", "east_n", priority=2, robot_id="amr_01",
        ),
        0.0,
    )
    c1.submit(
        OrderRequest(
            "p1-west", "p1-west-k", "move_pallet", MOVE_CAPABILITIES,
            "east_n", "west_n", priority=1, robot_id="amr_02",
        ),
        0.0,
    )
    sim1 = FleetSimulator(c1, dt=0.25, resolve_deadlocks=True)
    rep1 = sim1.run(max_seconds=max_seconds)
    r1_nodes = c1.order("p1-east").route_nodes
    r2_nodes = c1.order("p1-west").route_nodes
    p1_ok = (
        rep1["converged"]
        and not rep1["violations"]
        and c1.order("p1-east").state is OrderState.COMPLETED
        and c1.order("p1-west").state is OrderState.COMPLETED
        and r1_nodes != tuple(reversed(r2_nodes))
    )
    phases.append(
        {
            "id": "phase_1_bypass_routing",
            "pass": p1_ok,
            "amr_01_route": list(r1_nodes),
            "amr_02_route": list(r2_nodes),
            "sim_time": rep1["sim_time"],
        }
    )
    all_violations.extend(rep1["violations"])

    # ---- Phase 2: Head-on in north aisle + dynamic obstacle & amr_03 block bypass ----
    c2 = FleetCoordinator(
        facility,
        build_three_robot_fleet(
            {"amr_01": "west_n", "amr_02": "east_n", "amr_03": "aisle_s_mid"}
        ),
        avoid_occupied_nodes=True,
    )
    # Central aisle blocked by dynamic_obstacle_bypass; south aisle occupied by amr_03
    # plus dynamic obstacle at aisle_c_mid and aisle_s_mid.
    c2.set_dynamic_obstacle(
        nodes=("aisle_c_mid", "aisle_s_mid"),
        reason="dynamic_obstacle_bypass + amr_03",
        t=0.0,
    )
    o_a = c2.submit(
        OrderRequest(
            "p2-headon-1", "p2-1", "move_pallet", MOVE_CAPABILITIES,
            "west_n", "east_n", priority=5, robot_id="amr_01",
        ),
        0.0,
    )
    o_b = c2.submit(
        OrderRequest(
            "p2-headon-2", "p2-2", "move_pallet", MOVE_CAPABILITIES,
            "east_n", "west_n", priority=1, robot_id="amr_02",
        ),
        0.0,
    )
    c2.assign_pending(0.25)
    detected = c2.detect_deadlocks()
    resolutions = c2.resolve_deadlocks(0.5)
    sim2 = FleetSimulator(c2, dt=0.25, resolve_deadlocks=True)
    sim2.time = 0.5
    occ_violations: list[str] = []
    for _ in range(int(max_seconds / sim2.dt)):
        if not c2.unfinished_orders() and not c2.yield_tasks:
            break
        sim2.step()
        occ_violations.extend(_check_occupancy(c2))
    rep2 = sim2.report()
    p2_ok = (
        bool(detected)
        and any(a.get("action") == "yield_to_siding" for a in resolutions)
        and o_a.state is OrderState.COMPLETED
        and o_b.state is OrderState.COMPLETED
        and not occ_violations
        and not rep2["violations"]
    )
    phases.append(
        {
            "id": "phase_2_headon_deadlock_resolution",
            "pass": p2_ok,
            "deadlocks_detected": len(detected),
            "resolution_actions": resolutions,
            "amr_01_state": o_a.state.value,
            "amr_02_state": o_b.state.value,
            "occupancy_violations": occ_violations,
            "sim_time": rep2["sim_time"],
        }
    )
    all_violations.extend(rep2["violations"])
    all_violations.extend(occ_violations)

    # ---- Phase 3: Mid-route dynamic obstacle injection -> live re-routing ----
    c3 = FleetCoordinator(
        facility,
        build_three_robot_fleet(
            {"amr_01": "west_n", "amr_02": "drop_2", "amr_03": "charge_west"}
        ),
        avoid_occupied_nodes=True,
    )
    o3 = c3.submit(
        OrderRequest(
            "p3-reroute", "p3-1", "move_pallet", MOVE_CAPABILITIES,
            "west_n", "east_n", priority=1, robot_id="amr_01",
        ),
        0.0,
    )
    c3.assign_pending(0.25)
    initial_route = tuple(o3.route_nodes)
    # Advance amr_01 to aisle_w_n, then inject dynamic obstacle directly ahead at aisle_n_mid.
    c3.advance_to("amr_01", "aisle_w_n", 1.5)
    c3.set_dynamic_obstacle(nodes=("aisle_n_mid",), reason="moving_obstacle_north", t=2.0)
    rerouted_ids = c3.reroute_impacted(t=2.0)
    rerouted_route = tuple(o3.route_nodes)

    sim3 = FleetSimulator(c3, dt=0.25, resolve_deadlocks=True)
    sim3.time = 2.0
    rep3 = sim3.run(max_seconds=max_seconds)
    p3_ok = (
        "amr_01" in rerouted_ids
        and "aisle_n_mid" not in rerouted_route
        and rerouted_route != initial_route
        and o3.state is OrderState.COMPLETED
        and not rep3["violations"]
    )
    phases.append(
        {
            "id": "phase_3_dynamic_rerouting",
            "pass": p3_ok,
            "initial_route": list(initial_route),
            "rerouted_route": list(rerouted_route),
            "rerouted_robots": rerouted_ids,
            "order_state": o3.state.value,
            "sim_time": rep3["sim_time"],
        }
    )
    all_violations.extend(rep3["violations"])

    # ---- Phase 4: 3-robot high-density congestion (3-way cycle + dual chargers) ----
    congestion_path = ROOT / "facilities" / "warehouse_3robot_congestion.yaml"
    congestion_facility = load_facility(congestion_path)
    c4 = FleetCoordinator(
        congestion_facility,
        build_three_robot_fleet(
            {"amr_01": "aisle_w_n", "amr_02": "aisle_w_c", "amr_03": "aisle_w_s"}
        ),
        avoid_occupied_nodes=True,
        charge_threshold=0.30,
        charge_resume=0.80,
        charge_rate=0.05,
    )
    o4_1 = c4.submit(
        OrderRequest(
            "p4-3way-1", "p4-1", "move_pallet", MOVE_CAPABILITIES,
            "aisle_w_c", "aisle_c_mid", priority=5, robot_id="amr_01",
        ),
        0.0,
    )
    o4_2 = c4.submit(
        OrderRequest(
            "p4-3way-2", "p4-2", "move_pallet", MOVE_CAPABILITIES,
            "aisle_w_s", "aisle_s_mid", priority=3, robot_id="amr_02",
        ),
        0.0,
    )
    o4_3 = c4.submit(
        OrderRequest(
            "p4-3way-3", "p4-3", "move_pallet", MOVE_CAPABILITIES,
            "aisle_w_n", "aisle_n_mid", priority=1, robot_id="amr_03",
        ),
        0.0,
    )
    c4.assign_pending(0.25)
    p4_detected = c4.detect_deadlocks()
    p4_cycles = [f for f in p4_detected if f.get("kind") == "wait_for_cycle" and f.get("size", 0) >= 3]
    p4_resolutions = c4.resolve_deadlocks(0.5)
    sim4 = FleetSimulator(c4, dt=0.25, resolve_deadlocks=True)
    sim4.time = 0.5
    p4_occ_violations: list[str] = []
    for _ in range(int(max_seconds / sim4.dt)):
        if not c4.unfinished_orders() and not c4.yield_tasks:
            break
        sim4.step()
        p4_occ_violations.extend(_check_occupancy(c4))

    # Exercise dual charging bays concurrently after congestion clears.
    c4.set_battery("amr_01", 0.18, sim4.time)
    c4.set_battery("amr_03", 0.20, sim4.time)
    claimed_chargers = {task.charge_node for task in c4.charge_tasks.values()}
    for _ in range(int(max_seconds / sim4.dt)):
        if not c4.charge_tasks:
            break
        sim4.step()
        p4_occ_violations.extend(_check_occupancy(c4))
    rep4 = sim4.report()
    p4_analytics = c4.analytics(sim4.time)
    p4_ok = (
        bool(p4_cycles)
        and any(a.get("action") == "break_cycle_yield" for a in p4_resolutions)
        and len(claimed_chargers) == 2
        and o4_1.state is OrderState.COMPLETED
        and o4_2.state is OrderState.COMPLETED
        and o4_3.state is OrderState.COMPLETED
        and p4_analytics["fleet"]["total_charge_cycles"] >= 2
        and not p4_occ_violations
        and not rep4["violations"]
    )
    phases.append(
        {
            "id": "phase_4_3robot_congestion_and_dual_chargers",
            "pass": p4_ok,
            "three_way_cycles": p4_cycles,
            "resolution_actions": p4_resolutions,
            "claimed_chargers": sorted(claimed_chargers),
            "charge_cycles": p4_analytics["fleet"]["total_charge_cycles"],
            "occupancy_violations": p4_occ_violations,
            "sim_time": rep4["sim_time"],
        }
    )
    all_violations.extend(rep4["violations"])
    all_violations.extend(p4_occ_violations)

    criteria = [
        {
            "id": "D1",
            "pass": p1_ok,
            "detail": "Head-on robots use bypass aisle automatically when bypass is unobstructed",
        },
        {
            "id": "D2",
            "pass": p2_ok,
            "detail": "Head-on deadlock with bypass blocked is detected and resolved via siding yield without occupancy violations",
        },
        {
            "id": "D3",
            "pass": p3_ok,
            "detail": "Active route blocked mid-transit by dynamic obstacle re-routes atomically via free bypass",
        },
        {
            "id": "D4",
            "pass": p4_ok,
            "detail": "3-way intersection wait-for cycle is broken cleanly and dual charging bays serve concurrent low-battery robots",
        },
        {
            "id": "D5",
            "pass": all(p["pass"] for p in phases) and not all_violations,
            "detail": "All four stress phases complete with zero reservation/occupancy violations",
        },
    ]

    return {
        "scenario": "dynamic_obstacle_and_deadlock_stress",
        "evidence": "simulated",
        "passed": all(c["pass"] for c in criteria),
        "phases": phases,
        "criteria": criteria,
        "violations": all_violations,
    }


def run_ros_driver() -> int:
    """ROS 2 driver for ``deadlock_stress_test.launch.py`` inside Gazebo Harmonic."""
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.node import Node
    import valtoryn_interfaces.srv as iface_srvs

    rclpy.init()
    node = Node("deadlock_stress_driver")
    pub_bypass = node.create_publisher(Twist, "/model/dynamic_obstacle_bypass/cmd_vel", 10)
    pub_moving = node.create_publisher(Twist, "/model/moving_obstacle/cmd_vel", 10)
    submit_cli = node.create_client(iface_srvs.SubmitOrder, "/fleet/submit_order")
    status_cli = node.create_client(iface_srvs.GetOrderStatus, "/fleet/order_status")

    try:
        node.get_logger().info("Waiting for /fleet/submit_order...")
        if not submit_cli.wait_for_service(timeout_sec=90.0):
            node.get_logger().error("/fleet/submit_order never became available")
            return 2

        # Drive dynamic_obstacle_bypass toward central bypass corridor (x=0, y=0)
        twist = Twist()
        twist.linear.x = 0.6
        twist.linear.y = 0.45
        for _ in range(25):
            pub_bypass.publish(twist)
            pub_moving.publish(Twist())
            rclpy.spin_once(node, timeout_sec=0.2)
        pub_bypass.publish(Twist())

        orders = [
            ("stress-headon-1", "stress:h1", "west_n", "east_n", 5, "amr_01"),
            ("stress-headon-2", "stress:h2", "east_n", "west_n", 1, "amr_02"),
            ("stress-bypass-3", "stress:b3", "aisle_s_mid", "east_s", 2, "amr_03"),
        ]
        for oid, key, pickup, dropoff, prio, rid in orders:
            req = iface_srvs.SubmitOrder.Request()
            req.order_id = oid
            req.idempotency_key = key
            req.task_type = "move_pallet"
            req.required_capabilities = list(MOVE_CAPABILITIES)
            req.pickup_node = pickup
            req.dropoff_node = dropoff
            req.require_verified = True
            req.priority = prio
            req.robot_id = rid
            fut = submit_cli.call_async(req)
            rclpy.spin_until_future_complete(node, fut, timeout_sec=15.0)
            node.get_logger().info(f"Submitted {oid} ({pickup}->{dropoff}, {rid})")

        deadline = time.monotonic() + 300.0
        pending = {o[0] for o in orders}
        terminal: dict[str, str] = {}
        while pending and time.monotonic() < deadline:
            for oid in list(pending):
                sreq = iface_srvs.GetOrderStatus.Request()
                sreq.order_id = oid
                sfut = status_cli.call_async(sreq)
                rclpy.spin_until_future_complete(node, sfut, timeout_sec=5.0)
                if sfut.done() and sfut.result() is not None:
                    st = sfut.result().state
                    if st in ("COMPLETED", "FAILED", "REJECTED", "CANCELLED"):
                        pending.discard(oid)
                        terminal[oid] = st
                        node.get_logger().info(f"Order {oid} -> {st}")
            time.sleep(1.0)
        return 0 if all(terminal.get(o[0]) == "COMPLETED" for o in orders) else 1
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "generated" / "deadlock_stress_report.json",
    )
    parser.add_argument("--max-seconds", type=float, default=300.0)
    parser.add_argument(
        "--ros",
        action="store_true",
        help="run the live ROS 2 / Gazebo obstacle & head-on order driver",
    )
    args = parser.parse_args(argv)

    if args.ros:
        return run_ros_driver()

    report = run_offline_stress_test(max_seconds=args.max_seconds)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for c in report["criteria"]:
        print(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(
        f"report written to "
        f"{args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}"
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
