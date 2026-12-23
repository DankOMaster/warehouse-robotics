#!/usr/bin/env python3
"""Timeout/retry helpers of tools/run_multi_robot_check.py (issue #137).

Scope: these test the helper functions only. ``sh`` is run on short real shell
commands; the retry, readiness and goal-sending helpers run against a mocked ``bash``
and a mocked ``time.sleep``; process shutdown runs against a mocked process and
``os.killpg``. Nothing here starts ROS, Gazebo or Nav2, so a pass says nothing about
the live multi-robot check; that runs in the weekly Simulation workflow.
"""
from __future__ import annotations

import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "run_multi_robot_check", ROOT / "tools" / "run_multi_robot_check.py"
)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


class ShTests(unittest.TestCase):
    def test_timeout_is_returned_not_raised(self):
        result = check.sh("sleep 5; echo late", timeout=0.3)
        self.assertEqual(result.returncode, 124)
        self.assertIn("timed out", result.stderr)

    def test_normal_command_is_unchanged(self):
        result = check.sh("echo ok")
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "ok"))

    def test_timeout_keeps_partial_output(self):
        exc = subprocess.TimeoutExpired("cmd", 1.0, output=b"partial", stderr=None)
        with mock.patch.object(check.subprocess, "run", side_effect=exc):
            result = check.sh("cmd", timeout=1.0)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(result.stdout, "partial")


class RetryTests(unittest.TestCase):
    def fake(self, outputs):
        results = iter(
            subprocess.CompletedProcess("x", 0, out, "") for out in outputs
        )
        return mock.patch.object(check, "bash", side_effect=lambda *a, **k: next(results))

    def test_one_slow_start_is_absorbed(self):
        with self.fake(["", "data"]), mock.patch.object(check.time, "sleep"):
            result = check.bash_retry("probe", Path("setup"), attempts=3)
        self.assertEqual(result.stdout, "data")

    def test_missing_data_still_fails_after_bounded_attempts(self):
        with self.fake(["", "", ""]) as patched, mock.patch.object(check.time, "sleep"):
            result = check.bash_retry("probe", Path("setup"), attempts=3)
        self.assertEqual(result.stdout, "")
        self.assertEqual(patched.call_count, 3)

    def test_success_on_first_try_does_not_retry(self):
        with self.fake(["data"]), mock.patch.object(check.time, "sleep") as sleep:
            check.bash_retry("probe", Path("setup"), attempts=3)
        sleep.assert_not_called()


class WaitReadyAndGoalTests(unittest.TestCase):
    def test_wait_ready_requires_active_bt_navigators(self):
        responses = iter([
            subprocess.CompletedProcess("x", 0, "/navigate_to_pose\n/amr02/navigate_to_pose\n", ""),
            subprocess.CompletedProcess("x", 0, "unconfigured [1]", ""),
            subprocess.CompletedProcess("x", 0, "inactive [2]", ""),
            subprocess.CompletedProcess("x", 0, "/navigate_to_pose\n/amr02/navigate_to_pose\n", ""),
            subprocess.CompletedProcess("x", 0, "active [3]", ""),
            subprocess.CompletedProcess("x", 0, "active [3]", ""),
        ])
        with (
            mock.patch.object(check, "bash", side_effect=lambda *a, **k: next(responses)),
            mock.patch.object(check.time, "sleep"),
        ):
            ok, _msg = check.wait_ready(Path("setup"), timeout=30.0)
        self.assertTrue(ok)

    def test_send_goal_retries_once_after_transient_failure(self):
        responses = iter([
            subprocess.CompletedProcess("x", 124, "", "[timed out after 120 s]"),
            subprocess.CompletedProcess("x", 0, "Goal accepted\nResult: Succeeded", ""),
        ])
        with (
            mock.patch.object(check, "bash", side_effect=lambda *a, **k: next(responses)),
            mock.patch.object(check.time, "sleep"),
        ):
            ok, _detail = check.send_goal(Path("setup"), "/navigate_to_pose", 1.0, 2.0)
        self.assertTrue(ok)


class StopProcessGroupTests(unittest.TestCase):
    def test_graceful_terminate_then_kill_on_timeout(self):
        proc = mock.MagicMock()
        proc.poll.return_value = None
        proc.pid = 4242
        proc.wait.side_effect = [subprocess.TimeoutExpired("cmd", 1.0), 0]
        with (
            mock.patch.object(check.os, "killpg", create=True) as killpg,
            mock.patch.object(check.os, "getpgid", return_value=4242, create=True),
            mock.patch.object(check.signal, "SIGKILL", 9, create=True),
        ):
            check._stop_process_group(proc, timeout=1.0)
        self.assertEqual(proc.wait.call_count, 2)
        self.assertEqual(killpg.call_count, 2)


if __name__ == "__main__":
    unittest.main()
