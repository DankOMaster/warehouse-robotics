#!/usr/bin/env python3
"""Comprehensive tests for mission checkpoints, recovery policies, extended
failure-injection scenarios (A-J), concurrency invariants, and recovery API."""
from __future__ import annotations

import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from valtoryn_facility.api import Credential, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fault_detector import FaultCategory, FaultDetector, FaultSeverity, FaultThresholds
from valtoryn_facility.fault_injection import (
    EXTENDED_FAULT_SCENARIOS,
    run_all_extended_scenarios,
    run_extended_scenario,
)
from valtoryn_facility.fault_recovery_engine import AutonomousRecoveryEngine, RecoveryState
from valtoryn_facility.mission_checkpoint import (
    CheckpointError,
    CheckpointStore,
    MissionStage,
)
from valtoryn_facility.recovery_policies import (
    DelayedHeartbeatGuard,
    FailureEventDeduplicator,
    RecoveryAction,
    RecoveryPolicyConfig,
    RecoveryStrategy,
    evaluate_recovery_action,
)
from valtoryn_facility.robot_lifecycle import (
    InvalidLifecycleTransition,
    RobotLifecycleState,
    StaleStateUpdateError,
    VersionedLifecycleTracker,
    transition_lifecycle_state,
)
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parents[1] / "facilities" / "warehouse_ai2.yaml"


class LifecycleExtensionTests(unittest.TestCase):
    def test_charging_and_maintenance_transitions(self) -> None:
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.AVAILABLE, RobotLifecycleState.CHARGING),
            RobotLifecycleState.CHARGING,
        )
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.CHARGING, RobotLifecycleState.AVAILABLE),
            RobotLifecycleState.AVAILABLE,
        )
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.UNAVAILABLE, RobotLifecycleState.MAINTENANCE),
            RobotLifecycleState.MAINTENANCE,
        )
        self.assertEqual(
            transition_lifecycle_state(RobotLifecycleState.MAINTENANCE, RobotLifecycleState.RECOVERING),
            RobotLifecycleState.RECOVERING,
        )
        with self.assertRaises(InvalidLifecycleTransition):
            transition_lifecycle_state(RobotLifecycleState.MAINTENANCE, RobotLifecycleState.AVAILABLE)

    def test_versioned_lifecycle_tracker_rejects_stale_updates(self) -> None:
        tracker = VersionedLifecycleTracker()
        tracker.apply("r1", RobotLifecycleState.BUSY, version=1, timestamp=10.0)
        with self.assertRaises(StaleStateUpdateError):
            tracker.apply("r1", RobotLifecycleState.AVAILABLE, version=1, timestamp=11.0)
        with self.assertRaises(StaleStateUpdateError):
            tracker.apply("r1", RobotLifecycleState.AVAILABLE, version=2, timestamp=9.0)
        tracker.apply("r1", RobotLifecycleState.UNAVAILABLE, version=2, timestamp=12.0)
        self.assertEqual(tracker.get("r1"), RobotLifecycleState.UNAVAILABLE)


class MissionCheckpointTests(unittest.TestCase):
    def test_post_pickup_timeout_requires_reconciliation_before_handover(self) -> None:
        store = CheckpointStore()
        store.create("t-1", "r1", "pick_1", "drop_1", now=0.0, last_confirmed_node="n0")
        store.advance("t-1", "r1", MissionStage.EN_ROUTE_TO_PICKUP, now=1.0)
        store.advance("t-1", "r1", MissionStage.AT_PICKUP, now=2.0, node_id="pick_1")
        store.advance("t-1", "r1", MissionStage.PICKED_UP, now=3.0, node_id="pick_1")

        cp = store.record_interruption("t-1", "r1", "TASK_EXECUTION_TIMEOUT", now=4.0, is_timeout=True)
        self.assertTrue(cp.requires_reconciliation)
        self.assertEqual(cp.stage, MissionStage.RECONCILIATION_REQUIRED)

        with self.assertRaises(CheckpointError):
            store.transfer_ownership("t-1", "r1", "r2", now=4.5)

        cp = store.reconcile(
            "t-1", 5.0, pickup_confirmed=True, dropoff_confirmed=False, confirmed_node="pick_1"
        )
        self.assertFalse(cp.requires_reconciliation)
        self.assertEqual(cp.stage, MissionStage.EN_ROUTE_TO_DROPOFF)
        self.assertEqual(cp.resume_target, "pick_1")

        cp = store.transfer_ownership("t-1", "r1", "r2", now=5.5)
        self.assertEqual(cp.robot_id, "r2")

    def test_stale_version_and_wrong_owner_rejected(self) -> None:
        store = CheckpointStore()
        store.create("t-2", "r1", "pick_1", "drop_1", now=0.0)
        with self.assertRaises(CheckpointError):
            store.advance("t-2", "r2", MissionStage.EN_ROUTE_TO_PICKUP, now=1.0)
        with self.assertRaises(CheckpointError):
            store.advance("t-2", "r1", MissionStage.EN_ROUTE_TO_PICKUP, now=1.0, version=1)

    def test_reconcile_refused_unless_checkpoint_requires_confirmation(self) -> None:
        path_to_completed = [
            MissionStage.EN_ROUTE_TO_PICKUP,
            MissionStage.AT_PICKUP,
            MissionStage.PICKED_UP,
            MissionStage.EN_ROUTE_TO_DROPOFF,
            MissionStage.AT_DROPOFF,
            MissionStage.DROPPED_OFF,
            MissionStage.COMPLETED,
        ]

        def checkpoint_at(target: MissionStage):
            store = CheckpointStore()
            store.create("t-3", "r1", "pick_1", "drop_1", now=0.0)
            if target is MissionStage.ASSIGNED:
                pass
            elif target is MissionStage.FAILED:
                store.advance("t-3", "r1", MissionStage.EN_ROUTE_TO_PICKUP, now=1.0)
                store.advance("t-3", "r1", MissionStage.FAILED, now=2.0)
            elif target is MissionStage.RECONCILIATION_REQUIRED:
                store.advance("t-3", "r1", MissionStage.EN_ROUTE_TO_PICKUP, now=1.0)
                store.record_interruption("t-3", "r1", "TASK_EXECUTION_TIMEOUT", now=2.0, is_timeout=True)
            else:
                for step in path_to_completed[: path_to_completed.index(target) + 1]:
                    store.advance("t-3", "r1", step, now=1.0)
            cp = store.get("t-3")
            assert cp is not None
            return store, cp

        for stage in MissionStage:
            with self.subTest(stage=stage.value):
                store, cp = checkpoint_at(stage)
                self.assertEqual(cp.stage, stage)
                before = cp.to_dict()
                if stage is MissionStage.RECONCILIATION_REQUIRED:
                    resolved = store.reconcile(
                        "t-3", 99.0,
                        pickup_confirmed=True, dropoff_confirmed=False, confirmed_node="pick_1",
                    )
                    self.assertEqual(resolved.stage, MissionStage.EN_ROUTE_TO_DROPOFF)
                    self.assertFalse(resolved.requires_reconciliation)
                    self.assertGreater(resolved.version, before["version"])
                else:
                    with self.assertRaises(CheckpointError) as ctx:
                        store.reconcile(
                            "t-3", 99.0,
                            pickup_confirmed=True, dropoff_confirmed=False, confirmed_node="pick_1",
                        )
                    if stage in (MissionStage.COMPLETED, MissionStage.FAILED):
                        self.assertIn(stage.value, str(ctx.exception))
                    self.assertEqual(store.get("t-3").to_dict(), before)

    def test_reconcile_after_interruption_and_late_second_call(self) -> None:
        paths = {
            MissionStage.ASSIGNED: [],
            MissionStage.EN_ROUTE_TO_PICKUP: [MissionStage.EN_ROUTE_TO_PICKUP],
            MissionStage.AT_PICKUP: [MissionStage.EN_ROUTE_TO_PICKUP, MissionStage.AT_PICKUP],
            MissionStage.PICKED_UP: [
                MissionStage.EN_ROUTE_TO_PICKUP, MissionStage.AT_PICKUP, MissionStage.PICKED_UP,
            ],
            MissionStage.EN_ROUTE_TO_DROPOFF: [
                MissionStage.EN_ROUTE_TO_PICKUP, MissionStage.AT_PICKUP,
                MissionStage.PICKED_UP, MissionStage.EN_ROUTE_TO_DROPOFF,
            ],
            MissionStage.AT_DROPOFF: [
                MissionStage.EN_ROUTE_TO_PICKUP, MissionStage.AT_PICKUP,
                MissionStage.PICKED_UP, MissionStage.EN_ROUTE_TO_DROPOFF, MissionStage.AT_DROPOFF,
            ],
        }
        outcomes = [
            (True, False, MissionStage.EN_ROUTE_TO_DROPOFF),
            (True, True, MissionStage.DROPPED_OFF),
            (False, False, MissionStage.EN_ROUTE_TO_PICKUP),
        ]
        for interrupted_stage, path in paths.items():
            for pickup_confirmed, dropoff_confirmed, expected in outcomes:
                with self.subTest(stage=interrupted_stage.value, pickup=pickup_confirmed, dropoff=dropoff_confirmed):
                    store = CheckpointStore()
                    store.create("t-4", "r1", "pick_1", "drop_1", now=0.0)
                    for step_index, step in enumerate(path, 1):
                        store.advance("t-4", "r1", step, now=float(step_index))
                    store.record_interruption("t-4", "r1", "TASK_EXECUTION_TIMEOUT", now=10.0, is_timeout=True)
                    self.assertEqual(store.get("t-4").stage, MissionStage.RECONCILIATION_REQUIRED)
                    cp = store.reconcile(
                        "t-4", 11.0,
                        pickup_confirmed=pickup_confirmed,
                        dropoff_confirmed=dropoff_confirmed,
                        confirmed_node="pick_1",
                    )
                    self.assertEqual(cp.stage, expected)
                    self.assertFalse(cp.requires_reconciliation)
                    before = cp.to_dict()
                    with self.assertRaises(CheckpointError):
                        store.reconcile(
                            "t-4", 12.0,
                            pickup_confirmed=not pickup_confirmed,
                            dropoff_confirmed=False,
                            confirmed_node="drop_1",
                        )
                    self.assertEqual(store.get("t-4").to_dict(), before)

class RecoveryPolicyTests(unittest.TestCase):
    def test_all_five_recovery_strategies(self) -> None:
        d_imm = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.IMMEDIATE_REASSIGN),
            elapsed_since_fault_s=0.0, attempts_so_far=0,
        )
        self.assertEqual(d_imm.action, RecoveryAction.REASSIGN_NOW)

        d_wait = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.DELAYED_REASSIGN, reassignment_delay_s=5.0),
            elapsed_since_fault_s=2.0, attempts_so_far=0,
        )
        self.assertEqual(d_wait.action, RecoveryAction.WAIT_DELAY)

        d_retry = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.RETRY_BEFORE_REASSIGN, max_retries=2),
            elapsed_since_fault_s=1.0, attempts_so_far=1,
        )
        self.assertEqual(d_retry.action, RecoveryAction.RETRY_ROBOT)

        d_prio_hi = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.PRIORITY_BASED_REASSIGN, priority_immediate_threshold=3),
            elapsed_since_fault_s=0.5, attempts_so_far=0, task_priority=4,
        )
        self.assertEqual(d_prio_hi.action, RecoveryAction.REASSIGN_NOW)

        d_prio_lo = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.PRIORITY_BASED_REASSIGN, priority_immediate_threshold=3, reassignment_delay_s=5.0),
            elapsed_since_fault_s=0.5, attempts_so_far=0, task_priority=1,
        )
        self.assertEqual(d_prio_lo.action, RecoveryAction.WAIT_DELAY)

        d_cost = evaluate_recovery_action(
            RecoveryPolicyConfig(strategy=RecoveryStrategy.LEAST_COST_ELIGIBLE),
            elapsed_since_fault_s=0.0, attempts_so_far=0,
        )
        self.assertEqual(d_cost.action, RecoveryAction.REASSIGN_NOW)

    def test_timeout_and_duplicate_precedence(self) -> None:
        cfg = RecoveryPolicyConfig(recovery_timeout_s=10.0)
        d_dup = evaluate_recovery_action(cfg, elapsed_since_fault_s=15.0, attempts_so_far=0, is_duplicate=True)
        self.assertEqual(d_dup.action, RecoveryAction.IGNORE_DUPLICATE)
        d_to = evaluate_recovery_action(cfg, elapsed_since_fault_s=10.0, attempts_so_far=0)
        self.assertEqual(d_to.action, RecoveryAction.ESCALATE_TIMEOUT)

    def test_deduplicator_and_delayed_heartbeat_guard(self) -> None:
        dedup = FailureEventDeduplicator(window_s=5.0)
        self.assertFalse(dedup.is_duplicate("r1", "HEARTBEAT_TIMEOUT", 1.0, task_id="o1"))
        self.assertTrue(dedup.is_duplicate("r1", "HEARTBEAT_TIMEOUT", 3.0, task_id="o1"))
        self.assertFalse(dedup.is_duplicate("r1", "HEARTBEAT_TIMEOUT", 10.0, task_id="o1"))

        guard = DelayedHeartbeatGuard()
        guard.mark_failed("r1", 5.0)
        self.assertFalse(guard.accept_heartbeat("r1", 4.0))
        self.assertFalse(guard.accept_heartbeat("r1", 5.0))
        self.assertTrue(guard.accept_heartbeat("r1", 6.0))


class ExtendedScenarioTests(unittest.TestCase):
    def test_all_ten_extended_scenarios_pass(self) -> None:
        results = run_all_extended_scenarios()
        self.assertEqual(len(results), len(EXTENDED_FAULT_SCENARIOS))
        by_name = {r["scenario"]: r for r in results}

        for name, item in by_name.items():
            self.assertEqual(item["consistency_issues"], [], f"ownership issues in {name}")

        self.assertTrue(by_name["disconnect_during_navigation"]["result"]["reassigned"])
        self.assertTrue(by_name["fail_during_delivery"]["result"]["reassigned"])
        self.assertTrue(by_name["stuck_in_corridor"]["result"]["reassigned"])
        self.assertTrue(by_name["fail_after_pickup_before_delivery"]["result"]["required_reconciliation"])
        self.assertEqual(by_name["fail_after_pickup_before_delivery"]["result"]["reconciled_stage"], "EN_ROUTE_TO_DROPOFF")
        self.assertTrue(by_name["replacement_becomes_unavailable"]["result"]["chain_recovered"])
        self.assertEqual(by_name["all_candidates_unavailable"]["result"]["reassigned_count"], 0)
        self.assertGreaterEqual(by_name["all_candidates_unavailable"]["result"]["waiting_count"], 1)
        self.assertTrue(by_name["recovery_timeout"]["result"]["escalated"])
        self.assertFalse(by_name["delayed_heartbeat_after_failure"]["result"]["stale_heartbeat_accepted"])
        self.assertTrue(by_name["delayed_heartbeat_after_failure"]["result"]["remained_unavailable"])
        self.assertEqual(by_name["simultaneous_dual_robot_failure"]["result"]["consistency_issues"], [])
        self.assertTrue(by_name["duplicate_failure_event"]["result"]["same_workflow"])
        self.assertEqual(by_name["duplicate_failure_event"]["result"]["duplicate_events_suppressed"], 2)

    def test_concurrent_duplicate_fault_events_are_safe(self) -> None:
        facility = load_facility(FACILITY_PATH)
        robots = {
            f"amr_{i + 1:02d}": RobotState(
                robot_id=f"amr_{i + 1:02d}",
                at_node=f"charge_{i + 1}" if i < 2 else f"pick_{i - 1}",
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.9,
            )
            for i in range(4)
        }
        coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
        coord.submit(
            OrderRequest(
                order_id="ord-c1",
                idempotency_key="k-c1",
                task_type="move_pallet",
                required_capabilities=("navigation.autonomous", "traffic.route_following"),
                pickup_node="pick_1",
                dropoff_node="drop_1",
                priority=3,
            )
        )
        coord.assign_pending(t=0.0)
        coord.tick(0.25, t=0.0)
        detector = FaultDetector(FaultThresholds(debounce_samples=1))
        engine = AutonomousRecoveryEngine(detector)
        flt = detector.record_explicit_fault(
            "amr_01", FaultCategory.COMMUNICATION_LOSS, FaultSeverity.CRITICAL, 1.0,
            robot_state="BUSY", task_id="ord-c1", detail="concurrent stress",
        )
        workflows: list[object] = []
        lock = threading.Lock()

        def worker() -> None:
            wf = engine.handle_fault(coord, flt, 1.1, dedup_key="same")
            with lock:
                workflows.append(wf)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=5.0)
        self.assertEqual(len({id(w) for w in workflows}), 1)
        self.assertEqual(coord.verify_ownership_consistency(), [])
        self.assertEqual(engine.get_state("amr_01"), RecoveryState.RECOVERY_PENDING)


class RecoveryApiTests(unittest.TestCase):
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

    def test_recovery_api_endpoints_and_rbac(self) -> None:
        facility = load_facility(FACILITY_PATH)
        robots = {
            f"amr_{i + 1:02d}": RobotState(
                robot_id=f"amr_{i + 1:02d}",
                at_node=f"charge_{i + 1}" if i < 2 else f"pick_{i - 1}",
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.9,
            )
            for i in range(4)
        }
        coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
        service = OrderService(facility, coord, state_path=None)
        creds = (
            Credential(name="op", token="op-tok", scopes=frozenset({"operator"})),
            Credential(name="wms", token="wms-tok", scopes=frozenset({"wms"})),
        )
        server = make_server(service, host="127.0.0.1", port=0, credentials=creds)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            st, data = self._req(base, "GET", "/api/v1/recovery/status", "op-tok")
            self.assertEqual(st, 200)
            self.assertIn("recovery", data)
            self.assertIn("policy", data["recovery"])

            st, hist = self._req(base, "GET", "/api/v1/recovery/history?limit=10", "op-tok")
            self.assertEqual(st, 200)
            self.assertIn("reassignment_history", hist)

            # WMS scope cannot mutate recovery policy.
            st, _ = self._req(base, "POST", "/api/v1/recovery/policy", "wms-tok", {"strategy": "DELAYED_REASSIGN"})
            self.assertEqual(st, 403)

            st, pol = self._req(
                base,
                "POST",
                "/api/v1/recovery/policy",
                "op-tok",
                {"strategy": "DELAYED_REASSIGN", "reassignment_delay_s": 7.5, "heartbeat_timeout_s": 6.0},
            )
            self.assertEqual(st, 200)
            self.assertEqual(pol["policy"]["strategy"], "DELAYED_REASSIGN")
            self.assertEqual(pol["policy"]["reassignment_delay_s"], 7.5)

            st, trig = self._req(base, "POST", "/api/v1/recovery/trigger", "op-tok", {"robot_id": "amr_01", "t": 1.0})
            self.assertEqual(st, 200)
            self.assertEqual(trig["result"]["status"], "noop")

            st, _ = self._req(base, "POST", "/api/v1/recovery/trigger", "op-tok", {"robot_id": "ghost_99", "t": 1.0})
            self.assertEqual(st, 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_unknown_extended_scenario_raises(self) -> None:
        with self.assertRaises(KeyError):
            run_extended_scenario("does_not_exist")


if __name__ == "__main__":
    unittest.main()
