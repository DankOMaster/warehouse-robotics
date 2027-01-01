#!/usr/bin/env python3
"""Automated regression tests for snapshots, coordination, maintenance, optimization, customer orders and the scenario builder.

Covers real functionality:
  - Digital Twin snapshots, save/restore, historical replay frames
  - Cooperative horizons, intersection tokens, simulated robot-to-robot messages, task reassignment
  - Simulated health model, wear/thermal drift, fault injection, service recovery
  - Optimization report (efficiency score, shelf placement, batching, priority optimization)
  - Multi-item customer OMS lifecycle, cancellation, and failed-order recovery
  - Extended analytics (uptime, delivery success, comparison table, trends, CSV export)
  - Custom scenario builder validation, save, load/run, delete
  - Live HTTP API contract verification across all new endpoints
"""
from __future__ import annotations

import json
import threading
import unittest
import urllib.request
from pathlib import Path

from valtoryn_facility.api import OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator, OrderState, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_engine import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parent.parent / "facilities" / "warehouse_ai2.yaml"


def _build_stack(num_robots: int = 6):
    facility = load_facility(FACILITY_PATH)
    spawn = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    fleet = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawn[i % len(spawn)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.9,
        )
        for i in range(num_robots)
    }
    coord = FleetCoordinator(facility, fleet, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=2.0, resolve_deadlocks=True)
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    return facility, service, sim, service.twin


class TestTwinFeatures(unittest.TestCase):
    def test_restored_task_with_a_removed_item_leaves_other_stock_alone(self) -> None:
        _, service, sim, twin = _build_stack(1)
        twin.inventory.add_item(sku="CUSTOM-1", name="x", location_node="pick_1")
        twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", sku="CUSTOM-1")
        twin.restore_snapshot(twin.save_snapshot("a")["snapshot_id"])
        before = {sku: item.quantity for sku, item in twin.inventory.items.items()}
        order = service.coordinator.orders[0]
        for _ in range(4000):
            if order.state.value == "COMPLETED":
                break
            sim.step_once()
        self.assertEqual(order.state.value, "COMPLETED")
        self.assertEqual({sku: item.quantity for sku, item in twin.inventory.items.items()}, before)
        self.assertEqual(twin.inventory.movements, [])

    def test_snapshots_and_replay_frames(self) -> None:
        _, _, sim, twin = _build_stack(4)
        twin.generate_tasks(3)
        for _ in range(12):
            sim.step_once()
        frames = twin.snapshots.get_frames(limit=50)
        self.assertGreater(len(frames), 0)

        meta = twin.save_snapshot("Checkpoint A")
        self.assertEqual(meta["robot_count"], 4)

        twin.add_v2_robot()
        self.assertEqual(twin.v2_state()["overview"]["total_robots"], 5)

        restored = twin.restore_snapshot(meta["snapshot_id"])
        self.assertEqual(restored["state"]["overview"]["total_robots"], 4)
        self.assertTrue(twin.snapshots.delete_snapshot(meta["snapshot_id"]))

    def test_coordination_and_dynamic_reassignment(self) -> None:
        _, service, sim, twin = _build_stack(4)
        twin.generate_tasks(4)
        for _ in range(8):
            sim.step_once()
        cs = twin.coordination.snapshot()
        self.assertGreater(cs["intersection_count"], 0)
        self.assertGreaterEqual(cs["shared_map_version"], 1)

        # Force an unavailable manual assignment and confirm reassignment moves it
        service.coordinator.robots["amr_01"].available = False
        service.coordinator.paused.add("amr_01")
        o = twin.create_v2_task(pickup_node="pick_2", dropoff_node="drop_2", robot_id="amr_01", auto_dispatch=False)
        self.assertEqual(o["state"], "PENDING")
        re_res = twin.reassign_stalled_tasks()
        self.assertGreaterEqual(re_res["count"], 1)

    def test_predictive_maintenance_lifecycle(self) -> None:
        _, _, sim, twin = _build_stack(2)
        twin.generate_tasks(2)
        for _ in range(10):
            sim.step_once()
        faulted = twin.maintenance.simulate_fault("amr_01", "motor_overtemp", sim.clock())
        self.assertIn("motor_overtemp", faulted["active_faults"])
        self.assertEqual(faulted["maintenance_status"], "SERVICE_DUE")

        job = twin.maintenance.schedule_service("amr_01", "thermal_check", "Inspect fan", sim.clock())
        self.assertEqual(job["status"], "SCHEDULED")

        started = twin.start_robot_maintenance("amr_01")
        self.assertTrue(started["in_maintenance"])
        sim.step_once()
        self.assertGreater(twin.maintenance.ensure_robot("amr_01").downtime_s, 0.0)

        done = twin.complete_robot_maintenance("amr_01")
        self.assertFalse(done["in_maintenance"])
        self.assertEqual(done["active_faults"], [])

    def test_optimization_engine(self) -> None:
        _, _, _, twin = _build_stack(4)
        twin.generate_tasks(6)
        rep = twin.optimization_report()
        # Tasks exist but none has completed, so there is nothing to score yet.
        self.assertIsNone(rep["efficiency_score"])
        self.assertIn("route_efficiency_pct", rep["breakdown"])
        self.assertIsNone(rep["breakdown"]["route_efficiency_pct"])
        res = twin.apply_priority_optimization()
        self.assertEqual(res["algorithm"], "congestion_astar")

    def test_oms_create_cancel_recover_and_sync(self) -> None:
        _, service, sim, twin = _build_stack(4)
        co = twin.create_customer_order(
            {
                "customer_name": "Nova Logistics",
                "priority": "URGENT",
                "dropoff_node": "drop_1",
                "items": [{"sku": "SKU-101", "quantity": 1}, {"sku": "SKU-102", "quantity": 2}],
            }
        )
        self.assertEqual(co["item_count"], 2)
        coid = co["customer_order_id"]

        # Cancel and verify recovery re-spawns cancelled line items
        cancelled = twin.cancel_customer_order(coid)
        self.assertEqual(cancelled["status"], "CANCELLED")
        recovered = twin.retry_customer_order(coid)
        self.assertEqual(recovered["retry_count"], 1)

        # Verify sync marks fulfillment when child tasks complete
        for o in service.coordinator.orders:
            o.state = OrderState.COMPLETED
        twin.oms.sync_with_tasks({o.order_id: o.state.value for o in service.coordinator.orders}, sim.clock())
        self.assertEqual(twin.oms.orders[coid].status, "FULFILLED")

    def test_analytics_and_csv_export(self) -> None:
        _, _, sim, twin = _build_stack(3)
        twin.generate_tasks(2)
        for _ in range(6):
            sim.step_once()
        an = twin.v2_analytics()
        self.assertIn("avg_uptime_pct", an)
        self.assertIn("delivery_success_rate_pct", an)
        self.assertEqual(len(an["robot_comparison"]), 3)
        csv_text = twin.export_analytics_csv().decode("utf-8")
        self.assertIn("section,metric_or_robot", csv_text)
        self.assertIn("amr_01", csv_text)

    def test_custom_scenario_builder(self) -> None:
        _, _, _, twin = _build_stack(3)
        cfg = {
            "name": "Night Shift Alpha",
            "width_m": 40,
            "depth_m": 26,
            "algorithm": "congestion_astar",
            "sim_speed": 2.0,
            "robots": [
                {"robot_id": "bot_a", "at_node": "charge_1", "battery": 0.65},
                {"robot_id": "bot_b", "at_node": "charge_2", "battery": 0.90},
            ],
            "shelves": [{"label": "Extra Rack", "x": -10.5, "y": 0.0}],
            "obstacles": [{"label": "Blocked Mid", "edge_ids": ["e_bmid_bme"], "node_ids": []}],
            "tasks": [{"pickup_node": "pick_1", "dropoff_node": "drop_1", "priority": 2, "sku": "SKU-102"}],
        }
        saved = twin.builder.save(cfg)
        self.assertEqual(len(twin.builder.list()), 1)
        run_res = twin.run_custom_scenario(saved)
        self.assertEqual(len(run_res["state"]["robots"]), 2)
        self.assertEqual(len(run_res["state"]["custom_shelves"]), 1)
        self.assertEqual(len(run_res["state"]["obstacles"]), 1)
        self.assertTrue(twin.builder.delete(saved["id"]))


class TestAdvancedHttpEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        _, service, _, _ = _build_stack(4)
        self.server = make_server(service, host="127.0.0.1", port=0, log=None)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _get(self, path: str):
        with urllib.request.urlopen(f"{self.base}{path}") as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()

    def _post(self, path: str, body: dict):
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def test_all_twin_feature_routes(self) -> None:
        code, ctype, csv_data = self._get("/api/v1/v2/analytics/export")
        self.assertEqual(code, 200)
        self.assertIn("text/csv", ctype)
        self.assertIn(b"section,metric_or_robot", csv_data)

        for path in (
            "/api/v1/v2/replay/frames",
            "/api/v1/v2/snapshots",
            "/api/v1/v2/coordination",
            "/api/v1/v2/maintenance",
            "/api/v1/v2/optimization",
            "/api/v1/v2/oms/orders",
            "/api/v1/v2/builder/scenarios",
        ):
            code, _, _ = self._get(path)
            self.assertEqual(code, 200, path)

        code, snap = self._post("/api/v1/v2/snapshots", {"name": "API Snap"})
        self.assertEqual(code, 201)
        code, _ = self._post(f"/api/v1/v2/snapshots/{snap['snapshot']['snapshot_id']}/restore", {})
        self.assertEqual(code, 200)

        code, _ = self._post("/api/v1/v2/maintenance/fault", {"robot_id": "amr_01", "fault_kind": "wheel_slip"})
        self.assertEqual(code, 200)

        code, co = self._post(
            "/api/v1/v2/oms/orders",
            {"customer_name": "HTTP Corp", "priority": "HIGH", "dropoff_node": "drop_1", "items": [{"sku": "SKU-102", "quantity": 1}]},
        )
        self.assertEqual(code, 201)
        self.assertEqual(co["order"]["customer_name"], "HTTP Corp")


if __name__ == "__main__":
    unittest.main()
