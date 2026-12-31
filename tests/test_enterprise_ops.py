#!/usr/bin/env python3
"""Integration and regression tests for enterprise ops, SLA, incidents, API, and bug fixes."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from valtoryn_facility.api import Credential, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.enterprise_ops import (
    EnterpriseOpsManager,
    IncidentCategory,
    IncidentSeverity,
    IncidentStatus,
)
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fault_detector import DetectedFault, FaultCategory, FaultDetector, FaultSeverity, FaultThresholds
from valtoryn_facility.fault_recovery_engine import AutonomousRecoveryEngine
from valtoryn_facility.recovery_service import update_recovery_policy
from valtoryn_facility.reliability_alerts import AlertSeverity, PredictiveAlertManager
try:
    from valtoryn_tooling.run_fleet_sim import build_fleet
except ModuleNotFoundError:
    from run_fleet_sim import build_fleet  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parent.parent


def _make_service():
    fac = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
    coord = FleetCoordinator(fac, build_fleet())
    svc = OrderService(fac, coord, clock=lambda: 0.0)
    nodes = list(fac.nodes.keys())
    return svc, nodes


class EnterpriseOpsTests(unittest.TestCase):
    def test_incident_detection_dedup_lifecycle_and_bounded_retries(self) -> None:
        svc, nodes = _make_service()
        mgr = EnterpriseOpsManager(svc)
        mgr.thresholds.max_recovery_attempts = 2
        mgr.thresholds.recovery_retry_delay_s = 5.0
        mgr.thresholds.recovery_backoff_multiplier = 2.0

        svc.submit_order({"idempotency_key": "k1", "task_type": "transport", "required_capabilities": ["navigation.autonomous"], "pickup_node": nodes[0], "dropoff_node": nodes[-1], "priority": 3, "time": 0.0})
        rids = sorted(svc.coordinator.robots.keys())
        svc.coordinator.mark_robot_unavailable(rids[0], "COMMS_LOSS", 10.0, detail="link drop")

        d1 = mgr.detect_all(110.0)
        self.assertGreaterEqual(len(d1["created"]), 1)
        count_after_first = len(mgr.list_incidents())

        # Second detect does not duplicate unresolved incidents.
        d2 = mgr.detect_all(111.0)
        self.assertEqual(d2["created"], [])
        self.assertEqual(len(mgr.list_incidents()), count_after_first)

        # Operator workflow: acknowledge, assign, note, resolve.
        inc_id = mgr.list_incidents(category=IncidentCategory.SLA_BREACH.value)[0]["incident_id"]
        mgr.acknowledge_incident(inc_id, operator="op1", now=112.0, note="checking")
        mgr.assign_incident(inc_id, "supervisor", now=113.0)
        mgr.add_incident_note(inc_id, "escalating manually", actor="op1", now=114.0)
        with self.assertRaises(ValueError):
            mgr.transition_incident(inc_id, IncidentStatus.DETECTED, now=115.0)
        mgr.transition_incident(inc_id, IncidentStatus.RESOLVED, now=116.0, note="done")
        resolved = mgr.get_incident(inc_id)
        assert resolved is not None
        self.assertEqual(resolved["status"], "RESOLVED")
        self.assertEqual(resolved["assignee"], "supervisor")
        self.assertGreaterEqual(len(resolved["notes"]), 3)

        # Bounded recovery retries on robot unavailable eventually escalate cleanly.
        ru_id = mgr.list_incidents(category=IncidentCategory.ROBOT_UNAVAILABLE.value)[0]["incident_id"]
        mgr.resolve_incidents(110.0)
        inc_after_1 = mgr.get_incident(ru_id)
        assert inc_after_1 is not None
        self.assertEqual(inc_after_1["attempts"], 1)
        # Backoff blocks immediate retry at 112.0.
        mgr.resolve_incidents(112.0)
        self.assertEqual(mgr.get_incident(ru_id)["attempts"], 1)  # type: ignore[index]
        # Second failure exhausts max_attempts=2 -> ESCALATED.
        mgr.resolve_incidents(125.0)
        final = mgr.get_incident(ru_id)
        assert final is not None
        self.assertEqual(final["status"], "ESCALATED")
        self.assertEqual(final["attempts"], 2)

    def test_auto_detection_timeout_nav_failure_throughput_and_downtime(self) -> None:
        svc, nodes = _make_service()
        mgr = EnterpriseOpsManager(svc)
        mgr.thresholds.task_timeout_s = 10.0
        mgr.thresholds.throughput_warmup_s = 10.0
        mgr.thresholds.min_throughput_orders_per_hour = 50.0
        mgr.thresholds.repeated_nav_failure_count = 1

        svc.submit_order({"idempotency_key": "t1", "task_type": "transport", "required_capabilities": ["navigation.autonomous"], "pickup_node": nodes[0], "dropoff_node": nodes[-1], "priority": 1, "time": 0.0})
        rids = sorted(svc.coordinator.robots.keys())
        svc.coordinator.assign_pending(0.0)
        svc.coordinator.go_offline(rids[0], 5.0)
        svc.coordinator.mark_robot_unavailable(rids[1], "NAV_FAILURE", 20.0, detail="blocked path")
        mgr.detect_all(25.0)
        mgr.detect_all(45.0)
        cats = {i["category"] for i in mgr.list_incidents()}
        self.assertIn(IncidentCategory.TASK_TIMEOUT.value, cats)
        self.assertIn(IncidentCategory.COMMUNICATION_FAILURE.value, cats)
        self.assertIn(IncidentCategory.LOW_THROUGHPUT.value, cats)
        ov = mgr.overview(45.0)
        self.assertGreater(ov["fleet"]["total_downtime_s"], 0.0)
        self.assertIsNotNone(ov["fleet"]["availability_pct"])

    def test_recovery_never_bypasses_estop(self) -> None:
        svc, _ = _make_service()
        rid = sorted(svc.coordinator.robots.keys())[0]
        svc.twin.trigger_estop(rid)
        mgr = EnterpriseOpsManager(svc)
        inc, _ = mgr._raise_or_refresh(
            IncidentCategory.ROBOT_UNAVAILABLE,
            IncidentSeverity.CRITICAL,
            f"{rid} estopped",
            now=10.0,
            robot_id=rid,
        )
        mgr.resolve_incidents(10.0)
        stored = mgr.get_incident(inc.incident_id)
        assert stored is not None
        self.assertTrue(any("emergency stop" in h["detail"] for h in stored["recovery_history"]))

    def test_audit_bug_regressions(self) -> None:
        # 1. reliability_alerts does not downgrade severity, guards resolve(), and bounds _by_id.
        am = PredictiveAlertManager(dedup_cooldown_s=0.0, max_history=2)
        a1, _ = am.raise_alert("r1", "T1", AlertSeverity.CRITICAL, "crit", 0.0)
        assert a1 is not None
        am.raise_alert("r1", "T1", AlertSeverity.LOW, "lower", 1.0)
        self.assertEqual(am.open_alerts()[0]["severity"], "CRITICAL")
        am.resolve(a1.alert_id, 2.0, note="first")
        am.resolve(a1.alert_id, 9.0, note="overwrite")
        self.assertEqual(am.history(5)[0]["resolution_note"], "first")
        am.raise_alert("r2", "T2", AlertSeverity.LOW, "m2", 3.0)
        am.raise_alert("r3", "T3", AlertSeverity.LOW, "m3", 4.0)
        self.assertLessEqual(len(am._by_id), 2)
        self.assertEqual(am.summary()["total_raised"], 3)

        # 2. fault_recovery_engine maps COMMUNICATION_LOSS -> COMMS_LOSS (sets coord.offline).
        svc, _ = _make_service()
        rid = sorted(svc.coordinator.robots.keys())[0]
        det = FaultDetector(FaultThresholds())
        eng = AutonomousRecoveryEngine(det)
        fault = DetectedFault("flt-1", rid, FaultCategory.COMMUNICATION_LOSS, 10.0, FaultSeverity.HIGH, "AVAILABLE", None, "FAULT_DETECTED", "lost")
        eng.handle_fault(svc.coordinator, fault, 10.0)
        self.assertIn(rid, svc.coordinator.offline)

        # 3. recovery_service.update_recovery_policy syncs detector thresholds.
        update_recovery_policy(svc, {"heartbeat_timeout_s": 17.0, "task_timeout_s": 250.0})
        self.assertEqual(svc._recovery_engine.detector.thresholds.heartbeat_timeout_s, 17.0)  # type: ignore[attr-defined]
        self.assertEqual(svc._recovery_engine.detector.thresholds.task_timeout_s, 250.0)  # type: ignore[attr-defined]


class OpsApiIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.svc, self.nodes = _make_service()
        creds = [
            Credential("op", "op-tok", frozenset({"operator"})),
            Credential("wms", "wms-tok", frozenset({"wms"})),
        ]
        self.server = make_server(self.svc, host="127.0.0.1", port=0, credentials=creds)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _req(self, method: str, path: str, token: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method=method,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_ops_endpoints_rbac_and_strict_query_validation(self) -> None:
        # Strict query-param validation rejects bad enums/numbers/booleans with 400.
        st, _ = self._req("GET", "/api/v1/v2/ops/incidents?severity=BOGUS", "op-tok")
        self.assertEqual(st, 400)
        st, _ = self._req("GET", "/api/v1/v2/ops/notifications?acknowledged=maybe", "op-tok")
        self.assertEqual(st, 400)
        st, _ = self._req("GET", "/api/v1/v2/ops/sla?limit=999999", "op-tok")
        self.assertEqual(st, 400)

        # RBAC: WMS cannot mutate operator-only ops routes.
        st, _ = self._req("POST", "/api/v1/v2/ops/incidents/evaluate", "wms-tok", {})
        self.assertEqual(st, 403)
        st, _ = self._req("POST", "/api/v1/v2/ops/sla/policies", "wms-tok", {"priority": "HIGH", "completion_target_s": 120})
        self.assertEqual(st, 403)

        # Operator workflow end-to-end.
        self.svc.submit_order({"idempotency_key": "api-1", "task_type": "transport", "required_capabilities": ["navigation.autonomous"], "pickup_node": self.nodes[0], "dropoff_node": self.nodes[-1], "priority": 3, "time": 0.0})
        st, pol = self._req("POST", "/api/v1/v2/ops/sla/policies", "op-tok", {"priority": "CRITICAL", "completion_target_s": 60.0})
        self.assertEqual(st, 200)
        self.assertEqual(pol["policy"]["completion_target_s"], 60.0)

        st, ev = self._req("POST", "/api/v1/v2/ops/incidents/evaluate", "op-tok", {"time": 120.0})
        self.assertEqual(st, 200)
        self.assertGreaterEqual(len(ev["detection"]["created"]), 1)

        st, ov = self._req("GET", "/api/v1/v2/ops/overview", "op-tok")
        self.assertEqual(st, 200)
        self.assertIn("sla", ov)
        self.assertIn("incidents", ov)

        st, pri = self._req("GET", "/api/v1/v2/ops/priorities", "op-tok")
        self.assertEqual(st, 200)
        self.assertEqual(pri["count"], 1)

        st, incs = self._req("GET", "/api/v1/v2/ops/incidents?category=SLA_BREACH", "op-tok")
        self.assertEqual(st, 200)
        iid = incs["incidents"][0]["incident_id"]
        st, act = self._req("POST", f"/api/v1/v2/ops/incidents/{iid}/action", "op-tok", {"action": "acknowledge", "note": "looking"})
        self.assertEqual(st, 200)
        self.assertEqual(act["incident"]["status"], "INVESTIGATING")

        st, ntfs = self._req("GET", "/api/v1/v2/ops/notifications", "op-tok")
        self.assertEqual(st, 200)
        nid = ntfs["notifications"][0]["notification_id"]
        st, ack = self._req("POST", f"/api/v1/v2/ops/notifications/{nid}/ack", "op-tok", {"operator": "op"})
        self.assertEqual(st, 200)
        self.assertTrue(ack["notification"]["acknowledged"])


if __name__ == "__main__":
    unittest.main()
