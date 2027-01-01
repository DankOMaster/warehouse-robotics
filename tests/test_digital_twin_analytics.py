#!/usr/bin/env python3
"""Automated tests for digital twin analytics and simulation benchmarking."""
from __future__ import annotations

import csv
import http.client
import io
import json
import threading
import unittest
from pathlib import Path

from valtoryn_facility.api import OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import OrderRequest, RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_benchmark_analytics import (
    BottleneckThresholdConfig,
    DigitalTwinCollector,
    compute_performance_metrics,
    detect_bottlenecks,
)
from valtoryn_facility.twin_benchmarking import (
    BenchmarkConfig,
    compare_benchmarks,
    export_report_csv,
    export_report_json,
    run_simulation_benchmark,
)
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS

ROOT = Path(__file__).resolve().parents[1]


class DigitalTwinAnalyticsTests(unittest.TestCase):
    def _build_service(self, robot_count: int = 3) -> tuple[OrderService, LiveSimController]:
        facility = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")
        spawns = sorted(facility.nodes)
        robots = {
            f"amr_{i + 1:02d}": RobotState(
                robot_id=f"amr_{i + 1:02d}",
                at_node=spawns[i % len(spawns)],
                capabilities=dict(DEFAULT_ROBOT_CAPS),
                available=True,
                battery=0.90,
            )
            for i in range(robot_count)
        }
        coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
        sim = LiveSimController(coord, dt=0.25, speed=1.0, resolve_deadlocks=True)
        svc = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
        sim.attach_service(svc)
        return svc, sim

    def test_collector_and_metric_calculations(self) -> None:
        svc, sim = self._build_service(robot_count=2)
        svc.coordinator.submit(
            OrderRequest(
                order_id="o-1",
                idempotency_key="k-1",
                task_type="move_pallet",
                required_capabilities=("navigation.autonomous", "traffic.route_following"),
                pickup_node="pick_1",
                dropoff_node="drop_1",
            )
        )
        collector = DigitalTwinCollector()
        for _ in range(240):
            sim.step_once()
            collector.track_distance(svc)
            collector.record_tick(svc)
            if svc.coordinator.analytics()["orders"]["completed"] >= 1:
                break

        self.assertGreaterEqual(len(collector.samples), 2)
        metrics = compute_performance_metrics(svc, collector)
        self.assertEqual(metrics["robot_count"], 2)
        self.assertGreaterEqual(metrics["tasks_completed"], 1)
        self.assertGreater(metrics["task_completion_rate_pct"], 0.0)
        self.assertGreater(metrics["fleet_throughput_per_hr"], 0.0)
        self.assertGreater(metrics["total_travel_distance_m"], 0.0)
        self.assertGreaterEqual(metrics["total_energy_wh"], 0.0)
        self.assertIn("robot_idle_time_s", metrics)
        self.assertIn("charging_time_s", metrics)
        self.assertIn("waiting_time_s", metrics)

    def test_rule_based_bottleneck_detection_all_categories(self) -> None:
        synthetic_metrics = {
            "sim_duration_s": 100.0,
            "total_tasks": 10,
            "failed_tasks": 3,
            "charging_time_s": 80.0,
            "avg_queue_wait_s": 12.0,
            "charging_stations": [{"station_id": "chg_1", "queue_length": 2}],
            "robots": [
                {"robot_id": "amr_01", "utilization_pct": 92.0, "orders_completed": 8},
                {"robot_id": "amr_02", "utilization_pct": 8.0, "orders_completed": 1},
            ],
            "raw_bottlenecks": {
                "nodes": [
                    {"node_id": "aisle_1", "node_type": "aisle", "wait_events": 4, "wait_time_s": 7.5}
                ],
                "edges": [],
            },
        }
        bns = detect_bottlenecks(synthetic_metrics, BottleneckThresholdConfig())
        kinds = {b["kind"] for b in bns}
        self.assertEqual(
            kinds,
            {
                "congested_area",
                "underutilized_robot",
                "overloaded_robot",
                "charging_bottleneck",
                "long_task_wait",
                "high_failure_rate",
            },
        )
        for b in bns:
            self.assertTrue(b["explanation"])
            self.assertTrue(b["improvement"])

    def test_benchmark_report_comparison_and_csv_json_exports(self) -> None:
        suite = compare_benchmarks(
            [
                BenchmarkConfig(
                    name="baseline_2_robots",
                    facility_path="facilities/warehouse_ref.yaml",
                    robot_count=2,
                    task_count=4,
                    allocation_algorithm="baseline_nearest",
                    routing_algorithm="dijkstra",
                    charging_strategy="reactive_low",
                    traffic_strategy="fifo_basic",
                    max_sim_time_s=80.0,
                ),
                BenchmarkConfig(
                    name="optimized_4_robots",
                    facility_path="facilities/warehouse_ref.yaml",
                    robot_count=4,
                    task_count=4,
                    allocation_algorithm="weighted_intelligent",
                    routing_algorithm="congestion_astar",
                    charging_strategy="proactive",
                    traffic_strategy="deadlock_avoidance",
                    max_sim_time_s=80.0,
                ),
            ]
        )
        self.assertEqual(len(suite["reports"]), 2)
        self.assertEqual(len(suite["comparison"]), 2)
        self.assertEqual(suite["comparison"][0]["rank"], 1)

        json_text = export_report_json(suite)
        parsed = json.loads(json_text)
        self.assertEqual(parsed["winner_name"], suite["winner_name"])

        csv_text = export_report_csv(suite["reports"])
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertEqual(len(rows), 2)
        self.assertIn("total_throughput_per_hr", rows[0])
        self.assertIn("avg_energy_consumption_wh", rows[0])

    def test_benchmark_rejects_path_traversal(self) -> None:
        with self.assertRaises(ValueError):
            run_simulation_benchmark(BenchmarkConfig(facility_path="../../etc/passwd"))

    def test_http_benchmark_endpoints_and_exports(self) -> None:
        svc, _ = self._build_service(robot_count=2)
        server = make_server(svc, host="127.0.0.1", port=0)
        port = server.server_address[1]
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=130)
            conn.request("GET", "/api/v1/v2/benchmark/analytics")
            r1 = conn.getresponse()
            body1 = json.loads(r1.read().decode("utf-8"))
            self.assertEqual(r1.status, 200)
            self.assertIn("metrics", body1)
            self.assertIn("bottlenecks", body1)

            conn.request(
                "POST",
                "/api/v1/v2/benchmark/run",
                body=json.dumps({"name": "http_run", "robot_count": 2, "task_count": 3, "max_sim_time_s": 60.0}),
                headers={"Content-Type": "application/json"},
            )
            r2 = conn.getresponse()
            body2 = json.loads(r2.read().decode("utf-8"))
            self.assertEqual(r2.status, 201)
            self.assertEqual(body2["report"]["name"], "http_run")

            conn.request("POST", "/api/v1/v2/benchmark/compare", body="{}", headers={"Content-Type": "application/json"})
            r3 = conn.getresponse()
            body3 = json.loads(r3.read().decode("utf-8"))
            self.assertEqual(r3.status, 200)
            self.assertGreaterEqual(len(body3["comparison"]), 2)

            conn.request("GET", "/api/v1/v2/benchmark/reports")
            r4 = conn.getresponse()
            body4 = json.loads(r4.read().decode("utf-8"))
            self.assertEqual(r4.status, 200)
            self.assertGreaterEqual(body4["count"], 3)

            conn.request("GET", "/api/v1/v2/benchmark/export?format=csv")
            r5 = conn.getresponse()
            csv_body = r5.read().decode("utf-8")
            self.assertEqual(r5.status, 200)
            self.assertIn("report_id,name,algorithm", csv_body)

            conn.request("GET", "/api/v1/v2/benchmark/export?format=json")
            r6 = conn.getresponse()
            json_body = json.loads(r6.read().decode("utf-8"))
            self.assertEqual(r6.status, 200)
            self.assertGreaterEqual(json_body["count"], 3)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_benchmark_digital_twin_quick(self) -> None:
        import tempfile
        from valtoryn_tooling.benchmark_digital_twin import main as bench_main

        with tempfile.TemporaryDirectory() as tmp:
            rc = bench_main(["--quick", "--out-json", f"{tmp}/r.json", "--out-csv", f"{tmp}/r.csv"])
            self.assertEqual(rc, 0)
            self.assertTrue(Path(f"{tmp}/r.json").is_file())
            self.assertTrue(Path(f"{tmp}/r.csv").is_file())


if __name__ == "__main__":
    unittest.main()
