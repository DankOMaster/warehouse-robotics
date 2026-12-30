#!/usr/bin/env python3
"""Tests for battery profiles, CC/CV charging curve, partial-charge targets,
11 reproducible energy scenarios, and charging profile/estimate/policy APIs."""
from __future__ import annotations

import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from valtoryn_facility.api import Credential, OrderService, make_server
from valtoryn_facility.battery_profiles import (
    BatteryProfileRegistry,
    RobotBatteryProfile,
    compute_cc_cv_charge_step,
    estimate_charge_time_s,
    estimate_remaining_runtime_s,
    evaluate_partial_charge_target,
)
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.energy_scenarios import (
    ENERGY_SCENARIOS,
    run_all_energy_scenarios,
    run_energy_scenario,
)
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

FACILITY_PATH = Path(__file__).resolve().parents[1] / "facilities" / "warehouse_ai2.yaml"


class BatteryProfileAndCurveTests(unittest.TestCase):
    def test_cc_cv_charge_curve_tapers_and_clamps(self) -> None:
        cc_step = compute_cc_cv_charge_step(0.50, 1.0, nominal_rate_per_s=0.01, taper_start_soc=0.80)
        cv_step = compute_cc_cv_charge_step(0.95, 1.0, nominal_rate_per_s=0.01, taper_start_soc=0.80)
        self.assertGreater(cc_step - 0.50, cv_step - 0.95)
        self.assertLessEqual(compute_cc_cv_charge_step(0.99, 100.0), 1.0)
        self.assertEqual(estimate_charge_time_s(0.90, 0.80), 0.0)
        self.assertGreater(estimate_charge_time_s(0.20, 1.0), estimate_charge_time_s(0.50, 1.0))

    def test_profile_registry_runtime_and_partial_charge(self) -> None:
        reg = BatteryProfileRegistry()
        reg.assign_robot("amr_heavy", "heavy_deck_amr")
        prof = reg.for_robot("amr_heavy")
        self.assertEqual(prof.profile_id, "heavy_deck_amr")
        empty_rt = estimate_remaining_runtime_s(0.60, prof, carrying=False)
        loaded_rt = estimate_remaining_runtime_s(0.60, prof, carrying=True)
        self.assertGreater(empty_rt, loaded_rt)
        self.assertEqual(estimate_remaining_runtime_s(0.05, prof), 0.0)

        need = evaluate_partial_charge_target(0.20, 0.50, resume_soc=0.80, min_buffer=0.05)
        self.assertTrue(need["needs_charge"])
        self.assertGreaterEqual(need["target_soc"], 0.80)

        ok = evaluate_partial_charge_target(0.75, 0.50, resume_soc=0.80, min_buffer=0.05)
        self.assertFalse(ok["needs_charge"])

        with self.assertRaises(ValueError):
            RobotBatteryProfile(profile_id="", nominal_capacity_wh=100.0)
        with self.assertRaises(ValueError):
            RobotBatteryProfile(profile_id="bad", safety_reserve_soc=0.9)


class EnergyScenarioTests(unittest.TestCase):
    def test_all_eleven_energy_scenarios_pass(self) -> None:
        results = run_all_energy_scenarios(seed=42)
        self.assertEqual(len(results), len(ENERGY_SCENARIOS))
        by_name = {r["scenario"]: r["result"] for r in results}

        self.assertTrue(by_name["low_battery_during_mission"]["low_battery_skipped"])
        self.assertTrue(by_name["mission_energy_infeasible"]["kept_pending"])
        self.assertGreaterEqual(by_name["competing_for_charging_stations"]["active_charge_tasks"], 1)
        self.assertEqual(by_name["charging_station_unavailable"]["failed_status"], "FAULTED")
        self.assertEqual(by_name["charging_station_unavailable"]["recovered_status"], "AVAILABLE")
        self.assertEqual(by_name["waiting_in_charging_queue"]["queue_length"], 4)
        self.assertTrue(by_name["charging_interrupted_during_mission"]["not_instant_100"])
        self.assertTrue(by_name["robot_returning_from_charging"]["reached_resume"])
        self.assertTrue(by_name["robot_returning_from_charging"]["within_bounds"])
        self.assertTrue(by_name["charging_congestion"]["needs_charge"])
        self.assertGreater(by_name["fleet_high_workload"]["avg_soc"], 0.0)
        self.assertTrue(by_name["different_robot_battery_profiles"]["profiles_distinct"])
        self.assertTrue(by_name["energy_aware_task_reassignment"]["reassigned"])

    def test_unknown_energy_scenario_raises(self) -> None:
        with self.assertRaises(KeyError):
            run_energy_scenario("does_not_exist")


class ChargingApiExtensionTests(unittest.TestCase):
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

    def test_profiles_estimate_and_policy_endpoints(self) -> None:
        facility = load_facility(FACILITY_PATH)
        robots = {
            "amr_01": RobotState(
                robot_id="amr_01",
                at_node=next(iter(facility.nodes)),
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.55,
            )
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
            st, profs = self._req(base, "GET", "/api/v1/charging/profiles", "op-tok")
            self.assertEqual(st, 200)
            self.assertGreaterEqual(len(profs["profiles"]), 3)

            st, est = self._req(
                base, "POST", "/api/v1/charging/estimate", "op-tok",
                {"robot_id": "amr_01", "soc": 0.40, "target_soc": 0.90, "carrying": True},
            )
            self.assertEqual(st, 200)
            self.assertGreater(est["estimated_charge_time_s"], 0.0)
            self.assertGreater(est["remaining_runtime_s"], 0.0)

            st, _ = self._req(
                base, "POST", "/api/v1/charging/estimate", "op-tok",
                {"robot_id": "missing_bot"},
            )
            self.assertEqual(st, 404)

            st, _ = self._req(
                base, "POST", "/api/v1/charging/policy", "wms-tok",
                {"queue_policy": "lowest_battery"},
            )
            self.assertEqual(st, 403)

            st, pol = self._req(
                base, "POST", "/api/v1/charging/policy", "op-tok",
                {"queue_policy": "lowest_battery", "starvation_age_s": 45.0},
            )
            self.assertEqual(st, 200)
            self.assertEqual(pol["queue_policy"], "lowest_battery")
            self.assertEqual(pol["starvation_age_s"], 45.0)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
