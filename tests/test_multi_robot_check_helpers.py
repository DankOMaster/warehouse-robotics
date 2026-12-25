#!/usr/bin/env python3
"""Timeout/retry helpers of tools/run_multi_robot_check.py (issue #137).

Scope: these test the helper functions only. ``sh`` is run on short real shell
commands; the retry, readiness and goal-sending helpers run against a mocked ``bash``
and a mocked ``time.sleep``; process shutdown runs against a mocked process and
``os.killpg``. Nothing here starts ROS, Gazebo or Nav2, so a pass says nothing about
the live multi-robot check; that runs in the weekly Simulation workflow.
"""
from __future__ import annotations

import ast
import importlib
import importlib.util
import subprocess
import sys
import tempfile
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
        result = check.sh(["sleep", "5"], timeout=0.3)
        self.assertEqual(result.returncode, 124)
        self.assertIn("timed out", result.stderr)

    def test_normal_command_is_unchanged(self):
        result = check.sh(["echo", "ok"])
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "ok"))

    def test_timeout_keeps_partial_output(self):
        exc = subprocess.TimeoutExpired("cmd", 1.0, output=b"partial", stderr=None)
        with mock.patch.object(check.subprocess, "run", side_effect=exc):
            result = check.sh(["cmd"], timeout=1.0)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(result.stdout, "partial")


class NoShellInjectionTests(unittest.TestCase):
    """Paths and arguments with shell characters stay data in all three launchers."""

    def test_setup_path_and_arguments_are_not_run_as_shell_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "a b; touch injected; $(touch injected)"
            folder.mkdir()
            setup = folder / "setup.bash"
            setup.write_text('export FROM_SETUP="yes $#"\ncmd=(false)\nset -- false\n', encoding="utf-8")
            hostile = "'; touch injected; $(touch injected) | cat"
            show = "import os, sys; print(os.environ['FROM_SETUP'], sys.argv[1:])"
            for name in ("run_multi_robot_check", "run_scenarios", "run_spike"):
                with self.subTest(tool=name):
                    tool = importlib.import_module(f"valtoryn_tooling.{name}")
                    result = subprocess.run(
                        tool.ros_command(setup, sys.executable, "-c", show, hostile),
                        capture_output=True, text=True, cwd=tmp, timeout=30,
                    )
                    self.assertEqual(result.stdout.strip(), f"yes 0 {[hostile]}", result.stderr)
            self.assertEqual([p.name for p in Path(tmp).rglob("injected")], [])

    def test_no_tool_gives_a_built_string_to_a_shell(self):
        """Only the constant script in ``ros_command`` may follow ``bash -c``."""
        found = []
        for path in sorted((ROOT / "tools").rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                where = f"{path.name}:{getattr(node, 'lineno', 0)}"
                if isinstance(node, ast.keyword) and node.arg == "shell":
                    if not (isinstance(node.value, ast.Constant) and node.value.value is False):
                        found.append(where)
                elif isinstance(node, ast.List):
                    for flag, script in zip(node.elts, node.elts[1:]):
                        if isinstance(flag, ast.Constant) and flag.value in ("-c", "-lc"):
                            constant = isinstance(script, ast.Constant) or (
                                isinstance(script, ast.Name) and script.id == "_WITH_SETUP"
                            )
                            if not constant:
                                found.append(where)
        self.assertEqual(found, [])

    def test_a_command_string_is_split_and_not_run_by_a_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            setup = Path(tmp) / "setup.bash"
            setup.touch()
            result = check.bash("echo 'a b'; echo $HOME", setup)
        self.assertEqual(result.stdout.strip(), "a b; echo $HOME")

    def test_a_missing_setup_file_stops_the_command(self):
        result = check.bash(["echo", "ran"], Path("/nonexistent/setup.bash"))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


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
