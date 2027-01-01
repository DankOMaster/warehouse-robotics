"""Production observability: structured logging, metrics, tracing, alerts, and circuit breaker.

Standard-library implementation requiring zero external runtime dependencies.
Designed to attach cleanly to ``OrderService``, ``MultiAgentPlatform``, and
``SelfOptimizationEngine`` without exposing secrets in logs or metrics.
"""
from __future__ import annotations

import enum
import json
import math
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping, TypeVar

from .deployment_config import APP_VERSION, evaluate_deployment

T = TypeVar("T")

_REDACTED_KEYS = frozenset(
    {"token", "tokens", "api_token", "apikey", "secret", "secrets", "password", "passwords", "authorization", "key"}
)
_KEY_SPLIT_RE = re.compile(r"[^a-zA-Z0-9]+|(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _is_sensitive_key(name: str) -> bool:
    lk = name.lower()
    if lk in _REDACTED_KEYS:
        return True
    words = [w.lower() for w in _KEY_SPLIT_RE.split(name) if w]
    return any(w in _REDACTED_KEYS for w in words)


def _redact_value(val: Any) -> Any:
    if isinstance(val, Mapping):
        return _redact(val)
    if isinstance(val, list):
        return [_redact_value(item) for item in val]
    if isinstance(val, tuple):
        return tuple(_redact_value(item) for item in val)
    return val


def _redact(fields: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in fields.items():
        key_str = str(k)
        if _is_sensitive_key(key_str):
            out[key_str] = "[REDACTED]"
        else:
            out[key_str] = _redact_value(v)
    return out


class StructuredLogger:
    """Thread-safe JSON-lines logger with correlation IDs and secret redaction."""

    _LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}

    def __init__(self, service: str = "valtoryn-fleet-api", *, level: str = "INFO", max_entries: int = 500) -> None:
        self.service = service
        self.level = level.upper() if level.upper() in self._LEVELS else "INFO"
        self._lock = threading.RLock()
        self.entries: deque[dict[str, Any]] = deque(maxlen=max_entries)

    def log(
        self,
        level: str,
        event: str,
        *,
        correlation_id: str = "",
        agent_id: str = "",
        task_id: str = "",
        fields: Mapping[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        lvl = level.upper()
        if self._LEVELS.get(lvl, 20) < self._LEVELS[self.level]:
            return None
        record: dict[str, Any] = {
            "ts": round(time.time(), 3),
            "level": lvl,
            "service": self.service,
            "version": APP_VERSION,
            "event": event,
        }
        if correlation_id:
            record["correlation_id"] = correlation_id
        if agent_id:
            record["agent_id"] = agent_id
        if task_id:
            record["task_id"] = task_id
        if fields:
            record["fields"] = _redact(fields)
        with self._lock:
            self.entries.appendleft(record)
        return record

    def to_json_lines(self, limit: int = 50) -> str:
        with self._lock:
            return "\n".join(json.dumps(e) for e in list(self.entries)[:limit])


class MetricsRegistry:
    """Thread-safe counters, gauges, and latency summaries with Prometheus export."""

    _NAME_RE = re.compile(r"^[a-zA-Z_:][a-zA-Z0-9_:]*$")

    def __init__(self, max_samples: int = 256) -> None:
        self._lock = threading.RLock()
        self._counters: dict[str, float] = {}
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, deque[float]] = {}
        self._histogram_totals: dict[str, tuple[int, float]] = {}
        self._max_samples = max(1, int(max_samples))

    def _validate_name(self, name: str) -> None:
        if not isinstance(name, str) or not self._NAME_RE.fullmatch(name):
            raise ValueError(f"invalid Prometheus metric name: {name!r}")

    def inc(self, name: str, value: float = 1.0) -> None:
        self._validate_name(name)
        with self._lock:
            self._counters[name] = self._counters.get(name, 0.0) + float(value)

    def set_gauge(self, name: str, value: float) -> None:
        self._validate_name(name)
        if not math.isfinite(value):
            return
        with self._lock:
            self._gauges[name] = float(value)

    def observe(self, name: str, value: float) -> None:
        self._validate_name(name)
        if not math.isfinite(value):
            return
        val = float(value)
        with self._lock:
            buf = self._histograms.setdefault(name, deque(maxlen=self._max_samples))
            buf.append(val)
            prev_count, prev_sum = self._histogram_totals.get(name, (0, 0.0))
            self._histogram_totals[name] = (prev_count + 1, prev_sum + val)

    def _summary(self, samples: deque[float], total_count: int, total_sum: float) -> dict[str, float]:
        ordered = sorted(samples)
        n = len(ordered)
        p95_idx = min(n - 1, max(0, int(math.ceil(0.95 * n)) - 1))
        return {
            "count": float(total_count),
            "sum": round(total_sum, 4),
            "avg": round(total_sum / total_count, 4),
            "min": round(ordered[0], 4),
            "max": round(ordered[-1], 4),
            "p95": round(ordered[p95_idx], 4),
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "counters": {k: round(v, 4) for k, v in sorted(self._counters.items())},
                "gauges": {k: round(v, 4) for k, v in sorted(self._gauges.items())},
                "latencies": {
                    k: self._summary(v, *self._histogram_totals[k])
                    for k, v in sorted(self._histograms.items())
                    if v
                },
            }

    def prometheus_text(self) -> str:
        """Render metrics in Prometheus text exposition format."""
        snap = self.snapshot()
        lines: list[str] = []
        for k, v in snap["counters"].items():
            lines.append(f"# TYPE {k} counter")
            lines.append(f"{k} {v}")
        for k, v in snap["gauges"].items():
            lines.append(f"# TYPE {k} gauge")
            lines.append(f"{k} {v}")
        for k, s in snap["latencies"].items():
            lines.append(f"# TYPE {k} summary")
            lines.append(f"{k}_sum {s['sum']}")
            lines.append(f"{k}_count {int(s['count'])}")
            lines.append(f'{k}{{quantile="0.95"}} {s["p95"]}')
        return "\n".join(lines) + ("\n" if lines else "")


@dataclass
class TraceSpan:
    """Lightweight distributed tracing span."""

    trace_id: str
    span_id: str
    name: str
    parent_span_id: str = ""
    start_time: float = 0.0
    end_time: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "OK"

    @property
    def duration_ms(self) -> float | None:
        if self.end_time is None:
            return None
        return round(max(0.0, (self.end_time - self.start_time) * 1000.0), 3)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration_ms"] = self.duration_ms
        return d


class Tracer:
    """In-memory bounded span recorder."""

    def __init__(self, max_spans: int = 300) -> None:
        self._lock = threading.RLock()
        self.spans: deque[TraceSpan] = deque(maxlen=max_spans)

    def start_span(
        self,
        name: str,
        *,
        trace_id: str = "",
        parent_span_id: str = "",
        attributes: Mapping[str, Any] | None = None,
    ) -> TraceSpan:
        return TraceSpan(
            trace_id=trace_id or uuid.uuid4().hex[:16],
            span_id=uuid.uuid4().hex[:8],
            name=name,
            parent_span_id=parent_span_id,
            start_time=time.monotonic(),
            attributes=_redact(attributes or {}),
        )

    def finish_span(self, span: TraceSpan, *, status: str = "OK") -> TraceSpan:
        span.end_time = time.monotonic()
        span.status = status
        with self._lock:
            self.spans.appendleft(span)
        return span


@dataclass(frozen=True)
class MetricAlertRule:
    """Threshold alert evaluated against actual recorded metric values."""

    rule_id: str
    metric: str
    operator: str  # gt | gte | lt | lte
    threshold: float
    severity: str = "WARNING"  # WARNING | CRITICAL
    description: str = ""


class AlertManager:
    """Evaluates real metric snapshots against configurable threshold rules."""

    def __init__(self, rules: list[MetricAlertRule] | None = None, max_history: int = 200) -> None:
        self.rules = list(rules or [])
        self._lock = threading.RLock()
        self.active_alerts: dict[str, dict[str, Any]] = {}
        self.history: deque[dict[str, Any]] = deque(maxlen=max_history)

    def evaluate(self, metrics: Mapping[str, float]) -> list[dict[str, Any]]:
        fired: list[dict[str, Any]] = []
        now = round(time.time(), 3)
        with self._lock:
            for rule in self.rules:
                if rule.metric not in metrics:
                    continue
                val = float(metrics[rule.metric])
                hit = (
                    (rule.operator == "gt" and val > rule.threshold)
                    or (rule.operator == "gte" and val >= rule.threshold)
                    or (rule.operator == "lt" and val < rule.threshold)
                    or (rule.operator == "lte" and val <= rule.threshold)
                )
                if hit:
                    alert = {
                        "rule_id": rule.rule_id,
                        "metric": rule.metric,
                        "value": round(val, 4),
                        "threshold": rule.threshold,
                        "severity": rule.severity,
                        "description": rule.description,
                        "ts": now,
                    }
                    self.active_alerts[rule.rule_id] = alert
                    self.history.appendleft(alert)
                    fired.append(alert)
                else:
                    self.active_alerts.pop(rule.rule_id, None)
        return fired

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active_count": len(self.active_alerts),
                "active": list(self.active_alerts.values()),
                "history": list(self.history)[:25],
            }


class CircuitState(str, enum.Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Minimal dependency circuit breaker (CLOSED -> OPEN -> HALF_OPEN)."""

    def __init__(self, *, failure_threshold: int = 3, recovery_timeout_s: float = 30.0) -> None:
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_timeout_s = max(0.1, float(recovery_timeout_s))
        self._lock = threading.Lock()
        self.state = CircuitState.CLOSED
        self.failures = 0
        self.opened_at: float | None = None
        self._half_open_probe_in_flight = False

    def call(self, fn: Callable[[], T], *, now: float | None = None) -> T:
        ts = time.monotonic() if now is None else float(now)
        is_probe = False
        with self._lock:
            if self.state == CircuitState.OPEN:
                if self.opened_at is not None and (ts - self.opened_at) >= self.recovery_timeout_s:
                    self.state = CircuitState.HALF_OPEN
                    self._half_open_probe_in_flight = True
                    is_probe = True
                else:
                    raise RuntimeError("circuit breaker is OPEN")
            elif self.state == CircuitState.HALF_OPEN:
                if self._half_open_probe_in_flight:
                    raise RuntimeError("circuit breaker is HALF_OPEN")
                self._half_open_probe_in_flight = True
                is_probe = True
        try:
            result = fn()
        except BaseException:
            with self._lock:
                self.failures += 1
                if is_probe or self.failures >= self.failure_threshold:
                    self.state = CircuitState.OPEN
                    self.opened_at = ts
                if is_probe:
                    self._half_open_probe_in_flight = False
            raise
        with self._lock:
            self.failures = 0
            self.state = CircuitState.CLOSED
            self.opened_at = None
            if is_probe:
                self._half_open_probe_in_flight = False
        return result


def readiness_report(
    env: dict[str, str] | None = None,
    *,
    dependencies_ok: bool = True,
) -> dict[str, Any]:
    """Return structured liveness/readiness probe payload."""
    dep = evaluate_deployment(env)
    ready = bool(dep["valid"] and dependencies_ok)
    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "live": True,
        "version": APP_VERSION,
        "profile": dep["profile"],
        "dependencies_ok": dependencies_ok,
        "issues": dep["issues"],
        "warnings": dep["warnings"],
    }
