#!/usr/bin/env python3
"""Tests for versioned/idempotent reservations, right-of-way policies, traffic
incidents, safe backtracking, deadlock advice, 10 traffic scenarios, and APIs."""
from __future__ import annotations

import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from valtoryn_facility.api import Credential, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.traffic_deadlock import DeadlockFinding, DeadlockKind
from valtoryn_facility.traffic_policies import (
    RightOfWayPolicy,
    RightOfWayRequest,
    TrafficIncidentRegistry,
    recommend_deadlock_recovery,
    select_right_of_way,
    validate_safe_backtrack,
)
from valtoryn_facility.traffic_reservations import TrafficReservationManager
from valtoryn_facility.traffic_scenarios import (
    TRAFFIC_SCENARIOS,
    run_all_traffic_scenarios,
    run_traffic_scenario,
)
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parents[1] / "facilities" / "warehouse_intersection_4way.yaml"


def _make_coord() -> FleetCoordinator:
    facility = load_facility(FACILITY_PATH)
    nodes = sorted(facility.nodes)
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=nodes[i % len(nodes)],
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.90,
        )
        for i in range(4)
    }
    return FleetCoordinator(facility, robots, avoid_occupied_nodes=True)


class ReservationHardeningTests(unittest.TestCase):
    def test_idempotent_reserve_and_stale_generation_release_rejected(self) -> None:
        mgr = TrafficReservationManager(load_facility(FACILITY_PATH))
        r1 = mgr.reserve("amr_01", "n_center", 0.0, 5.0, idempotency_key="k-1")
        r1_dup = mgr.reserve("amr_01", "n_center", 0.0, 5.0, idempotency_key="k-1")
        self.assertIsNotNone(r1)
        self.assertIsNotNone(r1_dup)
        assert r1 is not None and r1_dup is not None
        self.assertEqual(r1.reservation_id, r1_dup.reservation_id)
        self.assertEqual(r1.generation, 1)

        with self.assertRaises(ValueError):
            mgr.safe_release("amr_01", "n_center", expected_generation=99)

        released = mgr.safe_release("amr_01", "n_center", expected_generation=r1.generation)
        self.assertEqual(released, 1)
        self.assertEqual(mgr.verify_no_conflicts(), [])

    def test_concurrent_reservation_grants_exactly_one_owner(self) -> None:
        mgr = TrafficReservationManager(load_facility(FACILITY_PATH))
        granted: list[str] = []
        lock = threading.Lock()

        def try_reserve(rid: str) -> None:
            res = mgr.reserve(rid, "n_center", 0.0, 10.0)
            if res is not None:
                with lock:
                    granted.append(rid)

        threads = [threading.Thread(target=try_reserve, args=(f"amr_{i:02d}",)) for i in range(1, 9)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=5.0)

        self.assertEqual(len(granted), 1)
        self.assertEqual(mgr.verify_no_conflicts(), [])

    def test_priority_reservation_queue(self) -> None:
        mgr = TrafficReservationManager(load_facility(FACILITY_PATH))
        mgr.enqueue_request("amr_01", "n_load", priority=1, requested_at=1.0)
        mgr.enqueue_request("amr_02", "n_load", priority=5, requested_at=2.0)
        mgr.enqueue_request("amr_03", "n_load", priority=5, requested_at=1.5)
        q = mgr.queued_requests("n_load")["n_load"]
        self.assertEqual([e["robot_id"] for e in q], ["amr_03", "amr_02", "amr_01"])


class RightOfWayAndPolicyTests(unittest.TestCase):
    def test_all_six_policies_and_safety_override(self) -> None:
        reqs = [
            RightOfWayRequest("r_low", "x", requested_at=0.5, task_priority=1, deadline_t=50.0, capability_rank=1, wait_duration_s=40.0),
            RightOfWayRequest("r_hi", "x", requested_at=2.0, task_priority=5, deadline_t=10.0, capability_rank=2, wait_duration_s=1.0),
            RightOfWayRequest("r_cap", "x", requested_at=3.0, task_priority=2, deadline_t=30.0, capability_rank=9, wait_duration_s=1.0),
            RightOfWayRequest("r_em", "x", requested_at=4.0, task_priority=0, emergency_safety=True, deadline_t=99.0, capability_rank=0),
        ]
        # Emergency safety always wins under every policy.
        for policy in RightOfWayPolicy:
            ordered = select_right_of_way(reqs, policy, starvation_threshold_s=30.0)
            self.assertEqual(ordered[0].robot_id, "r_em", f"emergency did not win under {policy}")

        fcfs = [r.robot_id for r in select_right_of_way(reqs, RightOfWayPolicy.FCFS)]
        self.assertEqual(fcfs[1], "r_low")
        prio = [r.robot_id for r in select_right_of_way(reqs, RightOfWayPolicy.TASK_PRIORITY)]
        self.assertEqual(prio[1], "r_hi")
        deadline = [r.robot_id for r in select_right_of_way(reqs, RightOfWayPolicy.DEADLINE)]
        self.assertEqual(deadline[1], "r_hi")
        cap = [r.robot_id for r in select_right_of_way(reqs, RightOfWayPolicy.CAPABILITY)]
        self.assertEqual(cap[1], "r_cap")
        aging = [r.robot_id for r in select_right_of_way(reqs, RightOfWayPolicy.AGING, starvation_threshold_s=30.0)]
        self.assertEqual(aging[1], "r_low")

    def test_traffic_incidents_and_expiry(self) -> None:
        reg = TrafficIncidentRegistry()
        inc = reg.report("e1", resource_kind="edge", severity="blocking", now=1.0, expires_at=10.0)
        self.assertIn("e1", reg.blocked_resources(now=5.0)[1])
        self.assertNotIn("e1", reg.blocked_resources(now=12.0)[1])
        inc2 = reg.report("n1", resource_kind="node", severity="high", cost_penalty=4.5, now=1.0)
        self.assertEqual(reg.congestion_penalties(now=2.0)[1]["n1"], 4.5)
        reg.resolve(inc2.incident_id)
        self.assertEqual(reg.snapshot(now=2.0)["active_count"], 0)
        self.assertEqual(inc.active, False)

    def test_safe_backtrack_and_recovery_advice(self) -> None:
        coord = _make_coord()
        ok, reason = validate_safe_backtrack(coord, "amr_01", coord.robots["amr_01"].at_node)
        self.assertFalse(ok)
        self.assertIn("equals", reason)

        ok, _ = validate_safe_backtrack(coord, "amr_01", "nonexistent_node")
        self.assertFalse(ok)

        finding = DeadlockFinding(
            signature="INTERSECTION_BLOCKING:amr_01-amr_02:x",
            kind=DeadlockKind.INTERSECTION_BLOCKING,
            robots=("amr_01", "amr_02"),
            resources=("x",),
            detected_at=1.0,
        )
        advice = recommend_deadlock_recovery(finding, coord)
        self.assertEqual(advice["action"], "REROUTE")


class TrafficScenarioTests(unittest.TestCase):
    def test_all_ten_reproducible_traffic_scenarios(self) -> None:
        results = run_all_traffic_scenarios(seed=42)
        self.assertEqual(len(results), len(TRAFFIC_SCENARIOS))
        by_name = {r["scenario"]: r["result"] for r in results}

        self.assertTrue(by_name["shared_corridor"]["overlap_rejected"])
        self.assertTrue(by_name["shared_corridor"]["sequential_granted"])
        self.assertTrue(by_name["opposing_narrow_aisle"]["opposing_rejected"])
        self.assertTrue(by_name["four_way_intersection"]["emergency_first"])
        self.assertTrue(by_name["four_way_intersection"]["starved_before_fresh_low"])
        self.assertTrue(by_name["congested_loading_station"]["highest_priority_first"])
        self.assertTrue(by_name["simultaneous_reservations"]["idempotent_same_id"])
        self.assertTrue(by_name["simultaneous_reservations"]["conflicting_robot_rejected"])
        self.assertEqual(by_name["robot_failure_with_reservation"]["active_after_failure"], 0)
        self.assertEqual(by_name["comms_loss_with_reservation"]["expired_count"], 1)
        self.assertTrue(by_name["temporary_obstacle_blockage"]["edge_blocked"])
        self.assertTrue(by_name["temporary_obstacle_blockage"]["cleared_after_resolve"])
        self.assertTrue(by_name["deadlock_detect_and_recover"]["has_action"])
        self.assertEqual(by_name["high_density_traffic"]["conflicts"], [])

    def test_unknown_traffic_scenario_raises(self) -> None:
        with self.assertRaises(KeyError):
            run_traffic_scenario("does_not_exist")


class TrafficApiTests(unittest.TestCase):
    def _req(self, base: str, method: str, path: str, token: str, body: dict | None = None) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = Request(f"{base}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_traffic_api_reservations_incidents_and_policy(self) -> None:
        coord = _make_coord()
        service = OrderService(coord.facility, coord, state_path=None)
        creds = (
            Credential(name="op", token="op-tok", scopes=frozenset({"operator"})),
            Credential(name="wms", token="wms-tok", scopes=frozenset({"wms"})),
        )
        server = make_server(service, host="127.0.0.1", port=0, credentials=creds)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            st, _ = self._req(
                base, "POST", "/api/v1/traffic/reservations", "wms-tok",
                {"robot_id": "amr_01", "resource_id": "n_c", "start_t": 0, "end_t": 5},
            )
            self.assertEqual(st, 403)

            st, r1 = self._req(
                base, "POST", "/api/v1/traffic/reservations", "op-tok",
                {"robot_id": "amr_01", "resource_id": "n_c", "start_t": 0, "end_t": 5, "idempotency_key": "k1"},
            )
            self.assertEqual(st, 201)
            gen = r1["reservation"]["generation"]

            st, conflict = self._req(
                base, "POST", "/api/v1/traffic/reservations", "op-tok",
                {"robot_id": "amr_02", "resource_id": "n_c", "start_t": 1, "end_t": 6},
            )
            self.assertEqual(st, 409)
            self.assertFalse(conflict["granted"])

            st, _ = self._req(
                base, "POST", "/api/v1/traffic/reservations/release", "op-tok",
                {"robot_id": "amr_01", "resource_id": "n_c", "expected_generation": gen + 10},
            )
            self.assertEqual(st, 409)

            st, rel = self._req(
                base, "POST", "/api/v1/traffic/reservations/release", "op-tok",
                {"robot_id": "amr_01", "resource_id": "n_c", "expected_generation": gen},
            )
            self.assertEqual(st, 200)
            self.assertEqual(rel["released"], 1)

            st, inc = self._req(
                base, "POST", "/api/v1/traffic/incidents", "op-tok",
                {"resource_id": "edge_1", "severity": "blocking", "reason": "spill"},
            )
            self.assertEqual(st, 200)
            inc_id = inc["incident"]["incident_id"]

            st, inc_list = self._req(base, "GET", "/api/v1/traffic/incidents", "op-tok")
            self.assertEqual(st, 200)
            self.assertEqual(inc_list["active_count"], 1)

            st, _ = self._req(
                base, "POST", "/api/v1/traffic/incidents", "op-tok",
                {"resolve_incident_id": inc_id},
            )
            self.assertEqual(st, 200)

            st, pol = self._req(
                base, "POST", "/api/v1/traffic/policy", "op-tok",
                {"right_of_way_policy": "DEADLINE", "congestion_weight": 3.5},
            )
            self.assertEqual(st, 200)
            self.assertEqual(pol["right_of_way_policy"], "DEADLINE")
            self.assertEqual(pol["policy"]["congestion_weight"], 3.5)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
