#!/usr/bin/env python3
"""Unit and integration tests for intelligent inventory replenishment and forecasting."""
from __future__ import annotations

import unittest
from pathlib import Path

from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.inventory import InventoryManager
from valtoryn_facility.inventory_ops import ReservationLedger
from valtoryn_facility.inventory_replenishment import (
    DemandForecaster,
    ReplenishmentConfig,
    ReplenishmentEngine,
    ReplenishmentStatus,
)

REPO = Path(__file__).resolve().parent.parent


class InventoryReplenishmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")
        self.inv = InventoryManager(set(self.facility.nodes))
        self.ledger = ReservationLedger(self.inv)
        self.fc = DemandForecaster(default_window=4, default_horizon=3)
        self.eng = ReplenishmentEngine(self.facility, self.inv, self.ledger, self.fc)

    def test_demand_forecaster_trend_and_mae(self) -> None:
        empty = self.fc.forecast("SKU-999")
        self.assertEqual(empty.trend, "INSUFFICIENT_DATA")
        self.assertIsNone(empty.mae)

        for q in (2, 3, 6, 8, 10):
            self.fc.record_demand("SKU-103", q)
        f = self.fc.forecast("SKU-103")
        self.assertEqual(f.trend, "RISING")
        self.assertGreater(f.predicted_horizon_demand, 0.0)
        self.assertIsNotNone(f.mae)

        with self.assertRaises(ValueError):
            self.fc.record_demand("SKU-103", -1.0)

    def test_stock_buckets_and_replenishment_deduplication(self) -> None:
        self.eng.mark_damaged("SKU-103", 2)
        buckets = self.eng.stock_buckets("SKU-103")
        self.assertEqual(buckets["damaged_qty"], 2)
        self.assertEqual(buckets["available_qty"], buckets["physical_qty"] - 2)

        tasks = self.eng.evaluate_replenishment(t=0.0)
        self.assertTrue(any(t.sku == "SKU-103" for t in tasks))
        # Second evaluation does not create duplicates while tasks are open.
        self.assertEqual(self.eng.evaluate_replenishment(t=1.0), [])

    def test_replenishment_lifecycle_failure_rollback_and_reassignment(self) -> None:
        tasks = self.eng.evaluate_replenishment(t=0.0)
        self.assertGreaterEqual(len(tasks), 2)

        t0 = tasks[0]
        start_qty = self.inv.items[t0.sku].quantity
        self.eng.assign_task(t0.task_id, "amr_01", 2.0)
        self.eng.complete_task(t0.task_id, 10.0)
        # Idempotent completion does not double-replenish.
        self.eng.complete_task(t0.task_id, 11.0)
        self.assertEqual(self.inv.items[t0.sku].quantity, start_qty + t0.quantity)
        self.assertEqual(self.eng.stock_buckets(t0.sku)["in_transit_qty"], 0)

        t1 = tasks[1]
        before_qty = self.inv.items[t1.sku].quantity
        self.eng.assign_task(t1.task_id, "amr_02", 3.0)
        self.eng.reassign_task(t1.task_id, "amr_03", 4.0, "amr_02 offline")
        self.assertEqual(t1.assigned_robot, "amr_03")
        self.eng.fail_task(t1.task_id, 8.0, "charger fault")
        self.assertEqual(t1.status, ReplenishmentStatus.FAILED)
        self.assertEqual(self.inv.items[t1.sku].quantity, before_qty)
        self.assertEqual(self.eng.stock_buckets(t1.sku)["in_transit_qty"], 0)

    def test_inventory_audit_and_slotting_relocations(self) -> None:
        counts = {sku: item.quantity for sku, item in self.inv.items.items()}
        ok_audit = self.eng.run_audit(counts, t=10.0)
        self.assertEqual(ok_audit["inventory_accuracy_pct"], 100.0)
        self.assertEqual(ok_audit["discrepancy_count"], 0)

        counts["SKU-101"] -= 3
        bad_audit = self.eng.run_audit(counts, t=20.0)
        self.assertEqual(bad_audit["discrepancy_count"], 1)
        self.assertEqual(bad_audit["discrepancies"][0]["kind"], "SHORTAGE")

        reloc = self.eng.recommend_relocations(extra_demand={"SKU-103": 25})
        self.assertIn("distance_reduction_pct", reloc)
        self.assertIn("relocations", reloc)

    def test_config_validation_and_snapshot(self) -> None:
        with self.assertRaises(ValueError):
            ReplenishmentConfig(safety_stock_factor=0.5)
        with self.assertRaises(ValueError):
            ReplenishmentConfig(forecast_window=0)
        snap = self.eng.snapshot()
        self.assertIn("summary", snap)
        self.assertIn("buckets", snap)
        self.assertIn("forecasts", snap)

    def test_recommended_tasks_can_be_assigned_and_completed(self) -> None:
        self.inv.items["SKU-101"].quantity = 1
        rec_tasks = self.eng.evaluate_replenishment(t=1.0, create_tasks=False)
        self.assertTrue(rec_tasks)
        t0 = rec_tasks[0]
        self.assertEqual(t0.status, ReplenishmentStatus.RECOMMENDED)
        self.assertEqual(self.eng.stock_buckets(t0.sku)["in_transit_qty"], 0)
        assigned = self.eng.assign_task(t0.task_id, "amr_01", 2.0)
        self.assertEqual(assigned.status, ReplenishmentStatus.IN_TRANSIT)
        self.assertEqual(self.eng.stock_buckets(t0.sku)["in_transit_qty"], t0.quantity)

    def test_recommendations_do_not_block_subsequent_task_creation(self) -> None:
        self.inv.items["SKU-101"].quantity = 1
        rec_tasks = self.eng.evaluate_replenishment(t=1.0, create_tasks=False)
        self.assertTrue(rec_tasks)
        count_after_rec = len(self.eng.tasks)

        created_tasks = self.eng.evaluate_replenishment(t=2.0, create_tasks=True)
        self.assertTrue(created_tasks)
        self.assertTrue(all(t.status == ReplenishmentStatus.QUEUED for t in created_tasks))
        self.assertEqual(len(self.eng.tasks), count_after_rec)
    def test_complete_task_records_actual_added_and_unplaced_quantity(self) -> None:
        item = self.inv.items["SKU-101"]
        item.quantity = 1
        tasks = self.eng.evaluate_replenishment(t=1.0)
        t0 = tasks[0]
        self.eng.assign_task(t0.task_id, "amr_01", 2.0)
        item.quantity = item.max_capacity - 1
        done = self.eng.complete_task(t0.task_id, 3.0)
        self.assertEqual(done.added_quantity, 1)
        self.assertEqual(done.unplaced_quantity, max(0, t0.quantity - 1))


if __name__ == "__main__":
    unittest.main()
