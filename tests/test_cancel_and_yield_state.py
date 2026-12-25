#!/usr/bin/env python3
"""Order and robot state after an operator cancels work or a deadlock is resolved.

Regression tests for audit findings PY-01 (a cancelled order was dispatched later) and
PY-05 (a robot on its way to a charger was sent to a siding and never came back).
"""
from __future__ import annotations

import unittest

from tests.test_warehouse_ai2 import _build_stack
from valtoryn_facility.coordinator import OrderState


def _customer_order(twin, items: int):
    return twin.create_customer_order(
        {"customer_name": "Test", "dropoff_node": "drop_1",
         "items": [{"sku": "SKU-101"} for _ in range(items)]}
    )


class CancelledWorkStaysCancelledTests(unittest.TestCase):
    def test_cleared_tasks_are_never_dispatched(self) -> None:
        _, service, sim, twin = _build_stack(1)
        service.coordinator.pause_robot("amr_01")  # it takes the first task and does not move: the rest queue
        twin.generate_tasks(4)
        queued = [o for o in service.coordinator.orders if o.state is OrderState.PENDING]
        self.assertGreaterEqual(len(queued), 2)
        self.assertEqual(twin.clear_pending_tasks(), {"cancelled": len(queued)})
        service.coordinator.resume_robot("amr_01")
        for _ in range(1200):
            sim.step_once()
        self.assertEqual({o.state for o in queued}, {OrderState.CANCELLED})

    def test_queued_lines_of_a_cancelled_customer_order_are_never_dispatched(self) -> None:
        _, service, sim, twin = _build_stack(1)
        coord = service.coordinator
        coord.pause_robot("amr_01")
        coid = _customer_order(twin, 3)["customer_order_id"]
        queued = [o for o in coord.orders if o.state is OrderState.PENDING]
        self.assertGreaterEqual(len(queued), 2)
        twin.cancel_customer_order(coid)
        coord.resume_robot("amr_01")
        for _ in range(1200):
            sim.step_once()
        self.assertEqual({o.state for o in queued}, {OrderState.CANCELLED})

    def test_a_started_line_of_a_cancelled_customer_order_shows_its_real_state(self) -> None:
        _, service, sim, twin = _build_stack(2)
        coord = service.coordinator
        coord.pause_robot("amr_02")  # the second line has to wait
        coid = _customer_order(twin, 2)["customer_order_id"]
        self.assertEqual(sorted(o.state.name for o in coord.orders), ["IN_PROGRESS", "PENDING"])
        started = next(o for o in coord.orders if o.state is OrderState.IN_PROGRESS)
        cancelled = twin.cancel_customer_order(coid)
        self.assertEqual(cancelled["status"], "CANCELLED")
        self.assertEqual(sorted(i["status"] for i in cancelled["items"]), ["CANCELLED", "IN_PROGRESS"])
        for _ in range(2400):
            sim.step_once()
            if started.state is OrderState.COMPLETED:
                break
        twin.oms.sync_with_tasks({o.order_id: o.state.value for o in coord.orders}, sim.clock())
        order = twin.oms.orders[coid]
        self.assertEqual(order.status, "CANCELLED")
        self.assertEqual(sorted(i.status for i in order.items), ["CANCELLED", "COMPLETED"])

    def test_cancelling_a_fulfilled_customer_order_does_not_rewrite_it(self) -> None:
        _, service, sim, twin = _build_stack(1)
        coid = _customer_order(twin, 1)["customer_order_id"]
        for order in service.coordinator.orders:
            order.state = OrderState.COMPLETED
        twin.oms.sync_with_tasks({o.order_id: "COMPLETED" for o in service.coordinator.orders}, sim.clock())
        self.assertEqual(twin.cancel_customer_order(coid)["status"], "FULFILLED")


class YieldSelectionTests(unittest.TestCase):
    def _charging(self):
        _, service, _, _ = _build_stack(2)
        coord = service.coordinator
        robot = coord.robots["amr_01"]
        robot.at_node = "pick_1"
        robot.battery = coord.charge_threshold / 2
        self.assertTrue(coord.maybe_send_to_charge("amr_01", 0.0))
        return coord

    def test_a_robot_on_its_way_to_a_charger_is_not_sent_to_a_siding(self) -> None:
        coord = self._charging()
        route = coord.routes["amr_01"]
        self.assertGreater(len(route), 1)
        self.assertIsNone(coord.yield_to_siding("amr_01", t=1.0))
        self.assertEqual(coord.routes["amr_01"], route)
        self.assertNotIn("amr_01", coord.yield_tasks)

    def test_a_paused_robot_is_not_sent_to_a_siding(self) -> None:
        _, service, _, _ = _build_stack(2)
        coord = service.coordinator
        coord.pause_robot("amr_01", t=0.0)
        self.assertIsNone(coord.yield_to_siding("amr_01", t=1.0))
        self.assertNotIn("amr_01", coord.yield_tasks)


if __name__ == "__main__":
    unittest.main()
