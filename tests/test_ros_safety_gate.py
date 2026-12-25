#!/usr/bin/env python3
"""Live check that the safety gate, and nothing else, commands the wheels.

Runs in Gazebo with Nav2 and ``safety_gate:=True`` (``tools/run_scenarios.py --safety-gate``):

- the gate is the only publisher of the drive command topic;
- a denial during navigation stops the robot although Nav2 still asks for motion;
- the robot moves again when the denial ends.

The safety status is simulated. This says nothing about a physical stop.
"""
from __future__ import annotations

import shutil
import sys
import time
import unittest

HAS_ROS = sys.platform.startswith("linux") and shutil.which("ros2") is not None
if HAS_ROS:
    try:
        import rclpy
        from geometry_msgs.msg import TwistStamped
        from nav2_msgs.action import NavigateToPose
        from nav_msgs.msg import Odometry
        from rcl_interfaces.srv import SetParameters
        from rclpy.action import ActionClient
        from rclpy.node import Node
        from rclpy.parameter import Parameter
    except ImportError:
        HAS_ROS = False

DRIVE_TOPIC = "/diff_drive_controller/cmd_vel"
GATE_INPUT = "/cmd_vel_monitored"
TARGET = (-7.0, 0.0)  # west corridor; the scenario suite ends about 3 m east of it
MOVING = 0.10  # m/s
STILL = 0.02  # m/s


@unittest.skipUnless(HAS_ROS, "needs ROS 2 with Nav2")
class SafetyGateNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()
        cls.node = Node(
            "test_safety_gate_client",
            parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)],
        )
        cls.speed = 0.0
        cls.requested = 0.0
        cls.node.create_subscription(Odometry, "/diff_drive_controller/odom", cls._on_odom, 10)
        cls.node.create_subscription(TwistStamped, GATE_INPUT, cls._on_request, 10)
        cls.navigate = ActionClient(cls.node, NavigateToPose, "navigate_to_pose")
        cls.parameters = cls.node.create_client(SetParameters, "/simulated_safety_status/set_parameters")
        if not cls.navigate.wait_for_server(timeout_sec=30.0) or not cls.parameters.wait_for_service(30.0):
            raise unittest.SkipTest("needs a running simulation with safety_gate:=True")

    @classmethod
    def tearDownClass(cls):
        cls.node.destroy_node()
        rclpy.shutdown()

    @classmethod
    def _on_odom(cls, msg):
        cls.speed = max(abs(msg.twist.twist.linear.x), abs(msg.twist.twist.angular.z))

    @classmethod
    def _on_request(cls, msg):
        cls.requested = max(abs(msg.twist.linear.x), abs(msg.twist.angular.z))

    def now(self) -> float:
        return self.node.get_clock().now().nanoseconds * 1e-9

    def spin_until(self, condition, timeout: float) -> bool:
        """Spin until ``condition()`` holds; ``timeout`` is wall time."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if condition():
                return True
            rclpy.spin_once(self.node, timeout_sec=0.05)
        return False

    def spin_sim(self, seconds: float):
        end = self.now() + seconds
        self.assertTrue(self.spin_until(lambda: self.now() >= end, 60.0 + 10 * seconds), "simulation clock stopped")

    def wait(self, future, timeout: float = 15.0):
        self.assertTrue(self.spin_until(future.done, timeout), "no answer from ROS")
        return future.result()

    def set_emergency_stop(self, active: bool):
        request = SetParameters.Request()
        request.parameters = [Parameter("emergency_stop_active", value=active).to_parameter_msg()]
        self.assertTrue(self.wait(self.parameters.call_async(request)).results[0].successful)

    def test_1_the_gate_is_the_only_publisher_of_the_drive_command(self):
        def names():
            return [p.node_name for p in self.node.get_publishers_info_by_topic(DRIVE_TOPIC)]

        self.spin_until(lambda: names() == ["safety_gate_consumer"], 20.0)
        self.assertEqual(names(), ["safety_gate_consumer"])

    def test_2_a_denial_stops_the_robot_while_nav2_still_asks_for_motion(self):
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x, goal.pose.pose.position.y = TARGET
        goal.pose.pose.orientation.w = 1.0
        handle = self.wait(self.navigate.send_goal_async(goal))
        self.assertTrue(handle.accepted)
        try:
            self.assertTrue(self.spin_until(lambda: self.speed > MOVING, 40.0), "the robot never started")
            self.set_emergency_stop(True)
            self.spin_sim(1.5)  # time to see the denial and brake
            speeds, requests = [], []
            end = self.now() + 2.0
            while self.now() < end:
                rclpy.spin_once(self.node, timeout_sec=0.05)
                speeds.append(self.speed)
                requests.append(self.requested)
            print(f"denied for 2 s: max speed {max(speeds):.3f}, max requested {max(requests):.3f}")
            self.assertLess(max(speeds), STILL, "the robot moved during a denial")
            self.assertGreater(max(requests), STILL, "Nav2 asked for no motion, so this proves nothing")
            self.set_emergency_stop(False)
            self.assertTrue(self.spin_until(lambda: self.speed > MOVING, 40.0), "the robot did not resume")
        finally:
            self.set_emergency_stop(False)
            self.wait(handle.cancel_goal_async())


if __name__ == "__main__":
    unittest.main()
