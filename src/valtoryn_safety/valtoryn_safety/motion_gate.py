"""Fail-closed motion gate that consumes the safety-gate verdict (issue #88).

The safety monitor is read-only: it publishes a verdict and nothing acts on
it. This module is the pure core of the consumer (``safety_gate_consumer_node``).
It turns a verdict plus a requested velocity into the velocity that may be
sent to the drive.

Fail-closed rule: a missing or stale verdict, or a DENY verdict, always gives
zero velocity. So does a missing or stale request: the node repeats its output
at a fixed rate with a new time stamp, so the drive's own command timeout cannot
notice that navigation has stopped asking for motion. A command that is not a
finite number also gives zero. An
``ALLOW_DEGRADED`` verdict scales the command down by
``degraded_speed_scale``.

This is not a safety-rated stop path. The protective function stays in the
independent safety domain; this code only stops asking for motion.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .safety_gate import Verdict

DEFAULT_GATE_TIMEOUT_S = 0.5
DEFAULT_REQUEST_TIMEOUT_S = 0.5  # the drive controller's cmd_vel_timeout
DEFAULT_DEGRADED_SPEED_SCALE = 0.5

REASON_ALLOW = "allow"
REASON_ALLOW_DEGRADED = "allow_degraded"
REASON_DENY = "deny"
REASON_NO_VERDICT = "no_gate_verdict"
REASON_STALE = "gate_stale"
REASON_NO_REQUEST = "no_request"
REASON_REQUEST_STALE = "request_stale"
REASON_INVALID = "invalid_command"


@dataclass(frozen=True)
class MotionCommand:
    """Velocity that may be sent to the drive, and why."""

    linear_x: float
    angular_z: float
    allowed: bool
    reason: str


class MotionGateCore:
    """Verdict in, motion out. Transport-free so it is unit-testable."""

    def __init__(
        self,
        gate_timeout: float = DEFAULT_GATE_TIMEOUT_S,
        degraded_speed_scale: float = DEFAULT_DEGRADED_SPEED_SCALE,
        request_timeout: float = DEFAULT_REQUEST_TIMEOUT_S,
    ) -> None:
        if not math.isfinite(gate_timeout) or gate_timeout <= 0.0:
            raise ValueError("gate_timeout must be a positive finite number")
        if not math.isfinite(request_timeout) or request_timeout <= 0.0:
            raise ValueError("request_timeout must be a positive finite number")
        if (
            not math.isfinite(degraded_speed_scale)
            or not 0.0 <= degraded_speed_scale <= 1.0
        ):
            raise ValueError(
                "degraded_speed_scale must be a finite number from 0.0 to 1.0"
            )
        self.gate_timeout = gate_timeout
        self.degraded_speed_scale = degraded_speed_scale
        self.request_timeout = request_timeout
        self.last_verdict: Verdict | None = None
        self._receipt: float | None = None
        self._request: tuple[float, float, float] | None = None

    def on_gate(self, verdict: Verdict, receipt: float) -> None:
        """Record a verdict received at ``receipt`` (monotonic seconds)."""
        self.last_verdict = verdict
        self._receipt = receipt

    def on_request(self, linear_x: float, angular_z: float, receipt: float) -> None:
        """Record a velocity request received at ``receipt`` (monotonic seconds)."""
        self._request = (linear_x, angular_z, receipt)

    def output(self, now: float) -> MotionCommand:
        """Velocity to publish at ``now`` for the last request, if it is still current."""
        linear_x, angular_z, receipt = self._request or (0.0, 0.0, now)
        command = self.command(linear_x, angular_z, now)
        if not command.allowed:
            return command
        if self._request is None:
            return MotionCommand(0.0, 0.0, False, REASON_NO_REQUEST)
        if not abs(now - receipt) <= self.request_timeout:
            return MotionCommand(0.0, 0.0, False, REASON_REQUEST_STALE)
        return command

    def command(self, linear_x: float, angular_z: float, now: float) -> MotionCommand:
        """Velocity to publish at ``now``: the request, a scaled request, or zero."""
        if self.last_verdict is None or self._receipt is None:
            return MotionCommand(0.0, 0.0, False, REASON_NO_VERDICT)
        age = now - self._receipt
        if (
            not math.isfinite(age)
            or age > self.gate_timeout
            or age < -self.gate_timeout
        ):
            return MotionCommand(0.0, 0.0, False, REASON_STALE)
        if self.last_verdict is Verdict.DENY:
            return MotionCommand(0.0, 0.0, False, REASON_DENY)
        if not (math.isfinite(linear_x) and math.isfinite(angular_z)):
            return MotionCommand(0.0, 0.0, False, REASON_INVALID)
        if self.last_verdict is Verdict.ALLOW_DEGRADED:
            scale = self.degraded_speed_scale
            return MotionCommand(
                linear_x * scale,
                angular_z * scale,
                True,
                REASON_ALLOW_DEGRADED,
            )
        return MotionCommand(linear_x, angular_z, True, REASON_ALLOW)
