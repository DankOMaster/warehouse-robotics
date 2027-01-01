#!/usr/bin/env python3
"""Unit, integration, and regression tests for intelligent energy management."""
from __future__ import annotations

import unittest
from pathlib import Path

from valtoryn_facility.battery_energy import BatteryConfig
from valtoryn_facility.charging_scheduler import (
    ChargingScheduler,
    ChargingSchedulerConfig,
    QueuePolicy,
)
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import Capability, RobotState
from valtoryn_facility.energy_management import (
    ChargeAction,
    ChargingDecisionEngine,
    EnergyPolicyConfig,
    RobotEnergyContext,
    TelemetrySource,
)
from valtoryn_facility.energy_optimizer import (
    compute_fleet_energy_analytics,
    optimize_charging_distribution,
)
from valtoryn_facility.energy_router import EnergyRoutePlanner, compare_coordinator_energy_route
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.fleet_optimizer import CandidateContext, FleetOptimizationEngine
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES

REPO = Path(__file__).resolve().parent.parent


def _make_robots(facility, count: int = 3, battery: float = 0.80) -> dict[str, RobotState]:
    caps = {
        name: Capability(name=name, kind="behavior", verified=True, verification_ref="sim:p6")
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


class EnergyManagementUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")

    def test_energy_policy_config_and_reserve_policies(self) -> None:
        cons = EnergyPolicyConfig(reserve_policy="conservative", telemetry_source=TelemetrySource.HARDWARE)
        bal = EnergyPolicyConfig(reserve_policy="balanced")
        agg = EnergyPolicyConfig(reserve_policy="aggressive")
        self.assertGreater(cons.effective_reserve_soc(0.10), bal.effective_reserve_soc(0.10))
        self.assertGreater(bal.effective_reserve_soc(0.10), agg.effective_reserve_soc(0.10))
        self.assertEqual(cons.telemetry_source, TelemetrySource.HARDWARE)
        self.assertEqual(EnergyPolicyConfig.from_dict(cons.to_dict()), cons)
        with self.assertRaises(ValueError):
            EnergyPolicyConfig(reserve_policy="invalid")
        with self.assertRaises(ValueError):
            EnergyPolicyConfig(nominal_capacity_wh=0.0)

    def test_robot_energy_context_wh_and_source_separation(self) -> None:
        ctx = RobotEnergyContext(
            robot_id="amr_01",
            capacity_wh=1000.0,
            telemetry_source=TelemetrySource.HARDWARE,
            current_task_id="ord-1",
        )
        self.assertEqual(ctx.remaining_wh(0.45), 450.0)
        self.assertIsNone(ctx.remaining_wh(None))
        d = ctx.to_dict()
        self.assertEqual(d["telemetry_source"], "HARDWARE")
        self.assertEqual(d["current_task_id"], "ord-1")

    def test_charging_decision_engine_actions_and_hysteresis(self) -> None:
        bcfg = BatteryConfig(
            low_threshold=0.30,
            critical_threshold=0.15,
            charge_resume=0.80,
            emergency_reserve=0.08,
            battery_range_m=200.0,
        )
        pol = EnergyPolicyConfig(decision_cooldown_s=20.0, defer_max_queue=2)
        engine = ChargingDecisionEngine(self.facility, bcfg, pol)
        stations = [{"station_id": "chg_1", "distance_m": 10.0, "is_free": True, "queue_length": 0}]

        # Missing telemetry fails safe to return-to-charge urgent.
        d_bad = engine.evaluate_robot("r1", "pick_1", None, t=0.0, data_valid=False)
        self.assertEqual(d_bad.action, ChargeAction.RETURN_TO_CHARGE)
        self.assertTrue(d_bad.urgent)

        # Comfortable SoC continues operating (avoids unnecessary charging trip).
        d_ok = engine.evaluate_robot("r2", "pick_1", 0.85, t=0.0, station_candidates=stations, pending_orders_count=1)
        self.assertEqual(d_ok.action, ChargeAction.CONTINUE)
        self.assertFalse(d_ok.urgent)

        # Critical SoC triggers urgent charging even within cooldown.
        d_crit = engine.evaluate_robot("r3", "pick_1", 0.12, t=5.0, station_candidates=stations)
        self.assertEqual(d_crit.action, ChargeAction.CHARGE_URGENT)
        self.assertTrue(d_crit.urgent)

        # Active safe task finishes before charging.
        d_fin = engine.evaluate_robot(
            "r4", "pick_1", 0.28, t=0.0, has_active_task=True,
            remaining_task_energy_soc=0.04, station_candidates=stations,
        )
        self.assertEqual(d_fin.action, ChargeAction.RETURN_TO_CHARGE)
        self.assertFalse(d_fin.urgent)

        # Congested queue defers non-urgent idle robot.
        busy_stations = [{"station_id": "chg_1", "distance_m": 10.0, "is_free": False, "queue_length": 3}]
        d_def = engine.evaluate_robot("r5", "pick_1", 0.29, t=0.0, station_candidates=busy_stations)
        self.assertEqual(d_def.action, ChargeAction.DEFER)

        # Idle low-battery robot with free bay charges now.
        d_now = engine.evaluate_robot("r6", "pick_1", 0.25, t=0.0, station_candidates=stations)
        self.assertEqual(d_now.action, ChargeAction.CHARGE_NOW)

    def test_queue_policies_and_anti_starvation_aging(self) -> None:
        for policy in (
            QueuePolicy.FCFS,
            QueuePolicy.LOWEST_BATTERY,
            QueuePolicy.URGENCY,
            QueuePolicy.PRIORITY_AWARE,
            QueuePolicy.ENERGY_AWARE,
        ):
            cfg = ChargingSchedulerConfig(max_stations=1, queue_policy=policy.value, starvation_age_s=60.0)
            sched = ChargingScheduler(self.facility, config=cfg)
            sched.enqueue_robot("old_robot", 0.0, 0.28, priority=0)
            sched.enqueue_robot("new_robot", 10.0, 0.20, priority=2)
            # Re-sort at t=65s: old_robot age=65 >= 60 (starved), new_robot age=55 < 60.
            pool = sched.waiting_queue
            sched._sort_queue(pool, now=65.0)
            self.assertEqual(pool[0].robot_id, "old_robot", f"policy {policy.value} starved old_robot")

        # Invalid queue policy rejected.
        with self.assertRaises(ValueError):
            ChargingSchedulerConfig(queue_policy="nonexistent")

    def test_station_robot_compatibility_enforced(self) -> None:
        sched = ChargingScheduler(self.facility, config=ChargingSchedulerConfig(max_stations=1))
        st = next(iter(sched.stations.values()))
        st.compatible_robots = ("amr_02",)
        with self.assertRaises(ValueError):
            sched.reserve_station(st.station_id, "amr_01", 0.0)
        self.assertIsNone(sched.select_station("amr_01", "pick_1", 0.20))
        self.assertIsNotNone(sched.select_station("amr_02", "pick_1", 0.20))

    def test_energy_aware_route_planner_comparison(self) -> None:
        planner = EnergyRoutePlanner(self.facility, BatteryConfig(battery_range_m=150.0, emergency_reserve=0.08))
        picks = [n for n in sorted(self.facility.nodes) if n.startswith("pick_")]
        drops = [n for n in sorted(self.facility.nodes) if n.startswith("drop_")]
        chargers = [a.parent_node for a in self.facility.assets_of_type("charging_station")]
        cmp_res = planner.compare_routes(
            picks[0], drops[-1], carrying=True, payload_kg=60.0,
            current_soc=0.90, charger_nodes=chargers,
        )
        self.assertTrue(cmp_res["baseline"]["found"])
        self.assertTrue(cmp_res["energy_aware"]["found"])
        self.assertGreater(cmp_res["energy_aware"]["energy_wh"], 0.0)
        self.assertTrue(cmp_res["energy_aware"]["reachable_within_reserve"])

        # Heavy congestion on baseline edge makes energy-aware route prefer alternative if present.
        first_edge = cmp_res["baseline"]["edge_ids"][0]
        cmp_cong = planner.compare_routes(
            picks[0], drops[-1], carrying=True, payload_kg=60.0,
            current_soc=0.90, charger_nodes=chargers,
            edge_congestion={first_edge: 50.0},
        )
        self.assertLessEqual(
            cmp_cong["energy_aware"]["energy_wh"], cmp_cong["baseline"]["energy_wh"] + 1e-6
        )

    def test_fleet_optimizer_energy_aware_policy_registered(self) -> None:
        engine = FleetOptimizationEngine()
        self.assertIn("energy_aware", engine.supported_strategies())
        c1 = CandidateContext("amr_01", 10.0, 20.0, 0.90, 0.25, 100.0, 30.0, 0, 0.0, 1)
        c2 = CandidateContext("amr_02", 10.0, 45.0, 0.30, 0.25, 100.0, 30.0, 0, 0.0, 1)
        ranked = engine.evaluate_all([c1, c2])["energy_aware"]
        self.assertEqual(ranked[0]["robot_id"], "amr_01")

    def test_fleet_energy_analytics_and_distribution(self) -> None:
        robots_view = [
            {"robot_id": "amr_01", "soc": 0.20, "energy_consumed_soc": 0.30, "energy_charged_soc": 0.10, "charge_state": "CRITICAL_BATTERY", "valid": True},
            {"robot_id": "amr_02", "soc": 0.28, "energy_consumed_soc": 0.20, "energy_charged_soc": 0.0, "charge_state": "LOW_BATTERY", "valid": True},
            {"robot_id": "amr_03", "soc": 0.85, "energy_consumed_soc": 0.10, "energy_charged_soc": 0.20, "charge_state": "IDLE", "valid": True},
        ]
        stations_view = [
            {"station_id": "c1", "status": "AVAILABLE", "queue_length": 0, "sessions_completed": 2},
            {"station_id": "c2", "status": "OCCUPIED", "queue_length": 1, "sessions_completed": 3},
        ]
        ea = compute_fleet_energy_analytics(
            robots_view=robots_view,
            stations_view=stations_view,
            orders_completed=4,
            nominal_capacity_wh=1000.0,
            sim_time_s=200.0,
            total_charging_time_s=100.0,
            queue_wait_times_s=[5.0, 15.0],
        )
        self.assertAlmostEqual(ea["total_energy_consumed_wh"], 600.0, places=1)
        self.assertAlmostEqual(ea["energy_per_completed_task_wh"], 150.0, places=1)
        self.assertAlmostEqual(ea["avg_queue_wait_s"], 10.0, places=1)
        self.assertEqual(ea["total_sessions_completed"], 5)

        dist = optimize_charging_distribution(robots_view, stations_view)
        self.assertEqual(dist["assignments"][0]["robot_id"], "amr_01")
        self.assertEqual(dist["assignments"][0]["priority"], "URGENT")

    def test_coordinator_snapshot_includes_energy_analytics_and_route_compare(self) -> None:
        robots = _make_robots(self.facility, 3, battery=0.75)
        coord = FleetCoordinator(self.facility, robots)
        snap = coord.charging_snapshot(10.0)
        self.assertIn("energy_analytics", snap)
        self.assertEqual(snap["energy_analytics"]["telemetry_source"], "SIMULATED")
        picks = [n for n in sorted(self.facility.nodes) if n.startswith("pick_")]
        drops = [n for n in sorted(self.facility.nodes) if n.startswith("drop_")]
        cmp_res = compare_coordinator_energy_route(coord, picks[0], drops[0], carrying=True, current_soc=0.75)
        self.assertTrue(cmp_res["energy_aware"]["found"])

    def test_review_regression_guards(self) -> None:
        # 1. Compatible robots survive serialization round-trip and unused fields stay absent.
        sched = ChargingScheduler(self.facility, config=ChargingSchedulerConfig(max_stations=1))
        st = next(iter(sched.stations.values()))
        st.compatible_robots = ("amr_02",)
        restored = ChargingScheduler(self.facility, config=ChargingSchedulerConfig(max_stations=1))
        restored.load_dict(sched.to_dict())
        rst = restored.stations[st.station_id]
        self.assertEqual(rst.compatible_robots, ("amr_02",))
        self.assertNotIn("max_capacity", rst.to_dict())
        self.assertIsNone(restored.select_station("amr_01", "pick_1", 0.20))
        analytics = compute_fleet_energy_analytics(robots_view=[], stations_view=[], orders_completed=0)
        self.assertNotIn("unnecessary_charge_trips", analytics)
        self.assertNotIn("recent_decisions", analytics)

        # 2. all_queued(now=...) uses current time for anti-starvation aging.
        q_sched = ChargingScheduler(self.facility, config=ChargingSchedulerConfig(max_stations=1, starvation_age_s=60.0))
        q_sched.enqueue_robot("old_r", 0.0, 0.28, priority=0)
        q_sched.enqueue_robot("new_r", 10.0, 0.20, priority=2)
        self.assertEqual(q_sched.all_queued(now=65.0)[0].robot_id, "old_r")

        # 3. Cooldown deferral does not restart cooldown timer.
        bcfg = BatteryConfig(low_threshold=0.30, critical_threshold=0.15, charge_resume=0.80, emergency_reserve=0.08)
        pol = EnergyPolicyConfig(decision_cooldown_s=20.0)
        eng = ChargingDecisionEngine(self.facility, bcfg, pol)
        sts = [{"station_id": "c1", "distance_m": 5.0, "is_free": True, "queue_length": 0}]
        self.assertEqual(eng.evaluate_robot("r1", "pick_1", 0.28, t=0.0, station_candidates=sts).action, ChargeAction.CHARGE_NOW)
        self.assertEqual(eng.evaluate_robot("r1", "pick_1", 0.28, t=5.0, station_candidates=sts).action, ChargeAction.DEFER)
        self.assertEqual(eng.evaluate_robot("r1", "pick_1", 0.28, t=25.0, station_candidates=sts).action, ChargeAction.CHARGE_NOW)

        # 4. EnergyRoutePlanner accepts one-shot charger iterator and rejects blocked start / unreachable charger.
        planner = EnergyRoutePlanner(self.facility, bcfg)
        picks = [n for n in sorted(self.facility.nodes) if n.startswith("pick_")]
        drops = [n for n in sorted(self.facility.nodes) if n.startswith("drop_")]
        chargers = [a.parent_node for a in self.facility.assets_of_type("charging_station")]
        cmp_iter = planner.compare_routes(picks[0], drops[0], charger_nodes=iter(chargers), current_soc=0.90)
        self.assertEqual(cmp_iter["baseline"]["nearest_charger_node"], cmp_iter["energy_aware"]["nearest_charger_node"])
        self.assertIsNone(planner.energy_aware_path(picks[0], drops[0], blocked_nodes=[picks[0]]).route)
        self.assertFalse(planner.energy_aware_path(picks[0], drops[0], charger_nodes=["nonexistent_ch"], current_soc=1.0).reachable_within_reserve)

    def test_prefers_reachable_station_and_escalates_unreachable_return(self) -> None:
        bcfg = BatteryConfig(
            low_threshold=0.40,
            critical_threshold=0.15,
            charge_resume=0.80,
            emergency_reserve=0.08,
        )
        eng = ChargingDecisionEngine(self.facility, bcfg, EnergyPolicyConfig())
        unreachable_m = 0.50 / max(1e-6, bcfg.energy_per_m_empty)
        dec = eng.evaluate_robot(
            "r1",
            "pick_1",
            0.22,
            t=0.0,
            station_candidates=[
                {"station_id": "near_busy", "distance_m": 3.0, "is_free": False, "queue_length": 1},
                {"station_id": "far_free", "distance_m": unreachable_m, "is_free": True, "queue_length": 0},
            ],
        )
        self.assertEqual(dec.recommended_station_id, "near_busy")

        urgent = eng.evaluate_robot(
            "r2",
            "pick_1",
            0.36,
            t=1.0,
            station_candidates=[
                {"station_id": "far_only", "distance_m": unreachable_m, "is_free": True, "queue_length": 0},
            ],
        )
        self.assertEqual(urgent.action, ChargeAction.CHARGE_URGENT)
        self.assertTrue(urgent.urgent)
        self.assertIsNone(urgent.recommended_station_id)
        self.assertIn("no reachable charging station", urgent.reason)

        # Reserve-aware reachability: 21% return leaves 1% < 8% reserve, so near_busy wins even with queue_length=3.
        barely_over_m = 0.21 / max(1e-6, bcfg.energy_per_m_empty)
        near_busy_m = 0.005 / max(1e-6, bcfg.energy_per_m_empty)
        dec_res = eng.evaluate_robot(
            "r3",
            "pick_1",
            0.22,
            t=2.0,
            station_candidates=[
                {"station_id": "near_busy", "distance_m": near_busy_m, "is_free": False, "queue_length": 3},
                {"station_id": "far_free", "distance_m": barely_over_m, "is_free": True, "queue_length": 0},
            ],
        )
        self.assertEqual(dec_res.recommended_station_id, "near_busy")

        # Distance + wait ranked together when both reachable: 5m busy (1 queued) beats 250m free,
        # while 50m free beats 5m with 10 queued.
        dec_rank = eng.evaluate_robot(
            "r4",
            "pick_1",
            0.90,
            t=3.0,
            station_candidates=[
                {"station_id": "close_busy", "distance_m": 5.0, "is_free": False, "queue_length": 1},
                {"station_id": "far_free", "distance_m": 250.0, "is_free": True, "queue_length": 0},
            ],
        )
        self.assertEqual(dec_rank.recommended_station_id, "close_busy")

        dec_wait = eng.evaluate_robot(
            "r4b",
            "pick_1",
            0.90,
            t=3.5,
            station_candidates=[
                {"station_id": "close_long_queue", "distance_m": 5.0, "is_free": False, "queue_length": 10},
                {"station_id": "mid_free", "distance_m": 50.0, "is_free": True, "queue_length": 0},
            ],
        )
        self.assertEqual(dec_wait.recommended_station_id, "mid_free")

        # No station candidates at all when low -> urgent with no recommended station.
        no_st = eng.evaluate_robot("r5", "pick_1", 0.30, t=4.0, station_candidates=[])
        self.assertEqual(no_st.action, ChargeAction.CHARGE_URGENT)
        self.assertTrue(no_st.urgent)
        self.assertIsNone(no_st.recommended_station_id)
        self.assertIn("no charging station", no_st.reason)

        # Full robot with no station continues instead of escalating to CHARGE_URGENT.
        full_no_st = eng.evaluate_robot("r6", "pick_1", 0.95, t=5.0, station_candidates=[])
        self.assertEqual(full_no_st.action, ChargeAction.CONTINUE)
        self.assertFalse(full_no_st.urgent)
        self.assertIsNone(full_no_st.recommended_station_id)


if __name__ == "__main__":
    unittest.main()
