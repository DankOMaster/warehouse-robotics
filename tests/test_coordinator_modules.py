#!/usr/bin/env python3
"""``coordinator.py`` is a facade over the modules it was split into (roadmap step 4.2).

``FleetCoordinator`` was one 1,900-line class. Everything that imports from
``valtoryn_facility.coordinator`` must keep working, and ``state_io`` and ``sim`` reach into
the coordinator's private fields, so the facade's contract and the state they rely on are
pinned here.
"""
from __future__ import annotations

import inspect
import unittest

from valtoryn_facility import (
    coordinator,
    coordinator_charging,
    coordinator_core,
    coordinator_deadlocks,
    coordinator_execution,
    coordinator_health,
    coordinator_models,
    coordinator_orders,
    coordinator_reassignment,
    coordinator_recovery,
    coordinator_traffic,
    fleet_analytics,
)
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.facility_model import load_facility
from valtoryn_tooling.run_fleet_sim import build_fleet

IMPORTED_BY_OTHER_CODE = {
    "ChargeTask", "FleetCoordinator", "IdempotencyConflict", "Order", "OrderState", "RobotHold", "RobotState",
}
# Fields that state_io and sim read and write directly.
PRIVATE_STATE = ("_active", "_pending", "_by_key", "_by_id", "_offline_completions")


class FacadeTests(unittest.TestCase):
    def test_every_name_other_code_imports_is_still_importable(self):
        for name in IMPORTED_BY_OTHER_CODE:
            self.assertTrue(hasattr(coordinator, name), name)
        self.assertEqual(IMPORTED_BY_OTHER_CODE - set(coordinator.__all__) - {"RobotState"}, set())

    def test_the_records_are_defined_in_the_models_module(self):
        for name in ("Order", "OrderState", "ChargeTask", "RobotHold", "ProgressReport", "IdempotencyConflict"):
            self.assertIs(getattr(coordinator, name), getattr(coordinator_models, name))

    def test_the_class_is_the_core_with_nine_mixins(self):
        names = [c.__name__ for c in FleetCoordinator.__mro__]
        self.assertEqual(
            names[:11],
            ["FleetCoordinator", "ReassignmentMixin", "RecoveryMixin", "HealthMixin", "ExecutionMixin",
             "OrderFlowMixin", "DeadlockMixin", "TrafficMixin", "ChargingMixin",
             "AnalyticsMixin", "FleetCoordinatorBase"],
        )
        self.assertEqual(FleetCoordinator.__module__, "valtoryn_facility.coordinator")

    def test_it_has_the_expected_methods_after_charging_integration(self):
        methods = [n for n, f in inspect.getmembers(FleetCoordinator, callable) if not n.startswith("__")]
        self.assertEqual(len(methods), 108)

    def test_each_method_is_defined_in_exactly_one_module(self):
        seen: dict[str, str] = {}
        for module in (coordinator_core, coordinator_orders, coordinator_execution, coordinator_health,
                       coordinator_charging, coordinator_traffic, coordinator_deadlocks,
                       coordinator_reassignment, coordinator_recovery, fleet_analytics):
            for cls in vars(module).values():
                if inspect.isclass(cls) and cls.__module__ == module.__name__:
                    for name, member in vars(cls).items():
                        if inspect.isfunction(member):
                            self.assertNotIn(name, seen, f"{name} is defined in {seen.get(name)} and {module.__name__}")
                            seen[name] = module.__name__
        self.assertEqual(len(seen), 109)  # the 108 above plus __init__


class StateTests(unittest.TestCase):
    def test_the_private_fields_state_io_and_sim_use_exist_after_construction(self):
        coord = FleetCoordinator(load_facility(), build_fleet())
        for name in PRIVATE_STATE:
            self.assertTrue(hasattr(coord, name), name)

    def test_the_event_log_is_still_a_bounded_ring_buffer(self):
        coord = FleetCoordinator(load_facility(), build_fleet())
        self.assertEqual(FleetCoordinator.MAX_EVENTS, 10_000)
        for i in range(FleetCoordinator.MAX_EVENTS + 25):
            coord.record_event(float(i), f"e{i}")
        self.assertEqual(len(coord.events), FleetCoordinator.MAX_EVENTS)
        self.assertTrue(coord.events[-1].endswith(f"e{FleetCoordinator.MAX_EVENTS + 24}"))


if __name__ == "__main__":
    unittest.main()
