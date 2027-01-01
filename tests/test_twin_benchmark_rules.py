#!/usr/bin/env python3
"""The simulation benchmark runs what its labels say, and its HTTP routes stay bounded."""
from __future__ import annotations

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests import test_digital_twin_analytics as analytics_tests
from valtoryn_facility import twin_benchmarking as tb
from valtoryn_facility.api import make_server
from valtoryn_facility.dispatch import OrderRequest
from valtoryn_facility.robot_lifecycle import (
    EVENT_ROBOT_UNAVAILABLE,
    EVENT_TASK_REASSIGNED,
    ReassignmentEvent,
)
from valtoryn_facility.twin_benchmark_analytics import (
    DigitalTwinCollector,
    compute_performance_metrics,
    detect_bottlenecks,
)

ROOT = Path(__file__).resolve().parents[1]
AI2 = {"facility_path": "facilities/warehouse_ai2.yaml", "task_count": 8, "sim_dt_s": 0.5}
RESULT_KEYS = (
    "completed_tasks",
    "total_sim_duration_s",
    "avg_task_completion_time_s",
    "avg_travel_distance_m",
    "total_energy_wh",
    "charging_time_s",
    "waiting_time_s",
)


def _result(**kwargs):
    report = tb.run_simulation_benchmark(tb.BenchmarkConfig(**{"task_count": 6, **kwargs}))
    return report, tuple(report[k] for k in RESULT_KEYS)


class BenchmarkRunTests(unittest.TestCase):
    def test_orders_use_the_pickup_and_dropoff_stations(self):
        facility = tb.load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
        pairs = tb._station_pairs(facility)
        self.assertEqual({p for p, _ in pairs}, {"pick_1", "pick_2"})
        self.assertEqual({d for _, d in pairs}, {"drop_1", "drop_2"})

    def test_a_layout_without_named_stations_still_gets_station_pairs(self):
        facility = tb.load_facility(ROOT / "facilities" / "warehouse_intersection_4way.yaml")
        used = {n for pair in tb._station_pairs(facility) for n in pair}
        self.assertEqual(used, {"bay_w", "bay_e", "bay_n", "bay_s"})

    def test_work_is_shared_and_finished(self):
        report, _ = _result(robot_count=3)
        self.assertEqual(report["completed_tasks"], 6)
        self.assertEqual(report["failure_count"], 0)
        self.assertGreater(sum(r["orders_completed"] > 0 for r in report["robots"]), 1)

    def test_the_same_configuration_gives_the_same_result(self):
        self.assertEqual(_result()[1], _result()[1])

    def test_the_allocation_strategy_changes_the_run(self):
        self.assertNotEqual(
            _result(allocation_algorithm="baseline_nearest", **AI2)[1],
            _result(allocation_algorithm="weighted_intelligent", **AI2)[1],
        )

    def test_the_charging_strategy_changes_the_run(self):
        proactive = _result(charging_strategy="proactive")[0]
        disabled = _result(charging_strategy="disabled")[0]
        self.assertGreater(proactive["charging_time_s"], 0.0)
        self.assertEqual(disabled["charging_time_s"], 0.0)

    def test_unknown_strategies_and_unbounded_times_are_refused(self):
        for bad in (
            {"allocation_algorithm": "best"},
            {"routing_algorithm": "astar"},
            {"charging_strategy": "x"},
            {"traffic_strategy": "x"},
            {"max_sim_time_s": 1e9},
            {"max_sim_time_s": 0.0},
            {"max_sim_time_s": float("nan")},
            {"sim_dt_s": 0.001},
            {"robot_count": 0},
            {"task_count": 201},
            {"task_count": 2.5},
            {"seed": 1.5},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tb.BenchmarkConfig(**bad)

    def test_a_comparison_needs_one_workload(self):
        with self.assertRaisesRegex(ValueError, "same facility"):
            tb.compare_benchmarks([tb.BenchmarkConfig(task_count=2), tb.BenchmarkConfig(task_count=3)])
        with self.assertRaisesRegex(ValueError, "same facility"):
            tb.compare_benchmarks([tb.BenchmarkConfig(sim_dt_s=0.5), tb.BenchmarkConfig(sim_dt_s=1.0)])

    def test_the_suite_stays_within_the_robot_limit(self):
        suite = tb.strategy_suite(robot_count=tb.MAX_ROBOTS)
        self.assertEqual({c.robot_count for c in suite}, {tb.MAX_ROBOTS, tb.MAX_ROBOTS - 1})

    def test_only_layouts_in_the_facilities_folder_are_opened(self):
        with tempfile.NamedTemporaryFile(suffix=".yaml") as outside:
            for path in (outside.name, "README.md", "facilities/../README.md"):
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "facilities"):
                    tb._resolve_facility_path(path)

    def test_a_run_over_its_time_budget_stops(self):
        with self.assertRaises(tb.BenchmarkBudgetError):
            tb.run_simulation_benchmark(tb.BenchmarkConfig(), wall_budget_s=0.0)

    def test_csv_text_cannot_become_a_spreadsheet_formula(self):
        text = tb.export_report_csv([{"name": "=HYPERLINK(1)", "algorithm": " @x", "completed_tasks": -1}])
        self.assertIn("'=HYPERLINK(1)", text)
        self.assertIn("' @x", text)
        self.assertIn(",-1,", text)


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.svc, self.sim = analytics_tests.DigitalTwinAnalyticsTests()._build_service(robot_count=2)

    def test_reassignment_events_are_counted_once(self):
        self.svc.coordinator.reassignment_events += [
            ReassignmentEvent(EVENT_ROBOT_UNAVAILABLE, 1.0, "amr_01", "o-1"),
            ReassignmentEvent(EVENT_TASK_REASSIGNED, 1.0, "amr_01", "o-1"),
        ]
        collector = DigitalTwinCollector()
        collector.record_tick(self.svc)
        sample = collector.record_tick(self.svc)
        self.assertEqual((sample.reassignments, sample.robot_failures), (1, 1))
        live = compute_performance_metrics(self.svc)
        self.assertEqual((live["reassignment_events"], live["robot_failures"]), (1, 1))

    def test_events_are_counted_after_the_coordinator_dropped_old_ones(self):
        events = self.svc.coordinator.reassignment_events
        collector = DigitalTwinCollector()
        events += [ReassignmentEvent(EVENT_TASK_REASSIGNED, float(i), "amr_01") for i in range(3)]
        collector.record_tick(self.svc)
        events.append(ReassignmentEvent(EVENT_TASK_REASSIGNED, 3.0, "amr_01"))
        del events[0]  # the coordinator keeps a limited number of events
        self.assertEqual(collector.record_tick(self.svc).reassignments, 4)

    def test_a_rejected_order_does_not_raise_the_average_wait(self):
        coord = self.svc.coordinator
        coord.analytics(0.0)
        for i, node in enumerate(("pick_1", "nowhere")):
            coord.submit(
                OrderRequest(f"o-{i}", f"k-{i}", "move_pallet", ("no.such.capability",), node, "drop_1"), 10.0
            )
        # One order has waited 0 s and one task in the backlog 10 s. The rejected order never waited.
        self.assertEqual(compute_performance_metrics(self.svc, waiting_tasks=1)["avg_queue_wait_s"], 5.0)

    def test_a_congested_lane_is_a_bottleneck(self):
        edge = {"edge_id": "e_1", "wait_events": 4, "wait_time_s": 7.5}
        found = detect_bottlenecks({"raw_bottlenecks": {"nodes": [], "edges": [edge]}})
        self.assertEqual([(b["kind"], b["target"]) for b in found], [("congested_area", "e_1")])

    def test_charging_stations_are_reported(self):
        stations = compute_performance_metrics(self.svc)["charging_stations"]
        self.assertTrue(stations)
        self.assertIn("queue_length", stations[0])

    def test_distance_adds_up_over_several_trips(self):
        report, _ = _result(robot_count=1)
        robot = report["robots"][0]
        facility = tb.load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
        shortest = min(
            sum(facility.edge_length(facility.edges[e]) for e in facility.shortest_path(p, d).edge_ids)
            for p, d in tb._station_pairs(facility)
        )
        self.assertGreater(robot["orders_completed"], 1)
        self.assertGreaterEqual(robot["distance_m"], shortest * robot["orders_completed"])
        fastest = max(facility.effective_speed(e) for e in facility.edges.values())
        self.assertLessEqual(robot["distance_m"], fastest * report["total_sim_duration_s"])


class BenchmarkHttpTests(unittest.TestCase):
    def setUp(self):
        svc, _ = analytics_tests.DigitalTwinAnalyticsTests()._build_service(robot_count=2)
        self.server = make_server(svc, host="127.0.0.1", port=0)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def _call(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=60)
        self.addCleanup(conn.close)
        conn.request(method, f"/api/v1/v2/benchmark/{path}", None if body is None else json.dumps(body))
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read())

    def test_bad_requests_get_400(self):
        for path, body in (
            ("compare", {"configs": [1]}),
            ("compare", {"configs": "all"}),
            ("compare", {"configs": []}),
            ("compare", {"configs": [{}] * 9}),
            ("run", {"max_sim_time_s": 1e308}),
            ("run", {"max_sim_time_s": 10**400}),
            ("run", {"robot_count": 10**400}),
            ("run", {"routing_algorithm": "astar"}),
            ("run", {"facility_path": "/etc/hostname"}),
            ("run", {"name": 5}),
        ):
            with self.subTest(path=path, body=body):
                self.assertEqual(self._call("POST", path, body)[0], 400)
        self.assertEqual(self._call("GET", "export?format=xml")[0], 400)

    def test_a_second_benchmark_is_refused_while_one_runs(self):
        with tb.BENCHMARK_SLOT:
            status, body = self._call("POST", "run", {"task_count": 1})
        self.assertEqual((status, body["error"]["code"]), (409, "BENCHMARK_BUSY"))

    def test_a_benchmark_over_budget_gets_400_and_frees_the_slot(self):
        with mock.patch.object(tb, "HTTP_WALL_BUDGET_S", 0.0):
            status, body = self._call("POST", "run", {"task_count": 1})
        self.assertEqual((status, body["error"]["code"]), (400, "BENCHMARK_TOO_LARGE"))
        self.assertEqual(self._call("POST", "run", {"task_count": 1, "robot_count": 1})[0], 201)


if __name__ == "__main__":
    unittest.main()
