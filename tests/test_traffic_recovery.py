#!/usr/bin/env python3
"""Tests for deadlock detection, time-aware reservations, and traffic recovery.

Exercises unit, integration, persistence, HTTP API/RBAC, Gazebo asset, and
deterministic simulation scenarios (software only; no physical validation).
"""
from __future__ import annotations

import http.client
import json
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from valtoryn_facility.api import API_PREFIX, Credential, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.robot_lifecycle import FailureKind, RobotLifecycleState
from valtoryn_facility.sim import FleetSimulator
from valtoryn_facility.state_io import load_state, save_state
from valtoryn_facility.traffic_deadlock import DeadlockKind, build_wait_for_graph
from valtoryn_facility.traffic_recovery import (
    TrafficPolicyConfig,
    compute_effective_priority,
    score_yield_candidates,
)
from valtoryn_facility.traffic_reservations import TrafficReservationManager

ROOT = Path(__file__).resolve().parent.parent
MOVE_CAPS = ("navigation.autonomous", "traffic.route_following")


def _fleet(positions: dict[str, str], *, battery: float = 1.0) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="software", verified=True, verification_ref="sim:traffic")
        for name in MOVE_CAPS
    }
    return {
        rid: RobotState(rid, dict(caps), at_node=node, available=True, battery=battery)
        for rid, node in positions.items()
    }


def _order(oid: str, pickup: str, dropoff: str, *, priority: int = 0, robot_id: str = "") -> OrderRequest:
    return OrderRequest(oid, f"k:{oid}", "move_pallet", MOVE_CAPS, pickup, dropoff, priority=priority, robot_id=robot_id)


class TrafficReservationAndDetectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fac4 = load_facility(ROOT / "facilities" / "warehouse_intersection_4way.yaml")
        self.single = load_facility(ROOT / "facilities" / "single_lane_corridor.yaml")

    def test_time_window_reservations_allow_disjoint_and_block_overlap(self) -> None:
        mgr = TrafficReservationManager(self.fac4, default_grace_s=5.0)
        first = mgr.reserve("amr_01", "hub_c", 10.0, 14.0, order_id="o1")
        self.assertIsNotNone(first)
        # Overlapping request must be rejected.
        self.assertIsNone(mgr.reserve("amr_02", "hub_c", 12.0, 16.0, order_id="o2"))
        # Disjoint follow-up window succeeds.
        s, e = mgr.earliest_free_window("hub_c", 12.0, 4.0, robot_id="amr_02")
        self.assertEqual((s, e), (14.0, 18.0))
        second = mgr.reserve("amr_02", "hub_c", s, e, order_id="o2")
        self.assertIsNotNone(second)
        self.assertEqual(mgr.verify_no_conflicts(), [])

        # Overdue reservation does not expire while physically protected.
        self.assertEqual(mgr.expire_stale(50.0, protected_nodes={"hub_c": "amr_01"}), [second])
        self.assertEqual(len(mgr.active_reservations()), 1)
        self.assertEqual(mgr.release_resource("amr_01", "hub_c"), 1)
        self.assertEqual(mgr.active_reservations(), [])

    def test_no_false_positive_deadlock_when_alternative_robot_is_clear(self) -> None:
        coord = FleetCoordinator(
            self.fac4,
            _fleet({"amr_01": "bay_w", "amr_02": "bay_e", "amr_03": "charge_se"}),
        )
        coord.routes["amr_01"] = ("bay_w", "w_j")
        coord.route_edges["amr_01"] = ("e_bayw_wj",)
        coord.route_index["amr_01"] = 0
        coord._set_node_owner("bay_w", "amr_01", 0.0)
        coord._set_node_owner("w_j", "amr_01", 0.0)
        coord._set_edge_owner("e_bayw_wj", "amr_01", 0.0)
        # Pending order has amr_03 completely unblocked on the east side.
        o = coord.submit(_order("fp-1", "bay_e", "drop_south" if False else "bay_s"), 0.0)
        self.assertEqual(o.state, OrderState.PENDING)
        graph = build_wait_for_graph(
            self.fac4,
            robots=coord.robots,
            routes=coord.routes,
            route_edges=coord.route_edges,
            route_index=coord.route_index,
            node_owner=coord.node_owner,
            edge_owner=coord.edge_owner,
            pending_orders=coord.pending_orders(),
            holds=coord.holds,
            paused=coord.paused,
            offline=coord.offline,
            charge_tasks=coord.charge_tasks,
            now=1.0,
        )
        self.assertEqual(graph.findings, ())

    def test_policy_validation_and_starvation_escalation(self) -> None:
        with self.assertRaises(ValueError):
            TrafficPolicyConfig(w_priority=-1.0)
        with self.assertRaises(ValueError):
            TrafficPolicyConfig(max_recovery_attempts=0)
        pol = TrafficPolicyConfig(starvation_threshold_s=20.0, starvation_escalation_per_s=0.5)
        eff_low, starved_low = compute_effective_priority(1, 5.0, pol)
        self.assertFalse(starved_low)
        self.assertEqual(eff_low, 1.0)
        eff_esc, starved_esc = compute_effective_priority(1, 40.0, pol)
        self.assertTrue(starved_esc)
        self.assertGreater(eff_esc, 10.0)


class TrafficScenarioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fac4 = load_facility(ROOT / "facilities" / "warehouse_intersection_4way.yaml")
        self.single = load_facility(ROOT / "facilities" / "single_lane_corridor.yaml")

    # Scenario 1: Two robots entering the same narrow aisle.
    def test_scenario_1_narrow_aisle_head_on_detected_and_resolved(self) -> None:
        coord = FleetCoordinator(
            self.fac4, _fleet({"amr_01": "w_j", "amr_02": "e_j"})
        )
        coord.routes["amr_01"] = ("w_j", "hub_c", "e_j")
        coord.route_edges["amr_01"] = ("e_wj_hub", "e_hub_ej")
        coord.route_index["amr_01"] = 0
        coord.routes["amr_02"] = ("e_j", "hub_c", "w_j")
        coord.route_edges["amr_02"] = ("e_hub_ej", "e_wj_hub")
        coord.route_index["amr_02"] = 0
        coord._set_node_owner("w_j", "amr_01", 0.0)
        coord._set_node_owner("e_j", "amr_02", 0.0)
        coord._set_edge_owner("e_wj_hub", "amr_01", 0.0)
        coord._set_edge_owner("e_hub_ej", "amr_02", 0.0)

        det = coord.detect_traffic_deadlocks(1.0)
        kinds = {f["kind"] for f in det["findings"]}
        self.assertIn(DeadlockKind.NARROW_AISLE_DEADLOCK.value, kinds)
        actions = coord.resolve_traffic_deadlocks(1.0)
        self.assertTrue(any(a["status"] in ("REROUTED", "YIELDED") for a in actions))
        self.assertEqual(coord.traffic_manager.reservations.verify_no_conflicts(), [])

    # Scenario 2: Four robots approaching a 4-way intersection.
    def test_scenario_2_four_robots_4way_intersection_scheduling(self) -> None:
        coord = FleetCoordinator(
            self.fac4,
            _fleet({
                "amr_01": "w_j",
                "amr_02": "e_j",
                "amr_03": "n_j",
                "amr_04": "s_j",
            }),
            avoid_occupied_nodes=False,
        )
        orders = [
            coord.submit(_order("i1", "w_j", "bay_e", robot_id="amr_01", priority=3), 0.0),
            coord.submit(_order("i2", "e_j", "bay_w", robot_id="amr_02", priority=2), 0.0),
            coord.submit(_order("i3", "n_j", "bay_s", robot_id="amr_03", priority=1), 0.0),
            coord.submit(_order("i4", "s_j", "bay_n", robot_id="amr_04", priority=1), 0.0),
        ]
        sim = FleetSimulator(coord, dt=0.5)
        for _ in range(400):
            coord.traffic_manager.dispatch_congestion_aware(coord, sim.time)
            sim.step()
            coord.resolve_traffic_deadlocks(sim.time)
            self.assertEqual(coord.traffic_manager.reservations.verify_no_conflicts(), [])
            if all(o.state is OrderState.COMPLETED for o in orders):
                break
        self.assertEqual([o.state for o in orders], [OrderState.COMPLETED] * 4)
        self.assertEqual(sim.violations, [])

    # Scenario 3: Circular waiting between multiple robots (3-robot cycle).
    def test_scenario_3_three_robot_circular_wait(self) -> None:
        coord = FleetCoordinator(
            self.fac4, _fleet({"amr_01": "w_j", "amr_02": "n_j", "amr_03": "e_j"})
        )
        # w_j -> n_j -> e_j -> w_j circular wait over occupied/reserved junctions.
        coord.routes["amr_01"] = ("w_j", "nw", "n_j")
        coord.route_edges["amr_01"] = ("e_wj_nw", "e_nw_nj")
        coord.routes["amr_02"] = ("n_j", "ne", "e_j")
        coord.route_edges["amr_02"] = ("e_nj_ne", "e_ne_ej")
        coord.routes["amr_03"] = ("e_j", "hub_c", "w_j")
        coord.route_edges["amr_03"] = ("e_hub_ej", "e_wj_hub")
        for rid, node in (("amr_01", "w_j"), ("amr_02", "n_j"), ("amr_03", "e_j")):
            coord.route_index[rid] = 0
            coord._set_node_owner(node, rid, 0.0)

        det = coord.detect_traffic_deadlocks(2.0)
        kinds = {f["kind"] for f in det["findings"]}
        self.assertIn(DeadlockKind.MULTI_ROBOT_CYCLE.value, kinds)
        actions = coord.resolve_traffic_deadlocks(2.0)
        self.assertTrue(any(a["status"] in ("REROUTED", "YIELDED") for a in actions))
        self.assertEqual(coord.traffic_manager.reservations.verify_no_conflicts(), [])

    # Scenario 4: Blocked corridor (bypass reroute + safe hold when no bypass exists).
    def test_scenario_4_blocked_corridor_reroutes_or_holds_safely(self) -> None:
        coord = FleetCoordinator(self.fac4, _fleet({"amr_01": "bay_w"}))
        coord.submit(_order("blk-1", "bay_w", "bay_e", robot_id="amr_01"), 0.0)
        coord.assign_pending(0.5)
        coord.advance_to("amr_01", "w_j", 1.0)
        coord.set_dynamic_obstacle(nodes=("hub_c",), reason="spill", t=1.5)
        self.assertTrue(coord.reroute_robot("amr_01", t=1.5, congestion_aware=True))
        self.assertNotIn("hub_c", coord.routes["amr_01"])

        # In single-lane corridor with no bypass, coordinator keeps reservations safely.
        c2 = FleetCoordinator(self.single, _fleet({"amr_01": "bay_west"}))
        o2 = c2.submit(_order("blk-2", "bay_west", "bay_east", robot_id="amr_01"), 0.0)
        c2.assign_pending(0.5)
        c2.advance_to("amr_01", "n_west", 1.0)
        c2.set_dynamic_obstacle(nodes=("lane_mid",), reason="blocked", t=1.5)
        self.assertFalse(c2.reroute_robot("amr_01", t=1.5, congestion_aware=True))
        self.assertEqual(c2.routes["amr_01"], o2.route_nodes)

    # Scenario 5: Multiple simultaneous traffic conflicts.
    def test_scenario_5_multiple_simultaneous_conflicts_and_idempotency(self) -> None:
        coord = FleetCoordinator(
            self.fac4,
            _fleet({"amr_01": "w_j", "amr_02": "hub_c", "amr_03": "n_j", "amr_04": "s_j"}),
        )
        coord.routes["amr_01"] = ("w_j", "hub_c")
        coord.route_edges["amr_01"] = ("e_wj_hub",)
        coord.routes["amr_02"] = ("hub_c", "w_j")
        coord.route_edges["amr_02"] = ("e_wj_hub",)
        coord.routes["amr_03"] = ("n_j", "hub_c")
        coord.route_edges["amr_03"] = ("e_nj_hub",)
        coord.routes["amr_04"] = ("s_j", "hub_c")
        coord.route_edges["amr_04"] = ("e_hub_sj",)
        for rid, node in (("amr_01", "w_j"), ("amr_02", "hub_c"), ("amr_03", "n_j"), ("amr_04", "s_j")):
            coord.route_index[rid] = 0
            coord._set_node_owner(node, rid, 0.0)

        det = coord.detect_traffic_deadlocks(1.0)
        self.assertGreaterEqual(len(det["findings"]), 2)
        first = coord.resolve_traffic_deadlocks(1.0)
        self.assertTrue(first)
        # Immediate repeat within cooldown is idempotent.
        self.assertEqual(coord.resolve_traffic_deadlocks(1.2), [])
        self.assertEqual(coord.traffic_manager.reservations.verify_no_conflicts(), [])

    # Scenario 6: High-priority task keeps right-of-way during congestion.
    def test_scenario_6_high_priority_keeps_right_of_way(self) -> None:
        coord = FleetCoordinator(self.fac4, _fleet({"amr_01": "w_j", "amr_02": "e_j"}))
        coord.submit(_order("lo", "w_j", "e_j", robot_id="amr_01", priority=0), 0.0)
        coord.submit(_order("hi", "e_j", "w_j", robot_id="amr_02", priority=8), 0.0)
        # Seed active conflicting routes manually to inspect victim scoring directly.
        coord.routes["amr_01"] = ("w_j", "hub_c", "e_j")
        coord.route_edges["amr_01"] = ("e_wj_hub", "e_hub_ej")
        coord.route_index["amr_01"] = 0
        coord.routes["amr_02"] = ("e_j", "hub_c", "w_j")
        coord.route_edges["amr_02"] = ("e_hub_ej", "e_wj_hub")
        coord.route_index["amr_02"] = 0
        coord._active["amr_01"] = coord.order("lo")
        coord._active["amr_02"] = coord.order("hi")
        ranked = score_yield_candidates(
            coord, ("amr_01", "amr_02"), now=2.0,
            policy=coord.traffic_manager.policy, wait_started={"amr_01": 0.0, "amr_02": 0.0},
        )
        self.assertEqual(ranked[0]["robot_id"], "amr_01")  # low-priority yields first

    # Scenario 7: Low-priority robot waiting past threshold escalates (no starvation).
    def test_scenario_7_starvation_escalation_protects_waiting_robot(self) -> None:
        policy = TrafficPolicyConfig(starvation_threshold_s=20.0, starvation_escalation_per_s=1.0)
        coord = FleetCoordinator(
            self.fac4, _fleet({"amr_01": "w_j", "amr_02": "e_j"}), traffic_policy=policy
        )
        o_low = coord.submit(_order("st-lo", "w_j", "e_j", robot_id="amr_01", priority=0), 0.0)
        o_hi = coord.submit(_order("st-hi", "e_j", "w_j", robot_id="amr_02", priority=5), 40.0)
        coord._active["amr_01"] = o_low
        coord._active["amr_02"] = o_hi
        coord.routes["amr_01"] = ("w_j", "hub_c", "e_j")
        coord.routes["amr_02"] = ("e_j", "hub_c", "w_j")
        ranked = score_yield_candidates(
            coord, ("amr_01", "amr_02"), now=50.0,
            policy=policy, wait_started={"amr_01": 0.0, "amr_02": 48.0},
        )
        # amr_01 waited 50s (30s past threshold) and now outranks fresh priority-5 amr_02.
        self.assertEqual(ranked[0]["robot_id"], "amr_02")
        self.assertTrue(ranked[1]["starved"])

    # Scenario 8: A robot becomes unavailable during deadlock recovery.
    def test_scenario_8_robot_unavailable_during_deadlock_recovery(self) -> None:
        coord = FleetCoordinator(
            self.fac4, _fleet({"amr_01": "bay_w", "amr_02": "bay_e", "amr_03": "charge_nw"})
        )
        o1 = coord.submit(_order("u1", "bay_w", "bay_e", robot_id="amr_01", priority=4), 0.0)
        coord.assign_pending(0.5)
        coord.routes["amr_02"] = ("bay_e", "e_j", "hub_c", "w_j")
        coord.route_edges["amr_02"] = ("e_ej_baye", "e_hub_ej", "e_wj_hub")
        coord.route_index["amr_02"] = 0
        coord._set_node_owner("bay_e", "amr_02", 0.5)

        # amr_01 fails mid-conflict; reassignment transfers u1 while traffic manager recovers cleanly.
        res = coord.mark_robot_unavailable(
            "amr_01", FailureKind.HEARTBEAT_TIMEOUT.value, 1.0, release_reservations="all"
        )
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.UNAVAILABLE)
        self.assertTrue(res["reassigned"] or o1.state is OrderState.PENDING)
        coord.resolve_traffic_deadlocks(1.5)
        self.assertEqual(coord.verify_ownership_consistency(), [])
        self.assertEqual(coord.traffic_manager.reservations.verify_no_conflicts(), [])

    def test_coordinator_restart_preserves_traffic_state_and_loop_bound(self) -> None:
        policy = TrafficPolicyConfig(max_recovery_attempts=2, recovery_cooldown_s=0.0)
        coord = FleetCoordinator(
            self.single, _fleet({"amr_01": "bay_west", "amr_02": "bay_east"}), traffic_policy=policy
        )
        coord.traffic_manager.reservations.reserve("amr_01", "lane_mid", 1.0, 5.0, is_edge=True, order_id="p1")
        coord.routes["amr_01"] = ("bay_west", "n_west", "lane_w", "lane_mid", "lane_e")
        coord.route_edges["amr_01"] = ("e_bayw_nwest", "e_nwest_lanew", "e_lanew_lanemid", "e_lanemid_lanee")
        coord.routes["amr_02"] = ("bay_east", "n_east", "lane_e", "lane_mid")
        coord.route_edges["amr_02"] = ("e_neast_baye", "e_lanee_neast", "e_lanemid_lanee")
        coord._set_node_owner("lane_mid", "amr_01", 0.0)
        coord._set_node_owner("lane_e", "amr_02", 0.0)
        coord.pause_robot("amr_01", 0.0, reason="test pause")
        coord.pause_robot("amr_02", 0.0, reason="test pause")
        coord.resolve_traffic_deadlocks(1.0)
        coord.resolve_traffic_deadlocks(2.0)
        backoff = coord.resolve_traffic_deadlocks(3.0)
        self.assertTrue(any(a["status"] == "WAIT_BACKOFF" for a in backoff))

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "traffic_state.json"
            save_state(coord, path)
            restored = load_state(self.single, path)
        self.assertEqual(len(restored.traffic_manager.reservations.active_reservations()), 1)
        self.assertEqual(restored.traffic_manager._attempt_counts, coord.traffic_manager._attempt_counts)

    def test_gazebo_4way_world_and_facility_match(self) -> None:
        errs, warns = self.fac4.validate()
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])
        sdf_root = ROOT / "worlds" / "warehouse_intersection_4way.sdf"
        sdf_pkg = ROOT / "src" / "valtoryn_bringup" / "worlds" / "warehouse_intersection_4way.sdf"
        self.assertEqual(sdf_root.read_bytes(), sdf_pkg.read_bytes())
        tree = ET.fromstring(sdf_root.read_text(encoding="utf-8"))
        models = {m.attrib.get("name") for m in tree.findall(".//model")}
        self.assertIn("rack_nw", models)
        self.assertIn("station_bay_west", models)


class TrafficApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fac = load_facility(ROOT / "facilities" / "warehouse_intersection_4way.yaml")
        self.wms = Credential("wms", "wms-tok", frozenset({"wms"}))
        self.op = Credential("op", "op-tok", frozenset({"operator"}))
        self.coord = FleetCoordinator(self.fac, _fleet({"amr_01": "bay_w", "amr_02": "bay_e"}))
        self.service = OrderService(self.fac, self.coord, clock=lambda: 0.0)
        self.server = make_server(
            self.service, host="127.0.0.1", port=0, log=None, credentials=(self.wms, self.op)
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.service.recorder.close()
        self.thread.join(timeout=5)

    def _call(self, method: str, path: str, body=None, token: str | None = None):
        host, port = self.server.server_address[:2]
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        conn = http.client.HTTPConnection(host, port, timeout=10)
        try:
            conn.request(method, API_PREFIX + path, body=data, headers=headers)
            resp = conn.getresponse()
            return resp.status, json.loads(resp.read() or b"{}")
        finally:
            conn.close()

    def test_traffic_endpoints_rbac_and_dashboard(self) -> None:
        self.assertEqual(self._call("GET", "/traffic")[0], 401)
        self.assertEqual(self._call("POST", "/traffic/resolve", {}, token=self.wms.token)[0], 403)
        status, snap = self._call("GET", "/traffic", token=self.wms.token)
        self.assertEqual(status, 200)
        self.assertIn("wait_for_graph", snap)
        self.assertIn("reservations", snap)
        status, res = self._call("POST", "/traffic/resolve", {"time": 1.0}, token=self.op.token)
        self.assertEqual(status, 200)
        self.assertIn("actions", res)
        status, dash = self._call("GET", "/dashboard/state", token=self.op.token)
        self.assertEqual(status, 200)
        self.assertIn("traffic", dash)


if __name__ == "__main__":
    unittest.main()
