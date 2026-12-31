"""Bounded hardware connection state tracking and recovery management.

Tracks driver link state transitions, heartbeat timeouts, connection loss
detection, bounded exponential-backoff recovery attempts (never infinite
retry loops), and a bounded ring buffer of hardware communication errors.

NOTE: Software-side link supervision does not replace an independent
hardware watchdog, STO circuit, or certified safety channel.
"""
from __future__ import annotations

import enum
import math
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from typing import Any, Callable


class ConnectionState(str, enum.Enum):
    """Explicit connection lifecycle states for a hardware or HIL link."""

    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    DEGRADED = "DEGRADED"
    RECOVERING = "RECOVERING"
    FAULTED = "FAULTED"
    SHUTDOWN = "SHUTDOWN"


_ALLOWED_TRANSITIONS: dict[ConnectionState, frozenset[ConnectionState]] = {
    ConnectionState.DISCONNECTED: frozenset(
        {ConnectionState.CONNECTING, ConnectionState.FAULTED, ConnectionState.SHUTDOWN}
    ),
    ConnectionState.CONNECTING: frozenset(
        {
            ConnectionState.CONNECTED,
            ConnectionState.DEGRADED,
            ConnectionState.DISCONNECTED,
            ConnectionState.FAULTED,
            ConnectionState.SHUTDOWN,
        }
    ),
    ConnectionState.CONNECTED: frozenset(
        {
            ConnectionState.DEGRADED,
            ConnectionState.RECOVERING,
            ConnectionState.DISCONNECTED,
            ConnectionState.FAULTED,
            ConnectionState.SHUTDOWN,
        }
    ),
    ConnectionState.DEGRADED: frozenset(
        {
            ConnectionState.CONNECTED,
            ConnectionState.RECOVERING,
            ConnectionState.DISCONNECTED,
            ConnectionState.FAULTED,
            ConnectionState.SHUTDOWN,
        }
    ),
    ConnectionState.RECOVERING: frozenset(
        {
            ConnectionState.CONNECTED,
            ConnectionState.DEGRADED,
            ConnectionState.FAULTED,
            ConnectionState.DISCONNECTED,
            ConnectionState.SHUTDOWN,
        }
    ),
    ConnectionState.FAULTED: frozenset(
        {ConnectionState.DISCONNECTED, ConnectionState.SHUTDOWN}
    ),
    ConnectionState.SHUTDOWN: frozenset({ConnectionState.DISCONNECTED}),
}


@dataclass(frozen=True)
class ConnectionConfig:
    """Bounded timeout and retry settings for a hardware connection."""

    connect_timeout_s: float = 2.0
    comm_timeout_s: float = 2.0
    max_retries: int = 3
    initial_backoff_s: float = 0.25
    max_backoff_s: float = 5.0
    backoff_multiplier: float = 2.0
    max_error_history: int = 32

    def __post_init__(self) -> None:
        if not math.isfinite(self.connect_timeout_s) or self.connect_timeout_s <= 0.0:
            raise ValueError("connect_timeout_s must be positive and finite")
        if not math.isfinite(self.comm_timeout_s) or self.comm_timeout_s <= 0.0:
            raise ValueError("comm_timeout_s must be positive and finite")
        if isinstance(self.max_retries, bool) or self.max_retries < 0:
            raise ValueError("max_retries must be a non-negative integer")
        if not math.isfinite(self.initial_backoff_s) or self.initial_backoff_s < 0.0:
            raise ValueError("initial_backoff_s must be non-negative and finite")
        if not math.isfinite(self.max_backoff_s) or self.max_backoff_s < self.initial_backoff_s:
            raise ValueError("max_backoff_s must be finite and >= initial_backoff_s")
        if not math.isfinite(self.backoff_multiplier) or self.backoff_multiplier < 1.0:
            raise ValueError("backoff_multiplier must be finite and >= 1.0")
        if isinstance(self.max_error_history, bool) or self.max_error_history < 1:
            raise ValueError("max_error_history must be >= 1")


@dataclass(frozen=True)
class ConnectionErrorRecord:
    """Single bounded-history communication error entry."""

    timestamp: float
    state: str
    error: str
    attempt: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ConnectionManager:
    """Thread-safe connection state machine with bounded backoff retries."""

    def __init__(
        self,
        name: str,
        config: ConnectionConfig | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.name = name
        self.config = config or ConnectionConfig()
        self._clock: Callable[[], float] = clock or time.monotonic
        self._lock = threading.RLock()
        self._state = ConnectionState.DISCONNECTED
        self._last_heartbeat: float | None = None
        self._last_error: str = ""
        self._retry_count = 0
        self._next_retry_at: float | None = None
        self._total_failures = 0
        self._total_recoveries = 0
        self._errors: deque[ConnectionErrorRecord] = deque(
            maxlen=self.config.max_error_history
        )

    @property
    def state(self) -> ConnectionState:
        with self._lock:
            return self._state

    @property
    def retry_count(self) -> int:
        with self._lock:
            return self._retry_count

    @property
    def retries_exhausted(self) -> bool:
        with self._lock:
            return self._retry_count >= self.config.max_retries

    def _now(self, now: float | None) -> float:
        return self._clock() if now is None else float(now)

    def _transition(self, target: ConnectionState) -> None:
        if target == self._state:
            return
        if target not in _ALLOWED_TRANSITIONS[self._state]:
            raise ValueError(
                f"connection {self.name!r}: invalid transition "
                f"{self._state.value} -> {target.value}"
            )
        self._state = target

    def begin_connect(self, *, now: float | None = None) -> None:
        with self._lock:
            if self._state == ConnectionState.FAULTED:
                raise RuntimeError(
                    f"connection {self.name!r} is FAULTED; call reset() before reconnecting"
                )
            if self._state == ConnectionState.SHUTDOWN:
                raise RuntimeError(
                    f"connection {self.name!r} is SHUTDOWN; call reset() before reconnecting"
                )
            self._now(now)
            self._transition(ConnectionState.CONNECTING)

    def mark_connected(self, *, now: float | None = None) -> None:
        ts = self._now(now)
        with self._lock:
            was_recovering = self._state == ConnectionState.RECOVERING
            self._transition(ConnectionState.CONNECTED)
            self._last_heartbeat = ts
            self._retry_count = 0
            self._next_retry_at = None
            self._last_error = ""
            if was_recovering:
                self._total_recoveries += 1

    def mark_degraded(self, reason: str, *, now: float | None = None) -> None:
        ts = self._now(now)
        with self._lock:
            self._record_error(reason, ts)
            if self._state in (
                ConnectionState.CONNECTED,
                ConnectionState.CONNECTING,
                ConnectionState.RECOVERING,
            ):
                self._transition(ConnectionState.DEGRADED)

    def record_heartbeat(self, *, now: float | None = None) -> None:
        ts = self._now(now)
        if not math.isfinite(ts):
            raise ValueError("heartbeat timestamp must be finite")
        with self._lock:
            if self._state in (
                ConnectionState.CONNECTED,
                ConnectionState.DEGRADED,
                ConnectionState.RECOVERING,
            ):
                self._last_heartbeat = ts
                if self._state == ConnectionState.DEGRADED:
                    self._transition(ConnectionState.CONNECTED)

    def heartbeat_age_s(self, *, now: float | None = None) -> float | None:
        ts = self._now(now)
        with self._lock:
            if self._last_heartbeat is None:
                return None
            return ts - self._last_heartbeat

    def is_healthy(self, *, now: float | None = None) -> bool:
        ts = self._now(now)
        with self._lock:
            if self._state != ConnectionState.CONNECTED or self._last_heartbeat is None:
                return False
            age = ts - self._last_heartbeat
            return math.isfinite(age) and 0.0 <= age <= self.config.comm_timeout_s

    def check_timeout(self, *, now: float | None = None) -> bool:
        """Return True if a timeout transition to DEGRADED/FAULTED occurred."""
        ts = self._now(now)
        with self._lock:
            if self._state != ConnectionState.CONNECTED or self._last_heartbeat is None:
                return False
            age = ts - self._last_heartbeat
            if math.isfinite(age) and age <= self.config.comm_timeout_s:
                return False
            self._record_error(
                f"communication_timeout(age={age:.3f}s>{self.config.comm_timeout_s:.3f}s)",
                ts,
            )
            self._transition(ConnectionState.DEGRADED)
            return True

    def record_failure(self, error: str, *, now: float | None = None) -> ConnectionState:
        """Record a link failure, compute backoff, and latch FAULTED once exhausted."""
        ts = self._now(now)
        with self._lock:
            self._total_failures += 1
            self._retry_count += 1
            self._record_error(error, ts)
            if self._state == ConnectionState.SHUTDOWN:
                return self._state
            if self._retry_count > self.config.max_retries:
                self._next_retry_at = None
                self._transition(ConnectionState.FAULTED)
                return self._state
            backoff = min(
                self.config.max_backoff_s,
                self.config.initial_backoff_s
                * (self.config.backoff_multiplier ** (self._retry_count - 1)),
            )
            self._next_retry_at = ts + backoff
            if self._state in (ConnectionState.CONNECTED, ConnectionState.DEGRADED):
                self._transition(ConnectionState.RECOVERING)
            elif self._state == ConnectionState.CONNECTING:
                self._transition(ConnectionState.DISCONNECTED)
            return self._state

    def can_retry(self, *, now: float | None = None) -> bool:
        ts = self._now(now)
        with self._lock:
            if self._state in (
                ConnectionState.FAULTED,
                ConnectionState.SHUTDOWN,
                ConnectionState.CONNECTED,
            ):
                return False
            if self._retry_count >= self.config.max_retries:
                return False
            if self._next_retry_at is not None and ts < self._next_retry_at:
                return False
            return True

    def attempt_recovery(
        self,
        connect_fn: Callable[[], None],
        *,
        now: float | None = None,
    ) -> bool:
        """Perform a single bounded recovery attempt if eligible.

        Never loops infinitely: callers schedule future attempts using
        ``next_retry_at`` until ``FAULTED`` is latched.
        """
        ts = self._now(now)
        with self._lock:
            if not self.can_retry(now=ts):
                return False
            if self._state == ConnectionState.DISCONNECTED:
                self._transition(ConnectionState.CONNECTING)
            elif self._state in (ConnectionState.CONNECTED, ConnectionState.DEGRADED):
                self._transition(ConnectionState.RECOVERING)
        try:
            connect_fn()
        except Exception as exc:  # noqa: BLE001 - capture driver error cleanly
            self.record_failure(f"{type(exc).__name__}: {exc}", now=ts)
            return False
        self.mark_connected(now=ts)
        return True

    def shutdown(self, *, now: float | None = None) -> None:
        with self._lock:
            self._now(now)
            self._next_retry_at = None
            self._transition(ConnectionState.SHUTDOWN)

    def reset(self, *, operator_confirmed: bool = False) -> None:
        """Clear FAULTED or SHUTDOWN back to DISCONNECTED (requires confirmation)."""
        with self._lock:
            if self._state == ConnectionState.FAULTED and not operator_confirmed:
                raise ValueError(
                    f"connection {self.name!r} requires operator_confirmed=True to clear FAULTED"
                )
            self._next_retry_at = None
            self._retry_count = 0
            self._last_heartbeat = None
            self._last_error = ""
            self._transition(ConnectionState.DISCONNECTED)

    def _record_error(self, error: str, ts: float) -> None:
        self._last_error = str(error)
        self._errors.append(
            ConnectionErrorRecord(
                timestamp=ts,
                state=self._state.value,
                error=self._last_error,
                attempt=self._retry_count,
            )
        )

    def health_snapshot(self, *, now: float | None = None) -> dict[str, Any]:
        ts = self._now(now)
        with self._lock:
            age = None if self._last_heartbeat is None else ts - self._last_heartbeat
            return {
                "name": self.name,
                "state": self._state.value,
                "healthy": self.is_healthy(now=ts),
                "retry_count": self._retry_count,
                "max_retries": self.config.max_retries,
                "retries_exhausted": self._retry_count >= self.config.max_retries,
                "total_failures": self._total_failures,
                "total_recoveries": self._total_recoveries,
                "heartbeat_age_s": None if age is None else round(age, 4),
                "next_retry_at": self._next_retry_at,
                "last_error": self._last_error,
                "recent_errors": [rec.to_dict() for rec in self._errors],
            }
