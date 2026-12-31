"""Global optimal task assignment (Hungarian solver), fairness metrics, and benchmarking.

Complements ``fleet_optimizer.py`` and ``task_allocator.py`` with:
- Pure-Python exact Kuhn-Munkres / Hungarian minimum-cost assignment solver
- Task aging & priority escalation to prevent starvation
- Jain fairness index for robot workload balance
- Reproducible multi-strategy comparison benchmark (greedy vs Hungarian optimal)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OptimalAssignment:
    """One matched ``(task_id, robot_id)`` pair returned by the global optimizer."""

    task_id: str
    robot_id: str
    cost: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "robot_id": self.robot_id,
            "cost": round(self.cost, 4),
            "reason": self.reason,
        }


def solve_hungarian_assignment(
    cost_matrix: list[list[float]],
    *,
    inf_threshold: float = 1e8,
) -> list[tuple[int, int]]:
    """Solve minimum-cost bipartite matching (rows=tasks, cols=robots) deterministically.

    Handles rectangular matrices by padding with dummy rows/columns of cost 0.
    Any pair whose cost is >= ``inf_threshold`` (infeasible) is omitted from the result.
    Complexity: ``O(n^3)`` where ``n = max(len(rows), len(cols))``.
    """
    n_rows = len(cost_matrix)
    if n_rows == 0:
        return []
    n_cols = len(cost_matrix[0])
    if n_cols == 0:
        return []
    n = max(n_rows, n_cols)
    # Build padded square matrix (1-indexed potentials for standard Kuhn-Munkres).
    a: list[list[float]] = [
        [
            float(cost_matrix[i][j]) if (i < n_rows and j < n_cols) else 0.0
            for j in range(n)
        ]
        for i in range(n)
    ]
    u = [0.0] * (n + 1)
    v = [0.0] * (n + 1)
    p = [0] * (n + 1)
    way = [0] * (n + 1)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    pairs: list[tuple[int, int]] = []
    for j in range(1, n + 1):
        i = p[j]
        if 1 <= i <= n_rows and 1 <= j <= n_cols:
            if cost_matrix[i - 1][j - 1] < inf_threshold:
                pairs.append((i - 1, j - 1))
    pairs.sort()
    return pairs


def compute_effective_task_priority(
    base_priority: int,
    wait_duration_s: float,
    *,
    aging_per_s: float = 0.05,
    starvation_threshold_s: float = 30.0,
) -> tuple[float, bool]:
    """Escalate task priority monotonically with wait duration to prevent starvation."""
    wait = max(0.0, float(wait_duration_s))
    starved = wait >= starvation_threshold_s
    boost = wait * max(0.0, aging_per_s)
    if starved:
        boost += 1.0
    return float(base_priority) + boost, starved


def compute_jain_fairness_index(workloads: list[float]) -> float:
    """Return Jain's fairness index in ``[0.0, 1.0]`` (1.0 = perfectly balanced)."""
    if not workloads:
        return 1.0
    vals = [max(0.0, float(w)) for w in workloads]
    s = sum(vals)
    if s == 0.0:
        return 1.0
    sq = sum(w * w for w in vals)
    return round((s * s) / (len(vals) * sq), 4)


def optimize_task_assignments(
    task_ids: list[str],
    robot_ids: list[str],
    cost_matrix: list[list[float]],
    *,
    method: str = "hungarian_optimal",
    inf_threshold: float = 1e8,
) -> list[OptimalAssignment]:
    """Assign tasks to robots using exact Hungarian or greedy matching."""
    if not task_ids or not robot_ids or not cost_matrix:
        return []
    key = method.strip().lower()
    if key in ("hungarian", "hungarian_optimal", "multi_objective"):
        pairs = solve_hungarian_assignment(cost_matrix, inf_threshold=inf_threshold)
        reason = "global minimum-cost Hungarian matching"
    else:
        # Deterministic greedy baseline (row-by-row best unused column).
        used_cols: set[int] = set()
        pairs = []
        for i in range(len(task_ids)):
            best_j = -1
            best_c = inf_threshold
            for j in range(len(robot_ids)):
                if j in used_cols:
                    continue
                c = float(cost_matrix[i][j])
                if c < best_c:
                    best_c = c
                    best_j = j
            if best_j >= 0:
                used_cols.add(best_j)
                pairs.append((i, best_j))
        reason = f"greedy sequential matching ({key})"
    return [
        OptimalAssignment(
            task_id=task_ids[i],
            robot_id=robot_ids[j],
            cost=float(cost_matrix[i][j]),
            reason=reason,
        )
        for i, j in pairs
    ]


def benchmark_assignment_strategies(
    task_ids: list[str],
    robot_ids: list[str],
    cost_matrix: list[list[float]],
) -> dict[str, Any]:
    """Compare greedy vs exact Hungarian optimal assignment on the identical matrix."""
    results: dict[str, Any] = {}
    for method in ("greedy_fcfs", "hungarian_optimal"):
        matched = optimize_task_assignments(task_ids, robot_ids, cost_matrix, method=method)
        total_cost = sum(m.cost for m in matched)
        counts = {rid: 0 for rid in robot_ids}
        for m in matched:
            counts[m.robot_id] += 1
        results[method] = {
            "assigned_count": len(matched),
            "total_cost": round(total_cost, 4),
            "avg_cost": round(total_cost / len(matched), 4) if matched else 0.0,
            "fairness_index": compute_jain_fairness_index(list(counts.values())),
            "assignments": [m.to_dict() for m in matched],
        }
    g_cost = results["greedy_fcfs"]["total_cost"]
    h_cost = results["hungarian_optimal"]["total_cost"]
    savings_pct = (
        round(((g_cost - h_cost) / g_cost) * 100.0, 2)
        if g_cost > 0.0 and math.isfinite(g_cost)
        else 0.0
    )
    return {
        "tasks": len(task_ids),
        "robots": len(robot_ids),
        "strategies": results,
        "hungarian_cost_savings_pct": savings_pct,
    }
