#!/usr/bin/env python3
"""Event-driven warehouse workflow bus and order state-transition guard.

Provides an in-process, thread-safe event bus with:
  - Bounded event history (fixed memory footprint)
  - Idempotent event deduplication by ``event_id``
  - Safe subscriber dispatch with error isolation
  - Bounded retry queue and dead-letter inspection for failed handlers
  - Validated order state-transition matrix
"""
from __future__ import annotations

import threading
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

EVENT_TYPES: frozenset[str] = frozenset(
    {
        "OrderCreated",
        "OrderValidated",
        "InventoryReserved",
        "InventoryReservationFailed",
        "InventoryReleased",
        "PickingTaskCreated",
        "RobotAssigned",
        "PickingStarted",
        "PickingCompleted",
        "PackingQueued",
        "PackingStarted",
        "OrderFulfilled",
        "OrderFailed",
        "OrderCancelled",
        "TaskReassigned",
        "StationUnavailable",
        "StationRecovered",
        "ConsistencyAlert",
    }
)

# Allowed customer-order state transitions. Terminal states (FULFILLED, COMPLETED,
# CANCELLED) never leave their state; FAILED/PARTIAL may re-enter CREATED/QUEUED
# only via an explicit retry action.
VALID_ORDER_TRANSITIONS: dict[str, frozenset[str]] = {
    "CREATED": frozenset(
        {"CREATED", "QUEUED", "VALIDATED", "PICKING", "IN_TRANSIT", "PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "QUEUED": frozenset(
        {"QUEUED", "VALIDATED", "PICKING", "IN_TRANSIT", "PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "VALIDATED": frozenset(
        {"VALIDATED", "QUEUED", "PICKING", "IN_TRANSIT", "PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "PICKING": frozenset(
        {"PICKING", "IN_TRANSIT", "PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "IN_TRANSIT": frozenset(
        {"IN_TRANSIT", "PICKING", "PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "PACKING": frozenset(
        {"PACKING", "FULFILLED", "COMPLETED", "PARTIAL", "FAILED", "CANCELLED"}
    ),
    "PARTIAL": frozenset({"PARTIAL", "CREATED", "QUEUED", "PICKING", "FAILED", "CANCELLED"}),
    "FAILED": frozenset({"FAILED", "CREATED", "QUEUED", "CANCELLED"}),
    "FULFILLED": frozenset({"FULFILLED"}),
    "COMPLETED": frozenset({"COMPLETED"}),
    "CANCELLED": frozenset({"CANCELLED"}),
}


def validate_order_transition(current_status: str, target_status: str) -> bool:
    """Return True when ``current_status -> target_status`` is permitted."""
    cur = current_status.strip().upper()
    nxt = target_status.strip().upper()
    allowed = VALID_ORDER_TRANSITIONS.get(cur)
    if allowed is None:
        return False
    return nxt in allowed


@dataclass(frozen=True)
class WarehouseEvent:
    """One immutable warehouse domain event."""

    event_id: str
    event_type: str
    timestamp: float
    order_id: str = ""
    task_id: str = ""
    robot_id: str = ""
    sku: str = ""
    station_id: str = ""
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _RetryEntry:
    event: WarehouseEvent
    handler_name: str
    handler: Callable[[WarehouseEvent], None]
    attempts: int
    last_error: str
    failed_at: float


class WarehouseEventBus:
    """Thread-safe, idempotent event bus with bounded retry & dead-letter storage."""

    def __init__(
        self,
        *,
        max_events: int = 500,
        max_dedup_keys: int = 2000,
        max_retries: int = 3,
    ) -> None:
        self._lock = threading.RLock()
        self._events: deque[WarehouseEvent] = deque(maxlen=max_events)
        self._seen_order: deque[str] = deque(maxlen=max_dedup_keys)
        self._seen_set: set[str] = set()
        self._max_dedup_keys = max_dedup_keys
        self._max_retries = max(1, int(max_retries))
        self._subscribers: dict[str, list[tuple[str, Callable[[WarehouseEvent], None]]]] = {}
        self._retry_queue: deque[_RetryEntry] = deque(maxlen=200)
        self._dead_letter: deque[dict[str, Any]] = deque(maxlen=100)
        self._counts: Counter[str] = Counter()
        self._duplicates_ignored = 0
        self._seq = 0

    def subscribe(
        self,
        event_type: str,
        handler: Callable[[WarehouseEvent], None],
        *,
        name: str = "",
    ) -> None:
        """Register ``handler`` for ``event_type`` (or ``'*'`` for all events)."""
        if event_type != "*" and event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {event_type!r}")
        label = name or getattr(handler, "__name__", "subscriber")
        with self._lock:
            self._subscribers.setdefault(event_type, []).append((label, handler))

    def _remember(self, event_id: str) -> bool:
        """Record ``event_id``; return False if it was already processed."""
        if event_id in self._seen_set:
            return False
        if len(self._seen_order) >= self._max_dedup_keys:
            evicted = self._seen_order.popleft()
            self._seen_set.discard(evicted)
        self._seen_order.append(event_id)
        self._seen_set.add(event_id)
        return True

    def emit(
        self,
        event_type: str,
        *,
        timestamp: float,
        event_id: str | None = None,
        order_id: str = "",
        task_id: str = "",
        robot_id: str = "",
        sku: str = "",
        station_id: str = "",
        payload: dict[str, Any] | None = None,
    ) -> WarehouseEvent | None:
        """Publish an event idempotently. Returns ``None`` if duplicate ``event_id``."""
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {event_type!r}")
        with self._lock:
            if event_id is None:
                self._seq += 1
                eid = f"evt-{self._seq:06d}"
            else:
                eid = event_id.strip()
                if not eid:
                    raise ValueError("event_id must be non-empty")
            if not self._remember(eid):
                self._duplicates_ignored += 1
                return None
            event = WarehouseEvent(
                event_id=eid,
                event_type=event_type,
                timestamp=round(float(timestamp), 3),
                order_id=order_id,
                task_id=task_id,
                robot_id=robot_id,
                sku=sku,
                station_id=station_id,
                payload=dict(payload or {}),
            )
            self._events.appendleft(event)
            self._counts[event_type] += 1
            handlers = list(self._subscribers.get(event_type, ())) + list(
                self._subscribers.get("*", ())
            )
        for label, handler in handlers:
            try:
                handler(event)
            except Exception as exc:
                with self._lock:
                    self._retry_queue.append(
                        _RetryEntry(
                            event=event,
                            handler_name=label,
                            handler=handler,
                            attempts=1,
                            last_error=f"{type(exc).__name__}: {exc}",
                            failed_at=round(time.time(), 3),
                        )
                    )
        return event

    def retry_failed(self) -> dict[str, int]:
        """Re-attempt queued handler failures up to ``max_retries``."""
        with self._lock:
            pending = list(self._retry_queue)
            self._retry_queue.clear()
        recovered = 0
        requeued = 0
        dead_lettered = 0
        for entry in pending:
            try:
                entry.handler(entry.event)
                recovered += 1
            except Exception as exc:
                entry.attempts += 1
                entry.last_error = f"{type(exc).__name__}: {exc}"
                with self._lock:
                    if entry.attempts >= self._max_retries:
                        self._dead_letter.appendleft(
                            {
                                "event_id": entry.event.event_id,
                                "event_type": entry.event.event_type,
                                "handler": entry.handler_name,
                                "attempts": entry.attempts,
                                "error": entry.last_error,
                                "failed_at": round(time.time(), 3),
                            }
                        )
                        dead_lettered += 1
                    else:
                        self._retry_queue.append(entry)
                        requeued += 1
        return {
            "recovered": recovered,
            "requeued": requeued,
            "dead_lettered": dead_lettered,
        }

    def list_events(
        self,
        *,
        limit: int = 80,
        event_type: str = "",
        order_id: str = "",
    ) -> list[dict[str, Any]]:
        et = event_type.strip()
        oid = order_id.strip()
        with self._lock:
            out: list[dict[str, Any]] = []
            for evt in self._events:
                if et and evt.event_type != et:
                    continue
                if oid and evt.order_id != oid:
                    continue
                out.append(evt.to_dict())
                if len(out) >= limit:
                    break
            return out

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "total_emitted": sum(self._counts.values()),
                "buffered_count": len(self._events),
                "duplicates_ignored": self._duplicates_ignored,
                "retry_queue_size": len(self._retry_queue),
                "dead_letter_count": len(self._dead_letter),
                "by_type": dict(sorted(self._counts.items())),
                "dead_letters": list(self._dead_letter)[:10],
            }

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
            self._seen_order.clear()
            self._seen_set.clear()
            self._retry_queue.clear()
            self._dead_letter.clear()
            self._counts.clear()
            self._duplicates_ignored = 0
            self._seq = 0
