#!/usr/bin/env python3
"""Unified 3D fleet view runtime engine.

Wraps the repository's existing ``FleetCoordinator``, ``LiveSimController``,
and ``OrderService`` with modular Warehouse 2.0 subsystems:
  - Multi-algorithm pathfinding (A*, Dijkstra, Congestion-Aware A*)
  - Dynamic obstacle injection & rerouting telemetry
  - Inventory and barcode pickup/delivery verification
  - 12-state AMR lifecycle tracking & energy/load physics (software-simulated)
  - 20+ robot dynamic fleet scaling (add/remove/estop/auto-assign)
  - 7 predefined operational scenarios
  - Rule-based warehouse command assistant


**Module layout (roadmap step 4.3).** This module is the stable import point. The code now lives in
``twin_core`` (state, constants and small accessors), ``twin_tick``, ``twin_routing``, ``twin_fleet``,
``twin_tasks``, ``twin_orders``, ``twin_scenarios``, ``twin_state`` and ``twin_operations``;
``TwinEngine`` below is the core with the eight mixins mixed in.
Patch a name in the module that uses it, not here.
"""
from __future__ import annotations

from .twin_core import (  # noqa: F401
    BATTERY_CAPACITY_WH,
    DEFAULT_ROBOT_CAPS,
    ENERGY_WH_PER_M_EMPTY,
    ENERGY_WH_PER_M_LOADED,
    ENERGY_WH_PER_S_IDLE,
    NEAR_MISS_DIST_M,
    TwinEngineBase,
)
from .twin_fleet import FleetMixin
from .twin_operations import OperationsMixin
from .twin_orders import CustomerOrderMixin
from .twin_routing import RoutingMixin
from .twin_scenarios import ScenarioMixin
from .twin_state import StateMixin
from .twin_tasks import TaskMixin
from .twin_tick import TickMixin

__all__ = [
    "BATTERY_CAPACITY_WH",
    "DEFAULT_ROBOT_CAPS",
    "ENERGY_WH_PER_M_EMPTY",
    "ENERGY_WH_PER_M_LOADED",
    "ENERGY_WH_PER_S_IDLE",
    "NEAR_MISS_DIST_M",
    "TwinEngine",
]


class TwinEngine(
    TickMixin,
    RoutingMixin,
    FleetMixin,
    TaskMixin,
    CustomerOrderMixin,
    ScenarioMixin,
    StateMixin,
    OperationsMixin,
    TwinEngineBase,
):
    """Thread-safe 3D fleet view overlay attached to ``OrderService``."""
