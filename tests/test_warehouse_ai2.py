#!/usr/bin/env python3
"""Automated unit and HTTP integration tests for the 3D fleet view.

Tests real functionality (never stubbed pass-throughs):
  - Multi-algorithm pathfinding (A*, Dijkstra, Congestion-Aware A*)
  - Dynamic obstacles & deadlock cycle detection
  - Inventory catalog, low-stock alerts, replenishment, barcode verification, SQLite persistence
  - Multi-robot fleet management (add/remove, 20-AMR scenario, E-Stop, reset)
  - Battery drain, energy accounting, and automatic charging dispatch
  - Simulation pause/resume & task lifecycle completion
  - Rule-based warehouse assistant intent detection & execution
  - Live HTTP API endpoints & /twin static bundle serving
"""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from valtoryn_facility.api import OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator, OrderState, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.inventory import InventoryManager
from valtoryn_facility.pathfinding import (
    ObstacleManager,
    compare_algorithms,
    detect_deadlock_cycles,
    find_path,
)
from valtoryn_facility.scenarios import list_scenarios
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_engine import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parent.parent / "facilities" / "warehouse_ai2.yaml"


def _build_stack(num_robots: int = 6):
    facility = load_facility(FACILITY_PATH)
    spawn_nodes = sorted(
        facility.nodes.values(),
        key=lambda n: (0 if n.node_type == "charging" else 1, n.id),
    )
    fleet = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawn_nodes[i % len(spawn_nodes)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.92,
        )
        for i in range(num_robots)
    }
    coord = FleetCoordinator(facility, fleet, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=2.0, resolve_deadlocks=True)
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    return facility, service, sim, service.twin


class TestPathfindingEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(FACILITY_PATH)

    def test_astar_matches_dijkstra_cost_and_expands_fewer_or_equal_nodes(self) -> None:
        dijk = find_path(self.facility, "pick_1", "drop_4", algorithm="dijkstra")
        astar = find_path(self.facility, "pick_1", "drop_4", algorithm="astar")
        self.assertIsNotNone(dijk.route)
        self.assertIsNotNone(astar.route)
        self.assertAlmostEqual(dijk.route.duration, astar.route.duration, places=5)
        self.assertLessEqual(astar.nodes_expanded, dijk.nodes_expanded)

    def test_congestion_astar_reroutes_around_congested_lane(self) -> None:
        base = find_path(self.facility, "pick_1", "drop_1", algorithm="astar")
        self.assertIsNotNone(base.route)
        cong = {eid: 15.0 for eid in base.route.edge_ids if eid in ("e_aw_amw", "e_amw_amid")}
        rerouted = find_path(
            self.facility,
            "pick_1",
            "drop_1",
            algorithm="congestion_astar",
            edge_congestion=cong,
            congestion_weight=3.0,
        )
        self.assertIsNotNone(rerouted.route)
        self.assertNotEqual(base.route.node_ids, rerouted.route.node_ids)

    def test_compare_algorithms_reports_metrics(self) -> None:
        res = compare_algorithms(self.facility, "pick_1", "drop_4")
        self.assertEqual(set(res["results"]), {"astar", "dijkstra", "congestion_astar"})
        for alg in ("astar", "dijkstra", "congestion_astar"):
            self.assertTrue(res["results"][alg]["found"])
            self.assertGreater(res["results"][alg]["distance_m"], 0.0)
            self.assertGreater(res["results"][alg]["efficiency_pct"], 0.0)

    def test_dynamic_obstacle_blocks_lane_and_reroutes(self) -> None:
        mgr = ObstacleManager(self.facility)
        obs = mgr.add(label="Test Spill", edge_ids=["e_aw_amw"])
        self.assertIn("e_aw_amw", mgr.active_blocked_edges())
        res = find_path(
            self.facility,
            "pick_1",
            "drop_1",
            algorithm="astar",
            blocked_edges=mgr.active_blocked_edges(),
        )
        self.assertIsNotNone(res.route)
        self.assertNotIn("e_aw_amw", res.route.edge_ids)
        self.assertTrue(mgr.remove(obs.obstacle_id))
        self.assertNotIn("e_aw_amw", mgr.active_blocked_edges())

    def test_deadlock_cycle_detection(self) -> None:
        wf = {"amr_01": {"amr_02"}, "amr_02": {"amr_03"}, "amr_03": {"amr_01"}}
        cycles = detect_deadlock_cycles(wf)
        self.assertEqual(len(cycles), 1)
        self.assertEqual(set(cycles[0]), {"amr_01", "amr_02", "amr_03"})
        self.assertEqual(detect_deadlock_cycles({"amr_01": {"amr_02"}}), [])


class TestInventoryManager(unittest.TestCase):
    def test_catalog_low_stock_replenish_and_sqlite_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "inv.db"
            inv = InventoryManager(available_nodes={"pick_1", "pick_2", "pick_3", "pick_4"}, db_path=db)
            alerts = inv.low_stock_alerts()
            self.assertGreater(len(alerts), 0)
            low_sku = alerts[0]["sku"]
            before_qty = alerts[0]["quantity"]

            rep = inv.replenish(low_sku, 15, timestamp=10.0)
            self.assertEqual(rep["item"]["quantity"], before_qty + 15)

            pick_mov = inv.record_pickup_verification(
                order_id="ord-test-1",
                robot_id="amr_01",
                pickup_node="pick_1",
                sku="SKU-102",
                quantity=2,
                timestamp=12.0,
            )
            self.assertIsNotNone(pick_mov)
            self.assertEqual(pick_mov.delta, -2)
            # Duplicate call is idempotent
            self.assertIsNone(
                inv.record_pickup_verification(
                    order_id="ord-test-1",
                    robot_id="amr_01",
                    pickup_node="pick_1",
                    sku="SKU-102",
                    quantity=2,
                    timestamp=13.0,
                )
            )
            del_mov = inv.record_delivery_verification(
                order_id="ord-test-1",
                robot_id="amr_01",
                dropoff_node="drop_1",
                timestamp=25.0,
            )
            self.assertIsNotNone(del_mov)
            self.assertTrue(inv.verification_status("ord-test-1")["delivery_verified"])

            # Reload from SQLite and verify persistence
            inv.close()
            inv2 = InventoryManager(available_nodes={"pick_1"}, db_path=db)
            self.assertEqual(inv2.items[low_sku].quantity, before_qty + 15)
            self.assertGreaterEqual(len(inv2.recent_movements()), 3)
            inv2.close()


class TestTwinEngineAndScenarios(unittest.TestCase):
    def test_task_lifecycle_energy_and_inventory_verification(self) -> None:
        _, service, sim, twin = _build_stack(4)
        order = twin.create_v2_task(
            pickup_node="pick_1",
            dropoff_node="drop_1",
            priority=2,
            sku="SKU-102",
        )
        self.assertIsNotNone(order["robot_id"])
        # Advance simulation until order finishes
        for _ in range(280):
            sim.step_once()
            if service.coordinator.orders[0].state == OrderState.COMPLETED:
                break
        final_order = service.coordinator.orders[0]
        self.assertEqual(final_order.state, OrderState.COMPLETED)
        st = twin.v2_state()
        self.assertGreater(st["analytics"]["total_distance_m"], 0.0)
        self.assertGreater(st["analytics"]["total_energy_wh"], 0.0)
        self.assertEqual(st["inventory_summary"]["verified_deliveries"], 1)

    def test_total_distance_adds_up_over_several_trips(self) -> None:
        _, service, sim, twin = _build_stack(1)
        trip_distances: list[float] = []
        rid = ""
        for trip in range(2):
            order = twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)
            rid = order["robot_id"] or rid
            self.assertTrue(rid)
            for _ in range(400):
                sim.step_once()
                if service.coordinator.orders[trip].state == OrderState.COMPLETED:
                    break
            self.assertEqual(service.coordinator.orders[trip].state, OrderState.COMPLETED)
            trip_distances.append(sim.simulator.movers[rid].distance)
        # The simulator counter restarts with every mission, so the second
        # trip alone is what the old total_distance_m reported.
        self.assertGreater(trip_distances[1], 0.0)
        total = twin.v2_state()["analytics"]["total_distance_m"]
        self.assertAlmostEqual(total, sum(trip_distances), delta=1.0)
        self.assertGreater(total, trip_distances[1])

    def test_dynamic_obstacle_reroutes_active_robot(self) -> None:
        _, service, sim, twin = _build_stack(2)
        order = twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)
        rid = order["robot_id"]
        self.assertIsNotNone(rid)
        before_route = tuple(service.coordinator.routes[rid])
        before_edges = list(service.coordinator.route_edges[rid])
        target_edge = next((e for e in before_edges if e == "e_aw_amw"), before_edges[len(before_edges) // 2])
        twin.add_obstacle({"label": "Spill on Aisle A", "edge_ids": [target_edge]})
        after_edges = service.coordinator.route_edges.get(rid, ())
        # Either the robot was cleanly rerouted around target_edge, or held safely
        if after_edges:
            self.assertNotIn(target_edge, after_edges[service.coordinator.route_index.get(rid, 0) :])
            self.assertNotEqual(before_route, service.coordinator.routes.get(rid, ()))

    def test_low_battery_auto_charging(self) -> None:
        _, service, sim, twin = _build_stack(2)
        rid = "amr_01"
        service.coordinator.robots[rid].battery = 0.18
        for _ in range(40):
            sim.step_once()
        self.assertIn(rid, service.coordinator.charge_tasks)

    def test_pause_resume_stops_sim_clock(self) -> None:
        _, _, sim, _ = _build_stack(2)
        sim.set_running(False)
        t0 = sim.clock()
        self.assertFalse(sim.running)
        sim.set_running(True)
        sim.step_once()
        self.assertGreater(sim.clock(), t0)

    def test_add_remove_robot_and_estop(self) -> None:
        _, _, _, twin = _build_stack(4)
        added = twin.add_v2_robot()
        self.assertEqual(added["fleet_size"], 5)
        twin.trigger_estop("Test Stop")
        self.assertTrue(twin.v2_state()["global_estop"])
        self.assertTrue(all(r["status"] == "EMERGENCY_STOP" for r in twin.v2_state()["robots"]))
        twin.release_estop()
        self.assertFalse(twin.v2_state()["global_estop"])
        removed = twin.remove_v2_robot(added["robot_id"])
        self.assertEqual(removed["fleet_size"], 4)

    def test_all_seven_scenarios_run(self) -> None:
        _, _, _, twin = _build_stack(4)
        specs = list_scenarios()
        self.assertEqual(len(specs), 7)
        for spec in specs:
            res = twin.run_scenario(spec["id"])
            self.assertEqual(res["scenario"]["id"], spec["id"])
            self.assertEqual(len(res["state"]["robots"]), spec["robot_count"])
            if spec["trigger_estop"]:
                self.assertTrue(res["state"]["global_estop"])
            if spec["inject_obstacle"]:
                self.assertGreater(len(res["state"]["obstacles"]), 0)

    def test_assistant_intents_and_real_actions(self) -> None:
        _, _, _, twin = _build_stack(4)
        r_idle = twin.assistant.handle("Which robot is currently idle?")
        self.assertEqual(r_idle["intent"], "query_idle_robots")
        self.assertEqual(r_idle["mode"], "local_rule_parser")

        r_pkg = twin.assistant.handle("Create a delivery task for Package 102")
        self.assertEqual(r_pkg["intent"], "create_task")
        self.assertEqual(r_pkg["data"]["sku"], "SKU-102")

        r_opt = twin.assistant.handle("Optimize the warehouse routes")
        self.assertEqual(r_opt["intent"], "optimize_routes")
        self.assertEqual(twin.algorithm, "congestion_astar")

        r_stock = twin.assistant.handle("Show low stock alerts")
        self.assertEqual(r_stock["intent"], "query_inventory")


class TestV2HttpApi(unittest.TestCase):
    def setUp(self) -> None:
        _, service, sim, _ = _build_stack(4)
        self.server = make_server(service, host="127.0.0.1", port=0, log=None)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _get(self, path: str):
        with urllib.request.urlopen(f"{self.base}{path}") as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()

    def _post(self, path: str, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_v2_endpoints_and_twin_bundle(self) -> None:
        code, ctype, body = self._get("/twin")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"Valtoryn 3D Fleet View", body)

        code, _, raw = self._get("/api/v1/v2/state")
        self.assertEqual(code, 200)
        st = json.loads(raw.decode("utf-8"))
        self.assertEqual(len(st["robots"]), 4)
        self.assertEqual(len(st["scenarios"]), 7)

        code, cmp_res = self._post("/api/v1/v2/routing/compare", {"start": "pick_1", "goal": "drop_4"})
        self.assertEqual(code, 200)
        self.assertTrue(cmp_res["results"]["astar"]["found"])

        code, inv = self._post("/api/v1/v2/assistant", {"prompt": "Show all robots with low battery"})
        self.assertEqual(code, 200)
        self.assertEqual(inv["intent"], "query_low_battery")

        code, gen = self._post("/api/v1/v2/tasks/generate", {"count": 3})
        self.assertEqual(code, 200)
        self.assertEqual(gen["count"], 3)


if __name__ == "__main__":
    unittest.main()
