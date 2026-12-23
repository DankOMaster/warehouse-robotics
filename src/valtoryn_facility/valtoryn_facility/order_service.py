"""``OrderService``: the domain layer between the HTTP handlers and the fleet coordinator.

Split out of ``api.py`` (roadmap step 4.1). The core (construction, persistence and small
helpers) is here; the read side is in ``order_queries`` and the command side in
``order_commands``; ``OrderService`` is the three together.
"""
from __future__ import annotations

import math
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .coordinator import FleetCoordinator, Order
from .dispatch import RobotState
from .facility_model import FacilityMap
from .state_io import save_state
from .telemetry_store import ShiftRecorder
from .api_common import ORDER_NOT_FOUND, ROBOT_NOT_FOUND, ApiError, PersistenceFailed, _is_number
from .order_commands import OrderCommandsMixin
from .order_queries import OrderQueriesMixin


class OrderServiceBase:
    """Order intake and execution service over one coordinator.

    Every public method is thread-safe: the HTTP server is threaded and the
    coordinator is not. State lives in the coordinator's dictionaries;
    when ``state_path`` is given, every mutating call also writes the full
    coordinator state to that file atomically (see ``state_io``), so a
    restart preserves orders, idempotency keys, reservations and charge
    tasks. Without it the service is in-memory only.
    """

    def __init__(
        self,
        facility: FacilityMap,
        coordinator: FleetCoordinator,
        clock: Callable[[], float] | None = None,
        order_prefix: str = "ord",
        state_path: str | None = None,
        allow_client_time: bool = True,
        max_terminal_orders: int | None = None,
        sim_controller: Any = None,
        history_db: str | Path | None = None,
    ) -> None:
        # Retention: keep at most this many finished orders in memory and in
        # the state file (None keeps everything).
        self.max_terminal_orders = max_terminal_orders
        # ``allow_client_time`` keeps the simulator/test contract where callers
        # supply ``time``. Deployments that face untrusted clients should pass
        # False so every timestamp comes from the server clock.
        self.allow_client_time = allow_client_time
        self.facility = facility
        self.coordinator = coordinator
        self._clock = clock or time.monotonic
        self._order_prefix = order_prefix
        self._state_path = state_path
        self._sim_controller = sim_controller
        self.recorder = ShiftRecorder(history_db)
        self._lock = threading.RLock()
        self._order_seq = 0
        self._twin: Any = None
        # Rebuild the key index from the coordinator so a service restored
        # from a state file still recognises idempotent replays.
        self._keys: dict[str, str] = {
            order.idempotency_key: order.order_id
            for order in coordinator.orders
        }

    @property
    def twin(self) -> Any:
        if self._twin is None:
            from .twin_engine import TwinEngine

            self._twin = TwinEngine(self)
        return self._twin

    def _persist(self) -> None:
        if self.max_terminal_orders is not None:
            removed = self.coordinator.prune_terminal(self.max_terminal_orders)
            if removed:
                remaining = {o.idempotency_key for o in self.coordinator.orders}
                self._keys = {k: v for k, v in self._keys.items() if k in remaining}
        if self._state_path is not None:
            try:
                save_state(self.coordinator, self._state_path)
            except OSError as exc:
                raise PersistenceFailed(str(exc)) from exc
        self.record_shift_frame()

    # ---- helpers ------------------------------------------------------
    def now(self) -> float:
        return self._clock()

    def _time(self, body: dict[str, Any]) -> float:
        if "time" not in body:
            return self.now()
        if not self.allow_client_time:
            raise ApiError(
                400,
                "INVALID_REQUEST",
                "'time' is not accepted; timestamps come from the server clock",
            )
        value = body["time"]
        if not _is_number(value) or not math.isfinite(value):
            raise ApiError(
                400, "INVALID_REQUEST", "'time' must be a finite number"
            )
        return float(value)

    def _order(self, order_id: str) -> Order:
        try:
            return self.coordinator.order(order_id)
        except KeyError:
            raise ApiError(404, ORDER_NOT_FOUND, f"unknown order {order_id!r}") from None

    def _robot(self, robot_id: str) -> RobotState:
        robot = self.coordinator.robots.get(robot_id)
        if robot is None:
            raise ApiError(404, ROBOT_NOT_FOUND, f"unknown robot {robot_id!r}")
        return robot

    def _next_order_id(self) -> str:
        while True:
            self._order_seq += 1
            candidate = f"{self._order_prefix}-{self._order_seq:04d}"
            if not self.coordinator.has_order(candidate):
                return candidate

    @staticmethod
    def _string(body: dict[str, Any], name: str, required: bool = True) -> str:
        value = body.get(name)
        if value is None:
            if required:
                raise ApiError(400, "INVALID_REQUEST", f"'{name}' is required")
            return ""
        if not isinstance(value, str) or not value.strip():
            raise ApiError(400, "INVALID_REQUEST", f"'{name}' must be a non-empty string")
        return value.strip()

    def record_shift_frame(self, force: bool = False) -> bool:
        """Sample current coordinator telemetry into the SQLite shift log."""
        with self._lock:
            dash = self.dashboard_state()
            return self.recorder.record_snapshot(
                t=float(dash["coordinator_time"]),
                robots=dash["robots"],
                reservations=dash["reservations"],
                orders=dash["orders"],
                analytics=dash["analytics"],
                holds=dash["holds"],
                coordinator_events=list(self.coordinator.events),
                force=force,
            )


class OrderService(OrderCommandsMixin, OrderQueriesMixin, OrderServiceBase):
    """WMS-facing order and robot operations over one fleet coordinator."""
