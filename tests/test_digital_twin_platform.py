#!/usr/bin/env python3
"""Tests for digital-twin sync, persistent replay, multi-warehouse isolation,
layout validation, scenario reproducibility, deployment validation, and HTTP APIs.
"""
from __future__ import annotations

import itertools
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from valtoryn_facility.api import make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.deployment_config import evaluate_deployment
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.layout_editor import export_layout, import_layout, validate_layout
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.replay_sessions import SessionReplayStore
from valtoryn_facility.scenario_builder import ScenarioBuilderStore
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS
from valtoryn_facility.twin_platform import TwinPlatformHub
from valtoryn_facility.twin_sync import SyncConfig, TwinSyncEngine
from valtoryn_facility.warehouse_registry import WarehouseRegistry

ROOT = Path(__file__).resolve().parents[1]
AI2_MAP = ROOT / "facilities" / "warehouse_ai2.yaml"
REF_MAP = ROOT / "facilities" / "warehouse_ref.yaml"


def _make_service(facility_path: Path = AI2_MAP, robot_count: int = 4) -> OrderService:
    facility = load_facility(facility_path)
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.9,
        )
        for i in range(robot_count)
    }
    coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=1.0, resolve_deadlocks=True)
    svc = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(svc)
    return svc


def _sample_state(sim_time: float, *, battery: float = 0.85, units: int = 100, dup_robot: bool = False) -> dict:
    robots = [
        {
            "robot_id": "amr_01",
            "at_node": "pick_1",
            "pose": {"x": 1.0, "y": 2.0, "theta": 0.0},
            "battery": battery,
            "battery_pct": round(battery * 100, 1),
            "status": "IDLE",
        }
    ]
    if dup_robot:
        robots.append(dict(robots[0]))
    return {
        "sim": {"sim_time": sim_time},
        "robots": robots,
        "orders": [{"order_id": "ord-1", "state": "PENDING", "robot_id": None}],
        "inventory_summary": {"total_units": units},
        "analytics": {
            "tasks_completed": int(sim_time // 5),
            "throughput_per_hour": 12.0,
            "avg_delivery_time_s": 10.0,
            "fleet_utilization_pct": 50.0,
            "total_distance_m": sim_time * 0.5,
            "total_energy_wh": sim_time * 0.1,
        },
    }


class TestTwinSyncEngine(unittest.TestCase):
    def test_ingest_checksum_staleness_and_reconnect(self) -> None:
        eng = TwinSyncEngine("wh_a", SyncConfig(update_hz=4.0, stale_after_s=2.0, disconnect_after_s=6.0))
        self.assertEqual(eng.health(now_wall=100.0)["sync_state"], "WAITING")

        h1 = eng.ingest_state(_sample_state(1.0), wall_time=100.0)
        self.assertEqual(h1["sync_state"], "SYNCED")
        self.assertEqual(h1["data_origin"], "simulated")
        self.assertFalse(h1["is_live_physical"])
        self.assertTrue(h1["consistency_ok"])
        c1 = h1["state_checksum"]

        h2 = eng.ingest_state(_sample_state(2.0), wall_time=101.0)
        self.assertEqual(h2["state_checksum"], c1)
        h3 = eng.ingest_state(_sample_state(3.0, battery=0.5), wall_time=101.5)
        self.assertNotEqual(h3["state_checksum"], c1)

        # Staleness and disconnect transitions
        self.assertEqual(eng.health(now_wall=104.0)["sync_state"], "STALE")
        self.assertTrue(eng.health(now_wall=104.0)["stale"])
        self.assertEqual(eng.health(now_wall=108.0)["sync_state"], "DISCONNECTED")

        # Reconnect tracking
        eng.mark_disconnected("link drop", wall_time=109.0)
        self.assertEqual(eng.health(now_wall=109.1)["sync_state"], "DISCONNECTED")
        hr = eng.ingest_state(_sample_state(4.0), wall_time=110.0)
        self.assertEqual(hr["sync_state"], "SYNCED")
        self.assertEqual(hr["reconnect_count"], 1)

    def test_regression_drop_and_consistency_violations(self) -> None:
        eng = TwinSyncEngine("wh_a")
        eng.ingest_state(_sample_state(10.0), wall_time=100.0)
        hr = eng.ingest_state(_sample_state(5.0), origin="simulated", wall_time=101.0)
        self.assertEqual(hr["dropped_updates"], 1)
        self.assertEqual(hr["last_sim_time"], 10.0)
        self.assertFalse(hr["consistency_ok"])

        # Replayed frames are allowed to step backwards in time
        hrep = eng.ingest_state(_sample_state(2.0), origin="replayed", wall_time=102.0)
        self.assertEqual(hrep["sync_state"], "REPLAY")
        self.assertEqual(hrep["last_sim_time"], 2.0)

        hbad = eng.ingest_state(_sample_state(3.0, battery=1.5, units=-5, dup_robot=True), wall_time=103.0)
        self.assertFalse(hbad["consistency_ok"])
        joined = " ".join(hbad["consistency_issues"])
        self.assertIn("duplicate robot_id", joined)
        self.assertIn("battery out of", joined)
        self.assertIn("negative total inventory", joined)

        with self.assertRaises(ValueError):
            eng.ingest_state(_sample_state(4.0), origin="unknown")

        # Missing robot_id, duplicate order_id, manual reconnect, and reset
        st_edge = _sample_state(5.0)
        st_edge["robots"].append({"at_node": "pick_1"})
        st_edge["orders"].append({"order_id": "ord-1", "state": "PENDING"})
        h_edge = eng.ingest_state(st_edge, wall_time=104.0)
        self.assertFalse(h_edge["consistency_ok"])
        edge_issues = " ".join(h_edge["consistency_issues"])
        self.assertIn("missing robot_id", edge_issues)
        self.assertIn("duplicate order_id", edge_issues)

        eng.mark_disconnected("manual test", wall_time=105.0)
        h_rec = eng.reconnect(wall_time=106.0)
        self.assertEqual(h_rec["sync_state"], "SYNCED")
        self.assertEqual(h_rec["reconnect_count"], 1)

        eng.reset()
        self.assertEqual(eng.health(now_wall=107.0)["sync_state"], "WAITING")


class TestSessionReplayStore(unittest.TestCase):
    def test_record_replay_isolation_compare_export_and_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "replays.sqlite3"
            store = SessionReplayStore(db, max_sessions_per_warehouse=3)
            try:
                s1 = store.start_session("wh_a", "Run A", seed=42, config={"alg": "astar"})
                s2 = store.start_session("wh_a", "Run B", seed=99, config={"alg": "congestion_astar"})
                for t in (1.0, 6.0, 11.0):
                    store.record_frame(s1["session_id"], "wh_a", _sample_state(t))
                for t in (1.0, 6.0, 11.0, 16.0):
                    store.record_frame(s2["session_id"], "wh_a", _sample_state(t))
                store.record_event(s1["session_id"], "wh_a", sim_time=6.0, event_type="task_done", summary="ok")
                store.stop_session(s1["session_id"], "wh_a")
                store.stop_session(s2["session_id"], "wh_a")

                page = store.get_frames(s1["session_id"], "wh_a", limit=2, offset=1)
                self.assertEqual(page["total"], 3)
                self.assertEqual(page["count"], 2)
                self.assertEqual(page["data_origin"], "replayed")
                self.assertFalse(page["is_live"])
                for frame in page["frames"]:
                    self.assertEqual(frame["data_origin"], "replayed")
                    self.assertFalse(frame["is_live"])

                # Cross-warehouse isolation
                with self.assertRaises(KeyError):
                    store.get_frames(s1["session_id"], "wh_b")
                self.assertEqual(store.list_sessions("wh_b"), [])

                cmp_res = store.compare_sessions(s1["session_id"], s2["session_id"], "wh_a")
                self.assertEqual(cmp_res["data_origin"], "replayed")
                self.assertEqual(cmp_res["delta"]["tasks_completed"], 1)

                exp = store.export_session(s1["session_id"], "wh_a")
                self.assertFalse(exp["is_live"])
                self.assertEqual(len(exp["frames"]), 3)
                self.assertEqual(len(exp["events"]), 1)

                # Retention pruning (max 3 per warehouse)
                store.start_session("wh_a", "Run C")
                store.start_session("wh_a", "Run D")
                self.assertEqual(len(store.list_sessions("wh_a")), 3)

                # Online SQLite backup and reload
                bak = Path(tmp) / "backup.sqlite3"
                store.backup_to(bak)
                self.assertTrue(bak.is_file())
                reloaded = SessionReplayStore(bak)
                try:
                    self.assertEqual(len(reloaded.list_sessions("wh_a")), 3)
                finally:
                    reloaded.close()

                # Edge paths: blank warehouse_id, active session lookup, unknown IDs, time window filter
                with self.assertRaises(ValueError):
                    store.start_session("   ")
                s_act = store.start_session("wh_filter", "Filter Run")
                self.assertEqual(store.active_session_id("wh_filter"), s_act["session_id"])
                for t in (2.0, 5.0, 9.0):
                    store.record_frame(s_act["session_id"], "wh_filter", _sample_state(t))
                window = store.get_frames(s_act["session_id"], "wh_filter", from_t=4.0, to_t=8.0)
                self.assertEqual(window["count"], 1)
                self.assertEqual(window["frames"][0]["sim_time"], 5.0)
                with self.assertRaises(KeyError):
                    store.stop_session("ses-missing", "wh_filter")
                with self.assertRaises(KeyError):
                    store.record_frame("ses-missing", "wh_filter", _sample_state(1.0))
            finally:
                store.close()


class TestWarehouseRegistry(unittest.TestCase):
    def test_multi_warehouse_isolation_and_comparison(self) -> None:
        primary = _make_service(AI2_MAP, robot_count=4)
        reg = WarehouseRegistry("site_primary", primary)
        sec = reg.register_warehouse(
            warehouse_id="site_ref",
            name="Reference Site",
            facility_path=REF_MAP,
            robot_count=3,
        )
        self.assertEqual(sec["warehouse_id"], "site_ref")
        self.assertEqual(sec["robot_count"], 3)

        with self.assertRaises(ValueError):
            reg.register_warehouse(warehouse_id="site_ref", facility_path=REF_MAP)
        with self.assertRaises(ValueError):
            reg.register_warehouse(warehouse_id="bad id!!", facility_path=REF_MAP)
        with self.assertRaises(ValueError):
            reg.register_warehouse(warehouse_id="site_missing", facility_path="facilities/nope.yaml")
        with self.assertRaises(KeyError):
            reg.get_service("site_unknown")
        with self.assertRaises(KeyError):
            reg.warehouse_summary("site_unknown")

        # Mutate inventory on primary; secondary must remain untouched
        before_sec_units = reg.warehouse_summary("site_ref")["inventory_units"]
        primary.twin.inventory.replenish("SKU-101", 25)
        after_sec_units = reg.warehouse_summary("site_ref")["inventory_units"]
        self.assertEqual(before_sec_units, after_sec_units)

        # Robot IDs are disjoint
        p_ids = {r["robot_id"] for r in reg.warehouse_state("site_primary")["state"]["robots"]}
        s_ids = {r["robot_id"] for r in reg.warehouse_state("site_ref")["state"]["robots"]}
        self.assertEqual(p_ids & s_ids, set())

        report = reg.cross_warehouse_report()
        self.assertEqual(report["evidence"], "simulated")
        self.assertEqual(report["warehouse_count"], 2)
        self.assertEqual(report["totals"]["total_robots"], 7)
        self.assertGreaterEqual(len(report["recommendations"]), 1)


class TestLayoutEditor(unittest.TestCase):
    def test_valid_layout_and_roundtrip(self) -> None:
        facility = load_facility(AI2_MAP)
        data = facility.to_dict()
        res = validate_layout(data)
        self.assertTrue(res["valid"], res["errors"])
        self.assertEqual(res["summary"]["nodes"], len(facility.nodes))

        j_text, j_mime = export_layout(facility, "json")
        self.assertIn("json", j_mime)
        j_imp = import_layout(j_text, "json")
        self.assertTrue(j_imp["validation"]["valid"])
        self.assertIsNotNone(j_imp["layout"])

        y_text, y_mime = export_layout(facility, "yaml")
        self.assertIn("yaml", y_mime)
        y_imp = import_layout(y_text, "yaml")
        self.assertTrue(y_imp["validation"]["valid"])

    def test_invalid_layouts_rejected(self) -> None:
        bad = {
            "name": "",
            "default_speed": -1,
            "nodes": [
                {"id": "n1", "node_type": "station", "pose": {"x": 0.0, "y": 0.0}},
                {"id": "n1", "node_type": "station", "pose": {"x": float("nan"), "y": 0.0}},
                {"id": "island", "node_type": "waypoint", "pose": {"x": 5.0, "y": 5.0}},
            ],
            "edges": [
                {"id": "e1", "start_node": "n1", "end_node": "n1", "max_velocity": -2},
                {"id": "e2", "start_node": "n1", "end_node": "missing"},
            ],
            "zones": [{"id": "z1", "zone_type": "invalid", "polygon": [[0, 0], [1, 1]]}],
            "assets": [{"id": "a1", "asset_type": "pick_station", "parent_node": "nope"}],
        }
        res = validate_layout(bad)
        self.assertFalse(res["valid"])
        joined = "\n".join(res["errors"])
        for needle in ("name", "default_speed", "duplicate node", "finite", "self-loop", "missing", "disconnected", "zone_type", "polygon", "parent_node"):
            self.assertIn(needle, joined)

        # Non-object layout, wrong collection types, malformed entries, and non-standard types
        self.assertFalse(validate_layout("not-a-dict")["valid"])  # type: ignore[arg-type]
        malformed = {
            "name": "Malformed",
            "nodes": "oops",
            "edges": "oops",
            "zones": "oops",
            "assets": "oops",
        }
        self.assertFalse(validate_layout(malformed)["valid"])
        entry_res = validate_layout(
            {
                "name": "Bad Entries",
                "nodes": [
                    "bad",
                    {"id": ""},
                    {"id": "a", "node_type": "custom_pad", "pose": {"x": 0.0, "y": 0.0}},
                    {"id": "b", "node_type": "waypoint", "pose": {"x": 1.0, "y": 0.0}},
                ],
                "edges": [
                    "bad",
                    {"id": ""},
                    {"id": "e1", "start_node": "a", "end_node": "b"},
                    {"id": "e1", "start_node": "a", "end_node": "b"},
                ],
                "zones": [
                    "bad",
                    {"id": ""},
                    {"id": "z1", "zone_type": "keep_out", "polygon": [["x", 0], [1, 0], [0, 1]]},
                    {"id": "z1", "zone_type": "keep_out", "polygon": [[0, 0], [1, 0], [0, 1]]},
                ],
                "assets": [
                    "bad",
                    {"id": ""},
                    {"id": "a1", "asset_type": "custom_asset", "parent_node": "a"},
                    {"id": "a1", "asset_type": "pick_station", "parent_node": "a"},
                ],
            }
        )
        self.assertFalse(entry_res["valid"])
        self.assertEqual(len(entry_res["warnings"]), 2)


class TestScenarioAndDeployment(unittest.TestCase):
    def test_seeded_workload_reproducibility(self) -> None:
        nodes = [f"pick_{i}" for i in range(1, 5)] + [f"drop_{i}" for i in range(1, 5)]
        w1 = ScenarioBuilderStore.generate_seeded_workload(1234, nodes, 10, traffic_density="high")
        w2 = ScenarioBuilderStore.generate_seeded_workload(1234, nodes, 10, traffic_density="high")
        w3 = ScenarioBuilderStore.generate_seeded_workload(5678, nodes, 10, traffic_density="high")
        self.assertEqual(w1, w2)
        self.assertNotEqual(w1, w3)
        self.assertEqual(len(w1), 10)

        clean = ScenarioBuilderStore.validate(
            {"name": "Seeded", "random_seed": 7, "traffic_density": "low", "order_count": 4},
            valid_nodes=nodes,
        )
        self.assertEqual(clean["random_seed"], 7)
        self.assertEqual(len(clean["tasks"]), 4)
        with self.assertRaises(ValueError):
            ScenarioBuilderStore.validate({"name": "Bad", "traffic_density": "extreme"})

    def test_deployment_profiles(self) -> None:
        dev = evaluate_deployment({"VALTORYN_PROFILE": "dev"})
        self.assertTrue(dev["valid"])
        self.assertEqual(dev["deployment_state"], "configured_not_verified_live")

        prod_bad = evaluate_deployment({"VALTORYN_PROFILE": "prod", "VALTORYN_HOST": "0.0.0.0"})
        self.assertFalse(prod_bad["valid"])

        prod_ok = evaluate_deployment(
            {
                "VALTORYN_PROFILE": "prod",
                "VALTORYN_API_TOKEN": "tok-placeholder-for-unit-test",
                "VALTORYN_TLS_CERT": "/etc/ssl/cert.pem",
                "VALTORYN_TLS_KEY": "/etc/ssl/key.pem",
            }
        )
        self.assertTrue(prod_ok["valid"])

        bad_vals = evaluate_deployment({"VALTORYN_PROFILE": "staging", "VALTORYN_PORT": "99999", "VALTORYN_SYNC_HZ": "100"})
        self.assertFalse(bad_vals["valid"])
        self.assertEqual(len(bad_vals["issues"]), 3)

        bad_parse = evaluate_deployment(
            {
                "VALTORYN_PROFILE": "dev",
                "VALTORYN_PORT": "abc",
                "VALTORYN_SYNC_HZ": "fast",
                "VALTORYN_STALE_AFTER_S": "never",
            }
        )
        self.assertFalse(bad_parse["valid"])
        self.assertEqual(len(bad_parse["issues"]), 3)
        self.assertFalse(evaluate_deployment({"VALTORYN_PROFILE": "dev", "VALTORYN_STALE_AFTER_S": "0"})["valid"])


def _ticking_clock():
    """Give each replay session its own start time, so that pruning order is fixed."""
    clock = SimpleNamespace(time=itertools.count(1000.0).__next__, strftime=time.strftime)
    return mock.patch("valtoryn_facility.replay_sessions.time", clock)


class TestTickSampling(unittest.TestCase):
    def _hub(self, hz: str) -> TwinPlatformHub:
        with mock.patch.dict(os.environ, {"VALTORYN_SYNC_HZ": hz, "VALTORYN_REPLAY_DB": ""}):
            hub = TwinPlatformHub(_make_service().twin)
        self.addCleanup(hub.replays.close)
        return hub

    def _sampled(self, hub: TwinPlatformHub, ticks: int, dt: float = 0.25) -> list[int]:
        sampled = []
        with mock.patch.object(hub.sync, "ingest_state") as ingest:
            for tick in range(1, ticks + 1):
                before = ingest.call_count
                hub.on_tick(dt)
                if ingest.call_count > before:
                    sampled.append(tick)
        return sampled

    def test_fractional_rates_are_not_rounded_to_whole_ticks(self) -> None:
        self.assertEqual(self._sampled(self._hub("3"), 9), [1, 3, 4, 5, 7, 8, 9])
        for hz, count in (("3", 30), ("2.8", 28), ("1.5", 15), ("0.3", 3)):
            with self.subTest(hz=hz):
                self.assertEqual(len(self._sampled(self._hub(hz), 40)), count)

    def test_rate_is_kept_for_other_tick_lengths(self) -> None:
        self.assertEqual(self._sampled(self._hub("2"), 4, dt=0.5), [1, 2, 3, 4])
        self.assertEqual(len(self._sampled(self._hub("4"), 41, dt=0.1)), 17)

    def test_reset_restarts_the_pattern(self) -> None:
        hub = self._hub("3")
        first = self._sampled(hub, 6)
        hub.reset()
        self.assertEqual(self._sampled(hub, 6), first)

    def test_sampled_ticks_follow_the_configured_rate(self) -> None:
        every_tick = list(range(1, 18))
        cases = {"": every_tick, "inf": every_tick, "60": every_tick, "4": every_tick, "2": every_tick[::2], "1": every_tick[::4], "0.25": [1, 17]}
        for hz, expected in cases.items():
            with self.subTest(hz=hz or "default"):
                self.assertEqual(self._sampled(self._hub(hz), 17), expected)


class TestRecordingEventTracking(unittest.TestCase):
    EXPECTED = ["CONGESTION_ALERT", "ROBOT_FAILURE", "TASK_ASSIGNED"]

    def setUp(self) -> None:
        # Empty values give the default settings, whatever the shell has set.
        with mock.patch.dict(os.environ, {"VALTORYN_SYNC_HZ": "", "VALTORYN_REPLAY_DB": ""}):
            self.twin = _make_service().twin
        self.hub = self.twin.platform
        self.addCleanup(lambda: self.hub.replays.close())

        self.twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", robot_id="amr_01")
        self.twin.start_robot_maintenance("amr_03")
        real_snapshot = self.twin.intelligence.predictor.snapshot

        self.congested_zones = 1

        def congested(**kwargs):
            data = real_snapshot(**kwargs)
            for zone in data["zones"][: self.congested_zones]:
                zone["severity"] = "HIGH"
            return data

        patcher = mock.patch.object(self.twin.intelligence.predictor, "snapshot", side_effect=congested)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _start(self, **kwargs: str) -> str:
        return self.hub.start_recording(**kwargs)["session_id"]

    def _tick(self) -> None:
        self.hub.on_tick(0.25)

    def _event_types(self, session_id: str) -> list[str]:
        exported = self.hub.replays.export_session(session_id, self.hub.warehouse_id)
        return sorted(event["event_type"] for event in exported["events"])

    def _during_next_sample(self, action):
        """Run ``action`` after a tick has picked its session and before it records."""
        real_state, pending = self.twin.v2_state, [action]

        def v2_state():
            if pending:
                pending.pop()()
            return real_state()

        return mock.patch.object(self.twin, "v2_state", side_effect=v2_state)

    def _failing_event_write(self, number: int):
        """Fail the given event write once, counting from one."""
        real_record_event, calls = self.hub.replays.record_event, itertools.count(1)

        def record_event(*args, **kwargs):
            if next(calls) == number:
                raise sqlite3.OperationalError("database is locked")
            real_record_event(*args, **kwargs)

        return mock.patch.object(self.hub.replays, "record_event", side_effect=record_event)

    def test_each_recording_gets_its_own_frames_and_events(self) -> None:
        sim = self.twin.service._sim_controller
        for _ in range(5):
            sim.step_once()

        for _ in range(2):
            sid = self._start()
            sim.step_once()
            stopped = self.hub.stop_recording(sid)

            self.assertGreaterEqual(stopped["frame_count"], 1)
            self.assertEqual(self._event_types(sid), self.EXPECTED)

    def test_events_are_not_repeated_within_a_recording(self) -> None:
        self.hub.registry.register_warehouse(warehouse_id="site_ref", facility_path=REF_MAP, robot_count=1)
        with mock.patch.object(self.twin, "v2_state", wraps=self.twin.v2_state) as sampled:
            sid = self._start()
            self._tick()
            self._start(warehouse_id="site_ref")
            self._tick()
            with mock.patch.object(self.hub.replays, "start_session", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    self._start()
            self._tick()

        self.assertEqual(sampled.call_count, 3)
        self.assertEqual(self._event_types(sid), self.EXPECTED)

    def test_tick_still_running_for_the_old_recording_does_not_hide_events(self) -> None:
        self._start()
        new_sids: list[str] = []
        with self._during_next_sample(lambda: new_sids.append(self._start())):
            self._tick()
        self._tick()

        self.assertEqual(self._event_types(new_sids[0]), self.EXPECTED)

    def test_tick_for_a_pruned_recording_does_not_stop_the_new_one(self) -> None:
        self.hub.replays.close()
        self.hub.replays = SessionReplayStore(max_sessions_per_warehouse=1)
        new_sids: list[str] = []
        with _ticking_clock():
            self._start()
            with self._during_next_sample(lambda: new_sids.append(self._start())):
                self._tick()

        self.assertEqual(self.hub.summary()["active_session_id"], new_sids[0])


    def test_recording_pruned_between_its_frame_and_events(self) -> None:
        self.hub.replays.close()
        self.hub.replays = SessionReplayStore(max_sessions_per_warehouse=1)
        real_record_frame, new_sids = self.hub.replays.record_frame, []

        def record_frame_then_replace(*args):
            real_record_frame(*args)
            if not new_sids:
                new_sids.append(self._start())

        with _ticking_clock(), mock.patch.object(self.hub.replays, "record_frame", side_effect=record_frame_then_replace):
            self._start()
            self._tick()
            self.assertEqual(self.hub.summary()["active_session_id"], new_sids[0])
            self._tick()

        self.assertEqual(self._event_types(new_sids[0]), self.EXPECTED)

    def _overlap_start(self, action) -> str:
        real_start, second_done, threads = self.hub.replays.start_session, threading.Event(), []

        def second_request(sid: str) -> None:
            action(sid)
            second_done.set()

        def start_session(*args, **kwargs):
            meta = real_start(*args, **kwargs)
            if not threads:
                # Let a second request run before this one publishes its session.
                # It may have to wait for this one, hence the bounded wait.
                worker = threading.Thread(target=second_request, args=(meta["session_id"],), daemon=True)
                threads.append(worker)
                worker.start()
                second_done.wait(0.5)
            return meta

        with mock.patch.object(self.hub.replays, "start_session", side_effect=start_session):
            sid = self._start()
            threads[0].join(5)

        self.assertTrue(second_done.is_set())
        return sid

    def test_overlapping_starts_agree_on_the_active_recording(self) -> None:
        first = self._overlap_start(lambda _sid: self._start())
        self.assertIsNotNone(self.hub.replays.active_session_id(self.hub.warehouse_id))
        self.assertNotEqual(self.hub.summary()["active_session_id"], first)
        self.assertEqual(
            self.hub.summary()["active_session_id"],
            self.hub.replays.active_session_id(self.hub.warehouse_id),
        )

    def test_stop_during_start_does_not_reactivate_a_completed_recording(self) -> None:
        sid = self._overlap_start(self.hub.stop_recording)
        self.assertIsNone(self.hub.replays.active_session_id(self.hub.warehouse_id))
        self.assertIsNone(self.hub.summary()["active_session_id"])
        self._tick()
        meta = self.hub.replays.get_session_meta(sid, self.hub.warehouse_id)
        self.assertEqual(meta["status"], "COMPLETED")
        self.assertEqual((meta["frame_count"], meta["event_count"]), (0, 0))

    def test_failed_event_write_is_retried_without_repeats(self) -> None:
        self.twin.start_robot_maintenance("amr_02")
        self.congested_zones = 2
        expected = sorted(self.EXPECTED + ["CONGESTION_ALERT", "ROBOT_FAILURE"])

        for failing in range(1, len(expected) + 1):
            with self.subTest(failing_write=failing):
                sid = self._start()
                with self._failing_event_write(failing):
                    with self.assertRaises(sqlite3.OperationalError):
                        self._tick()
                    self._tick()

                self.assertEqual(self._event_types(sid), expected)


class TestReplayFrameCache(unittest.TestCase):
    def setUp(self) -> None:
        self.store = SessionReplayStore(max_sessions_per_warehouse=2)
        self.addCleanup(self.store.close)
        patcher = _ticking_clock()
        patcher.start()
        self.addCleanup(patcher.stop)

    def _session(self, warehouse_id: str, *, record: bool = True) -> str:
        sid = self.store.start_session(warehouse_id)["session_id"]
        if record:
            self.store.record_frame(sid, warehouse_id, _sample_state(1.0))
        return sid

    def test_stop_removes_only_the_stopped_session(self) -> None:
        stopped, running = self._session("wh_a"), self._session("wh_a")
        other = self._session("wh_b")
        silent = self._session("wh_b", record=False)
        with self.assertRaises(KeyError):
            self.store.stop_session(running, "wh_b")
        self.assertEqual(set(self.store._last_frame_digest), {stopped, running, other})

        self.store.stop_session(stopped, "wh_a")
        self.store.stop_session(silent, "wh_b")

        self.assertEqual(set(self.store._last_frame_digest), {running, other})

    def test_late_frame_does_not_cache_a_stopped_session(self) -> None:
        stopped, running = self._session("wh_a"), self._session("wh_a")
        self.store.stop_session(stopped, "wh_a")

        self.store.record_frame(stopped, "wh_a", _sample_state(1.0))
        self.assertEqual(self.store.get_session_meta(stopped, "wh_a")["frame_count"], 1)
        self.store.record_frame(stopped, "wh_a", _sample_state(2.0))
        self.store.record_frame(stopped, "wh_a", _sample_state(2.0))
        self.store.record_frame(running, "wh_a", _sample_state(1.0))
        with self.assertRaises(KeyError):
            self.store.record_frame(stopped, "wh_b", _sample_state(3.0))

        self.assertEqual(set(self.store._last_frame_digest), {running})
        # The late frame is still stored, and the running session still skips repeats.
        self.assertEqual(self.store.get_session_meta(stopped, "wh_a")["frame_count"], 2)
        self.assertEqual(self.store.get_session_meta(running, "wh_a")["frame_count"], 1)

    def test_failed_commit_leaves_nothing_for_the_retry_to_commit(self) -> None:
        sid = self._session("wh_a", record=False)
        failing = []

        def authorize(action, argument, *_):
            commit = (action, argument) == (sqlite3.SQLITE_TRANSACTION, "COMMIT")
            return sqlite3.SQLITE_DENY if commit and failing else sqlite3.SQLITE_OK

        self.store._conn.set_authorizer(authorize)
        writes = {
            "frame": lambda: self.store.record_frame(sid, "wh_a", _sample_state(1.0)),
            "event": lambda: self.store.record_event(sid, "wh_a", sim_time=1.0, event_type="TASK_ASSIGNED", summary="ord-1"),
        }
        for name, write in writes.items():
            with self.subTest(write=name):
                failing.append(True)
                with self.assertRaises(sqlite3.DatabaseError):
                    write()
                failing.clear()
                write()

                exported = self.store.export_session(sid, "wh_a")
                self.assertEqual(len(exported[f"{name}s"]), 1)
                self.assertEqual(exported["session"][f"{name}_count"], 1)

    def test_event_for_a_deleted_or_foreign_session_is_refused(self) -> None:
        sid = self._session("wh_a")
        for session_id, warehouse_id in (("ses-deleted", "wh_a"), (sid, "wh_b")):
            with self.subTest(session_id=session_id, warehouse_id=warehouse_id), self.assertRaises(KeyError):
                self.store.record_event(session_id, warehouse_id, sim_time=1.0, event_type="TASK_ASSIGNED", summary="x")
        self.assertEqual(self.store.get_session_meta(sid, "wh_a")["event_count"], 0)

    def test_pruning_removes_only_the_deleted_sessions(self) -> None:
        other = self._session("wh_b")
        oldest, kept = self._session("wh_a"), self._session("wh_a")
        self.assertIn(oldest, self.store._last_frame_digest)

        newest = self._session("wh_a")

        with self.assertRaises(KeyError):
            self.store.get_session_meta(oldest, "wh_a")
        self.assertEqual(set(self.store._last_frame_digest), {other, kept, newest})


class TestPlatformHttpApi(unittest.TestCase):
    def setUp(self) -> None:
        self.svc = _make_service(AI2_MAP, robot_count=3)
        self.server: ThreadingHTTPServer = make_server(self.svc, host="127.0.0.1", port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = Request(f"http://127.0.0.1:{self.port}/api/v1{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_end_to_end_platform_routes(self) -> None:
        code, sync = self._req("GET", "/v2/platform/sync")
        self.assertEqual(code, 200)
        self.assertEqual(sync["warehouse_id"], "site_primary")

        code, s1 = self._req("POST", "/v2/platform/sessions/start", {"name": "API Run 1", "seed": 42})
        self.assertEqual(code, 201)
        sid1 = s1["session"]["session_id"]
        self.svc.twin.platform.on_tick(0.25)
        self.svc.twin.platform.on_tick(0.25)
        code, stopped = self._req("POST", f"/v2/platform/sessions/{sid1}/stop", {})
        self.assertEqual(code, 200)
        self.assertEqual(stopped["session"]["status"], "COMPLETED")

        code, s2 = self._req("POST", "/v2/platform/sessions/start", {"name": "API Run 2", "seed": 7})
        self.assertEqual(code, 201)
        sid2 = s2["session"]["session_id"]
        self.svc.twin.platform.on_tick(0.25)
        self._req("POST", f"/v2/platform/sessions/{sid2}/stop", {})

        code, frames = self._req("GET", f"/v2/platform/sessions/{sid1}/frames?limit=10&offset=0")
        self.assertEqual(code, 200)
        self.assertEqual(frames["data_origin"], "replayed")
        self.assertFalse(frames["is_live"])
        self.assertGreaterEqual(frames["total"], 1)

        code, exp = self._req("GET", f"/v2/platform/sessions/{sid1}/export")
        self.assertEqual(code, 200)
        self.assertFalse(exp["is_live"])

        code, cmp_res = self._req("POST", "/v2/platform/sessions/compare", {"session_a": sid1, "session_b": sid2})
        self.assertEqual(code, 200)
        self.assertIn("delta", cmp_res)

        code, wh = self._req(
            "POST",
            "/v2/platform/warehouses",
            {"warehouse_id": "site_west", "name": "West Annex", "facility_path": "facilities/warehouse_ref.yaml", "robot_count": 2},
        )
        self.assertEqual(code, 201)
        self.assertEqual(wh["warehouse"]["robot_count"], 2)

        code, wh_list = self._req("GET", "/v2/platform/warehouses")
        self.assertEqual(code, 200)
        self.assertEqual(wh_list["count"], 2)

        code, wh_cmp = self._req("GET", "/v2/platform/warehouses/compare")
        self.assertEqual(code, 200)
        self.assertEqual(wh_cmp["warehouse_count"], 2)

        code, wh_st = self._req("GET", "/v2/platform/warehouses/site_west/state")
        self.assertEqual(code, 200)
        self.assertEqual(wh_st["warehouse_id"], "site_west")

        code, val_ok = self._req("POST", "/v2/platform/layout/validate", {"layout": self.svc.facility.to_dict()})
        self.assertEqual(code, 200)
        self.assertTrue(val_ok["valid"])

        with urlopen(f"http://127.0.0.1:{self.port}/api/v1/v2/platform/layout/export?format=json", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            exported = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(exported["name"], self.svc.facility.name)

        code, dep = self._req("GET", "/v2/platform/deployment")
        self.assertEqual(code, 200)
        self.assertEqual(dep["deployment_state"], "configured_not_verified_live")

        # Sessions listing + 400/404 error handlers
        code, ses_list = self._req("GET", "/v2/platform/sessions")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(ses_list["count"], 2)
        self.assertEqual(self._req("POST", "/v2/platform/sessions/start", {"warehouse_id": "nope"})[0], 400)
        self.assertEqual(self._req("POST", "/v2/platform/sessions/ses-missing/stop", {})[0], 404)
        self.assertEqual(self._req("GET", "/v2/platform/sessions/ses-missing/frames")[0], 404)
        self.assertEqual(self._req("GET", "/v2/platform/sessions/ses-missing/export")[0], 404)
        self.assertEqual(self._req("POST", "/v2/platform/sessions/compare", {"session_a": "x", "session_b": "y"})[0], 404)
        self.assertEqual(self._req("POST", "/v2/platform/warehouses", {"warehouse_id": "bad id!", "facility_path": "facilities/warehouse_ref.yaml"})[0], 400)
        self.assertEqual(self._req("GET", "/v2/platform/warehouses/nope/state")[0], 404)

        # Platform hub reset & stale active session guard
        hub = self.svc.twin.platform
        hub._active_session_id = "ses-deleted"
        hub._tick_counter = 0
        hub.on_tick(0.25)
        self.assertIsNone(hub._active_session_id)
        hub.reset()
        self.assertEqual(hub.sync.health()["sync_state"], "WAITING")
        from valtoryn_facility.twin_platform import _env_float
        self.assertEqual(_env_float("VALTORYN_NONEXISTENT_TEST_VAR", 3.5), 3.5)


if __name__ == "__main__":
    unittest.main()
