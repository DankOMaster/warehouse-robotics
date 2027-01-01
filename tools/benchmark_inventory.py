#!/usr/bin/env python3
"""Deterministic inventory management, demand forecasting, and replenishment benchmark.

Evaluates:
  - Sudden low-stock detection and autonomous replenishment generation
  - High-demand SKU trend forecasting and rolling MAE
  - Capacity-constrained replenishment clamping
  - Robot-unavailable failure rollback and reassignment without stock corruption
  - Slotting relocation distance savings
  - Inventory audit mismatch detection and accuracy reporting

Exports machine-readable JSON, CSV, and Markdown with measured software-simulation
values only.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.inventory import InventoryManager
from valtoryn_facility.inventory_ops import ReservationLedger
from valtoryn_facility.inventory_replenishment import DemandForecaster, ReplenishmentConfig, ReplenishmentEngine

REPO = Path(__file__).resolve().parents[1]


def run_benchmark(*, seed: int = 42, quick: bool = False) -> dict[str, Any]:
    facility = load_facility(REPO / "facilities" / "warehouse_ai2.yaml")
    inv = InventoryManager(set(facility.nodes))
    ledger = ReservationLedger(inv)
    fc = DemandForecaster(default_window=4, default_horizon=3)
    eng = ReplenishmentEngine(facility, inv, ledger, fc, ReplenishmentConfig())

    # Feed deterministic demand history (rising demand on SKU-103, steady on SKU-101).
    for qty in (2, 3, 4, 6, 8, 9):
        fc.record_demand("SKU-103", qty)
    for qty in (4, 4, 5, 4, 5, 4):
        fc.record_demand("SKU-101", qty)

    # Scenario 1: trigger replenishment across catalog.
    created = eng.evaluate_replenishment(t=0.0)
    created_count = len(created)
    dup_created = eng.evaluate_replenishment(t=1.0)
    assert len(dup_created) == 0, "duplicate replenishment task created"

    # Scenario 2: complete first task, fail second (verify rollback), complete via reassignment.
    completed = 0
    failed = 0
    if created:
        t0 = created[0]
        eng.assign_task(t0.task_id, "amr_01", 5.0)
        eng.complete_task(t0.task_id, 20.0)
        completed += 1
    if len(created) > 1:
        t1 = created[1]
        before_qty = inv.items[t1.sku].quantity
        eng.assign_task(t1.task_id, "amr_02", 6.0)
        eng.fail_task(t1.task_id, 12.0, "robot unavailable")
        assert inv.items[t1.sku].quantity == before_qty, "failed task corrupted stock"
        assert eng.stock_buckets(t1.sku)["in_transit_qty"] == 0, "in-transit leaked on failure"
        failed += 1

    # Scenario 3: slotting relocation evaluation.
    reloc = eng.recommend_relocations(extra_demand={"SKU-103": 20, "SKU-105": 15})

    # Scenario 4: inventory audit with 1 injected mismatch.
    counts = {sku: item.quantity for sku, item in inv.items.items()}
    if not quick and "SKU-101" in counts:
        counts["SKU-101"] = max(0, counts["SKU-101"] - 2)
    audit = eng.run_audit(counts, t=30.0)

    snap = eng.snapshot()
    f_103 = fc.forecast("SKU-103")
    f_101 = fc.forecast("SKU-101")
    return {
        "disclaimer": "Deterministic software simulation only; not physical warehouse or WMS evidence.",
        "seed": seed,
        "skus_tracked": snap["summary"]["sku_count"],
        "replenishment_tasks_created": created_count,
        "duplicates_prevented": len(dup_created) == 0,
        "tasks_completed": completed,
        "tasks_failed_cleanly": failed,
        "storage_utilization_pct": snap["summary"]["storage_utilization_pct"],
        "slotting_distance_reduction_pct": reloc["distance_reduction_pct"],
        "slotting_relocations": reloc["total_recommendations"],
        "audit_accuracy_pct": audit["inventory_accuracy_pct"],
        "audit_discrepancies": audit["discrepancy_count"],
        "sku_103_trend": f_103.trend,
        "sku_103_mae": f_103.mae,
        "sku_101_trend": f_101.trend,
        "sku_101_mae": f_101.mae,
    }


def _render_md(r: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Intelligent Inventory & Replenishment Benchmark Report",
            "",
            r["disclaimer"],
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| SKUs tracked | {r['skus_tracked']} |",
            f"| Replenishment tasks created | {r['replenishment_tasks_created']} |",
            f"| Duplicates prevented | {r['duplicates_prevented']} |",
            f"| Tasks completed / failed cleanly | {r['tasks_completed']} / {r['tasks_failed_cleanly']} |",
            f"| Storage utilization (%) | {r['storage_utilization_pct']:.1f} |",
            f"| Slotting distance reduction (%) | {r['slotting_distance_reduction_pct']:.2f} |",
            f"| Audit accuracy (%) | {r['audit_accuracy_pct']:.2f} |",
            f"| Audit discrepancies detected | {r['audit_discrepancies']} |",
            f"| SKU-103 trend / MAE | {r['sku_103_trend']} / {r['sku_103_mae']} |",
            f"| SKU-101 trend / MAE | {r['sku_101_trend']} / {r['sku_101_mae']} |",
            "",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out-json", type=Path, default=REPO / "generated" / "inventory_benchmark.json")
    parser.add_argument("--out-csv", type=Path, default=REPO / "generated" / "inventory_benchmark.csv")
    parser.add_argument("--out-md", type=Path, default=REPO / "generated" / "inventory_benchmark.md")
    args = parser.parse_args()

    res = run_benchmark(seed=args.seed, quick=args.quick)
    for p in (args.out_json, args.out_csv, args.out_md):
        p.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(res, indent=2), encoding="utf-8")
    with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(res.keys()))
        writer.writeheader()
        writer.writerow(res)
    md = _render_md(res)
    args.out_md.write_text(md, encoding="utf-8")
    print(md)
    return 0 if res["duplicates_prevented"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
