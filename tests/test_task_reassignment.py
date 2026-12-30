#!/usr/bin/env python3
"""Tests for failure-aware dynamic task reassignment, lifecycle, and recovery.

Exercises unit, integration, persistence, HTTP API/RBAC, and deterministic
simulation scenarios (software only; no physical hardware validation).
"""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from valtoryn_facility.api import API_PREFIX, Credential, OrderService, make_server
from valtoryn_facility.coordinator import (
    FleetCoordinator,
    InvalidLifecycleTransition,
    OrderState,
    ReassignmentWeights,
    RobotLifecycleState,
)
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.reassignment_scoring import rank_replacement_candidates
from valtoryn_facility.robot_lifecycle import (
    EVENT_RESERVATION_RELEASED,
    EVENT_ROBOT_AVAILABLE,
    EVENT_ROBOT_RECOVERING,
    EVENT_ROBOT_UNAVAILABLE,
    EVENT_TASK_INTERRUPTED,
    EVENT_TASK_REASSIGNED,
    EVENT_TASK_REQUEUED,
    FailureKind,
    transition_lifecycle_state,
)
from valtoryn_facility.sim import FleetSimulator
from valtoryn_facility.state_io import load_state, save_state

ROOT = Path(__file__).resolve().parent.parent
MOVE_CAPS = ("navigation.autonomous", "traffic.route_following")


def _caps(*names: str, verified: bool = True) -> dict[str, Capability]:
    return {
        name: Capability(
            name=name,
            kind="software",
            verified=verified,
            verification_ref="sim:test" if verified else "",
        )
        for name in names
    }


def _make_fleet(
    positions: dict[str, str] | None = None,
    *,
    battery: float = 0.95,
    extra_caps: tuple[str, ...] = (),
) -> dict[str, RobotState]:
    pos = positions or {
        "amr_01": "pick_1",
        "amr_02": "pick_2",
        "amr_03": "charge_1",
        "amr_04": "charge_4",
    }
    return {
        rid: RobotState(
            robot_id=rid,
            at_node=node,
            capabilities=_caps(*MOVE_CAPS, *extra_caps),
            available=True,
            battery=battery,
        )
        for rid, node in pos.items()
    }


def _order(
    order_id: str,
    pickup: str = "pick_1",
    dropoff: str = "drop_1",
    *,
    priority: int = 0,
    robot_id: str = "",
    caps: tuple[str, ...] = MOVE_CAPS,
) -> OrderRequest:
    return OrderRequest(
        order_id=order_id,
        idempotency_key=f"key:{order_id}",
        task_type="move_pallet",
        required_capabilities=caps,
        pickup_node=pickup,
        dropoff_node=dropoff,
        priority=priority,
        robot_id=robot_id,
    )


def _event_types(coord: FleetCoordinator) -> list[str]:
    return [e.event_type for e in coord.reassignment_events]


class LifecycleAndScoringTests(unittest.TestCase):
    def test_valid_and_invalid_lifecycle_transitions(self) -> None:
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.AVAILABLE, RobotLifecycleState.BUSY),
            RobotLifecycleState.BUSY,
        )
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.BUSY, RobotLifecycleState.UNAVAILABLE),
            RobotLifecycleState.UNAVAILABLE,
        )
        self.assertEqual(
            transition_lifecycle_state(
                RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.RECOVERING
            ),
            RobotLifecycleState.RECOVERING,
        )
        self.assertEqual(
            transition_lifecycle_state(
                RobotLifecycleState.RECOVERING, RobotLifecycleState.AVAILABLE
            ),
            RobotLifecycleState.AVAILABLE,
        )
        for src, dst in (
            (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.AVAILABLE),
            (RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.BUSY),
            (RobotLifecycleState.RECOVERING, RobotLifecycleState.BUSY),
            (RobotLifecycleState.DEGRADED, RobotLifecycleState.AVAILABLE),
        ):
            with self.subTest(src=src, dst=dst):
                with self.assertRaises(InvalidLifecycleTransition):
                    transition_lifecycle_state(src, dst, robot_id="amr_01")

    def test_weights_validation_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            ReassignmentWeights(distance=-0.1)
        with self.assertRaises(ValueError):
            ReassignmentWeights(battery=float("nan"))
        with self.assertRaises(ValueError):
            ReassignmentWeights(distance_scale_s=0.0)

    def test_candidate_scoring_excludes_low_battery_and_incompatible_caps(self) -> None:
        facility = load_facility(ROOT / "facilities" / "warehouse_ai2.yaml")
        fleet = {
            "r_low_batt": RobotState("r_low_batt", _caps(*MOVE_CAPS, "payload.lift"), "pick_1", True, 0.10),
            "r_no_cap": RobotState("r_no_cap", _caps(*MOVE_CAPS), "pick_1", True, 0.99),
            "r_unverified": RobotState(
                "r_unverified",
                {**_caps(*MOVE_CAPS), **_caps("payload.lift", verified=False)},
                "pick_1",
                True,
                0.99,
            ),
            "r_good_far": RobotState("r_good_far", _caps(*MOVE_CAPS, "payload.lift"), "drop_4", True, 0.95),
            "r_good_near": RobotState("r_good_near", _caps(*MOVE_CAPS, "payload.lift"), "pick_1", True, 0.90),
        }
        res = rank_replacement_candidates(
            _order("t1", "pick_1", "drop_1", caps=(*MOVE_CAPS, "payload.lift")),
            fleet,
            facility,
            min_battery=0.25,
        )
        self.assertEqual([c.robot_id for c in res.candidates], ["r_good_near", "r_good_far"])
        self.assertIn("LOW_BATTERY", res.exclusions["r_low_batt"])
        self.assertIn("MISSING_CAPABILITY", res.exclusions["r_no_cap"])
        self.assertIn("UNVERIFIED_CAPABILITY", res.exclusions["r_unverified"])

    def test_candidate_scoring_responds_to_configurable_weights(self) -> None:
        facility = load_facility(ROOT / "facilities" / "warehouse_ai2.yaml")
        fleet = {
            "r_near_low": RobotState("r_near_low", _caps(*MOVE_CAPS), "pick_1", True, 0.30),
            "r_far_full": RobotState("r_far_full", _caps(*MOVE_CAPS), "drop_4", True, 1.00),
        }
        dist_heavy = rank_replacement_candidates(
            _order("t1", "pick_1", "drop_1"),
            fleet,
            facility,
            weights=ReassignmentWeights(distance=0.95, battery=0.05, workload=0.0, availability=0.0, priority=0.0),
        )
        batt_heavy = rank_replacement_candidates(
            _order("t1", "pick_1", "drop_1"),
            fleet,
            facility,
            weights=ReassignmentWeights(distance=0.05, battery=0.95, workload=0.0, availability=0.0, priority=0.0),
        )
        self.assertEqual(dist_heavy.best.robot_id, "r_near_low")
        self.assertEqual(batt_heavy.best.robot_id, "r_far_full")

    def test_degraded_robot_excluded_from_reassignment(self) -> None:
        facility = load_facility(ROOT / "facilities" / "warehouse_ai2.yaml")
        coord = FleetCoordinator(
            facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2", "amr_03": "drop_4"}),
        )
        coord.mark_robot_degraded("amr_02", FailureKind.DEGRADED_HEALTH.value, 0.0, detail="motor temp")
        order = coord.submit(_order("o1", "pick_1", "drop_1", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        self.assertEqual(order.robot_id, "amr_01")
        res = coord.mark_robot_unavailable("amr_01", FailureKind.ROBOT_OFFLINE.value, 2.0, release_reservations="all")
        self.assertEqual(res["reassigned"][0]["to_robot"], "amr_03")
        self.assertEqual(coord.robot_lifecycle_state("amr_02"), RobotLifecycleState.DEGRADED)


class ReassignmentScenarioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(ROOT / "facilities" / "warehouse_ai2.yaml")

    # Scenario 1: A robot loses its heartbeat while executing a task.
    def test_scenario_1_heartbeat_timeout_reassigns_active_task(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
            heartbeat_timeout=10.0,
        )
        order = coord.submit(_order("hb-1", "pick_1", "drop_1", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        coord.record_heartbeat("amr_01", 2.0)
        coord.record_heartbeat("amr_02", 12.0)

        self.assertEqual(coord.check_robot_health(11.0), [])
        coord.record_heartbeat("amr_02", 15.0)
        detections = coord.check_robot_health(15.0, release_reservations="all")
        self.assertEqual(len(detections), 1)
        self.assertEqual(detections[0]["kind"], FailureKind.HEARTBEAT_TIMEOUT.value)
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.UNAVAILABLE)
        self.assertEqual(order.state, OrderState.IN_PROGRESS)
        self.assertEqual(order.robot_id, "amr_02")
        self.assertEqual(coord.verify_ownership_consistency(), [])

        types = _event_types(coord)
        for expected in (
            EVENT_ROBOT_UNAVAILABLE,
            EVENT_TASK_INTERRUPTED,
            EVENT_TASK_REQUEUED,
            EVENT_RESERVATION_RELEASED,
            EVENT_TASK_REASSIGNED,
        ):
            self.assertIn(expected, types)

    # Scenario 2: A robot fails during navigation.
    def test_scenario_2_navigation_failure_mid_route(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
        )
        order = coord.submit(_order("nav-1", "pick_1", "drop_4", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        route = coord.routes["amr_01"]
        coord.advance_to("amr_01", route[1], 2.0)

        res = coord.handle_navigation_failure(
            "amr_01", "Nav2 aborted goal", t=3.0, release_reservations="all"
        )
        self.assertEqual(res["reason_code"], FailureKind.NAVIGATION_FAILURE.value)
        self.assertEqual(order.robot_id, "amr_02")
        self.assertEqual(order.state, OrderState.IN_PROGRESS)
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 3: An alternative robot receives and completes the interrupted task.
    def test_scenario_3_replacement_robot_completes_task_in_sim(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
            heartbeat_timeout=5.0,
        )
        sim = FleetSimulator(coord, dt=0.5)
        order = coord.submit(_order("sim-1", "pick_1", "drop_1", robot_id="amr_01"), sim.time)
        sim.step()
        self.assertEqual(order.robot_id, "amr_01")

        # Advance a bit, then lose amr_01's heartbeat and let amr_02 finish.
        for _ in range(4):
            sim.step()
            coord.record_heartbeat("amr_02", sim.time)
        coord.mark_robot_unavailable(
            "amr_01", FailureKind.HEARTBEAT_TIMEOUT.value, sim.time, release_reservations="all"
        )
        self.assertEqual(order.robot_id, "amr_02")
        report = sim.run(max_seconds=200.0)
        self.assertEqual(order.state, OrderState.COMPLETED)
        self.assertEqual(order.robot_id, "amr_02")
        self.assertEqual(report["violations"], [])
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 4: No eligible replacement robot is available.
    def test_scenario_4_no_eligible_replacement_stays_pending_then_dispatches(self) -> None:
        fleet = _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"})
        fleet["amr_02"].battery = 0.10  # below min_battery
        coord = FleetCoordinator(self.facility, fleet, min_battery=0.25)
        order = coord.submit(_order("wait-1", "pick_1", "drop_1", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        res = coord.mark_robot_unavailable(
            "amr_01", FailureKind.ROBOT_OFFLINE.value, 2.0, release_reservations="all"
        )
        self.assertEqual(res["reassigned"], [])
        self.assertEqual(order.state, OrderState.PENDING)
        self.assertIsNone(order.robot_id)
        self.assertEqual(coord.reassignment_records["wait-1"].status, "WAITING_FOR_ROBOT")

        # Once amr_02 is charged, reconciling assigns the waiting task automatically.
        coord.robots["amr_02"].battery = 0.90
        moved = coord.reconcile_reassignments(5.0)
        self.assertEqual(len(moved), 1)
        self.assertEqual(order.state, OrderState.IN_PROGRESS)
        self.assertEqual(order.robot_id, "amr_02")

    # Scenario 5: Multiple robots become unavailable simultaneously.
    def test_scenario_5_simultaneous_multi_robot_failure(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({
                "amr_01": "pick_1",
                "amr_02": "pick_4",
                "amr_03": "drop_1",
                "amr_04": "drop_4",
            }),
        )
        o1 = coord.submit(_order("m1", "pick_1", "drop_1", robot_id="amr_01", priority=2), 0.0)
        o2 = coord.submit(_order("m2", "pick_4", "drop_4", robot_id="amr_02", priority=5), 0.0)
        coord.assign_pending(1.0)
        coord.mark_robot_unavailable(
            "amr_01", FailureKind.ROBOT_OFFLINE.value, 2.0, release_reservations="all", reassign_now=False
        )
        coord.mark_robot_unavailable(
            "amr_02", FailureKind.HEARTBEAT_TIMEOUT.value, 2.0, release_reservations="all", reassign_now=False
        )
        moved = coord.reconcile_reassignments(2.0)
        self.assertEqual([m["task_id"] for m in moved], ["m2", "m1"])
        self.assertEqual({o1.robot_id, o2.robot_id}, {"amr_03", "amr_04"})
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 6: A task is reassigned without duplicate execution (idempotency).
    def test_scenario_6_idempotent_reassignment_no_duplicate_execution(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2", "amr_03": "drop_4"}),
        )
        req = _order("dup-1", "pick_1", "drop_1", robot_id="amr_01")
        order = coord.submit(req, 0.0)
        coord.assign_pending(1.0)

        first = coord.mark_robot_unavailable(
            "amr_01", FailureKind.HEARTBEAT_TIMEOUT.value, 2.0, release_reservations="all"
        )
        second = coord.mark_robot_unavailable(
            "amr_01", FailureKind.HEARTBEAT_TIMEOUT.value, 3.0, release_reservations="all"
        )
        self.assertFalse(first["already_unavailable"])
        self.assertTrue(second["already_unavailable"])
        self.assertEqual(coord.reconcile_reassignments(4.0), [])
        # Idempotent replay of the original order request returns the same order.
        replayed = coord.submit(req, 5.0)
        self.assertIs(replayed, order)
        self.assertEqual(_event_types(coord).count(EVENT_ROBOT_UNAVAILABLE), 1)
        self.assertEqual(_event_types(coord).count(EVENT_TASK_REASSIGNED), 1)
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 7: A recovered robot does not reclaim an already reassigned task.
    def test_scenario_7_recovered_robot_does_not_reclaim_transferred_task(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
        )
        order = coord.submit(_order("rec-1", "pick_1", "drop_1", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        coord.mark_robot_unavailable(
            "amr_01", FailureKind.NAVIGATION_FAILURE.value, 2.0, release_reservations="all"
        )
        self.assertEqual(order.robot_id, "amr_02")

        begin = coord.begin_robot_recovery("amr_01", 3.0)
        self.assertEqual(begin["state_to"], RobotLifecycleState.RECOVERING.value)
        # Failing health check keeps robot in RECOVERING.
        blocked = coord.complete_robot_recovery("amr_01", 4.0, health_ok=False, comms_ok=True)
        self.assertFalse(blocked["recovered"])
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.RECOVERING)

        done = coord.complete_robot_recovery("amr_01", 5.0, health_ok=True, comms_ok=True)
        self.assertTrue(done["recovered"])
        self.assertEqual(coord.robot_lifecycle_state("amr_01"), RobotLifecycleState.AVAILABLE)
        self.assertEqual(order.robot_id, "amr_02")
        self.assertIs(coord.active_order("amr_02"), order)
        self.assertIsNone(coord.active_order("amr_01"))
        self.assertIn(EVENT_ROBOT_RECOVERING, _event_types(coord))
        self.assertIn(EVENT_ROBOT_AVAILABLE, _event_types(coord))
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 8: Stale reservations are handled correctly without harming others.
    def test_scenario_8_stale_reservations_released_while_preserving_other_robots(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "drop_4"}),
        )
        o1 = coord.submit(_order("res-1", "pick_1", "drop_4", robot_id="amr_01"), 0.0)
        o2 = coord.submit(_order("res-2", "drop_4", "pick_4", robot_id="amr_02"), 0.0)
        coord.assign_pending(1.0)
        self.assertEqual(o1.state, OrderState.IN_PROGRESS)
        self.assertGreaterEqual(len(coord.routes["amr_01"]), 4)
        amr02_nodes = {n for n, own in coord.node_owner.items() if own == "amr_02"}
        amr02_edges = {e for e, own in coord.edge_owner.items() if own == "amr_02"}

        # stale_only keeps immediate corridor hold for amr_01, releases downstream stale reservations.
        coord.advance_to("amr_01", coord.routes["amr_01"][1], 2.0)
        res = coord.mark_robot_unavailable(
            "amr_01", FailureKind.NAVIGATION_FAILURE.value, 3.0, release_reservations="stale_only"
        )
        self.assertTrue(res["preserved_hold"])
        self.assertTrue(res["released_nodes"] or res["released_edges"])
        self.assertIn("amr_01", coord.holds)
        # Other robot's legitimate reservations are completely untouched.
        if o2.state is OrderState.IN_PROGRESS:
            self.assertEqual(
                {n for n, own in coord.node_owner.items() if own == "amr_02"}, amr02_nodes
            )
            self.assertEqual(
                {e for e, own in coord.edge_owner.items() if own == "amr_02"}, amr02_edges
            )

        # Recovery refuses to clear hold without confirmed position.
        coord.begin_robot_recovery("amr_01", 4.0)
        blocked = coord.complete_robot_recovery("amr_01", 4.5, health_ok=True, comms_ok=True)
        self.assertFalse(blocked["recovered"])
        self.assertIn("position_confirmation_required", blocked["issues"])

        held_node = coord.holds["amr_01"].node_ids[0]
        ok = coord.complete_robot_recovery(
            "amr_01", 5.0, health_ok=True, comms_ok=True, position_confirmed=True, node_id=held_node
        )
        self.assertTrue(ok["recovered"])
        self.assertNotIn("amr_01", coord.holds)
        self.assertEqual(coord.verify_ownership_consistency(), [])

    # Scenario 9: Fleet coordinator restarts during reassignment.
    def test_scenario_9_coordinator_restart_during_reassignment(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
        )
        coord.robots["amr_02"].battery = 0.15  # force WAITING_FOR_ROBOT
        coord.submit(_order("rst-1", "pick_1", "drop_1", robot_id="amr_01", priority=7), 0.0)
        coord.assign_pending(1.0)
        coord.mark_robot_unavailable(
            "amr_01", FailureKind.HEARTBEAT_TIMEOUT.value, 2.0, release_reservations="all"
        )
        self.assertEqual(coord.reassignment_records["rst-1"].status, "WAITING_FOR_ROBOT")

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "coord_state.json"
            save_state(coord, path)
            restored = load_state(self.facility, path)

        self.assertEqual(restored.robot_lifecycle_state("amr_01"), RobotLifecycleState.UNAVAILABLE)
        self.assertEqual(restored.reassignment_records["rst-1"].status, "WAITING_FOR_ROBOT")
        self.assertEqual(restored.order("rst-1").request.priority, 7)
        self.assertEqual(restored._requeued_from.get("rst-1"), "amr_01")
        self.assertGreaterEqual(len(restored.reassignment_events), 3)

        restored.robots["amr_02"].battery = 0.95
        moved = restored.reconcile_reassignments(6.0)
        self.assertEqual(len(moved), 1)
        self.assertEqual(restored.order("rst-1").robot_id, "amr_02")
        self.assertEqual(restored.order("rst-1").request.priority, 7)
        self.assertEqual(restored.verify_ownership_consistency(), [])

    # Scenario 10: High-priority task is preserved during reassignment.
    def test_scenario_10_high_priority_task_wins_scarce_replacement(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2", "amr_03": "charge_1"}),
        )
        low = coord.submit(_order("p-low", "pick_1", "drop_1", robot_id="amr_01", priority=1), 0.0)
        high = coord.submit(_order("p-high", "pick_2", "drop_2", robot_id="amr_02", priority=9), 0.0)
        coord.assign_pending(1.0)
        coord.mark_robot_unavailable(
            "amr_01", FailureKind.ROBOT_OFFLINE.value, 2.0, release_reservations="all", reassign_now=False
        )
        coord.mark_robot_unavailable(
            "amr_02", FailureKind.ROBOT_OFFLINE.value, 2.0, release_reservations="all", reassign_now=False
        )
        moved = coord.reconcile_reassignments(2.0)
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]["task_id"], "p-high")
        self.assertEqual(high.robot_id, "amr_03")
        self.assertEqual(high.request.priority, 9)
        self.assertEqual(low.state, OrderState.PENDING)
        self.assertEqual(low.request.priority, 1)

    def test_stuck_detection_and_comms_loss_timeout(self) -> None:
        coord = FleetCoordinator(
            self.facility,
            _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}),
            heartbeat_timeout=0.0,
            stall_timeout=20.0,
        )
        order = coord.submit(_order("stk-1", "pick_1", "drop_1", robot_id="amr_01"), 0.0)
        coord.assign_pending(1.0)
        self.assertEqual(coord.check_robot_health(1.0), [])
        detections = coord.check_robot_health(25.0, release_reservations="all")
        self.assertEqual([d["kind"] for d in detections], [FailureKind.STUCK_DETECTED.value])
        self.assertEqual(order.robot_id, "amr_02")

        # Extended comms loss triggers COMMS_LOSS when comms_loss_timeout is specified.
        coord.go_offline("amr_02", 30.0)
        self.assertEqual(coord.check_robot_health(35.0, comms_loss_timeout=10.0), [])
        loss = coord.check_robot_health(41.0, comms_loss_timeout=10.0, release_reservations="all")
        self.assertEqual([d["kind"] for d in loss], [FailureKind.COMMS_LOSS.value])
        self.assertEqual(coord.robot_lifecycle_state("amr_02"), RobotLifecycleState.UNAVAILABLE)


class ReassignmentApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(ROOT / "facilities" / "warehouse_ai2.yaml")
        self.wms = Credential("wms", "wms-tok", frozenset({"wms"}))
        self.op = Credential("op", "op-tok", frozenset({"operator"}))
        self.coord = FleetCoordinator(self.facility, _make_fleet({"amr_01": "pick_1", "amr_02": "pick_2"}))
        self.service = OrderService(self.facility, self.coord, clock=lambda: 0.0)
        self.server = make_server(
            self.service, host="127.0.0.1", port=0, log=None, credentials=(self.wms, self.op)
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address[:2]
        self.origin = f"http://{host}:{port}"
        self.base = f"{self.origin}{API_PREFIX}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.service.recorder.close()
        self.thread.join(timeout=5)

    def _call(self, method: str, path: str, body=None, token: str | None = None):
        import http.client

        host, port = self.server.server_address[:2]
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        conn = http.client.HTTPConnection(host, port, timeout=10)
        try:
            conn.request(method, API_PREFIX + path, body=data, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            return resp.status, json.loads(raw or b"{}")
        finally:
            conn.close()

    def test_reassignment_api_rbac_and_dashboard_surface(self) -> None:
        # Unauthenticated and WMS scope rejected on operator endpoints.
        self.assertEqual(self._call("POST", "/robots/amr_01/unavailable", {})[0], 401)
        self.assertEqual(
            self._call("POST", "/robots/amr_01/unavailable", {}, token=self.wms.token)[0], 403
        )
        self.assertEqual(
            self._call("POST", "/robots/amr_01/recover", {}, token=self.wms.token)[0], 403
        )
        self.assertEqual(
            self._call("POST", "/reassignment/reconcile", {}, token=self.wms.token)[0], 403
        )

        # Submit and dispatch an order, then fail amr_01 and recover it.
        status, _ = self._call(
            "POST",
            "/orders",
            {
                "order_id": "api-1",
                "task_type": "move_pallet",
                "required_capabilities": list(MOVE_CAPS),
                "pickup_node": "pick_1",
                "dropoff_node": "drop_1",
                "robot_id": "amr_01",
                "idempotency_key": "api-k1",
            },
            token=self.wms.token,
        )
        self.assertEqual(status, 201)
        self._call("POST", "/dispatch", {}, token=self.wms.token)

        status, fail = self._call(
            "POST",
            "/robots/amr_01/unavailable",
            {"reason_code": "NAV_FAILURE", "release_reservations": "all", "time": 2.0},
            token=self.op.token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(fail["result"]["reassigned"][0]["to_robot"], "amr_02")

        status, snap = self._call("GET", "/reassignment", token=self.wms.token)
        self.assertEqual(status, 200)
        self.assertEqual(snap["summary"]["succeeded"], 1)
        self.assertEqual(snap["lifecycle_states"]["amr_01"], "UNAVAILABLE")

        status, dash = self._call("GET", "/dashboard/state", token=self.op.token)
        self.assertEqual(status, 200)
        self.assertIn("reassignment", dash)
        self.assertEqual(dash["reassignment"]["summary"]["succeeded"], 1)

        status, rec = self._call(
            "POST",
            "/robots/amr_01/recover",
            {"health_ok": True, "comms_ok": True, "time": 5.0},
            token=self.op.token,
        )
        self.assertEqual(status, 200)
        self.assertTrue(rec["result"]["recovered"])
        self.assertEqual(self.coord.order("api-1").robot_id, "amr_02")

        # Dashboard HTML exposes the reassignment panel and reconcile button.
        with urllib.request.urlopen(self.origin + "/", timeout=10) as r:
            html = r.read().decode("utf-8")
        self.assertIn('id="reassignment-panel"', html)
        self.assertIn('id="reconcile-reassignments-btn"', html)


if __name__ == "__main__":
    unittest.main()
