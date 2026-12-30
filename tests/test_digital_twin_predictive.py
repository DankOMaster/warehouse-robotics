#!/usr/bin/env python3
"""Tests for Digital Twin sync, replay deduplication/events/seek, scenario duplication, and What-If simulator."""
from __future__ import annotations

import unittest

from valtoryn_facility.intelligence_scenarios import build_intelligence_stack
from valtoryn_facility.predictive_simulator import (
    WhatIfConfig,
    compare_what_if,
    recommend_optimizations,
    run_what_if,
)
from valtoryn_facility.replay_sessions import SessionReplayStore
from valtoryn_facility.scenario_builder import ScenarioBuilderStore


class DigitalTwinPredictiveTests(unittest.TestCase):
    def test_replay_deduplication_events_and_timeline_seek(self) -> None:
        store = SessionReplayStore(":memory:")
        meta = store.start_session("site_primary", "dedup-test", seed=42)
        sid = meta["session_id"]

        state1 = {
            "sim": {"sim_time": 1.0},
            "robots": [{"robot_id": "amr_01", "status": "IDLE", "at_node": "pick_1", "pose": {"x": 0.0, "y": 0.0}, "battery_pct": 90.0}],
            "orders": [],
            "analytics": {"tasks_completed": 0},
        }
        state1_dup = {
            "sim": {"sim_time": 2.0},
            "robots": [{"robot_id": "amr_01", "status": "IDLE", "at_node": "pick_1", "pose": {"x": 0.0, "y": 0.0}, "battery_pct": 90.0}],
            "orders": [],
            "analytics": {"tasks_completed": 0},
        }
        state2 = {
            "sim": {"sim_time": 3.5},
            "robots": [{"robot_id": "amr_01", "status": "BUSY", "at_node": "pick_2", "pose": {"x": 1.5, "y": 0.0}, "battery_pct": 89.0}],
            "orders": [{"order_id": "ord-1", "state": "IN_PROGRESS", "robot_id": "amr_01"}],
            "analytics": {"tasks_completed": 0},
        }

        store.record_frame(sid, "site_primary", state1)
        store.record_frame(sid, "site_primary", state1_dup)  # identical state -> suppressed
        store.record_frame(sid, "site_primary", state2)
        store.record_event(sid, "site_primary", sim_time=3.5, event_type="TASK_ASSIGNED", summary="ord-1 -> amr_01")
        store.stop_session(sid, "site_primary")

        info = store.get_session_meta(sid, "site_primary")
        self.assertEqual(info["frame_count"], 2)
        self.assertEqual(info["event_count"], 1)

        seek_early = store.seek_frame(sid, "site_primary", 2.5)
        self.assertEqual(seek_early["data_origin"], "replayed")
        self.assertFalse(seek_early["is_live"])
        self.assertEqual(seek_early["frame"]["sim_time"], 1.0)

        seek_late = store.seek_frame(sid, "site_primary", 4.0)
        self.assertEqual(seek_late["frame"]["sim_time"], 3.5)
        store.close()

    def test_twin_platform_records_events_and_sync_health(self) -> None:
        _, sim, twin = build_intelligence_stack(3)
        meta = twin.platform.start_recording("live-events", seed=42)
        sid = meta["session_id"]

        twin.intelligence.allocate_and_create_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)
        twin.start_robot_maintenance("amr_03")
        for _ in range(40):
            sim.step_once()
        twin.platform.stop_recording(sid)

        exported = twin.platform.replays.export_session(sid, twin.platform.warehouse_id)
        event_types = {e["event_type"] for e in exported["events"]}
        self.assertIn("TASK_ASSIGNED", event_types)
        self.assertIn("ROBOT_FAILURE", event_types)
        self.assertEqual(twin.platform.summary()["sync"]["sync_state"], "SYNCED")

    def test_scenario_builder_duplicate_and_predictive_fields(self) -> None:
        store = ScenarioBuilderStore()
        saved = store.save(
            {
                "name": "Peak Shift",
                "robot_count": 6,
                "scheduling_policy": "congestion_aware",
                "traffic_policy": "deadlock_avoidance",
                "min_battery": 0.30,
                "duration_s": 180.0,
                "task_arrival_rate_per_min": 12.0,
            }
        )
        cloned = store.duplicate(saved["id"], "Peak Shift - 8 Robots")
        self.assertNotEqual(cloned["id"], saved["id"])
        self.assertEqual(cloned["name"], "Peak Shift - 8 Robots")
        self.assertEqual(cloned["scheduling_policy"], "congestion_aware")
        self.assertEqual(cloned["task_arrival_rate_per_min"], 12.0)

    def test_what_if_determinism_comparison_and_recommendations(self) -> None:
        cfg_a = WhatIfConfig(name="base_4_robots", robot_count=4, duration_s=35.0, task_arrival_rate_per_min=10.0, seed=42)
        cfg_b = WhatIfConfig(name="base_4_robots", robot_count=4, duration_s=35.0, task_arrival_rate_per_min=10.0, seed=42)
        run1 = run_what_if(cfg_a)
        run2 = run_what_if(cfg_b)
        self.assertEqual(run1["metrics"], run2["metrics"])

        comp = compare_what_if(
            [
                cfg_a,
                WhatIfConfig(
                    name="scaled_6_robots_blocked",
                    robot_count=6,
                    duration_s=35.0,
                    task_arrival_rate_per_min=10.0,
                    seed=42,
                    blocked_edges=("e_bmid_bme",),
                    disabled_robots=("amr_06",),
                ),
            ]
        )
        self.assertEqual(len(comp["comparison"]), 2)
        self.assertGreaterEqual(len(recommend_optimizations(run1)), 1)


if __name__ == "__main__":
    unittest.main()
