"""Service facade for order batching, Hungarian global assignment, and strategy benchmarks."""
from __future__ import annotations

from typing import Any

from .api_common import ApiError
from .assignment_optimizer import benchmark_assignment_strategies, optimize_task_assignments
from .fleet_optimizer import CANONICAL_STRATEGIES, STRATEGY_ALIASES
from .order_batching import BatchPolicyConfig, BatchTask, plan_order_batches, policy_to_dict


def list_allocation_strategies(service: Any) -> dict[str, Any]:
    return {
        "canonical": list(CANONICAL_STRATEGIES) + ["hungarian_optimal", "greedy_fcfs"],
        "aliases": dict(STRATEGY_ALIASES),
    }


def create_order_batches(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    raw_tasks = body.get("tasks")
    if not isinstance(raw_tasks, list):
        raise ApiError(400, "INVALID_REQUEST", "'tasks' must be a list")
    raw_policy = body.get("policy") or {}
    if not isinstance(raw_policy, dict):
        raise ApiError(400, "INVALID_REQUEST", "'policy' must be an object")
    try:
        raw_max_payload = raw_policy.get("max_payload_kg", 100.0)
        if isinstance(raw_max_payload, bool):
            raise ValueError("max_payload_kg must be a number, not bool")
        policy = BatchPolicyConfig(
            max_batch_size=int(raw_policy.get("max_batch_size", 3)),
            max_payload_kg=float(raw_max_payload),
            max_pickup_radius_m=float(raw_policy.get("max_pickup_radius_m", 12.0)),
            max_dropoff_radius_m=float(raw_policy.get("max_dropoff_radius_m", 15.0)),
            urgent_priority_threshold=int(raw_policy.get("urgent_priority_threshold", 4)),
            allow_mixed_capabilities=bool(raw_policy.get("allow_mixed_capabilities", False)),
        )
        tasks = []
        for item in raw_tasks:
            if not isinstance(item, dict):
                raise ValueError("each task must be an object")
            raw_payload = item.get("payload_kg", 0.0)
            if isinstance(raw_payload, bool):
                raise ValueError("payload_kg must be a number, not bool")
            tasks.append(
                BatchTask(
                    task_id=str(item["task_id"]),
                    pickup_node=str(item["pickup_node"]),
                    dropoff_node=str(item["dropoff_node"]),
                    payload_kg=float(raw_payload),
                    priority=int(item.get("priority", 1)),
                    required_capabilities=tuple(
                        item.get("required_capabilities", ("navigation.autonomous", "traffic.route_following"))
                    ),
                    deadline_t=None if item.get("deadline_t") is None else float(item["deadline_t"]),
                    created_at=float(item.get("created_at", 0.0)),
                    pickup_xy=(float(item.get("pickup_x", 0.0)), float(item.get("pickup_y", 0.0))),
                    dropoff_xy=(float(item.get("dropoff_x", 0.0)), float(item.get("dropoff_y", 0.0))),
                )
            )
    except (KeyError, OverflowError, TypeError, ValueError) as exc:
        raise ApiError(400, "INVALID_REQUEST", f"invalid batch request: {exc}") from exc

    plan = plan_order_batches(tasks, policy)
    return {
        "policy": policy_to_dict(policy),
        "batch_count": len(plan.batches),
        "batches": [b.to_dict() for b in plan.batches],
        "unbatchable_count": len(plan.unbatchable),
        "unbatchable": [u.to_dict() for u in plan.unbatchable],
    }


def optimize_allocation(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    task_ids = body.get("task_ids")
    robot_ids = body.get("robot_ids")
    cost_matrix = body.get("cost_matrix")
    method = str(body.get("method", "hungarian_optimal"))
    if not isinstance(task_ids, list) or not isinstance(robot_ids, list) or not isinstance(cost_matrix, list):
        raise ApiError(400, "INVALID_REQUEST", "'task_ids', 'robot_ids', and 'cost_matrix' must be lists")
    if len(cost_matrix) != len(task_ids) or any(len(row) != len(robot_ids) for row in cost_matrix):
        raise ApiError(400, "INVALID_REQUEST", "cost_matrix dimensions must match task_ids x robot_ids")
    assignments = optimize_task_assignments(
        [str(t) for t in task_ids],
        [str(r) for r in robot_ids],
        [[float(c) for c in row] for row in cost_matrix],
        method=method,
    )
    return {
        "method": method,
        "assigned_count": len(assignments),
        "total_cost": round(sum(a.cost for a in assignments), 4),
        "assignments": [a.to_dict() for a in assignments],
    }


def run_allocation_benchmark(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    task_ids = body.get("task_ids")
    robot_ids = body.get("robot_ids")
    cost_matrix = body.get("cost_matrix")
    if not isinstance(task_ids, list) or not isinstance(robot_ids, list) or not isinstance(cost_matrix, list):
        raise ApiError(400, "INVALID_REQUEST", "'task_ids', 'robot_ids', and 'cost_matrix' must be lists")
    if len(cost_matrix) != len(task_ids) or any(len(row) != len(robot_ids) for row in cost_matrix):
        raise ApiError(400, "INVALID_REQUEST", "cost_matrix dimensions must match task_ids x robot_ids")
    return benchmark_assignment_strategies(
        [str(t) for t in task_ids],
        [str(r) for r in robot_ids],
        [[float(c) for c in row] for row in cost_matrix],
    )
