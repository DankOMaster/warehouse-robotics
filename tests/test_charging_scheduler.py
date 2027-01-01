#!/usr/bin/env python3
"""Unit, integration, simulation, persistence, and API tests for battery & charging scheduling."""
from __future__ import annotations

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from valtoryn_facility.api import API_PREFIX, Credential, OrderService, make_server
from valtoryn_facility.api_common import PersistenceFailed
from valtoryn_facility.battery_energy import (
    BatteryChargeState,
    BatteryConfig,
    BatteryMonitor,
    classify_charge_state,
    estimate_energy_for_route,
)
from valtoryn_facility.charging_scheduler import (
    ChargingScheduler,
    ChargingSchedulerConfig,
    ChargingStationStatus,
)
from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import FleetSimulator
from valtoryn_facility.health_telemetry import RobotHealthSample
from valtoryn_facility.state_io import coordinator_from_dict, coordinator_to_dict, load_state, save_state
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES

REPO = Path(__file__).resolve().parent.parent
WMS_CRED = Credential("wms", "wms-tok", frozenset({"wms"}))
OP_CRED = Credential("ops", "ops-tok", frozenset({"operator"}))
GW_CRED = Credential("gw", "gw-tok", frozenset({"gateway:amr_01"}))


def _make_fleet(facility, count: int, *, battery: float = 0.90) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="behavior", verified=True, verification_ref="sim:test")
        for name in MOVE_CAPABILITIES
    }
    picks = [n for n in sorted(facility.nodes) if n.startswith("pick_")]
    return {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            capabilities=dict(caps),
            at_node=picks[i % len(picks)],
            battery=battery,
        )
        for i in range(count)
    }


def _order(oid: str, pickup: str, dropoff: str, *, priority: int = 0, robot_id: str = "") -> OrderRequest:
    return OrderRequest(
        order_id=oid,
        idempotency_key=f"key-{oid}",
        task_type="move_pallet",
        required_capabilities=MOVE_CAPABILITIES,
        pickup_node=pickup,
        dropoff_node=dropoff,
        priority=priority,
        robot_id=robot_id,
    )


class BatteryAndEnergyUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")

    def test_battery_state_classification_and_monitor_totals(self) -> None:
        cfg = BatteryConfig(low_threshold=0.30, critical_threshold=0.15, charge_resume=0.80, full_threshold=0.98)
        self.assertEqual(classify_charge_state(0.99, cfg), BatteryChargeState.FULLY_CHARGED)
        self.assertEqual(classify_charge_state(0.60, cfg), BatteryChargeState.IDLE)
        self.assertEqual(classify_charge_state(0.60, cfg, discharging=True), BatteryChargeState.DISCHARGING)
        self.assertEqual(classify_charge_state(0.25, cfg), BatteryChargeState.LOW_BATTERY)
        self.assertEqual(classify_charge_state(0.10, cfg), BatteryChargeState.CRITICAL_BATTERY)
        self.assertEqual(classify_charge_state(0.45, cfg, charging=True), BatteryChargeState.CHARGING)
        self.assertEqual(classify_charge_state(0.99, cfg, charging=True), BatteryChargeState.FULLY_CHARGED)
        self.assertEqual(classify_charge_state(None, cfg), BatteryChargeState.UNKNOWN)

        mon = BatteryMonitor(cfg)
        mon.record_level("amr_01", 0.80, 0.0)
        mon.record_level("amr_01", 0.50, 10.0, discharging=True)
        rec = mon.record_level("amr_01", 0.65, 20.0, charging=True, charge_rate=0.01, target_soc=0.80)
        self.assertAlmostEqual(rec.energy_consumed_soc, 0.30, places=4)
        self.assertAlmostEqual(rec.energy_charged_soc, 0.15, places=4)
        self.assertAlmostEqual(rec.eta_full_s or 0.0, 15.0, places=2)

    def test_missing_stale_and_invalid_battery_data_handled_safely(self) -> None:
        cfg = BatteryConfig(stale_after_s=10.0)
        mon = BatteryMonitor(cfg)
        mon.record_level("amr_01", 0.70, 0.0)
        self.assertTrue(mon.is_data_usable("amr_01", 5.0))
        self.assertFalse(mon.is_data_usable("amr_01", 25.0))
        self.assertTrue(mon.records["amr_01"].stale)

        bad = mon.record_invalid("amr_02", "sensor_timeout", 5.0)
        self.assertFalse(bad.valid)
        self.assertEqual(bad.charge_state, BatteryChargeState.UNKNOWN)
        self.assertFalse(mon.is_data_usable("amr_02", 5.0))

        est = estimate_energy_for_route(float("nan"), self.facility, config=cfg)
        self.assertFalse(est.sufficient)
        self.assertEqual(est.reason, "missing_or_invalid_battery_data")

    def test_predictive_energy_estimation_checks_task_charger_and_reserve(self) -> None:
        cfg = BatteryConfig(battery_range_m=100.0, loaded_factor=1.5, emergency_reserve=0.10, task_overhead_soc=0.02)
        leg1 = self.facility.shortest_path("pick_1", "pick_4")
        leg2 = self.facility.shortest_path("pick_4", "drop_4")
        assert leg1 is not None and leg2 is not None
        ok_est = estimate_energy_for_route(
            0.95, self.facility, route_to_pickup=leg1, route_to_dropoff=leg2,
            charger_nodes=["charge_1", "charge_4"], config=cfg,
        )
        self.assertTrue(ok_est.sufficient)
        self.assertEqual(ok_est.nearest_charger_node, "charge_4")
        self.assertGreater(ok_est.required_soc, ok_est.task_energy + ok_est.transit_energy)

        low_est = estimate_energy_for_route(
            0.25, self.facility, route_to_pickup=leg1, route_to_dropoff=leg2,
            charger_nodes=["charge_1", "charge_4"], config=cfg,
        )
        self.assertFalse(low_est.sufficient)
        self.assertIn("insufficient_energy", low_est.reason)

    def test_invalid_battery_config_raises(self) -> None:
        with self.assertRaises(ValueError):
            BatteryConfig(low_threshold=0.90, charge_resume=0.50)


class ChargingSchedulerUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")

    def test_station_selection_conflicts_expiry_and_queue_priority(self) -> None:
        sched = ChargingScheduler(
            self.facility,
            config=ChargingSchedulerConfig(max_stations=2, reservation_ttl_s=20.0),
        )
        self.assertEqual(len(sched.stations), 2)
        sids = sorted(sched.stations)

        sel1 = sched.select_station("amr_01", "pick_1", 0.25)
        assert sel1 is not None
        sched.reserve_station(sel1.station.station_id, "amr_01", 0.0)
        # Cannot double-book the same station.
        with self.assertRaises(ValueError):
            sched.reserve_station(sel1.station.station_id, "amr_02", 1.0)

        # Second robot gets the other free station.
        sel2 = sched.select_station("amr_02", "pick_1", 0.22)
        assert sel2 is not None
        self.assertNotEqual(sel2.station.station_id, sel1.station.station_id)
        sched.reserve_station(sel2.station.station_id, "amr_02", 1.0)

        # No free station remains when allow_busy=False.
        self.assertIsNone(sched.select_station("amr_03", "pick_1", 0.20, allow_busy=False))

        # Critical robot jumps ahead in queue.
        sched.enqueue_robot("amr_03", 2.0, 0.24, priority=0, critical=False, station_id=sids[0])
        sched.enqueue_robot("amr_04", 3.0, 0.08, priority=1, critical=True, station_id=sids[0])
        self.assertEqual([q.robot_id for q in sched.stations[sids[0]].queue], ["amr_04", "amr_03"])

        # Reservation TTL expiry frees un-docked reservation safely.
        expired = sched.expire_reservations(25.0)
        self.assertEqual(len(expired), 2)
        self.assertTrue(all(st.is_free for st in sched.stations.values()))

    def test_station_failure_and_recovery(self) -> None:
        sched = ChargingScheduler(self.facility, config=ChargingSchedulerConfig(max_stations=2))
        sids = sorted(sched.stations)
        sched.mark_occupied(sids[0], "amr_01", 0.0)
        sched.enqueue_robot("amr_02", 1.0, 0.20, station_id=sids[0])
        affected = sched.set_station_failed(sids[0], 2.0, reason="overvoltage")
        self.assertEqual(set(affected), {"amr_01", "amr_02"})
        self.assertEqual(sched.stations[sids[0]].status, ChargingStationStatus.FAULTED)
        self.assertEqual([q.robot_id for q in sched.waiting_queue], ["amr_02"])
        sched.recover_station(sids[0], 5.0)
        self.assertTrue(sched.stations[sids[0]].is_free)


class ChargingIntegrationAndSimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")

    def test_low_battery_task_exclusion_and_emergency_reassignment(self) -> None:
        robots = _make_fleet(self.facility, 2, battery=0.90)
        bcfg = BatteryConfig(
            battery_range_m=120.0, low_threshold=0.30, critical_threshold=0.15,
            charge_resume=0.80, emergency_reserve=0.10, enforce_energy_checks=True,
            allow_emergency_reassignment=True,
        )
        coord = FleetCoordinator(self.facility, robots, battery_config=bcfg)
        # amr_01 lacks energy for pick_1->drop_4+charger+reserve; amr_02 handles it.
        robots["amr_01"].battery = 0.28
        coord.submit(_order("ord-e1", "pick_1", "drop_4"), t=0.0)
        started = coord.assign_pending(t=0.0)
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0].robot_id, "amr_02")

        # Robot with enough energy is allowed to finish safely without interruption.
        robots["amr_02"].battery = 0.85
        res_ok = coord.evaluate_charging_and_energy(1.0)
        self.assertEqual(res_ok["emergency_reassignments"], [])

        # If amr_02 drops below critical mid-route, task reassigns to healthy robot.
        robots["amr_01"].battery = 0.90
        robots["amr_02"].battery = 0.10
        res_em = coord.evaluate_charging_and_energy(2.0)
        self.assertIn("amr_02", res_em["emergency_reassignments"])
        self.assertEqual(coord.order("ord-e1").robot_id, "amr_01")
        self.assertEqual(coord.order("ord-e1").state, OrderState.IN_PROGRESS)

    def test_multi_robot_competing_for_limited_chargers_and_failover(self) -> None:
        robots = _make_fleet(self.facility, 4, battery=0.35)
        bcfg = BatteryConfig(
            battery_range_m=120.0, low_threshold=0.30, critical_threshold=0.12,
            charge_resume=0.82, emergency_reserve=0.08, enforce_energy_checks=True,
        )
        ccfg = ChargingSchedulerConfig(max_stations=2, reservation_ttl_s=120.0, default_charge_rate=0.025)
        coord = FleetCoordinator(
            self.facility, robots, battery_config=bcfg, charging_config=ccfg,
            charge_threshold=0.30, charge_resume=0.82, charge_rate=0.025,
        )
        # Send all 4 robots below threshold simultaneously: 2 reserve, 2 queue.
        for rid, soc in (("amr_01", 0.24), ("amr_02", 0.22), ("amr_03", 0.18), ("amr_04", 0.26)):
            coord.set_battery(rid, soc, 0.0)
        self.assertEqual(len(coord.charge_tasks), 2)
        self.assertGreaterEqual(len(coord.charging_scheduler.all_queued()), 2)

        # Submit 2 orders and run deterministic simulation until charging + orders complete.
        coord.submit(_order("ord-s1", "pick_1", "drop_1"), t=1.0)
        coord.submit(_order("ord-s2", "pick_2", "drop_2"), t=1.0)
        sim = FleetSimulator(coord, dt=0.5)
        report = sim.run(max_seconds=300.0)
        self.assertTrue(report["converged"], report["violations"])
        self.assertEqual(report["violations"], [])
        self.assertTrue(all(o["state"] == "COMPLETED" for o in report["orders"]))
        self.assertTrue(all(r["battery"] >= 0.30 for r in report["robots"].values()))

        # Station failure failover & persistence round-trip.
        sid = sorted(coord.charging_scheduler.stations)[0]
        coord.set_battery("amr_01", 0.20, sim.time + 1.0)
        coord.fail_charging_station(sid, sim.time + 2.0, reason="connector fault")
        self.assertEqual(coord.charging_scheduler.stations[sid].status, ChargingStationStatus.FAULTED)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            save_state(coord, p)
            loaded = load_state(self.facility, p)
        self.assertEqual(loaded.charging_scheduler.stations[sid].status, ChargingStationStatus.FAULTED)
        self.assertIn("amr_01", loaded.battery_monitor.records)


class ChargingCoordinatorSafetyTests(unittest.TestCase):
    """A robot on its way to a charger keeps its lanes; stations are never booked twice."""

    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")

    def _coord(self, count: int = 1, battery: float = 0.20, **options) -> FleetCoordinator:
        return FleetCoordinator(self.facility, _make_fleet(self.facility, count, battery=battery), **options)

    def _drive(self, coord: FleetCoordinator, robot_id: str, t: float) -> None:
        for node in coord.routes[robot_id][1:]:
            coord.advance_to(robot_id, node, t)

    def _en_route(self, **options) -> tuple[FleetCoordinator, str]:
        coord = self._coord(**options)
        self.assertTrue(coord.maybe_send_to_charge("amr_01", 0.0))
        self.assertFalse(coord.charge_tasks["amr_01"].docked)
        station = coord.charging_scheduler.station_for_robot("amr_01")
        assert station is not None
        return coord, station.station_id

    def test_a_long_drive_does_not_expire_the_reservation(self) -> None:
        coord, sid = self._en_route()
        route, nodes, edges = coord.routes["amr_01"], dict(coord.node_owner), dict(coord.edge_owner)
        result = coord.evaluate_charging_and_energy(500.0)
        self.assertEqual(result["expired_reservations"], [])
        self.assertEqual((coord.routes["amr_01"], coord.node_owner, coord.edge_owner), (route, nodes, edges))
        self.assertEqual(coord.charging_scheduler.stations[sid].reserved_by, "amr_01")

    def test_a_station_fault_leaves_the_lanes_of_an_approaching_robot_reserved(self) -> None:
        coord, sid = self._en_route()
        nodes, edges = dict(coord.node_owner), dict(coord.edge_owner)
        coord.fail_charging_station(sid, 1.0)
        self.assertEqual((coord.node_owner, coord.edge_owner), (nodes, edges))
        self._drive(coord, "amr_01", 2.0)
        # It cannot dock, so it is free to go to another station.
        self.assertNotIn("amr_01", coord.charge_tasks)
        self.assertTrue(coord.robots["amr_01"].available)
        coord.evaluate_charging_and_energy(3.0)
        other = coord.charging_scheduler.station_for_robot("amr_01")
        assert other is not None
        self.assertNotEqual(other.station_id, sid)

    def test_recovering_a_working_station_keeps_its_reservation(self) -> None:
        coord, sid = self._en_route()
        coord.recover_charging_station(sid, 1.0)
        self.assertEqual(coord.charging_scheduler.stations[sid].reserved_by, "amr_01")

    def test_a_station_id_or_node_cannot_be_registered_twice(self) -> None:
        coord, sid = self._en_route()
        node = coord.charging_scheduler.stations[sid].node_id
        for station_id in (sid, "another"):
            with self.subTest(station_id), self.assertRaises(ValueError):
                coord.register_charging_station(station_id, node)
        self.assertEqual(coord.charging_scheduler.stations[sid].reserved_by, "amr_01")

    def test_emergency_reassignment_keeps_the_lane_the_robot_stands_on(self) -> None:
        coord = self._coord(2, 0.90, battery_config=BatteryConfig(enforce_energy_checks=True))
        coord.submit(_order("ord-1", "pick_1", "drop_4"), t=0.0)
        rid = coord.assign_pending(t=0.0)[0].robot_id
        coord.advance_to(rid, coord.routes[rid][1], 1.0)
        here, ahead = coord.routes[rid][1:3]
        coord.robots[rid].battery = 0.05
        self.assertEqual(coord.evaluate_charging_and_energy(2.0)["emergency_reassignments"], [rid])
        self.assertEqual((coord.node_owner.get(here), coord.node_owner.get(ahead)), (rid, rid))

    def test_the_battery_config_sets_the_range_and_thresholds_in_use(self) -> None:
        coord = self._coord(battery=0.90, battery_config=BatteryConfig(battery_range_m=100.0, low_threshold=0.40))
        self.assertEqual((coord.battery_range_m, coord.charge_threshold), (100.0, 0.40))
        coord.consume_distance("amr_01", 10.0)
        self.assertAlmostEqual(coord.robots["amr_01"].battery, 0.80)

    def test_energy_checks_and_reservations_survive_a_restart(self) -> None:
        coord, sid = self._en_route(battery_config=BatteryConfig(enforce_energy_checks=True))
        data = json.loads(json.dumps(coordinator_to_dict(coord)))
        self.assertTrue(coordinator_from_dict(self.facility, data).battery_config.enforce_energy_checks)
        # A file written before the scheduler existed has only the charge task.
        del data["charging_scheduler"], data["battery"]
        old = coordinator_from_dict(self.facility, data)
        self.assertEqual(old.charging_scheduler.stations[sid].reserved_by, "amr_01")

    def test_energy_shortage_is_not_reported_as_a_health_restriction(self) -> None:
        coord = self._coord(
            battery=0.35, battery_config=BatteryConfig(battery_range_m=60.0, enforce_energy_checks=True)
        )
        coord.submit(_order("ord-1", "pick_1", "drop_4"), t=0.0)
        self.assertEqual(coord.assign_pending(t=0.0), [])
        detail = coord.order("ord-1").queue_detail
        self.assertIn("INSUFFICIENT_ENERGY", detail)
        self.assertNotIn("HEALTH_RESTRICTED", detail)

    def test_state_of_health_is_not_derived_from_the_charge_level(self) -> None:
        coord = self._coord(battery=0.90)
        coord.record_health_telemetry(RobotHealthSample(robot_id="amr_01", timestamp=1.0, battery_pct=20.0))
        coord.set_battery("amr_01", 0.90, 2.0)
        self.assertIsNone(coord.battery_monitor.records["amr_01"].soh_pct)

    def test_delivered_energy_is_what_the_battery_gained(self) -> None:
        coord, sid = self._en_route(battery=0.10)
        self._drive(coord, "amr_01", 1.0)
        for i in range(100):
            coord.tick(1.0, 2.0 + i)
        station = coord.charging_scheduler.stations[sid]
        self.assertEqual(station.sessions_completed, 1)
        self.assertAlmostEqual(station.energy_delivered_soc, coord.robots["amr_01"].battery - 0.10)

    def test_the_queue_forgets_recharged_and_removed_robots(self) -> None:
        coord = self._coord(3, charging_config=ChargingSchedulerConfig(max_stations=1))
        coord.evaluate_charging_and_energy(0.0)
        queued = [q.robot_id for q in coord.charging_scheduler.all_queued()]
        self.assertEqual(len(queued), 2)
        coord.robots[queued[0]].battery = 0.95
        del coord.robots[queued[1]]
        coord.evaluate_charging_and_energy(1.0)
        self.assertEqual(coord.charging_scheduler.all_queued(), [])

    def test_removing_a_docked_robot_frees_its_station(self) -> None:
        coord = self._coord(2, 0.90)
        twin = OrderService(self.facility, coord).twin
        coord.set_battery("amr_01", 0.20, 0.0)
        station = coord.charging_scheduler.station_for_robot("amr_01")
        assert station is not None
        twin.remove_v2_robot("amr_01")
        self.assertTrue(station.is_free)
        self.assertNotIn("amr_01", coord.battery_monitor.records)


class ChargingApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")
        self.coord = FleetCoordinator(self.facility, _make_fleet(self.facility, 2, battery=0.50))
        self.service = OrderService(self.facility, self.coord)
        self.server = make_server(
            self.service, host="127.0.0.1", port=0, log=None,
            credentials=(WMS_CRED, OP_CRED, GW_CRED),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.host, self.port = self.server.server_address[:2]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.service.recorder.close()
        self.thread.join(timeout=5)

    def _req(self, method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
        conn = http.client.HTTPConnection(self.host, self.port, timeout=10)
        hdrs = {"Content-Type": "application/json", "Connection": "close"}
        if token:
            hdrs["Authorization"] = f"Bearer {token}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        try:
            conn.request(method, f"{API_PREFIX}{path}", body=payload, headers=hdrs)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw or "{}")
        finally:
            conn.close()

    def test_charging_routes_rbac_and_dashboard_snapshot(self) -> None:
        st, _ = self._req("POST", "/charging/stations", {"action": "fail", "station_id": "charger_1"}, token=WMS_CRED.token)
        self.assertEqual(st, 403)
        st, _ = self._req("POST", "/charging/schedule", {}, token=GW_CRED.token)
        self.assertEqual(st, 403)

        st, snap = self._req("GET", "/charging", token=WMS_CRED.token)
        self.assertEqual(st, 200)
        self.assertEqual(snap["summary"]["total_stations"], 4)

        st, res = self._req(
            "POST", "/charging/stations", {"action": "fail", "station_id": "charger_1", "reason": "breaker trip"},
            token=OP_CRED.token,
        )
        self.assertEqual(st, 200)
        self.assertEqual(res["charging"]["summary"]["faulted_stations"], 1)

        st, res = self._req(
            "POST", "/charging/stations", {"action": "recover", "station_id": "charger_1"}, token=OP_CRED.token
        )
        self.assertEqual(st, 200)
        self.assertEqual(res["charging"]["summary"]["faulted_stations"], 0)

        for bad in (True, "0.5", -1):
            body = {"action": "register", "station_id": "new", "node_id": "pick_1", "charge_rate": bad}
            st, _ = self._req("POST", "/charging/stations", body, token=OP_CRED.token)
            self.assertEqual(st, 400, bad)

        st, res = self._req("POST", "/charging/schedule", {}, token=OP_CRED.token)
        self.assertEqual(st, 200)
        self.assertIn("dispatched", res["result"])

        st, dash = self._req("GET", "/dashboard/state", token=OP_CRED.token)
        self.assertEqual(st, 200)
        self.assertIn("charging", dash)

    def test_a_failed_save_rolls_the_station_back(self) -> None:
        def broken() -> None:
            raise PersistenceFailed("disk full")

        self.service._state_path = Path("unused.json")
        self.service._persist = broken  # type: ignore[method-assign]
        st, err = self._req(
            "POST", "/charging/stations", {"action": "fail", "station_id": "charger_1"}, token=OP_CRED.token
        )
        self.assertEqual((st, err["error"]["code"]), (503, "PERSISTENCE_FAILED"))
        self.assertEqual(
            self.service.coordinator.charging_scheduler.stations["charger_1"].status,
            ChargingStationStatus.AVAILABLE,
        )


if __name__ == "__main__":
    unittest.main()
