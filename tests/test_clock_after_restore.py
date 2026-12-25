#!/usr/bin/env python3
"""The simulator clock continues after a restart instead of starting at 0 (audit finding PY-09)."""
from __future__ import annotations

import unittest

from tests.test_warehouse_ai2 import _build_stack
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.state_io import coordinator_from_dict, coordinator_to_dict


class ClockAfterRestoreTests(unittest.TestCase):
    def test_a_step_that_logs_nothing_still_moves_the_clock(self) -> None:
        _, service, _, twin = _build_stack(1)
        twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1")
        coord = service.coordinator
        coord.advance_to("amr_01", coord.routes["amr_01"][1], t=100.0)
        self.assertEqual(coord.last_t, 100.0)

    def test_the_clock_never_runs_backwards(self) -> None:
        _, service, _, _ = _build_stack(1)
        service.coordinator.record_event(50.0, "x")
        service.coordinator.assign_pending(10.0)
        self.assertEqual(service.coordinator.last_t, 50.0)

    def test_a_restored_simulation_continues_at_the_saved_time(self) -> None:
        facility, service, _, _ = _build_stack(1)
        service.coordinator.record_event(100.0, "x")
        restored = coordinator_from_dict(facility, coordinator_to_dict(service.coordinator))
        self.assertEqual(restored.last_t, 100.0)
        self.assertEqual(LiveSimController(restored).simulator.time, 100.0)

    def test_a_state_file_without_a_clock_still_loads(self) -> None:
        facility, service, _, _ = _build_stack(1)
        data = coordinator_to_dict(service.coordinator)
        data.pop("last_t", None)
        self.assertEqual(coordinator_from_dict(facility, data).last_t, 0.0)


if __name__ == "__main__":
    unittest.main()
