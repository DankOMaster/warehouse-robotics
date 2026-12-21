#!/usr/bin/env python3
"""Predefined warehouse scenarios for Warehouse Robotics AI 2.0."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    name: str
    description: str
    robot_count: int
    algorithm: str
    sim_speed: float
    task_count: int
    low_battery_robots: int = 0
    inject_obstacle: bool = False
    trigger_estop: bool = False
    highlight: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SCENARIOS: dict[str, ScenarioSpec] = {
    "normal": ScenarioSpec(
        id="normal",
        name="Normal Warehouse Operations",
        description="Balanced fleet of 6 AMRs executing mixed-priority SKU pickup and dock deliveries with A* routing.",
        robot_count=6,
        algorithm="astar",
        sim_speed=1.0,
        task_count=6,
        highlight="Standard throughput & battery balance",
    ),
    "high_demand": ScenarioSpec(
        id="high_demand",
        name="High-Demand Order Fulfillment",
        description="Burst of 18 priority orders across all pickup shelves and outbound docks with 10 active AMRs.",
        robot_count=10,
        algorithm="congestion_astar",
        sim_speed=2.0,
        task_count=18,
        highlight="Priority queue & fleet utilization stress",
    ),
    "low_battery": ScenarioSpec(
        id="low_battery",
        name="Low-Battery Fleet Scenario",
        description="Half the fleet drops below charge threshold to test automatic charging dispatch, station queues, and battery-aware task assignment.",
        robot_count=8,
        algorithm="astar",
        sim_speed=2.0,
        task_count=8,
        low_battery_robots=4,
        highlight="Auto-charging & charger queue management",
    ),
    "congested": ScenarioSpec(
        id="congested",
        name="Congested Warehouse Scenario",
        description="12 AMRs converge through the narrow central aisles, exercising congestion-aware A* routing and deadlock recovery.",
        robot_count=12,
        algorithm="congestion_astar",
        sim_speed=2.0,
        task_count=14,
        highlight="Congestion heatmaps & wait-for cycle breaking",
    ),
    "dynamic_obstacle": ScenarioSpec(
        id="dynamic_obstacle",
        name="Dynamic Obstacle Scenario",
        description="Runtime pallet spill blocks a primary horizontal lane mid-operation, forcing automatic rerouting around the hazard.",
        robot_count=8,
        algorithm="congestion_astar",
        sim_speed=1.0,
        task_count=10,
        inject_obstacle=True,
        highlight="Live obstacle avoidance & lane rerouting",
    ),
    "emergency_stop": ScenarioSpec(
        id="emergency_stop",
        name="Emergency Stop Scenario",
        description="Active warehouse fleet immediately enters EMERGENCY_STOP hold state to verify operator safety override and recovery workflow.",
        robot_count=6,
        algorithm="astar",
        sim_speed=1.0,
        task_count=6,
        trigger_estop=True,
        highlight="Global fleet hold & safe resume",
    ),
    "multi_robot_coordination": ScenarioSpec(
        id="multi_robot_coordination",
        name="Multi-Robot Coordination Test",
        description="20-robot high-density AMR fleet operating concurrently with congestion-aware routing, charging balance, and deadlock detection.",
        robot_count=20,
        algorithm="congestion_astar",
        sim_speed=2.0,
        task_count=20,
        highlight="20-AMR fleet scaling benchmark",
    ),
}


def list_scenarios() -> list[dict[str, Any]]:
    return [s.to_dict() for s in SCENARIOS.values()]


def get_scenario(scenario_id: str) -> ScenarioSpec:
    key = scenario_id.strip().lower()
    if key not in SCENARIOS:
        raise KeyError(f"unknown scenario {scenario_id!r}; expected {list(SCENARIOS)}")
    return SCENARIOS[key]
