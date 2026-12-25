#!/usr/bin/env python3
"""Tests for the fail-closed motion gate and its wiring (issue #88).

Covers the pure consumer policy: no verdict, stale verdict, DENY, ALLOW,
ALLOW_DEGRADED, bad inputs and bad parameters. Also checks the static wiring
that the issue asked for: the three-way status message is registered, the
bringup starts both safety nodes, and the simulation keeps the gate opt-in.

Run: python -m unittest tests.test_motion_gate -v
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_safety.motion_gate import (  # noqa: E402
    REASON_ALLOW,
    REASON_ALLOW_DEGRADED,
    REASON_DENY,
    REASON_INVALID,
    REASON_NO_REQUEST,
    REASON_NO_VERDICT,
    REASON_REQUEST_STALE,
    REASON_STALE,
    MotionGateCore,
)
from valtoryn_safety.safety_gate import (  # noqa: E402
    Verdict,
    verdict_code,
    verdict_from_code,
)
from valtoryn_tooling.run_multi_robot_check import publisher_nodes  # noqa: E402
from valtoryn_safety.sim_safety_status_node import (  # noqa: E402
    SIMULATED_STATE_ID,
    status_values,
)


def core_with(verdict: Verdict | None = None, receipt: float = 100.0) -> MotionGateCore:
    core = MotionGateCore(gate_timeout=0.5, degraded_speed_scale=0.5)
    if verdict is not None:
        core.on_gate(verdict, receipt)
    return core


class MotionGateCoreTests(unittest.TestCase):
    def test_no_verdict_ever_received_publishes_zero(self):
        command = core_with().command(0.4, 0.2, now=100.0)
        self.assertEqual((command.linear_x, command.angular_z), (0.0, 0.0))
        self.assertFalse(command.allowed)
        self.assertEqual(command.reason, REASON_NO_VERDICT)

    def test_allow_passes_the_request_through(self):
        command = core_with(Verdict.ALLOW).command(0.4, -0.2, now=100.0)
        self.assertAlmostEqual(command.linear_x, 0.4)
        self.assertAlmostEqual(command.angular_z, -0.2)
        self.assertTrue(command.allowed)
        self.assertEqual(command.reason, REASON_ALLOW)

    def test_deny_publishes_zero(self):
        command = core_with(Verdict.DENY).command(0.4, 0.2, now=100.0)
        self.assertEqual((command.linear_x, command.angular_z), (0.0, 0.0))
        self.assertFalse(command.allowed)
        self.assertEqual(command.reason, REASON_DENY)

    def test_degraded_verdict_scales_the_request(self):
        command = core_with(Verdict.ALLOW_DEGRADED).command(0.4, 0.2, now=100.0)
        self.assertAlmostEqual(command.linear_x, 0.2)
        self.assertAlmostEqual(command.angular_z, 0.1)
        self.assertTrue(command.allowed)
        self.assertEqual(command.reason, REASON_ALLOW_DEGRADED)

    def test_stale_verdict_publishes_zero(self):
        core = MotionGateCore(gate_timeout=0.5)
        core.on_gate(Verdict.ALLOW, receipt=100.0)
        command = core.command(0.4, 0.0, now=100.6)
        self.assertEqual((command.linear_x, command.angular_z), (0.0, 0.0))
        self.assertFalse(command.allowed)
        self.assertEqual(command.reason, REASON_STALE)

    def test_a_fresh_verdict_restores_motion(self):
        core = core_with(Verdict.DENY, receipt=100.0)
        self.assertFalse(core.command(0.4, 0.0, now=100.1).allowed)
        core.on_gate(Verdict.ALLOW, receipt=100.2)
        self.assertTrue(core.command(0.4, 0.0, now=100.3).allowed)

    def test_non_finite_time_values_fail_closed(self):
        for now in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(now=now):
                command = core_with(Verdict.ALLOW).command(0.4, 0.0, now=now)
                self.assertFalse(command.allowed)
                self.assertEqual(command.linear_x, 0.0)
                self.assertEqual(command.reason, REASON_STALE)

    def test_a_verdict_from_the_future_beyond_timeout_fails_closed(self):
        command = core_with(Verdict.ALLOW, receipt=110.0).command(
            0.4, 0.0, now=100.0
        )
        self.assertFalse(command.allowed)
        self.assertEqual(command.reason, REASON_STALE)

    def test_a_non_finite_request_fails_closed(self):
        for linear, angular in (
            (float("nan"), 0.0),
            (0.0, float("inf")),
            (float("-inf"), 0.0),
        ):
            with self.subTest(linear=linear, angular=angular):
                command = core_with(Verdict.ALLOW).command(
                    linear, angular, now=100.0
                )
                self.assertFalse(command.allowed)
                self.assertEqual(command.linear_x, 0.0)
                self.assertEqual(command.angular_z, 0.0)
                self.assertEqual(command.reason, REASON_INVALID)

    def test_a_deny_verdict_wins_over_a_bad_request(self):
        command = core_with(Verdict.DENY).command(float("nan"), 0.0, now=100.0)
        self.assertEqual(command.reason, REASON_DENY)

    def test_degraded_scale_is_configurable(self):
        core = MotionGateCore(degraded_speed_scale=0.25)
        core.on_gate(Verdict.ALLOW_DEGRADED, receipt=100.0)
        command = core.command(0.4, 0.0, now=100.1)
        self.assertAlmostEqual(command.linear_x, 0.1)

    def test_a_zero_degraded_scale_stops_motion(self):
        core = MotionGateCore(degraded_speed_scale=0.0)
        core.on_gate(Verdict.ALLOW_DEGRADED, receipt=100.0)
        command = core.command(0.4, 0.0, now=100.1)
        self.assertEqual(command.linear_x, 0.0)
        self.assertTrue(command.allowed)

    def test_bad_parameters_are_refused(self):
        for kwargs in (
            {"gate_timeout": 0.0},
            {"gate_timeout": -0.5},
            {"gate_timeout": float("nan")},
            {"degraded_speed_scale": -0.1},
            {"degraded_speed_scale": 1.5},
            {"degraded_speed_scale": float("inf")},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    MotionGateCore(**kwargs)


class RequestFreshnessTests(unittest.TestCase):
    """The gate repeats its output, so it must not repeat a request nobody makes any more."""

    def test_a_fresh_request_passes(self):
        core = core_with(Verdict.ALLOW)
        core.on_request(0.4, -0.2, receipt=100.0)
        command = core.output(now=100.1)
        self.assertEqual((command.linear_x, command.angular_z), (0.4, -0.2))

    def test_no_request_publishes_zero(self):
        command = core_with(Verdict.ALLOW).output(now=100.0)
        self.assertEqual((command.linear_x, command.allowed), (0.0, False))
        self.assertEqual(command.reason, REASON_NO_REQUEST)

    def test_an_old_request_publishes_zero_while_the_verdict_is_still_allow(self):
        core = core_with(Verdict.ALLOW)
        core.on_request(0.4, 0.2, receipt=100.0)
        core.on_gate(Verdict.ALLOW, receipt=100.6)
        command = core.output(now=100.6)
        self.assertEqual((command.linear_x, command.angular_z), (0.0, 0.0))
        self.assertFalse(command.allowed)
        self.assertEqual(command.reason, REASON_REQUEST_STALE)

    def test_the_verdict_is_reported_before_the_request(self):
        self.assertEqual(core_with(Verdict.DENY).output(now=100.0).reason, REASON_DENY)

    def test_a_bad_request_timeout_is_refused(self):
        for value in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                MotionGateCore(request_timeout=value)


class VerdictCodeTests(unittest.TestCase):
    def test_codes_round_trip(self):
        for verdict in (Verdict.ALLOW, Verdict.ALLOW_DEGRADED, Verdict.DENY):
            with self.subTest(verdict=verdict):
                self.assertIs(verdict_from_code(verdict_code(verdict)), verdict)

    def test_codes_match_the_message_constants(self):
        self.assertEqual(verdict_code(Verdict.ALLOW), 0)
        self.assertEqual(verdict_code(Verdict.ALLOW_DEGRADED), 1)
        self.assertEqual(verdict_code(Verdict.DENY), 2)

    def test_an_unknown_code_is_refused(self):
        for code in (-1, 3, 99):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    verdict_from_code(code)


class SimulatedStatusTests(unittest.TestCase):
    """The simulated status source says clearly that it is simulated."""

    def test_healthy_values_allow_motion(self):
        values = status_values()
        self.assertTrue(values["safety_domain_alive"])
        self.assertTrue(values["protective_field_clear"])
        self.assertFalse(values["emergency_stop_active"])
        self.assertFalse(values["degraded_mode"])

    def test_the_state_id_marks_the_data_as_simulated(self):
        self.assertIn("SIMULATED", SIMULATED_STATE_ID)
        self.assertEqual(status_values()["safety_state_id"], SIMULATED_STATE_ID)

    def test_degraded_mode_is_optional(self):
        self.assertTrue(status_values(degraded_mode=True)["degraded_mode"])

    def test_the_node_logs_that_it_is_not_a_safety_domain(self):
        source = (ROOT / "src/valtoryn_safety/valtoryn_safety/sim_safety_status_node.py")
        text = source.read_text(encoding="utf-8")
        self.assertIn("SIMULATED SafetyStatus source", text)
        self.assertIn("safety domain and say nothing about real safety", text)


class SimulatedStopTests(unittest.TestCase):
    def test_the_simulated_source_can_report_an_emergency_stop(self):
        values = status_values(emergency_stop_active=True)
        self.assertTrue(values["emergency_stop_active"])
        self.assertIn("SIMULATED", values["safety_state_id"])
        self.assertNotIn("HEALTHY", values["safety_state_id"])


class DriveCommandRoutingTests(unittest.TestCase):
    """With the gate on, velocity goes smoother -> collision monitor -> gate -> controller."""

    BRINGUP = ROOT / "src" / "valtoryn_bringup"

    def constant(self, launch_file: str, name: str) -> str:
        tree = ast.parse((self.BRINGUP / "launch" / launch_file).read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
                return ast.literal_eval(node.value)
        self.fail(f"{launch_file} does not define {name}")

    def test_no_launch_file_relies_on_an_argument_nav2_does_not_have(self):
        for path in sorted((self.BRINGUP / "launch").glob("*.launch.py")):
            with self.subTest(path.name):
                self.assertNotIn("use_collision_monitor", path.read_text(encoding="utf-8"))

    def test_the_monitor_output_is_the_gate_input(self):
        monitored = self.constant("nav2.launch.py", "GATE_INPUT_TOPIC")
        self.assertEqual(monitored, self.constant("safety_gate.launch.py", "GATE_INPUT_TOPIC"))
        # Relative, so that each robot's namespace applies to both ends.
        self.assertFalse(monitored.startswith("/"))

    def test_without_the_gate_every_monitor_feeds_its_own_controller(self):
        for name, prefix in (("nav2_params", ""), ("nav2_params_amr02", "/amr02"), ("nav2_params_amr03", "/amr03")):
            with self.subTest(name):
                params = yaml.safe_load((self.BRINGUP / "config" / f"{name}.yaml").read_text(encoding="utf-8"))
                monitor = params["collision_monitor"]["ros__parameters"]
                self.assertEqual(monitor["cmd_vel_out_topic"], f"{prefix}/diff_drive_controller/cmd_vel")

    def test_every_robot_gets_its_own_gate(self):
        text = (self.BRINGUP / "launch" / "sim_bringup.launch.py").read_text(encoding="utf-8")
        self.assertIn('_safety_gate_actions("")', text)
        self.assertIn("_safety_gate_actions(ns)", text)

    def test_gate_topics_follow_the_robot_namespace(self):
        for name in ("safety_monitor_node", "safety_gate_consumer_node", "sim_safety_status_node"):
            source = (ROOT / "src/valtoryn_safety/valtoryn_safety" / f"{name}.py").read_text(encoding="utf-8")
            strings = [n.value for n in ast.walk(ast.parse(source))
                       if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            with self.subTest(name):
                self.assertEqual([v for v in strings if v.startswith("/")], [])


class PublisherListTests(unittest.TestCase):
    """The two-robot check reads publishers from ``ros2 topic info -v``."""

    ENDPOINT = ("Node name: {name}\nNode namespace: /\nTopic type: geometry_msgs/msg/TwistStamped\n"
                "Topic type hash: RIHS01_00\nEndpoint type: {kind}\nGID: 01.0f\nQoS profile:\n"
                "  Reliability: RELIABLE\n")

    def info(self, *endpoints: tuple[str, str]) -> str:
        return "Type: geometry_msgs/msg/TwistStamped\n\n" + "\n".join(
            self.ENDPOINT.format(name=name, kind=kind) for name, kind in endpoints)

    def test_only_publishers_are_listed(self):
        text = self.info(("collision_monitor", "PUBLISHER"), ("safety_gate_consumer", "PUBLISHER"),
                         ("diff_drive_controller", "SUBSCRIPTION"))
        self.assertEqual(publisher_nodes(text), ["collision_monitor", "safety_gate_consumer"])

    def test_a_subscriber_listed_first_is_not_taken_for_the_publisher(self):
        text = self.info(("diff_drive_controller", "SUBSCRIPTION"), ("collision_monitor", "PUBLISHER"))
        self.assertEqual(publisher_nodes(text), ["collision_monitor"])

    def test_a_missing_topic_has_no_publishers(self):
        self.assertEqual(publisher_nodes("Unknown topic '/x'"), [])


class WiringTests(unittest.TestCase):
    """The static half of issue #88: launch entry, message, consumer."""

    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_status_message_is_registered(self):
        self.assertTrue(
            (ROOT / "src/valtoryn_interfaces/msg/SafetyGateStatus.msg").is_file()
        )
        self.assertIn(
            "msg/SafetyGateStatus.msg",
            self.read("src/valtoryn_interfaces/CMakeLists.txt"),
        )

    def test_bringup_starts_the_monitor_and_the_gate(self):
        launch = self.read("src/valtoryn_bringup/launch/safety_gate.launch.py")
        self.assertIn("valtoryn-safety-monitor", launch)
        self.assertIn("valtoryn-safety-gate", launch)
        self.assertIn("simulated_safety_status", launch)

    def test_simulation_starts_the_gate_only_when_asked(self):
        sim = self.read("src/valtoryn_bringup/launch/sim_bringup.launch.py")
        self.assertIn('"safety_gate"', sim)
        self.assertIn('default_value="False"', sim)
        self.assertIn("safety_gate.launch.py", sim)

    def test_gate_entry_point_is_installed(self):
        setup = self.read("src/valtoryn_safety/setup.py")
        self.assertIn("valtoryn-safety-gate", setup)

    def test_scripts_install_under_the_safety_package(self):
        # A copy-paste from valtoryn_drive put the scripts in the wrong prefix,
        # so `ros2 run valtoryn_safety ...` found no executable.
        setup_cfg = self.read("src/valtoryn_safety/setup.cfg")
        self.assertIn("install_scripts=$base/lib/valtoryn_safety", setup_cfg)
        self.assertIn("script_dir=$base/lib/valtoryn_safety", setup_cfg)

    def test_consumer_reads_a_verdict_and_refuses_unknown_codes(self):
        node = self.read(
            "src/valtoryn_safety/valtoryn_safety/safety_gate_consumer_node.py"
        )
        self.assertIn("verdict_from_code", node)
        self.assertIn("Verdict.DENY", node)

    def test_monitor_publishes_the_three_way_verdict(self):
        node = self.read("src/valtoryn_safety/valtoryn_safety/safety_monitor_node.py")
        self.assertIn('"safety_gate_status"', node)
        self.assertIn("verdict_code", node)

    def test_simulation_uses_the_labelled_simulated_status_source(self):
        launch = self.read("src/valtoryn_bringup/launch/safety_gate.launch.py")
        self.assertIn("valtoryn-sim-safety-status", launch)
        self.assertIn('"simulated_status"', launch)
        sim = self.read("src/valtoryn_bringup/launch/sim_bringup.launch.py")
        self.assertIn('"simulated_status": "True"', sim)

    def test_scenario_runner_can_enable_the_gate(self):
        runner = self.read("tools/run_scenarios.py")
        self.assertIn("--safety-gate", runner)
        self.assertIn("safety_gate:=True", runner)

    def test_runner_checks_that_a_reused_stack_is_alive(self):
        runner = self.read("tools/run_scenarios.py")
        self.assertIn("def simulation_is_ready", runner)
        self.assertIn("action_listed and simulation_is_ready", runner)
        self.assertIn('"timeout", "10", "ros2", "lifecycle", "get", "/bt_navigator"', runner)

    def test_ci_runs_the_scenarios_with_the_gate(self):
        workflow = self.read(".github/workflows/simulation.yml")
        self.assertIn("--safety-gate", workflow)


if __name__ == "__main__":
    unittest.main()
