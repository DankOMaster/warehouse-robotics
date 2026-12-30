#!/usr/bin/env python3
"""Regression tests for maintenance start/complete state checks and pause preservation."""
from __future__ import annotations

import unittest

from tests.test_api_scopes import OPERATOR, ScopeTestBase, bearer


class V2MaintenanceLifecycleTests(ScopeTestBase):
    def setUp(self) -> None:
        self.serve(credentials=(OPERATOR,))
        self.headers = bearer(OPERATOR.token)
        self.coord = self.server.service.coordinator
        self.twin = self.server.service.twin
        self.rid = sorted(self.coord.robots)[0]

    def test_complete_without_start_returns_409_and_changes_nothing(self) -> None:
        self.coord.pause_robot(self.rid)
        status, fault_payload = self.request(
            "POST",
            "/v2/maintenance/fault",
            {"robot_id": self.rid, "fault_kind": "motor_overtemp"},
            headers=self.headers,
        )
        self.assertEqual(status, 200, fault_payload)
        history_before = list(self.twin.maintenance.history)
        profile_before = self.twin.maintenance.ensure_robot(self.rid).to_dict()
        self.assertIn("motor_overtemp", profile_before["active_faults"])

        status, payload = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/complete",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 409, payload)
        self.assertIn("not in maintenance", payload["error"]["detail"])

        # Pause, faults, and history must remain untouched.
        self.assertIn(self.rid, self.coord.paused)
        profile_after = self.twin.maintenance.ensure_robot(self.rid).to_dict()
        self.assertEqual(profile_after["active_faults"], profile_before["active_faults"])
        self.assertEqual(profile_after["last_service_at"], profile_before["last_service_at"])
        self.assertEqual(list(self.twin.maintenance.history), history_before)

    def test_second_start_returns_409_and_writes_no_second_entry(self) -> None:
        status, first = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200, first)
        history_after_first = list(self.twin.maintenance.history)
        started_at = first["profile"]["maintenance_started_at"]

        status, second = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 409, second)
        self.assertIn("already in maintenance", second["error"]["detail"])
        self.assertEqual(list(self.twin.maintenance.history), history_after_first)
        self.assertEqual(
            self.twin.maintenance.ensure_robot(self.rid).maintenance_started_at,
            started_at,
        )

    def test_robot_paused_before_maintenance_stays_paused_after_complete(self) -> None:
        self.coord.pause_robot(self.rid)
        status, started = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200, started)
        self.assertTrue(started["profile"]["in_maintenance"])

        status, completed = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/complete",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200, completed)
        self.assertFalse(completed["profile"]["in_maintenance"])
        self.assertIn(self.rid, self.coord.paused)

    def test_estop_during_maintenance_still_holds_robot_after_complete(self) -> None:
        status, _ = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200)
        status, _ = self.request(
            "POST",
            "/v2/estop",
            {"reason": "test stop during maintenance"},
            headers=self.headers,
        )
        self.assertEqual(status, 200)

        status, completed = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/complete",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200, completed)
        self.assertIn(self.rid, self.coord.paused)

        # Releasing the e-stop resumes the robot since it was not paused before maintenance.
        status, _ = self.request("POST", "/v2/estop/release", {}, headers=self.headers)
        self.assertEqual(status, 200)
        self.assertNotIn(self.rid, self.coord.paused)

    def test_pre_maintenance_pause_survives_estop_during_maintenance(self) -> None:
        self.coord.pause_robot(self.rid)
        status, _ = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200)
        status, _ = self.request("POST", "/v2/estop", {"reason": "test"}, headers=self.headers)
        self.assertEqual(status, 200)
        status, _ = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/complete",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200)
        self.assertIn(self.rid, self.coord.paused)

        status, _ = self.request("POST", "/v2/estop/release", {}, headers=self.headers)
        self.assertEqual(status, 200)
        self.assertIn(self.rid, self.coord.paused)

    def test_robot_added_again_after_removal_in_maintenance_starts_clean(self) -> None:
        status, _ = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200)
        self.twin.remove_v2_robot(self.rid)
        self.twin.add_v2_robot(robot_id=self.rid)
        self.assertFalse(self.twin.maintenance.is_in_maintenance(self.rid))

        status, payload = self.request(
            "POST",
            f"/v2/maintenance/{self.rid}/start",
            {},
            headers=self.headers,
        )
        self.assertEqual(status, 200, payload)
        self.assertIn(self.rid, self.coord.paused)


if __name__ == "__main__":
    unittest.main()
