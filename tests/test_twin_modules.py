#!/usr/bin/env python3
"""``twin_engine.py`` is a facade over the modules it was split into (roadmap step 4.3).

``TwinEngine`` was one 1,500-line class. The API handlers, the assistant and the tests use it
through ``service.twin``, so its public surface and its composition are pinned here.
"""
from __future__ import annotations

import inspect
import unittest

from valtoryn_facility import (
    twin_core,
    twin_engine,
    twin_fleet,
    twin_operations,
    twin_orders,
    twin_routing,
    twin_scenarios,
    twin_state,
    twin_tasks,
    twin_tick,
)
from valtoryn_facility.twin_engine import TwinEngine

CONSTANTS = (
    "BATTERY_CAPACITY_WH", "DEFAULT_ROBOT_CAPS", "ENERGY_WH_PER_M_EMPTY", "ENERGY_WH_PER_M_LOADED",
    "ENERGY_WH_PER_S_IDLE", "NEAR_MISS_DIST_M",
)
PUBLIC_API = (
    "on_tick", "v2_state", "v2_analytics", "export_analytics_csv", "create_v2_task", "generate_tasks",
    "clear_pending_tasks", "add_v2_robot", "remove_v2_robot", "trigger_estop", "release_estop", "set_robot_estop",
    "add_obstacle", "remove_obstacle", "set_routing_algorithm", "compare_routes", "reset_simulation", "run_scenario",
    "run_custom_scenario", "save_snapshot", "restore_snapshot", "reassign_stalled_tasks", "maintenance_snapshot",
    "start_robot_maintenance", "complete_robot_maintenance", "optimization_report", "apply_priority_optimization",
    "create_customer_order", "cancel_customer_order", "retry_customer_order", "edge_congestion_map", "node_congestion_map",
)


class FacadeTests(unittest.TestCase):
    def test_the_constants_other_code_uses_are_importable_from_the_facade(self):
        for name in CONSTANTS:
            self.assertIs(getattr(twin_engine, name), getattr(twin_core, name), name)

    def test_the_class_is_the_core_with_eight_mixins(self):
        names = [c.__name__ for c in TwinEngine.__mro__]
        self.assertEqual(
            names[:10],
            ["TwinEngine", "TickMixin", "RoutingMixin", "FleetMixin", "TaskMixin", "CustomerOrderMixin",
             "ScenarioMixin", "StateMixin", "OperationsMixin", "TwinEngineBase"],
        )
        self.assertEqual(TwinEngine.__module__, "valtoryn_facility.twin_engine")

    def test_the_public_api_is_all_there(self):
        for name in PUBLIC_API:
            self.assertTrue(callable(getattr(TwinEngine, name, None)), name)

    def test_each_method_is_defined_in_exactly_one_module(self):
        seen: dict[str, str] = {}
        for module in (twin_core, twin_tick, twin_routing, twin_fleet, twin_tasks, twin_orders, twin_scenarios,
                       twin_state, twin_operations):
            for cls in vars(module).values():
                if inspect.isclass(cls) and cls.__module__ == module.__name__:
                    for name, member in vars(cls).items():
                        if inspect.isfunction(member):
                            self.assertNotIn(name, seen, f"{name} is defined in {seen.get(name)} and {module.__name__}")
                            seen[name] = module.__name__
        self.assertEqual(len(seen), 45)  # 45 functions; the 46th member of the old class is the `facility` property
        self.assertIsInstance(vars(twin_core.TwinEngineBase)["facility"], property)

    def test_no_section_banners_are_left_in_the_twin_modules(self):
        import re
        from pathlib import Path

        banner = re.compile(r"^\s*# -{3,}.*-{3,}\s*$")
        for module in (twin_engine, twin_core, twin_tick, twin_routing, twin_fleet, twin_tasks, twin_orders,
                       twin_scenarios, twin_state, twin_operations):
            lines = Path(module.__file__).read_text(encoding="utf-8").splitlines()
            self.assertEqual([l for l in lines if banner.match(l)], [], module.__name__)


if __name__ == "__main__":
    unittest.main()
