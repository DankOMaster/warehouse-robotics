"""Configurable deterministic recovery policies, deduplication, and heartbeat guards.

Provides explicit recovery strategies (immediate, delayed, retry-before-reassign,
priority-based, least-cost eligible), idempotent failure-event deduplication, and
stale/delayed heartbeat rejection so transient glitches never resurrect a failed
robot or trigger duplicate task ownership.
"""
from __future__ import annotations

import math
import threading
from collections import deque
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class RecoveryStrategy(str, Enum):
    """Deterministic recovery strategy applied when a robot fails."""

    IMMEDIATE_REASSIGN = "IMMEDIATE_REASSIGN"
    DELAYED_REASSIGN = "DELAYED_REASSIGN"
    RETRY_BEFORE_REASSIGN = "RETRY_BEFORE_REASSIGN"
    PRIORITY_BASED_REASSIGN = "PRIORITY_BASED_REASSIGN"
    LEAST_COST_ELIGIBLE = "LEAST_COST_ELIGIBLE"


class RecoveryAction(str, Enum):
    """Action returned by the deterministic policy evaluator."""

    REASSIGN_NOW = "REASSIGN_NOW"
    WAIT_DELAY = "WAIT_DELAY"
    RETRY_ROBOT = "RETRY_ROBOT"
    ESCALATE_TIMEOUT = "ESCALATE_TIMEOUT"
    IGNORE_DUPLICATE = "IGNORE_DUPLICATE"


def _positive_finite(value: Any, name: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    num = float(value)
    if not math.isfinite(num) or (num < 0.0 if allow_zero else num <= 0.0):
        op = ">= 0" if allow_zero else "> 0"
        raise ValueError(f"{name} must be finite and {op}, got {value!r}")
    return num


@dataclass(frozen=True)
class RecoveryPolicyConfig:
    """Validated, serializable recovery policy and failure-detection timing."""

    strategy: RecoveryStrategy = RecoveryStrategy.IMMEDIATE_REASSIGN
    heartbeat_interval_s: float = 2.0
    heartbeat_timeout_s: float = 8.0
    comms_loss_timeout_s: float = 15.0
    task_timeout_s: float = 120.0
    stuck_duration_s: float = 15.0
    max_retries: int = 3
    retry_delay_s: float = 5.0
    backoff_multiplier: float = 1.5
    reassignment_delay_s: float = 5.0
    recovery_timeout_s: float = 30.0
    priority_immediate_threshold: int = 3
    allow_degraded_dispatch: bool = False
    duplicate_event_window_s: float = 10.0

    def __post_init__(self) -> None:
        if not isinstance(self.strategy, RecoveryStrategy):
            raise ValueError(f"invalid recovery strategy: {self.strategy!r}")
        _positive_finite(self.heartbeat_interval_s, "heartbeat_interval_s")
        _positive_finite(self.heartbeat_timeout_s, "heartbeat_timeout_s")
        _positive_finite(self.comms_loss_timeout_s, "comms_loss_timeout_s")
        _positive_finite(self.task_timeout_s, "task_timeout_s")
        _positive_finite(self.stuck_duration_s, "stuck_duration_s")
        _positive_finite(self.retry_delay_s, "retry_delay_s", allow_zero=True)
        _positive_finite(self.backoff_multiplier, "backoff_multiplier")
        _positive_finite(self.reassignment_delay_s, "reassignment_delay_s", allow_zero=True)
        _positive_finite(self.recovery_timeout_s, "recovery_timeout_s")
        _positive_finite(self.duplicate_event_window_s, "duplicate_event_window_s", allow_zero=True)
        if isinstance(self.max_retries, bool) or self.max_retries < 0:
            raise ValueError(f"max_retries must be an integer >= 0, got {self.max_retries!r}")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["strategy"] = self.strategy.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecoveryPolicyConfig:
        raw_strategy = data.get("strategy", RecoveryStrategy.IMMEDIATE_REASSIGN.value)
        strategy = (
            raw_strategy
            if isinstance(raw_strategy, RecoveryStrategy)
            else RecoveryStrategy(str(raw_strategy).upper())
        )
        return cls(
            strategy=strategy,
            heartbeat_interval_s=float(data.get("heartbeat_interval_s", 2.0)),
            heartbeat_timeout_s=float(data.get("heartbeat_timeout_s", 8.0)),
            comms_loss_timeout_s=float(data.get("comms_loss_timeout_s", 15.0)),
            task_timeout_s=float(data.get("task_timeout_s", 120.0)),
            stuck_duration_s=float(data.get("stuck_duration_s", 15.0)),
            max_retries=int(data.get("max_retries", 3)),
            retry_delay_s=float(data.get("retry_delay_s", 5.0)),
            backoff_multiplier=float(data.get("backoff_multiplier", 1.5)),
            reassignment_delay_s=float(data.get("reassignment_delay_s", 5.0)),
            recovery_timeout_s=float(data.get("recovery_timeout_s", 30.0)),
            priority_immediate_threshold=int(data.get("priority_immediate_threshold", 3)),
            allow_degraded_dispatch=bool(data.get("allow_degraded_dispatch", False)),
            duplicate_event_window_s=float(data.get("duplicate_event_window_s", 10.0)),
        )


@dataclass(frozen=True)
class RecoveryDecision:
    """Result of evaluating a failure under the configured policy."""

    action: RecoveryAction
    strategy: RecoveryStrategy
    reason: str
    wait_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.value,
            "strategy": self.strategy.value,
            "reason": self.reason,
            "wait_s": round(self.wait_s, 3),
        }


def evaluate_recovery_action(
    config: RecoveryPolicyConfig,
    *,
    elapsed_since_fault_s: float,
    attempts_so_far: int,
    task_priority: int = 0,
    is_duplicate: bool = False,
) -> RecoveryDecision:
    """Deterministically choose the next recovery action for a failed robot."""
    if is_duplicate:
        return RecoveryDecision(
            action=RecoveryAction.IGNORE_DUPLICATE,
            strategy=config.strategy,
            reason="duplicate failure event within deduplication window",
        )
    if elapsed_since_fault_s >= config.recovery_timeout_s:
        return RecoveryDecision(
            action=RecoveryAction.ESCALATE_TIMEOUT,
            strategy=config.strategy,
            reason=(
                f"elapsed {elapsed_since_fault_s:.2f}s >= "
                f"recovery_timeout_s {config.recovery_timeout_s:.2f}s"
            ),
        )
    strategy = config.strategy
    if strategy in (RecoveryStrategy.IMMEDIATE_REASSIGN, RecoveryStrategy.LEAST_COST_ELIGIBLE):
        return RecoveryDecision(
            action=RecoveryAction.REASSIGN_NOW,
            strategy=strategy,
            reason=f"strategy {strategy.value} reassigns immediately",
        )
    if strategy is RecoveryStrategy.DELAYED_REASSIGN:
        remaining = config.reassignment_delay_s - elapsed_since_fault_s
        if remaining > 0.0:
            return RecoveryDecision(
                action=RecoveryAction.WAIT_DELAY,
                strategy=strategy,
                reason=f"waiting {remaining:.2f}s before reassignment",
                wait_s=remaining,
            )
        return RecoveryDecision(
            action=RecoveryAction.REASSIGN_NOW,
            strategy=strategy,
            reason="reassignment delay elapsed",
        )
    if strategy is RecoveryStrategy.RETRY_BEFORE_REASSIGN:
        if attempts_so_far < config.max_retries:
            return RecoveryDecision(
                action=RecoveryAction.RETRY_ROBOT,
                strategy=strategy,
                reason=f"retry attempt {attempts_so_far + 1}/{config.max_retries}",
            )
        return RecoveryDecision(
            action=RecoveryAction.REASSIGN_NOW,
            strategy=strategy,
            reason=f"exhausted {config.max_retries} robot retry attempt(s)",
        )
    # PRIORITY_BASED_REASSIGN
    if task_priority >= config.priority_immediate_threshold:
        return RecoveryDecision(
            action=RecoveryAction.REASSIGN_NOW,
            strategy=strategy,
            reason=(
                f"task priority {task_priority} >= threshold "
                f"{config.priority_immediate_threshold}"
            ),
        )
    remaining = config.reassignment_delay_s - elapsed_since_fault_s
    if remaining > 0.0:
        return RecoveryDecision(
            action=RecoveryAction.WAIT_DELAY,
            strategy=strategy,
            reason=f"low-priority task waiting {remaining:.2f}s before reassignment",
            wait_s=remaining,
        )
    return RecoveryDecision(
        action=RecoveryAction.REASSIGN_NOW,
        strategy=strategy,
        reason="low-priority reassignment delay elapsed",
    )


class FailureEventDeduplicator:
    """Thread-safe bounded deduplicator preventing duplicate failure handling."""

    def __init__(self, window_s: float = 10.0, *, max_entries: int = 1000) -> None:
        self.window_s = max(0.0, float(window_s))
        self._max_entries = max(1, int(max_entries))
        self._lock = threading.RLock()
        self._seen: dict[tuple[str, str, str, str], float] = {}
        self._order: deque[tuple[str, str, str, str]] = deque()
        self.suppressed_count = 0

    def is_duplicate(
        self,
        robot_id: str,
        category: str,
        now: float,
        *,
        task_id: str = "",
        dedup_key: str = "",
    ) -> bool:
        """Return True if an identical failure event arrived inside ``window_s``."""
        key = (robot_id, category, task_id, dedup_key)
        with self._lock:
            prev_ts = self._seen.get(key)
            if prev_ts is not None and (now - prev_ts) <= self.window_s:
                self.suppressed_count += 1
                return True
            if key not in self._seen:
                self._order.append(key)
            self._seen[key] = float(now)
            while len(self._order) > self._max_entries:
                old = self._order.popleft()
                self._seen.pop(old, None)
            return False


class DelayedHeartbeatGuard:
    """Rejects stale heartbeats that arrive after a robot was marked failed."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._failed_at: dict[str, float] = {}
        self.rejected_stale_count = 0

    def mark_failed(self, robot_id: str, failed_at: float) -> None:
        with self._lock:
            self._failed_at[robot_id] = float(failed_at)

    def clear_failure(self, robot_id: str) -> None:
        with self._lock:
            self._failed_at.pop(robot_id, None)

    def accept_heartbeat(self, robot_id: str, heartbeat_ts: float) -> bool:
        """Return False if ``heartbeat_ts`` predates or equals the failure timestamp."""
        with self._lock:
            failed_at = self._failed_at.get(robot_id)
            if failed_at is not None and float(heartbeat_ts) <= failed_at:
                self.rejected_stale_count += 1
                return False
            return True
