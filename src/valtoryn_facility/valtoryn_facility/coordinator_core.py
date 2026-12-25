"""``FleetCoordinatorBase``: the state of the fleet coordinator and its small accessors.

Split out of ``coordinator.py`` (roadmap step 4.2). The behaviour is in the mixins that
``FleetCoordinator`` combines with this class.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .dispatch import (
    DEFAULT_MIN_BATTERY,
    RobotState,
)
from .facility_model import FacilityMap
from .coordinator_models import (
    OrderState,
    TERMINAL_STATES,
    ChargeTask,
    RobotHold,
    ProgressReport,
    Order,
)


class FleetCoordinatorBase:
    """Reservation/queue baseline over one facility model and a robot set."""

    def __init__(
        self,
        facility: FacilityMap,
        robots: dict[str, RobotState],
        min_battery: float = DEFAULT_MIN_BATTERY,
        battery_range_m: float = 400.0,
        charge_threshold: float = 0.30,
        charge_resume: float = 0.80,
        charge_rate: float = 0.01,
        progress_stale_after: float = 60.0,
        avoid_occupied_nodes: bool = False,
    ) -> None:
        if progress_stale_after < 0:
            raise ValueError("progress_stale_after must be >= 0")
        self.facility = facility
        self.robots = robots
        self.min_battery = min_battery
        self.battery_range_m = battery_range_m
        self.charge_threshold = charge_threshold
        self.charge_resume = charge_resume
        self.charge_rate = charge_rate
        self.progress_stale_after = progress_stale_after
        self.avoid_occupied_nodes = avoid_occupied_nodes
        self.orders: list[Order] = []
        self.node_owner: dict[str, str] = {}
        self.edge_owner: dict[str, str] = {}
        self.routes: dict[str, tuple[str, ...]] = {}
        self.route_edges: dict[str, tuple[str, ...]] = {}
        self.route_index: dict[str, int] = {}
        self.offline: set[str] = set()
        self.paused: set[str] = set()
        self.dynamic_blocked_nodes: dict[str, str] = {}
        self.dynamic_blocked_edges: dict[str, str] = {}
        self.yield_tasks: dict[str, str] = {}
        self._resume_after_yield: dict[str, list[str]] = {}
        self._yield_cooldown_until: dict[str, float] = {}
        # Indexes that keep lookups independent of backlog size: the order-id
        # index, the PENDING worklist and each robot's active order. Without them
        # every submit/lookup/complete scanned ``self.orders`` and per-order cost
        # grew with the queue (measured by the ``cycle`` benchmark workload).
        self._by_key: dict[str, Order] = {}
        self._by_id: dict[str, Order] = {}
        self._pending: list[Order] = []
        self._active: dict[str, Order] = {}
        self._offline_completions: dict[str, float] = {}
        self.charge_tasks: dict[str, ChargeTask] = {}
        self.holds: dict[str, RobotHold] = {}
        # Latest robot-reported progress/ETA per robot. Runtime-only: these
        # statements describe a live route and are dropped on restart and when
        # the route ends (``_release``).
        self.progress: dict[str, ProgressReport] = {}
        self.last_t = 0.0
        self.events: list[str] = []
        self.events_logged = 0  # total ever logged; ``events`` keeps only the newest
        # Derived KPI and bottleneck analytics accumulators (not persisted in snapshot).
        self._analytics_t0: float | None = None
        self._analytics_now: float = 0.0
        self._robot_busy_s: dict[str, float] = {}
        self._robot_charging_s: dict[str, float] = {}
        self._charge_cycles: dict[str, int] = {}
        self._robot_orders_completed: dict[str, int] = {}
        self._node_reserved_at: dict[str, float] = {}
        self._edge_reserved_at: dict[str, float] = {}
        self._node_reserved_s: dict[str, float] = {}
        self._edge_reserved_s: dict[str, float] = {}
        self._node_res_count: dict[str, int] = {}
        self._edge_res_count: dict[str, int] = {}
        self._node_wait_s: dict[str, float] = {}
        self._edge_wait_s: dict[str, float] = {}
        self._node_wait_count: dict[str, int] = {}
        self._edge_wait_count: dict[str, int] = {}
        self._order_blocked_since: dict[str, tuple[float, set[str], set[str]]] = {}

    def _touch_time(self, t: float | None) -> float:
        now = self.last_t if t is None else float(t)
        if now > self._analytics_now:
            self._analytics_now = now
        if self._analytics_t0 is None:
            self._analytics_t0 = now
        else:
            self._analytics_t0 = min(self._analytics_t0, now)
        return now

    def _set_node_owner(self, node_id: str, robot_id: str, t: float) -> None:
        prev = self.node_owner.get(node_id)
        if prev != robot_id:
            if prev is not None:
                self._del_node_owner(node_id, t)
            self._node_reserved_at[node_id] = t
            self._node_res_count[node_id] = self._node_res_count.get(node_id, 0) + 1
        elif node_id not in self._node_reserved_at:
            self._node_reserved_at[node_id] = t
        self.node_owner[node_id] = robot_id

    def _del_node_owner(self, node_id: str, t: float) -> None:
        if node_id in self.node_owner:
            del self.node_owner[node_id]
        start = self._node_reserved_at.pop(node_id, None)
        if start is not None:
            self._node_reserved_s[node_id] = self._node_reserved_s.get(node_id, 0.0) + max(
                0.0, t - start
            )

    def _set_edge_owner(self, edge_id: str, robot_id: str, t: float) -> None:
        prev = self.edge_owner.get(edge_id)
        if prev != robot_id:
            if prev is not None:
                self._del_edge_owner(edge_id, t)
            self._edge_reserved_at[edge_id] = t
            self._edge_res_count[edge_id] = self._edge_res_count.get(edge_id, 0) + 1
        elif edge_id not in self._edge_reserved_at:
            self._edge_reserved_at[edge_id] = t
        self.edge_owner[edge_id] = robot_id

    def _del_edge_owner(self, edge_id: str, t: float) -> None:
        if edge_id in self.edge_owner:
            del self.edge_owner[edge_id]
        start = self._edge_reserved_at.pop(edge_id, None)
        if start is not None:
            self._edge_reserved_s[edge_id] = self._edge_reserved_s.get(edge_id, 0.0) + max(
                0.0, t - start
            )

    # ---- dispatch -----------------------------------------------------
    def _all_blocked_nodes(self, exclude_robot: str | None = None) -> set[str]:
        blocked = {
            n for n, owner in self.node_owner.items() if owner != exclude_robot
        }
        blocked.update(self.dynamic_blocked_nodes)
        return blocked

    def _all_blocked_edges(self, exclude_robot: str | None = None) -> set[str]:
        blocked = {
            e for e, owner in self.edge_owner.items() if owner != exclude_robot
        }
        blocked.update(self.dynamic_blocked_edges)
        return blocked

    def _occupied_node_owners(self) -> dict[str, str]:
        if not self.avoid_occupied_nodes:
            return {}
        return {
            robot.at_node: robot_id
            for robot_id, robot in self.robots.items()
            if robot.at_node
        }

    # ---- execution ----------------------------------------------------
    def active_order(self, robot_id: str) -> Order | None:
        return self._active.get(robot_id)

    def _now(self, now: float | None) -> float:
        return self.last_t if now is None else float(now)

    def _remaining_route(self, robot_id: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        route = self.routes.get(robot_id, ())
        edges = self.route_edges.get(robot_id, ())
        idx = self.route_index.get(robot_id, 0)
        return route[idx:], edges[idx:]

    # ---- reporting ----------------------------------------------------
    def _order(self, order_id: str) -> Order:
        order = self._by_id.get(order_id)
        if order is None:
            raise KeyError(f"unknown order {order_id!r}")
        return order

    def order(self, order_id: str) -> Order:
        """Look an order up by id through the index (backlog-independent)."""
        return self._order(order_id)

    def has_order(self, order_id: str) -> bool:
        return order_id in self._by_id

    def record_event(self, t: float, message: str) -> None:
        """Append an externally observed event (monitors, gateways) to the log."""
        self._log(t, message)

    def _log(self, t: float, message: str) -> None:
        self._touch_time(t)
        self.last_t = max(self.last_t, float(t))
        self.events.append(f"t={t:.2f} {message}")
        self.events_logged += 1
        excess = len(self.events) - self.MAX_EVENTS
        if excess > 0:
            del self.events[:excess]

    def prune_terminal(self, keep: int) -> int:
        """Drop the oldest finished orders, keeping the newest ``keep``.

        Only COMPLETED/FAILED/REJECTED orders are removed (never PENDING,
        IN_PROGRESS or NEEDS_VERIFICATION). Their idempotency keys are
        forgotten with them, so a replay of a pruned key creates a new order:
        choose ``keep`` larger than the WMS retry window. Returns the number
        removed."""
        if keep < 0:
            raise ValueError("keep must be >= 0")
        finished = [o for o in self.orders if o.state in TERMINAL_STATES]
        doomed = finished[: max(0, len(finished) - keep)]
        if not doomed:
            return 0
        gone = {id(o) for o in doomed}
        self.orders = [o for o in self.orders if id(o) not in gone]
        for order in doomed:
            self._by_id.pop(order.order_id, None)
            if self._by_key.get(order.idempotency_key) is order:
                del self._by_key[order.idempotency_key]
        return len(doomed)

    def pending_orders(self) -> list[Order]:
        return list(self._pending)

    def unfinished_orders(self) -> list[Order]:
        return [
            o
            for o in self.orders
            if o.state not in TERMINAL_STATES
            and o.state is not OrderState.NEEDS_VERIFICATION
        ]

    def snapshot(self) -> dict[str, Any]:
        return {
            "orders": [order.snapshot() for order in self.orders],
            "robots": {
                robot_id: {
                    "at_node": robot.at_node,
                    "available": robot.available,
                    "battery": round(robot.battery, 4),
                    "offline": robot_id in self.offline,
                    "paused": robot_id in self.paused,
                    "yielding": robot_id in self.yield_tasks,
                    "charging": robot_id in self.charge_tasks,
                    "charge_docked": (
                        self.charge_tasks[robot_id].docked
                        if robot_id in self.charge_tasks
                        else False
                    ),
                    "held": robot_id in self.holds,
                    "progress": self.progress_view(robot_id),
                }
                for robot_id, robot in sorted(self.robots.items())
            },
            "reservations": {
                "nodes": dict(sorted(self.node_owner.items())),
                "edges": dict(sorted(self.edge_owner.items())),
            },
            "events": list(self.events),
        }

    # The event log is a diagnostic ring buffer: it is persisted and returned
    # in every snapshot, so it must not grow without bound.
    MAX_EVENTS = 10_000

    if TYPE_CHECKING:
        # Methods that live in the other mixins, declared here so that each mixin can call them with
        # checked types. mypy verifies that each one matches the real definition.
        def _release(self, robot_id: str, t: float | None = None) -> None: ...
        def _try_reserve(self, robot_id: str, node_ids: tuple[str, ...], edge_ids: tuple[str, ...], t: float | None = None) -> bool: ...
        def _hold_or_release(self, order: Order, reason: str, t: float) -> None: ...
        def _finalise(self, order: Order, t: float) -> Order: ...
        def _detach_robot(self, order: Order, t: float | None = None) -> None: ...
        def resume_robot(self, robot_id: str, t: float = 0.0, reason: str = "instantAction stopPause") -> bool: ...
        def pause_robot(self, robot_id: str, t: float = 0.0, reason: str = "instantAction startPause") -> bool: ...
        def reroute_impacted(self, t: float = 0.0) -> list[str]: ...
        def progress_view(self, robot_id: str | None, now: float | None = None) -> dict[str, Any] | None: ...
        def detect_deadlocks(self) -> list[dict[str, Any]]: ...
        def assign_pending(self, t: float = 0.0) -> list[Order]: ...
        def _has_chargers(self) -> bool: ...
        def _finish_yield(self, robot_id: str, t: float, cooldown_s: float = 0.0) -> None: ...
        def _finish_charge(self, robot_id: str, t: float) -> None: ...
