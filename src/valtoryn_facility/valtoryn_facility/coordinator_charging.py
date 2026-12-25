"""Battery and charging behaviour of the fleet coordinator.

Split out of ``coordinator.py`` (roadmap step 4.2); the methods are unchanged.
"""
from __future__ import annotations


import math
from typing import TYPE_CHECKING, Any

from .coordinator_models import (
    ChargeTask,
    RobotHold,
)


if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{name} must be a finite number, got {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return number


class ChargingMixin(_Host):
    """Battery state and charge tasks, mixed into ``FleetCoordinator``."""

    # ---- charging -----------------------------------------------------
    def _has_chargers(self) -> bool:
        return any(
            asset.available and asset.parent_node in self.facility.nodes
            for asset in self.facility.assets_of_type("charging_station")
        )

    def maybe_send_to_charge(self, robot_id: str, t: float = 0.0) -> bool:
        """Dispatch an idle, low-battery robot to the nearest reachable charger.

        Returns True when a charge route was reserved. The robot keeps its
        normal lane reservations while driving to the station, so charging
        obeys the same traffic rules as order work. A robot already at a
        charger node docks immediately; one with an empty battery (0%) is
        stranded and is left alone rather than sent driving on nothing."""
        robot = self.robots.get(robot_id)
        if robot is None:
            return False
        if (
            not robot.available
            or robot_id in self.offline
            or robot_id in self.paused
            or robot_id in self.yield_tasks
            or robot_id in self._active
            or robot_id in self.charge_tasks
        ):
            return False
        if not (0.0 < robot.battery < self.charge_threshold):
            return False

        # Charger contention: a charger node hosts at most one robot — skip
        # nodes already claimed by another robot's charge task (docked or
        # still en route).
        claimed = {
            task.charge_node
            for rid, task in self.charge_tasks.items()
            if rid != robot_id
        }
        best: tuple[str, Any] | None = None
        for asset in self.facility.assets_of_type("charging_station"):
            if not asset.available or asset.parent_node not in self.facility.nodes:
                continue
            node_id = asset.parent_node
            if node_id in claimed:
                continue
            route = self.facility.shortest_path(
                robot.at_node,
                node_id,
                blocked_nodes=self.node_owner,
                blocked_edges=self.edge_owner,
            )
            if route is not None and (
                best is None or route.duration < best[1].duration
            ):
                best = (node_id, route)
        if best is None:
            return False

        charge_node, route = best
        if not self._try_reserve(robot_id, route.node_ids, route.edge_ids, t=t):
            return False

        self._touch_time(t)
        self._charge_cycles[robot_id] = self._charge_cycles.get(robot_id, 0) + 1
        robot.available = False
        self.routes[robot_id] = route.node_ids
        self.route_edges[robot_id] = route.edge_ids
        self.route_index[robot_id] = 0
        task = ChargeTask(
            robot_id=robot_id,
            charge_node=charge_node,
            node_ids=route.node_ids,
            started_at=t,
            docked=not route.edge_ids,
            docked_at=t if not route.edge_ids else None,
        )
        self.charge_tasks[robot_id] = task
        self._log(
            t,
            f"{robot_id} dispatched to charger at {charge_node} "
            f"(battery {robot.battery:.0%})",
        )
        return True

    def _finish_charge(self, robot_id: str, t: float) -> None:
        robot = self.robots[robot_id]
        self._release(robot_id, t=t)
        robot.available = True
        self.routes.pop(robot_id, None)
        self.route_edges.pop(robot_id, None)
        self.route_index.pop(robot_id, None)
        task = self.charge_tasks.pop(robot_id, None)
        if task is not None:
            self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
                0.0, t - task.started_at
            )
        self._log(t, f"{robot_id} charged to {robot.battery:.0%}; back in service")

    def set_battery(self, robot_id: str, level: float, t: float = 0.0) -> None:
        """Record a *reported* state of charge (0..1) and react to it.

        This is the live-gateway counterpart of ``consume_distance``/``tick``
        (which model battery in simulation): a docked robot that reports at or
        above ``charge_resume`` returns to service, and an idle robot below
        ``charge_threshold`` is sent to a charger. Raises ``ValueError`` for a
        non-numeric, boolean, non-finite or out-of-range level and ``KeyError``
        for an unknown robot."""
        numeric_level = _finite_number(level, "battery level")
        if not (0.0 <= numeric_level <= 1.0):
            raise ValueError(f"battery level must be within 0..1, got {level!r}")
        robot = self.robots[robot_id]
        robot.battery = numeric_level
        task = self.charge_tasks.get(robot_id)
        if task is not None:
            if task.docked and robot.battery >= self.charge_resume:
                self._finish_charge(robot_id, t)
        else:
            self.maybe_send_to_charge(robot_id, t)

    def consume_distance(self, robot_id: str, distance: float) -> None:
        """Drain battery according to distance travelled (metres).

        Raises ``ValueError`` for a non-numeric, boolean, non-finite or
        negative distance and ``KeyError`` for an unknown robot."""
        travel = _finite_number(distance, "distance")
        if travel < 0.0:
            raise ValueError(f"distance must be >= 0, got {distance!r}")
        robot = self.robots[robot_id]
        robot.battery = min(1.0, max(0.0, robot.battery - travel / self.battery_range_m))

    def abort_charge(self, robot_id: str, t: float = 0.0, reason: str = "charge route failed") -> bool:
        """Give up a charge task whose route could not be driven.

        Like a failed outcome mid-route, the robot's position is unconfirmed,
        so it is held (last node, lane, node ahead stay reserved) rather than
        released. A robot that already reached its charger (route finished)
        is simply returned to service. Returns False if no charge task exists."""
        task = self.charge_tasks.get(robot_id)
        if task is None:
            return False
        route = self.routes.get(robot_id, ())
        index = self.route_index.get(robot_id, 0)
        edges = self.route_edges.get(robot_id, ())
        del self.charge_tasks[robot_id]
        self._robot_charging_s[robot_id] = self._robot_charging_s.get(robot_id, 0.0) + max(
            0.0, t - task.started_at
        )
        self._release(robot_id, t=t)
        robot = self.robots[robot_id]
        for container in (self.routes, self.route_edges, self.route_index):
            container.pop(robot_id, None)
        if not route or index >= len(route) - 1:
            robot.available = True
            self._log(t, f"{robot_id} charge task aborted at {robot.at_node} ({reason})")
            return True
        keep_nodes = tuple(route[index : index + 2])
        keep_edges = tuple(edges[index : index + 1])
        for node_id in keep_nodes:
            self._set_node_owner(node_id, robot_id, t)
        for edge_id in keep_edges:
            self._set_edge_owner(edge_id, robot_id, t)
        robot.available = False
        self.holds[robot_id] = RobotHold(robot_id, reason, t, "", keep_nodes, keep_edges)
        self._log(t, f"{robot_id} held at {route[index]} ({reason})")
        return True
