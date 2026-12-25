"""The pose reset of tools/run_scenarios.py between repetitions.

The Gazebo and ROS commands are replaced, so this checks the message that is sent and
how a failure is reported, not that AMCL moves its estimate.
"""
from __future__ import annotations

import contextlib
import io
import math
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import yaml
from valtoryn_tooling import run_scenarios


class PoseResetTests(unittest.TestCase):
    def reset(self, returncode: int = 0, stderr: str = "") -> tuple[bool, list[str], str]:
        done = subprocess.CompletedProcess([], returncode, "", stderr)
        out = io.StringIO()
        with (
            mock.patch.object(run_scenarios.subprocess, "run"),
            mock.patch.object(run_scenarios.time, "sleep"),
            mock.patch.object(run_scenarios, "_run_bounded", return_value=done) as run,
            contextlib.redirect_stdout(out),
        ):
            ok = run_scenarios.reset_robot_pose(Path("setup.bash"), x=-7.0, y=4.0, yaw=-1.5)
        return ok, run.call_args.args[0], out.getvalue()

    def test_the_initial_pose_message_is_complete(self):
        ok, command, _ = self.reset()
        self.assertTrue(ok)
        message = yaml.safe_load(command[-1])
        orientation = message["pose"]["pose"].pop("orientation")
        self.assertEqual(message, {
            "header": {"frame_id": "map"},
            "pose": {"pose": {"position": {"x": -7.0, "y": 4.0, "z": 0.0}}},
        })
        self.assertAlmostEqual(2 * math.atan2(orientation["z"], orientation["w"]), -1.5, places=5)

    def test_a_failed_reset_is_reported(self):
        ok, _, output = self.reset(returncode=1, stderr="bad message")
        self.assertFalse(ok)
        self.assertIn("WARNING", output)
        self.assertIn("bad message", output)


if __name__ == "__main__":
    unittest.main()
