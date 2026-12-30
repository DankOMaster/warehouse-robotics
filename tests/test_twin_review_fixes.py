#!/usr/bin/env python3
"""Regression tests for the defects found in the review of #208 (3D fleet view).

One test per finding, each written to fail on the behaviour that was reviewed:
operator pauses undone by the simulation tick, the assistant calling methods that do
not exist, orders left running for a removed robot, obstacle sync wiping foreign
blocks, maintenance and e-stop state corrupting availability, bad input turning into
a 500, orphan tasks from a rejected customer order, and the twin missing from the wheel.
"""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from tests.test_warehouse_ai2 import _build_stack
from tools.build_packages import verify_facility_data
from valtoryn_facility.api import API_PREFIX, make_server
from valtoryn_facility.coordinator import OrderState


def start_order(service, sim, twin, steps: int = 3) -> str:
    """Put one robot on a route and return its id."""
    twin.create_v2_task(pickup_node="pick_1", dropoff_node="drop_1", priority=2)
    for _ in range(steps):
        sim.step_once()
    coord = sim.coordinator
    moving = [rid for rid in coord.routes if rid in coord.route_edges]
    assert moving, "no robot received a route"
    return moving[0]


class SimulationPauseTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator

    def test_an_operator_pause_survives_the_tick_when_there_are_no_obstacles(self):
        rid = start_order(self.service, self.sim, self.twin)
        self.coord.pause_robot(rid)  # what POST /robots/{id}/pause and VDA startPause do
        for _ in range(5):
            self.sim.step_once()
        self.assertIn(rid, self.coord.paused)

    def test_the_obstacle_hold_releases_only_the_robots_it_paused(self):
        rid = start_order(self.service, self.sim, self.twin)
        next_edge = self.coord.route_edges[rid][self.coord.route_index.get(rid, 0)]
        self.sim._hold_robots_before_blocked_edges({next_edge}, self.twin)
        self.assertIn(rid, self.coord.paused)
        self.assertIn(rid, self.sim._obstacle_paused)
        self.sim._hold_robots_before_blocked_edges(set(), self.twin)
        self.assertNotIn(rid, self.coord.paused)
        self.assertNotIn(rid, self.sim._obstacle_paused)

    def test_clearing_an_obstacle_does_not_resume_an_operator_paused_robot(self):
        rid = start_order(self.service, self.sim, self.twin)
        self.coord.pause_robot(rid)
        next_edge = self.coord.route_edges[rid][self.coord.route_index.get(rid, 0)]
        self.sim._hold_robots_before_blocked_edges({next_edge}, self.twin)
        self.assertNotIn(rid, self.sim._obstacle_paused)  # not this block's pause
        self.sim._hold_robots_before_blocked_edges(set(), self.twin)
        self.assertIn(rid, self.coord.paused)

    def test_an_estop_that_arrives_while_held_keeps_the_robot_stopped(self):
        rid = start_order(self.service, self.sim, self.twin)
        next_edge = self.coord.route_edges[rid][self.coord.route_index.get(rid, 0)]
        self.sim._hold_robots_before_blocked_edges({next_edge}, self.twin)
        self.twin.trigger_estop("test")
        self.sim._hold_robots_before_blocked_edges(set(), self.twin)
        self.assertIn(rid, self.coord.paused)


class AssistantTests(unittest.TestCase):
    def setUp(self):
        _, self.service, self.sim, self.twin = _build_stack(3)

    def test_pause_resume_and_reset_intents_run(self):
        for prompt, intent in (("pause", "sim_pause"), ("resume", "sim_resume"), ("reset sim", "sim_reset")):
            with self.subTest(prompt=prompt):
                result = self.twin.assistant.handle(prompt)
                self.assertTrue(result["ok"])
                self.assertEqual(result["intent"], intent)

    def test_pause_actually_pauses_the_simulation(self):
        self.twin.assistant.handle("pause")
        self.assertFalse(self.sim.running)
        self.twin.assistant.handle("resume")
        self.assertTrue(self.sim.running)


class RobotRemovalTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator

    def test_removing_a_busy_robot_cancels_its_order_instead_of_orphaning_it(self):
        rid = start_order(self.service, self.sim, self.twin)
        order = self.coord.active_order(rid)
        self.assertIs(order.state, OrderState.IN_PROGRESS)
        self.twin.remove_v2_robot(rid)
        self.assertIs(order.state, OrderState.CANCELLED)
        self.assertIsNone(self.coord.active_order(rid))
        for table in (self.coord.progress, self.coord.yield_tasks, self.coord.routes):
            self.assertNotIn(rid, table)
        self.assertNotIn(rid, self.coord.robots)

    def test_an_unnamed_removal_never_picks_a_busy_robot(self):
        # No idle robot: two are executing tasks, the third is in maintenance.
        picks, drops = self.twin._pick_and_drop_nodes()
        first, second, third = sorted(self.coord.robots)
        self.twin.create_v2_task(pickup_node=picks[0], dropoff_node=drops[0], robot_id=first)
        self.twin.create_v2_task(pickup_node=picks[2], dropoff_node=drops[2], robot_id=third)
        self.twin.start_robot_maintenance(second)
        for _ in range(3):
            self.sim.step_once()
        self.assertIsNotNone(self.coord.active_order(first))
        self.assertIsNotNone(self.coord.active_order(third))
        with self.assertRaises(ValueError):
            self.twin.remove_v2_robot(None)
        self.assertEqual(len(self.coord.robots), 3)
        self.assertIsNotNone(self.coord.active_order(first))

    def test_an_idle_robot_is_removed_when_none_is_named(self):
        removed = self.twin.remove_v2_robot(None)
        self.assertNotIn(removed["removed"], self.coord.robots)


class ObstacleSyncTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator
        self.node = sorted(self.facility.nodes)[0]
        self.edge = sorted(self.facility.edges)[0]

    def test_syncing_obstacles_keeps_blocks_that_came_from_elsewhere(self):
        self.coord.dynamic_blocked_nodes[self.node] = "external block"
        added = self.twin.add_obstacle({"edge_ids": [self.edge]})
        self.assertEqual(self.coord.dynamic_blocked_nodes.get(self.node), "external block")
        self.assertIn(self.edge, self.coord.dynamic_blocked_edges)
        self.twin.remove_obstacle(added["obstacle_id"])
        self.assertEqual(self.coord.dynamic_blocked_nodes.get(self.node), "external block")
        self.assertNotIn(self.edge, self.coord.dynamic_blocked_edges)

    def test_an_external_block_on_the_same_key_is_restored_not_deleted(self):
        self.coord.dynamic_blocked_edges[self.edge] = "external block"
        added = self.twin.add_obstacle({"edge_ids": [self.edge]})
        self.assertNotEqual(self.coord.dynamic_blocked_edges[self.edge], "external block")
        self.twin.remove_obstacle(added["obstacle_id"])
        self.assertEqual(self.coord.dynamic_blocked_edges.get(self.edge), "external block")


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator

    def test_a_busy_robot_keeps_its_order_and_is_never_handed_a_second_one(self):
        rid = start_order(self.service, self.sim, self.twin)
        order = self.coord.active_order(rid)
        self.twin.start_robot_maintenance(rid)
        self.assertIn(rid, self.coord.paused)
        self.twin.create_v2_task(pickup_node="pick_2", dropoff_node="drop_2", priority=3)
        self.twin.complete_robot_maintenance(rid)
        self.assertNotIn(rid, self.coord.paused)  # resumes the order it was holding
        self.assertIs(self.coord.active_order(rid), order)
        self.assertFalse(self.coord.robots[rid].available)  # still busy, so not assignable
        for _ in range(5):
            self.sim.step_once()
        active = [o for o in self.coord.orders if o.robot_id == rid and o.state is OrderState.IN_PROGRESS]
        self.assertEqual(active, [order])

    def test_an_idle_robot_returns_to_service_after_maintenance(self):
        rid = sorted(self.coord.robots)[0]
        self.twin.start_robot_maintenance(rid)
        self.assertFalse(self.coord.robots[rid].available)
        self.twin.complete_robot_maintenance(rid)
        self.assertTrue(self.coord.robots[rid].available)
        self.assertNotIn(rid, self.coord.paused)

    def test_an_estop_during_maintenance_still_holds_the_robot_afterwards(self):
        rid = sorted(self.coord.robots)[0]
        self.twin.start_robot_maintenance(rid)
        self.twin.trigger_estop("test")
        self.twin.complete_robot_maintenance(rid)
        self.assertIn(rid, self.coord.paused)


class EstopConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator

    def test_a_robot_added_during_a_global_estop_is_stopped(self):
        self.twin.trigger_estop("test")
        added = self.twin.add_v2_robot()
        self.assertIn(added["robot_id"], self.coord.paused)
        self.assertIn(added["robot_id"], self.twin.robot_estops)
        self.twin.release_estop()
        self.assertNotIn(added["robot_id"], self.coord.paused)

    def test_releasing_an_estop_keeps_a_pause_that_was_there_before_it(self):
        rid = sorted(self.coord.robots)[0]
        self.coord.pause_robot(rid)
        self.twin.trigger_estop("test")
        self.twin.release_estop()
        self.assertIn(rid, self.coord.paused)
        other = sorted(self.coord.robots)[1]
        self.assertNotIn(other, self.coord.paused)

    def test_a_per_robot_release_does_nothing_while_the_global_estop_is_active(self):
        rid = sorted(self.coord.robots)[0]
        self.twin.trigger_estop("test")
        result = self.twin.set_robot_estop(rid, False)
        self.assertTrue(result["estop"])
        self.assertIn(rid, self.coord.paused)
        self.assertTrue(self.twin.global_estop)

    def test_a_per_robot_estop_still_engages_and_clears_normally(self):
        rid = sorted(self.coord.robots)[0]
        self.twin.set_robot_estop(rid, True)
        self.assertIn(rid, self.coord.paused)
        self.twin.set_robot_estop(rid, False)
        self.assertNotIn(rid, self.coord.paused)


class CustomerOrderTests(unittest.TestCase):
    def setUp(self):
        self.facility, self.service, self.sim, self.twin = _build_stack(3)
        self.coord = self.sim.coordinator

    def test_a_bad_later_item_creates_no_tasks_at_all(self):
        before = len(self.coord.orders)
        with self.assertRaises(ValueError):
            self.twin.create_customer_order(
                {"items": [{"sku": "SKU-102", "quantity": 1}, {"sku": "SKU-103", "quantity": "two"}]}
            )
        self.assertEqual(len(self.coord.orders), before)
        self.assertEqual(self.twin.oms.orders, {})

    def test_an_unknown_node_creates_no_tasks(self):
        before = len(self.coord.orders)
        with self.assertRaises(ValueError):
            self.twin.create_customer_order(
                {"items": [{"sku": "SKU-102"}, {"sku": "SKU-103", "pickup_node": "no_such_node"}]}
            )
        self.assertEqual(len(self.coord.orders), before)

    def test_a_line_without_a_sku_is_rejected_not_defaulted(self):
        """A missing, empty or blank sku used to become SKU-102 silently."""
        before = len(self.coord.orders)
        for bad in ({}, {"sku": None}, {"sku": ""}, {"sku": "   "}, {"quantity": 3}):
            with self.subTest(item=bad):
                with self.assertRaisesRegex(ValueError, "item 2: sku is required"):
                    self.twin.create_customer_order({"items": [{"sku": "SKU-102"}, bad]})
        self.assertEqual(len(self.coord.orders), before)
        self.assertEqual(self.twin.oms.orders, {})

    def test_a_valid_order_still_creates_one_task_per_item(self):
        before = len(self.coord.orders)
        order = self.twin.create_customer_order(
            {"items": [{"sku": "SKU-102", "quantity": 2}, {"sku": "SKU-103"}]}
        )
        self.assertEqual(len(self.coord.orders), before + 2)
        self.assertEqual(len(order["items"]), 2)


def serve(service):
    server = make_server(service, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def stop():
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    server._stop = stop  # type: ignore[attr-defined]
    return server


def call(server, method, path, body=None):
    url = f"http://127.0.0.1:{server.server_address[1]}{API_PREFIX}{path}"
    request = urllib.request.Request(
        url,
        method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return exc.code, json.loads(raw) if raw.strip() else {}


class BadInputTests(unittest.TestCase):
    def setUp(self):
        _, self.service, self.sim, self.twin = _build_stack(3)
        self.server = serve(self.service)
        self.addCleanup(self.server._stop)

    def test_malformed_values_are_a_400_not_a_500(self):
        cases = [
            ("POST", "/v2/sim/reset", {"robot_count": "abc"}),
            ("POST", "/v2/sim/reset", {"robot_count": None}),
            ("POST", "/v2/sim/reset", {"robot_count": [3]}),
            ("POST", "/v2/sim/reset", {"robot_count": 999}),
            ("POST", "/v2/tasks/generate", {"count": "many"}),
            ("POST", "/v2/robots/add", {"battery": "full"}),
            ("POST", "/v2/robots/add", {"battery": [1]}),
            ("GET", "/v2/inventory/movements?limit=abc", None),
            ("GET", "/v2/replay/frames?from_t=x", None),
            ("GET", "/v2/replay/frames?to_t=nan", None),
            ("POST", "/v2/inventory/items", {"sku": "X1", "quantity": "lots"}),
            ("POST", "/v2/inventory/items", {"sku": "X1", "barcode": 12345}),
            ("POST", "/v2/inventory/items", {"sku": "X1", "unit_weight_kg": "heavy"}),
            ("POST", "/v2/inventory/replenish", {"sku": "SKU-102", "quantity": "x"}),
        ]
        for method, path, body in cases:
            with self.subTest(case=f"{method} {path} {body}"):
                status, payload = call(self.server, method, path, body)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")

    def test_an_order_with_a_bad_later_line_leaves_no_orphan_task(self):
        before = len(self.service.coordinator.orders)
        status, _ = call(
            self.server,
            "POST",
            "/v2/oms/orders",
            {"items": [{"sku": "SKU-102"}, {"sku": "SKU-103", "quantity": "two"}]},
        )
        self.assertEqual(status, 400)
        self.assertEqual(len(self.service.coordinator.orders), before)

    def test_an_order_line_without_a_sku_is_a_400(self):
        before = len(self.service.coordinator.orders)
        for item in ({}, {"sku": ""}, {"quantity": 2}):
            with self.subTest(item=item):
                status, payload = call(self.server, "POST", "/v2/oms/orders", {"items": [item]})
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
        self.assertEqual(len(self.service.coordinator.orders), before)

    def test_replenish_requires_a_sku_but_keeps_404_for_unknown(self):
        for body in ({}, {"sku": ""}, {"sku": "   "}):
            with self.subTest(body=body):
                status, payload = call(self.server, "POST", "/v2/inventory/replenish", body)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("sku", payload["error"]["detail"])
        status, payload = call(self.server, "POST", "/v2/inventory/replenish", {"sku": "NOPE"})
        self.assertEqual(status, 404, payload)
        self.assertEqual(payload["error"]["code"], "NOT_FOUND")

    def test_well_formed_requests_still_succeed(self):
        for method, path, body in (
            ("GET", "/v2/inventory/movements?limit=5", None),
            ("GET", "/v2/replay/frames?from_t=0&to_t=100", None),
            ("POST", "/v2/tasks/generate", {"count": 2}),
            ("POST", "/v2/robots/add", {"battery": 0.8}),
        ):
            with self.subTest(case=f"{method} {path}"):
                status, _ = call(self.server, method, path, body)
                self.assertIn(status, (200, 201))
        status, _ = call(self.server, "POST", "/v2/sim/reset", {"robot_count": 4})
        self.assertEqual(status, 200)

    def test_priority_must_be_a_whole_json_number(self):
        for bad in (1.9, True, "3", "high", None, [1]):
            with self.subTest(priority=bad):
                status, payload = call(
                    self.server,
                    "POST",
                    "/v2/tasks",
                    {
                        "pickup_node": "pick_1",
                        "dropoff_node": "drop_1",
                        "priority": bad,
                    },
                )
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn("priority", payload["error"]["detail"])

    def test_whole_number_and_missing_priority_are_accepted(self):
        for priority in (1, 1.0, None):
            with self.subTest(priority=priority):
                body = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}
                if priority is not None:
                    body["priority"] = priority
                status, payload = call(self.server, "POST", "/v2/tasks", body)
                self.assertEqual(status, 201, payload)
                self.assertIn("order_id", payload["order"])

    def assert_refuses_non_booleans(self, path, field, state, body=None):
        """Every value that is not a JSON boolean is a 400 and leaves ``state()`` as it was."""
        before = state()
        for bad in (None, 0, 1, "false"):
            with self.subTest(path=path, field=field, value=bad):
                status, payload = call(self.server, "POST", path, {**(body or {}), field: bad})
                self.assertEqual(state(), before)
                self.assertEqual(status, 400, payload)
                self.assertEqual(payload["error"]["code"], "INVALID_REQUEST")
                self.assertIn(field, payload["error"]["detail"])

    def estop_state(self, rid):
        return rid in self.twin.robot_estops, rid in self.service.coordinator.paused

    def test_only_an_explicit_false_releases_a_stopped_robot(self):
        rid = sorted(self.service.coordinator.robots)[0]
        path = f"/v2/robots/{rid}/estop"
        self.twin.set_robot_estop(rid, True)
        self.assertEqual(self.estop_state(rid), (True, True))
        self.assert_refuses_non_booleans(path, "active", lambda: self.estop_state(rid))
        self.assertEqual(self.estop_state(rid), (True, True))
        status, payload = call(self.server, "POST", path, {"active": False})
        self.assertEqual((status, payload["estop"]), (200, False))
        self.assertEqual(self.estop_state(rid), (False, False))

    def test_a_robot_is_stopped_by_true_or_a_missing_field_only(self):
        rid = sorted(self.service.coordinator.robots)[0]
        path = f"/v2/robots/{rid}/estop"
        self.assert_refuses_non_booleans(path, "active", lambda: self.estop_state(rid))
        for body in ({}, {"active": True}):
            with self.subTest(body=body):
                self.twin.set_robot_estop(rid, False)
                status, payload = call(self.server, "POST", path, body)
                self.assertEqual((status, payload["estop"]), (200, True))
                self.assertEqual(self.estop_state(rid), (True, True))

    def test_auto_assign_changes_only_on_a_boolean(self):
        for body, expected in (({"enabled": False}, False), ({}, True), ({"enabled": True}, True)):
            with self.subTest(body=body):
                self.twin.auto_assign = not expected
                status, payload = call(self.server, "POST", "/v2/auto-assign", body)
                self.assertEqual((status, payload), (200, {"auto_assign": expected}))
                self.assert_refuses_non_booleans("/v2/auto-assign", "enabled", lambda: self.twin.auto_assign)

    def test_a_task_with_a_non_boolean_auto_dispatch_is_not_created(self):
        route = {"pickup_node": "pick_1", "dropoff_node": "drop_1"}
        self.assert_refuses_non_booleans(
            "/v2/tasks", "auto_dispatch", lambda: len(self.service.coordinator.orders), route
        )

    def test_a_task_without_auto_dispatch_follows_the_auto_assign_setting(self):
        for setting, field, assigned in (
            (False, {}, False),
            (True, {"auto_dispatch": False}, False),
            (True, {}, True),
        ):
            with self.subTest(auto_assign=setting, field=field):
                self.twin.clear_pending_tasks()
                self.twin.auto_assign = setting
                body = {"pickup_node": "pick_1", "dropoff_node": "drop_1", **field}
                status, payload = call(self.server, "POST", "/v2/tasks", body)
                self.assertEqual(status, 201, payload)
                self.assertEqual(bool(payload["order"]["robot_id"]), assigned)

    def test_an_explicit_auto_dispatch_overrides_the_auto_assign_setting(self):
        self.twin.auto_assign = False
        body = {"pickup_node": "pick_1", "dropoff_node": "drop_1", "auto_dispatch": True}
        status, payload = call(self.server, "POST", "/v2/tasks", body)
        self.assertEqual(status, 201, payload)
        self.assertTrue(payload["order"]["robot_id"])


class WheelContentTests(unittest.TestCase):
    INDEX = (
        '<script type="module" crossorigin src="/twin/assets/index-AAA.js"></script>'
        '<link rel="stylesheet" crossorigin href="/twin/assets/index-BBB.css">'
    )
    COMPLETE = [
        "valtoryn_facility/dashboard/index.html",
        "valtoryn_facility/digital_twin/index.html",
        "valtoryn_facility/digital_twin/assets/index-AAA.js",
        "valtoryn_facility/digital_twin/assets/index-BBB.css",
    ]

    def check(self, names):
        verify_facility_data("w.whl", names, lambda _name: self.INDEX)

    def test_a_complete_wheel_passes(self):
        self.check(self.COMPLETE)

    def test_a_wheel_without_the_twin_is_rejected(self):
        for missing in self.COMPLETE:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.check([n for n in self.COMPLETE if n != missing])


if __name__ == "__main__":
    unittest.main()
