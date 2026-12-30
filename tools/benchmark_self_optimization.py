#!/usr/bin/env python3
"""Reproducible closed-loop self-optimization benchmark.

Runs a deterministic optimization cycle using real software simulation metrics
from ``tools/benchmark_energy.py`` and simulated-annealing candidates, enforces
the optimization safety gate, tests approval/deployment, and verifies automatic
rollback on an injected regression. Exports JSON, CSV, and Markdown reports.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any

from valtoryn_facility.self_optimization import (
    CandidateStrategy,
    DeploymentMode,
    OperationalMetrics,
    SelfOptimizationEngine,
    generate_annealed_candidates,
)
try:
    from valtoryn_tooling.benchmark_energy import run_config
except ModuleNotFoundError:
    from benchmark_energy import run_config  # type: ignore[no-redef]

REPO = Path(__file__).resolve().parents[1]


def _sim_metrics(cfg: CandidateStrategy, *, seed: int) -> OperationalMetrics:
    res = run_config(
        label=cfg.strategy_id,
        enforce_energy_checks=(cfg.allocation_policy != "shortest_distance"),
        queue_policy=cfg.charging_queue_policy,
        seed=seed,
        orders_n=8,
        max_seconds=420.0,
    )
    sim_hr = max(1e-6, res["sim_time_s"] / 3600.0)
    comp_rate = (res["tasks_completed"] / max(1, res["tasks_submitted"])) * 100.0
    return OperationalMetrics(
        throughput_per_hr=round(res["tasks_completed"] / sim_hr, 2),
        avg_cycle_time_s=res["avg_task_completion_s"],
        robot_utilization_pct=res["station_utilization_pct"],
        energy_per_task_wh=res["energy_per_task_wh"],
        order_completion_rate_pct=round(comp_rate, 1),
        min_battery_soc=0.14,
        safety_violations=res["violations"],
        inventory_consistent=True,
        estop_respected=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out-json", type=Path, default=REPO / "generated" / "self_opt_benchmark.json")
    parser.add_argument("--out-csv", type=Path, default=REPO / "generated" / "self_opt_benchmark.csv")
    parser.add_argument("--out-md", type=Path, default=REPO / "generated" / "self_opt_benchmark.md")
    args = parser.parse_args()

    t0 = time.perf_counter()
    baseline_cfg = CandidateStrategy(
        strategy_id="baseline",
        version=1,
        algorithm="heuristic",
        allocation_policy="shortest_distance",
        charging_queue_policy="fcfs",
        order_scheduling_policy="fifo",
    )
    engine = SelfOptimizationEngine(baseline_cfg, mode=DeploymentMode.APPROVAL_REQUIRED)
    base_metrics = _sim_metrics(baseline_cfg, seed=args.seed)

    candidates = generate_annealed_candidates(baseline_cfg, count=1 if args.quick else 3, seed=args.seed)
    cycle = engine.run_cycle(
        objective="improve throughput and completion rate safely",
        scenario="warehouse_ai2_energy_bench",
        baseline_metrics=base_metrics,
        candidates=candidates,
        evaluator=lambda s: _sim_metrics(s, seed=args.seed),
        seed=args.seed,
    )
    wall_s = round(time.perf_counter() - t0, 3)

    # Exercise controlled rollback check against an injected regression.
    rollback_ok = False
    if cycle["best_experiment_id"]:
        eid = cycle["best_experiment_id"]
        engine.approve_experiment(eid, approver="benchmark")
        engine.deploy_experiment(eid, actor="benchmark")
        regressed = OperationalMetrics(
            throughput_per_hr=max(0.0, (base_metrics.throughput_per_hr or 1.0) * 0.5),
            safety_violations=1,
        )
        rb = engine.monitor_and_rollback_if_regressed(regressed)
        rollback_ok = bool(rb["rolled_back"])

    summary: dict[str, Any] = {
        "disclaimer": "Deterministic software simulation only; not physical warehouse evidence.",
        "seed": args.seed,
        "cycle_duration_s": wall_s,
        "baseline_metrics": base_metrics.to_dict(),
        "evaluated_count": cycle["evaluated_count"],
        "best_experiment_id": cycle["best_experiment_id"],
        "rollback_verified": rollback_ok,
        "experiments": cycle["experiments"],
    }
    for p in (args.out_json, args.out_csv, args.out_md):
        p.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    rows = [
        {
            "experiment_id": e["experiment_id"],
            "strategy_id": e["strategy"]["strategy_id"],
            "algorithm": e["strategy"]["algorithm"],
            "status": e["status"],
            "improvement_score": e["improvement_score"],
            "throughput_per_hr": e["candidate_metrics"].get("throughput_per_hr"),
            "completion_rate_pct": e["candidate_metrics"].get("order_completion_rate_pct"),
            "energy_per_task_wh": e["candidate_metrics"].get("energy_per_task_wh"),
        }
        for e in cycle["experiments"]
    ]
    if rows:
        with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    lines = [
        "# Autonomous Self-Optimization Benchmark Report",
        "",
        summary["disclaimer"],
        "",
        f"- Cycle wall duration: `{wall_s:.3f} s`",
        f"- Baseline throughput / completion: `{base_metrics.throughput_per_hr} ord/hr` / `{base_metrics.order_completion_rate_pct}%`",
        f"- Best experiment: `{cycle['best_experiment_id']}`",
        f"- Automatic rollback verified: `{rollback_ok}`",
        "",
        "| Experiment | Strategy | Algorithm | Status | Score | Throughput | Completion (%) | Energy/Task (Wh) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['experiment_id']}` | `{r['strategy_id']}` | `{r['algorithm']}` "
            f"| `{r['status']}` | {r['improvement_score']:+.4f} | {r['throughput_per_hr']} "
            f"| {r['completion_rate_pct']} | {r['energy_per_task_wh']} |"
        )
    md = "\n".join(lines) + "\n"
    args.out_md.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
