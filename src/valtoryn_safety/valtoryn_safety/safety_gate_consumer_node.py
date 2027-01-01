#!/usr/bin/env python3
"""Fail-closed velocity gate that consumes the safety-gate verdict (issue #88).

The safety monitor only publishes a verdict. This node is the consumer that
acts on it:

- subscribes to ``SafetyGateStatus`` on ``safety_gate_status``;
- subscribes to the requested velocity on ``cmd_vel_in`` (``TwistStamped``);
- publishes the velocity that may be sent to the drive on ``cmd_vel_out``
  at ``publish_rate``.

Topic names are relative, so one gate per robot can run in the robot's namespace.

The rule lives in :class:`valtoryn_safety.motion_gate.MotionGateCore`: no
verdict, a stale verdict, or DENY publishes zero, and so does a request older
than ``request_timeout``. ALLOW passes the request through. ALLOW_DEGRADED scales it by ``degraded_speed_scale``.

This node is not a safety-rated stop path. It only stops asking for motion;
the protective function stays in the independent safety domain. It must be
the only publisher of the drive command topic, so route Nav2 to
``cmd_vel_in`` and let this node publish the controller topic.

The node needs ROS 2 (rclpy, geometry_msgs, valtoryn_interfaces). The policy
core is unit-tested without ROS in
``src/valtoryn_safety/test/test_motion_gate.py``.
"""
from __future__ import annotations

import math
import time

from .motion_gate import (
    DEFAULT_DEGRADED_SPEED_SCALE,
    DEFAULT_GATE_TIMEOUT_S,
    DEFAULT_REQUEST_TIMEOUT_S,
    MotionGateCore,
)
from .safety_gate import (
    Verdict,
    stamp_from_message_age,
    verdict_from_code,
)
from .safety_monitor_node import message_age_seconds

DEFAULT_PUBLISH_RATE_HZ = 20.0


def main() -> int:
    try:
        import rclpy
        from geometry_msgs.msg import TwistStamped
        from rclpy.node import Node
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

        from valtoryn_interfaces.msg import SafetyGateStatus
    except ImportError as exc:  # pragma: no cover - ROS not installed here
        raise SystemExit(
            "safety_gate_consumer_node requires ROS 2 (rclpy, geometry_msgs, "
            "valtoryn_interfaces); run on a ROS 2 host"
        ) from exc

    class SafetyGateConsumerNode(Node):
        def __init__(self) -> None:
            super().__init__("safety_gate_consumer")
            self.declare_parameter("gate_timeout", DEFAULT_GATE_TIMEOUT_S)
            self.declare_parameter("request_timeout", DEFAULT_REQUEST_TIMEOUT_S)
            self.declare_parameter("degraded_speed_scale", DEFAULT_DEGRADED_SPEED_SCALE)
            self.declare_parameter("publish_rate", DEFAULT_PUBLISH_RATE_HZ)
            self.declare_parameter("gate_topic", "safety_gate_status")
            self.declare_parameter("input_topic", "cmd_vel_in")
            self.declare_parameter("output_topic", "cmd_vel_out")

            self._core = MotionGateCore(
                gate_timeout=float(self.get_parameter("gate_timeout").value),
                degraded_speed_scale=float(
                    self.get_parameter("degraded_speed_scale").value
                ),
                request_timeout=float(self.get_parameter("request_timeout").value),
            )
            publish_rate = float(self.get_parameter("publish_rate").value)
            if not math.isfinite(publish_rate) or publish_rate <= 0.0:
                raise ValueError("publish_rate must be a positive finite number")

            self._last_reason: str | None = None

            # A verdict is liveness information, so it must be fresh on
            # arrival; a latched replay of an old verdict must not enable
            # motion. Same QoS choice as the safety monitor.
            qos = QoSProfile(
                reliability=ReliabilityPolicy.RELIABLE,
                durability=DurabilityPolicy.VOLATILE,
                depth=1,
            )
            self.create_subscription(
                SafetyGateStatus,
                str(self.get_parameter("gate_topic").value),
                self._on_gate,
                qos,
            )
            self.create_subscription(
                TwistStamped,
                str(self.get_parameter("input_topic").value),
                self._on_request,
                10,
            )
            self._pub = self.create_publisher(
                TwistStamped, str(self.get_parameter("output_topic").value), 10
            )
            self.create_timer(1.0 / publish_rate, self._tick)

        def _message_stamp(self, msg_stamp) -> float:
            receipt = time.monotonic()
            now_ns = self.get_clock().now().nanoseconds
            age = message_age_seconds(msg_stamp.sec, msg_stamp.nanosec, now_ns)
            return stamp_from_message_age(receipt, age)

        def _on_gate(self, msg: SafetyGateStatus) -> None:
            try:
                verdict = verdict_from_code(int(msg.verdict))
            except ValueError:
                # An unknown code is not a reason to trust the gate.
                verdict = Verdict.DENY
            else:
                motion_allowed = getattr(msg, "motion_allowed", None)
                if motion_allowed is not None:
                    expected = verdict in (Verdict.ALLOW, Verdict.ALLOW_DEGRADED)
                    if bool(motion_allowed) != expected:
                        verdict = Verdict.DENY
            self._core.on_gate(verdict, self._message_stamp(msg.stamp))

        def _on_request(self, msg: TwistStamped) -> None:
            self._core.on_request(
                float(msg.twist.linear.x),
                float(msg.twist.angular.z),
                self._message_stamp(msg.header.stamp),
            )

        def _tick(self) -> None:
            command = self._core.output(time.monotonic())
            out = TwistStamped()
            out.header.stamp = self.get_clock().now().to_msg()
            out.twist.linear.x = command.linear_x
            out.twist.angular.z = command.angular_z
            self._pub.publish(out)
            if command.reason != self._last_reason:
                self._last_reason = command.reason
                if command.allowed:
                    self.get_logger().info(f"motion gate {command.reason}")
                else:
                    self.get_logger().warn(
                        f"motion gate {command.reason}: motion blocked"
                    )

    rclpy.init()
    node = SafetyGateConsumerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        # A signal can shut the context down before this block runs.
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
