"""Reproducible multi-robot traffic simulation scenarios on existing facility maps."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator
from .dispatch import OrderRequest, RobotState
from .facility_model import load_facility
from .traffic_deadlock import DeadlockKind
from .traffic_policies import (
    RightOfWayPolicy,
    RightOfWayRequest,
    TrafficIncidentRegistry,
    recommend_deadlock_recovery,
    select_right_of_way,
)
from .twin_core import DEFAULT_ROBOT_CAPS

INTERSECTION_FACILITY = (
    Path(__file__).resolve().parents[3] / "facilities" / "warehouse_intersection_4way.yaml"
)

TRAFFIC_SCENARIOS = (
    "shared_corridor",
    "opposing_narrow_aisle",
    "four_way_intersection",
    "congested_loading_station",
    "simultaneous_reservations",
    "robot_failure_with_reservation",
    "comms_loss_with_reservation",
    "temporary_obstacle_blockage",
    "deadlock_detect_and_recover",
    "high_density_traffic",
)


def _build_coordinator(robot_count: int = 4) -> FleetCoordinator:
    facility = load_facility(INTERSECTION_FACILITY)
    node_ids = sorted(facility.nodes)
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=node_ids[i % len(node_ids)],
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.90,
        )
        for i in range(robot_count)
    }
    return FleetCoordinator(facility, robots, avoid_occupied_nodes=True)


def run_traffic_scenario(scenario_id: str, *, seed: int = 42) -> dict[str, Any]:
    """Run one deterministic traffic coordination scenario (no external simulator required)."""
    if scenario_id not in TRAFFIC_SCENARIOS:
        raise KeyError(
            f"unknown traffic scenario {scenario_id!r}; expected {TRAFFIC_SCENARIOS}"
        )

    coord = _build_coordinator(6 if scenario_id == "high_density_traffic" else 4)
    res_mgr = coord.traffic_manager.reservations
    intersections = sorted(res_mgr.intersections)
    narrow_edges = sorted(res_mgr.narrow_aisles)
    target_node = intersections[0] if intersections else next(iter(coord.facility.nodes))
    target_edge = narrow_edges[0] if narrow_edges else next(iter(coord.facility.edges))

    if scenario_id == "shared_corridor":
        r1 = res_mgr.reserve("amr_01", target_edge, 0.0, 5.0, is_edge=True, direction="a->b")
        r2_overlap = res_mgr.reserve("amr_02", target_edge, 2.0, 7.0, is_edge=True, direction="a->b")
        r2_seq = res_mgr.reserve("amr_02", target_edge, 5.0, 10.0, is_edge=True, direction="a->b")
        result: dict[str, Any] = {
            "first_granted": r1 is not None,
            "overlap_rejected": r2_overlap is None,
            "sequential_granted": r2_seq is not None,
            "conflicts": res_mgr.verify_no_conflicts(),
        }

    elif scenario_id == "opposing_narrow_aisle":
        r1 = res_mgr.reserve("amr_01", target_edge, 0.0, 6.0, is_edge=True, direction="u->v")
        r2 = res_mgr.reserve("amr_02", target_edge, 1.0, 7.0, is_edge=True, direction="v->u")
        win = res_mgr.earliest_free_window(target_edge, 1.0, 4.0, robot_id="amr_02")
        result = {
            "first_granted": r1 is not None,
            "opposing_rejected": r2 is None,
            "next_free_window": list(win),
        }

    elif scenario_id == "four_way_intersection":
        reqs = [
            RightOfWayRequest("amr_01", target_node, 1.0, task_priority=1),
            RightOfWayRequest("amr_02", target_node, 1.2, task_priority=3),
            RightOfWayRequest("amr_03", target_node, 1.5, emergency_safety=True, task_priority=0),
            RightOfWayRequest("amr_04", target_node, 0.5, task_priority=1, wait_duration_s=45.0),
        ]
        ordered = select_right_of_way(reqs, RightOfWayPolicy.AGING, starvation_threshold_s=30.0)
        order_ids = [r.robot_id for r in ordered]
        result = {
            "intersection": target_node,
            "order": order_ids,
            "emergency_first": order_ids[0] == "amr_03",
            "starved_before_fresh_low": order_ids.index("amr_04") < order_ids.index("amr_01"),
        }

    elif scenario_id == "congested_loading_station":
        res_mgr.reserve("amr_01", target_node, 0.0, 10.0, priority=2)
        res_mgr.enqueue_request("amr_02", target_node, priority=1, requested_at=1.0)
        res_mgr.enqueue_request("amr_03", target_node, priority=4, requested_at=2.0)
        q = res_mgr.queued_requests(target_node)[target_node]
        result = {
            "queue_order": [e["robot_id"] for e in q],
            "highest_priority_first": q[0]["robot_id"] == "amr_03",
        }

    elif scenario_id == "simultaneous_reservations":
        r1 = res_mgr.reserve("amr_01", target_node, 0.0, 5.0, idempotency_key="sim-k1")
        r1_dup = res_mgr.reserve("amr_01", target_node, 0.0, 5.0, idempotency_key="sim-k1")
        r2 = res_mgr.reserve("amr_02", target_node, 0.0, 5.0, idempotency_key="sim-k2")
        result = {
            "idempotent_same_id": r1 is not None and r1_dup is not None and r1.reservation_id == r1_dup.reservation_id,
            "conflicting_robot_rejected": r2 is None,
            "conflicts": res_mgr.verify_no_conflicts(),
        }

    elif scenario_id == "robot_failure_with_reservation":
        res_mgr.reserve("amr_01", target_node, 0.0, 5.0)
        coord.mark_robot_unavailable("amr_01", "NAV_FAILURE", 2.0, release_reservations="all")
        active = [r for r in res_mgr.active_reservations() if r.robot_id == "amr_01"]
        result = {"active_after_failure": len(active), "conflicts": res_mgr.verify_no_conflicts()}

    elif scenario_id == "comms_loss_with_reservation":
        res_mgr.reserve("amr_01", target_node, 0.0, 5.0, grace_s=2.0)
        expired = res_mgr.expire_stale(10.0)
        result = {"expired_count": len(expired), "conflicts": res_mgr.verify_no_conflicts()}

    elif scenario_id == "temporary_obstacle_blockage":
        reg = TrafficIncidentRegistry()
        inc = reg.report(target_edge, resource_kind="edge", severity="blocking", reason="fallen pallet", now=1.0, expires_at=20.0)
        blocked_n, blocked_e = reg.blocked_resources(now=5.0)
        reg.resolve(inc.incident_id)
        after_n, after_e = reg.blocked_resources(now=6.0)
        result = {
            "edge_blocked": target_edge in blocked_e and not blocked_n,
            "cleared_after_resolve": target_edge not in after_e and not after_n,
        }

    elif scenario_id == "deadlock_detect_and_recover":
        from .traffic_deadlock import DeadlockFinding

        finding = DeadlockFinding(
            signature="NARROW_AISLE_DEADLOCK:amr_01-amr_02:e1",
            kind=DeadlockKind.NARROW_AISLE_DEADLOCK,
            robots=("amr_01", "amr_02"),
            resources=(target_edge,),
            detail="opposing robots",
            detected_at=1.0,
        )
        rec = recommend_deadlock_recovery(finding, coord)
        result = {"recommendation": rec, "has_action": rec["action"] == "YIELD_TO_SIDING"}

    else:  # high_density_traffic
        picks = [n for n in sorted(coord.facility.nodes) if "pick" in n]
        drops = [n for n in sorted(coord.facility.nodes) if "drop" in n]
        for i in range(6):
            p = picks[i % len(picks)] if picks else sorted(coord.facility.nodes)[0]
            d = drops[i % len(drops)] if drops else sorted(coord.facility.nodes)[-1]
            if p == d:
                continue
            coord.submit(
                OrderRequest(
                    order_id=f"hd-{i:02d}",
                    idempotency_key=f"hd-k-{i:02d}",
                    task_type="move_pallet",
                    required_capabilities=("navigation.autonomous", "traffic.route_following"),
                    pickup_node=p,
                    dropoff_node=d,
                    priority=(i % 4) + 1,
                )
            )
        started = coord.traffic_manager.dispatch_congestion_aware(coord, now=0.0)
        result = {
            "dispatched": len(started),
            "conflicts": res_mgr.verify_no_conflicts(),
        }

    return {
        "scenario": scenario_id,
        "seed": seed,
        "evidence": "simulated",
        "result": result,
    }


def run_all_traffic_scenarios(*, seed: int = 42) -> list[dict[str, Any]]:
    return [run_traffic_scenario(s, seed=seed) for s in TRAFFIC_SCENARIOS]
