"""Exercise the task executor's startup with real ROS parameter overrides."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class TaskExecutorLoopRateTest(unittest.TestCase):
    def run_executor(self, rate):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory) / "success.xml"
            tree.write_text(
                '<root BTCPP_format="4" main_tree_to_execute="TestTree">'
                '<BehaviorTree ID="TestTree"><AlwaysSuccess/></BehaviorTree>'
                "</root>",
                encoding="utf-8",
            )
            command = [executor, "--ros-args", "-p", f"tree_xml:={tree}"]
            if rate is not None:
                command += ["-p", f"loop_rate_hz:={rate}"]
            return subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=10,
                env={
                    **os.environ,
                    "ROS_AUTOMATIC_DISCOVERY_RANGE": "OFF",
                    "ROS_STATIC_PEERS": "",
                },
            )

    def test_invalid_rates_fail_before_mission_execution(self):
        for rate in ("0.0", "-1.0", ".nan", ".inf", "-.inf"):
            with self.subTest(rate=rate):
                result = self.run_executor(rate)
                self.assertGreater(result.returncode, 0, result.stdout)
                self.assertIn(
                    "Parameter 'loop_rate_hz' must be finite and greater than zero",
                    result.stdout,
                )
                self.assertNotIn("Initializing BehaviorTreeFactory", result.stdout)
                self.assertNotIn("Starting mission execution loop", result.stdout)

    def test_unrepresentable_interval_fails_before_mission_execution(self):
        result = self.run_executor("1.0e-300")
        self.assertGreater(result.returncode, 0, result.stdout)
        self.assertIn(
            "Parameter 'loop_rate_hz' is too small for a representable loop interval",
            result.stdout,
        )
        self.assertNotIn("Starting mission execution loop", result.stdout)

    def test_default_and_explicit_valid_rates_complete_mission(self):
        for rate, logged_rate in ((None, "10.0"), ("2.5", "2.5"), ("12.5", "12.5")):
            with self.subTest(rate=rate):
                result = self.run_executor(rate)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn(f"rate: {logged_rate} Hz", result.stdout)
                self.assertIn("Mission completed with SUCCESS", result.stdout)

    def test_large_finite_rate_completes_mission(self):
        result = self.run_executor("1.0e300")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Mission completed with SUCCESS", result.stdout)


if __name__ == "__main__":
    executor = sys.argv.pop(1)
    unittest.main()
