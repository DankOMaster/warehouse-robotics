"""Exercise the task executor's startup with real ROS parameter overrides."""

import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import uuid

import rclpy
from rclpy.parameter_client import AsyncParameterClient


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

    def test_autostart_disabled_exits_on_sigint(self):
        """Require a parameter response before SIGINT, proving the executor is spinning."""
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory) / "success.xml"
            tree.write_text(
                '<root BTCPP_format="4" main_tree_to_execute="TestTree">'
                '<BehaviorTree ID="TestTree"><AlwaysSuccess/></BehaviorTree>'
                "</root>",
                encoding="utf-8",
            )
            # Keep discovery on this host and use a unique node so parallel runs cannot cross-talk.
            # A temporary directory name can contain "__", which ROS does not accept in a name.
            node_name = f"task_executor_{uuid.uuid4().hex}"
            ros_environment = {
                **os.environ,
                "ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST",
                "ROS_STATIC_PEERS": "",
            }
            command = [
                executor,
                "--ros-args",
                "-p",
                f"tree_xml:={tree}",
                "-p",
                "autostart:=false",
                "-r",
                f"__node:={node_name}",
            ]
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=ros_environment,
            )
            output = bytearray()
            try:
                self.assertIsNotNone(process.stdout)
                # Match the other process tests' ten-second bound, including startup.
                deadline = time.monotonic() + 10
                waiting_log = b"Autostart disabled; waiting for external activation"
                while waiting_log not in output:
                    remaining = deadline - time.monotonic()
                    if (
                        remaining <= 0
                        or not select.select([process.stdout], [], [], remaining)[0]
                    ):
                        self.fail(f"Timed out waiting for the startup log: {output!r}")
                    # Read bytes directly so buffered text lines cannot hide a ready log.
                    chunk = os.read(process.stdout.fileno(), 4096)
                    if not chunk:
                        self.fail(
                            f"Executor exited before reaching the waiting branch: {output!r}"
                        )
                    output.extend(chunk)

                # The log precedes spin's wait-set construction. A real service response proves
                # that construction completed, so SIGINT cannot interrupt that startup window.
                with mock.patch.dict(os.environ, ros_environment):
                    rclpy.init(args=[])
                self.addCleanup(rclpy.try_shutdown)
                probe = rclpy.create_node(f"{node_name}_probe")
                self.addCleanup(probe.destroy_node)
                client = AsyncParameterClient(probe, node_name)
                self.assertTrue(
                    client.wait_for_services(timeout_sec=10),
                    f"Executor parameter services were not discovered: {output!r}",
                )
                response = client.get_parameters(["autostart"])
                rclpy.spin_until_future_complete(probe, response, timeout_sec=10)
                self.assertTrue(
                    response.done(), "Executor did not process the parameter request"
                )
                result = response.result()
                self.assertIsNotNone(result)
                self.assertEqual(len(result.values), 1)
                self.assertFalse(result.values[0].bool_value)

                process.send_signal(signal.SIGINT)
                tail, _ = process.communicate(timeout=10)
                output.extend(tail)
                self.assertEqual(process.returncode, 0, bytes(output))
                self.assertNotIn(b"Starting mission execution loop", output)
            finally:
                # Reap the child and close its pipes even after failed assertions or timeouts.
                if process.poll() is None:
                    process.kill()
                process.communicate()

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
