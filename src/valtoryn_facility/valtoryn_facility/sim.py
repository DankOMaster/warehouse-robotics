#!/usr/bin/env python3
"""Deterministic fleet-coordination simulation over the facility lane graph.

This is a *software* simulation of the coordinator's traffic behaviour: robots
advance along their reserved lane routes at the facility speed limits, node by
node, with the clock advanced in fixed steps. It is NOT a physics simulation
and it does not exercise Gazebo, Nav2 or ros2_control. Multi-robot behaviour in
Gazebo is checked separately by tools/run_multi_robot_check.py and
tools/run_3robot_gazebo_check.py (weekly Simulation workflow).

What it does verify is coordination logic: reservation conflicts, queueing,
speed-limit handling, comms-loss store-and-forward and order lifecycle.
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Any

from .coordinator import FleetCoordinator
from .dispatch import OrderRequest
from .facility_model import FacilityMap


@dataclass
class Mover:
    robot_id: str
    node_ids: tuple[str, ...]
    edge_ids: tuple[str, ...]
    index: int = 0
    travelled_on_edge: float = 0.0
    distance: float = 0.0
    finished: bool = False


class FleetSimulator:
    def __init__(
        self,
        coordinator: FleetCoordinator,
        facility: FacilityMap | None = None,
        dt: float = 0.25,
        resolve_deadlocks: bool = False,
    ) -> None:
        if dt <= 0:
            raise ValueError("dt must be positive")
        self.coordinator = coordinator
        self.facility = facility or coordinator.facility
        self.dt = dt
        self.resolve_deadlocks = resolve_deadlocks
        self.time = 0.0
        self.movers: dict[str, Mover] = {}
        self.violations: list[str] = []

    # ---- bookkeeping ---------------------------------------------------
    def _sync_movers(self) -> None:
        # Drop movers whose route was cleared externally (e.g. hold or reassignment).
        for robot_id in [
            rid for rid in self.movers if rid not in self.coordinator.routes
        ]:
            del self.movers[robot_id]
        for robot_id, route in self.coordinator.routes.items():
            existing = self.movers.get(robot_id)
            if existing is not None and existing.node_ids == route:
                if not existing.finished:
                    continue
                # A finished mover is replaced only when the coordinator
                # started a new route (route_index reset to 0). A route that
                # is fully consumed but still held — e.g. a robot docked at
                # a charger while it recharges — must not respawn a mover at
                # index 0, which would walk the route backwards.
                if self.coordinator.route_index.get(robot_id, 0) >= len(route) - 1:
                    continue
            # A robot may take a second mission in the same simulation, and that
            # mission can have exactly the same route as the first (same pickup
            # and dropoff). A finished mover is always replaced, never reused.
            self.movers[robot_id] = Mover(
                robot_id=robot_id,
                node_ids=route,
                edge_ids=self.coordinator.route_edges[robot_id],
            )

    def _claim_violation(self, mover: Mover, edge_id: str) -> None:
        owner = self.coordinator.edge_owner.get(edge_id)
        if owner != mover.robot_id:
            self.violations.append(
                f"t={self.time:.2f} {mover.robot_id} traversing lane {edge_id!r} "
                f"held by {owner or 'nobody'}"
            )

    def _finish(self, mover: Mover) -> None:
        mover.finished = True
        self.coordinator.complete_route(mover.robot_id, self.time)

    def _step_mover(self, mover: Mover) -> None:
        if mover.finished:
            return
        if mover.robot_id in self.coordinator.paused:
            return
        if mover.index >= len(mover.node_ids) - 1:
            self._finish(mover)
            return

        edge_id = mover.edge_ids[mover.index]
        edge = self.facility.edges[edge_id]
        self._claim_violation(mover, edge_id)
        self.coordinator.advance_to(
            mover.robot_id, mover.node_ids[mover.index], self.time
        )

        length = self.facility.edge_length(edge)
        speed = self.facility.effective_speed(edge)
        advance = speed * self.dt
        mover.travelled_on_edge += advance
        mover.distance += advance
        active_order = self.coordinator.active_order(mover.robot_id)
        carrying = bool(
            active_order is not None
            and active_order.request.pickup_node in mover.node_ids[: mover.index + 1]
        )
        self.coordinator.consume_distance(mover.robot_id, advance, carrying=carrying)

        if mover.travelled_on_edge >= length - 1e-9:
            mover.index += 1
            mover.travelled_on_edge = 0.0
            self.coordinator.advance_to(
                mover.robot_id, mover.node_ids[mover.index], self.time
            )
            if mover.index >= len(mover.node_ids) - 1:
                self._finish(mover)

    # ---- driving -------------------------------------------------------
    def step(self) -> None:
        # Recharge docked robots first so a robot that resumes this tick can
        # be dispatched in the same step.
        self.coordinator.tick(self.dt, self.time)
        if self.resolve_deadlocks:
            self.coordinator.resolve_deadlocks(self.time)
        else:
            self.coordinator.assign_pending(self.time)
        # Idle robots below the charge threshold head for the best available
        # charger (or queue); expired reservations and station failovers run too.
        self.coordinator.evaluate_charging_and_energy(self.time)
        self._sync_movers()
        for mover in list(self.movers.values()):
            self._step_mover(mover)
        self.time += self.dt

    def run(self, max_seconds: float = 900.0) -> dict[str, Any]:
        while self.time < max_seconds:
            if (
                not self.coordinator.unfinished_orders()
                and not self.coordinator.charge_tasks
            ):
                break
            if (
                self.movers
                and not self.coordinator.pending_orders()
                and not self.coordinator.charge_tasks
                and all(mover.finished for mover in self.movers.values())
            ):
                # Every robot has reached its last node and no robot is still
                # driving to or sitting on a charger; anything still open is
                # waiting for a human (verification) or a reconnecting robot,
                # not for simulation time to pass.
                break
            self.step()
        if (
            self.coordinator.unfinished_orders() or self.coordinator.charge_tasks
        ) and self.time >= max_seconds:
            self.violations.append(
                f"simulation did not converge within {max_seconds:.0f}s"
            )
        return self.report()

    # ---- reporting -----------------------------------------------------
    def report(self) -> dict[str, Any]:
        snapshot = self.coordinator.snapshot()
        return {
            "sim_time": round(self.time, 3),
            "converged": not self.coordinator.unfinished_orders(),
            "violations": list(self.violations),
            "orders": snapshot["orders"],
            "robots": {
                robot_id: {
                    **state,
                    "distance": round(self.movers[robot_id].distance, 3)
                    if robot_id in self.movers
                    else 0.0,
                }
                for robot_id, state in snapshot["robots"].items()
            },
            "reservations": snapshot["reservations"],
            "events": snapshot["events"],
        }


class LiveSimController:
    """Thread-safe background runner for ``FleetSimulator`` behind ``OrderService``.

    Intended for interactive dashboard demonstrations (``serve_fleet_api.py --sim``)
    so submitted WMS orders execute along the facility graph in real time without
    requiring ROS/Gazebo. Not a physics simulator.
    """

    def __init__(
        self,
        coordinator: FleetCoordinator,
        dt: float = 0.25,
        speed: float = 1.0,
        resolve_deadlocks: bool = False,
    ) -> None:
        if not 0.25 <= speed <= 10.0:
            raise ValueError("speed must be between 0.25 and 10.0")
        self.coordinator = coordinator
        self.simulator = FleetSimulator(
            coordinator, dt=dt, resolve_deadlocks=resolve_deadlocks
        )
        self.simulator.time = float(coordinator.last_t)
        self.running = True
        self.speed = float(speed)
        self.service: Any = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_progress_index: dict[str, tuple[tuple[str, ...], int]] = {}
        self._demo_seq = 0
        self._tick_count = 0
        # Robots paused by the dynamic-obstacle hold below, so that block only ever
        # releases its own pauses. An operator pause or a VDA 5050 startPause (both
        # live in coordinator.paused) must survive until that same party resumes.
        self._obstacle_paused: set[str] = set()

    def attach_service(self, service: Any) -> None:
        self.service = service

    def clock(self) -> float:
        return round(self.simulator.time, 3)

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def set_running(self, running: bool) -> None:
        if self.service is not None:
            with self.service._lock:
                self.running = bool(running)
        else:
            self.running = bool(running)

    def set_speed(self, speed: float) -> None:
        if not 0.25 <= speed <= 10.0:
            raise ValueError("speed must be between 0.25 and 10.0")
        if self.service is not None:
            with self.service._lock:
                self.speed = float(speed)
        else:
            self.speed = float(speed)

    def _discrete_signature(self) -> tuple[Any, ...]:
        return (
            tuple((o.order_id, o.state.value, o.robot_id) for o in self.coordinator.orders),
            tuple(sorted((rid, r.at_node, r.available) for rid, r in self.coordinator.robots.items())),
            tuple(sorted(self.coordinator.node_owner.items())),
            tuple(sorted(self.coordinator.edge_owner.items())),
            tuple(sorted(self.coordinator.holds)),
            tuple(sorted((rid, ct.docked) for rid, ct in self.coordinator.charge_tasks.items())),
        )

    def _remaining_eta(self, mover: Mover) -> float:
        if mover.finished or mover.index >= len(mover.edge_ids):
            return 0.0
        total = 0.0
        for idx in range(mover.index, len(mover.edge_ids)):
            edge = self.simulator.facility.edges[mover.edge_ids[idx]]
            length = self.simulator.facility.edge_length(edge)
            speed = max(1e-6, self.simulator.facility.effective_speed(edge))
            if idx == mover.index:
                rem = max(0.0, length - mover.travelled_on_edge)
            else:
                rem = length
            total += rem / speed
        return total

    def _hold_robots_before_blocked_edges(self, blocked_edges, twin) -> None:
        """Pause robots about to enter a blocked edge; release only the ones paused here."""
        coord = self.coordinator
        for rid, edge_ids in list(coord.route_edges.items()):
            idx = coord.route_index.get(rid, 0)
            ahead_blocked = idx < len(edge_ids) and edge_ids[idx] in blocked_edges
            if ahead_blocked and rid not in coord.paused:
                coord.paused.add(rid)
                self._obstacle_paused.add(rid)
        for rid in list(self._obstacle_paused):
            held_edges = coord.route_edges.get(rid) or ()
            held_idx = coord.route_index.get(rid, 0)
            still_blocked = held_idx < len(held_edges) and held_edges[held_idx] in blocked_edges
            if still_blocked:
                continue
            self._obstacle_paused.discard(rid)
            # An e-stop that arrived meanwhile owns the pause now; leave it in place.
            if not twin.global_estop and rid not in twin.robot_estops:
                coord.paused.discard(rid)

    def step_once(self) -> None:
        lock = self.service._lock if self.service is not None else threading.RLock()
        with lock:
            # Drop movers whose route was cleared externally (e.g. mid-route hold).
            for rid in [
                rid for rid in self.simulator.movers if rid not in self.coordinator.routes
            ]:
                del self.simulator.movers[rid]
                self._last_progress_index.pop(rid, None)

            before = self._discrete_signature()
            self._tick_count += 1
            twin = getattr(self.service, "twin", None) if self.service is not None else None
            # Honor V2 dynamic obstacles before stepping: hold a robot whose next edge is
            # blocked and release it once that edge is clear (or it has no route). Only
            # robots held here are ever released here.
            if twin is not None:
                self._hold_robots_before_blocked_edges(twin.obstacles.active_blocked_edges(), twin)
            # Throttle expensive O(R*O) deadlock scans on large fleets (12-30 AMRs)
            # while still running them cleanly every ~1s of simulated time.
            if len(self.coordinator.robots) > 6 and self.simulator.resolve_deadlocks:
                orig_rd = self.simulator.resolve_deadlocks
                if self._tick_count % 4 != 1:
                    self.simulator.resolve_deadlocks = False
                try:
                    self.simulator.step()
                finally:
                    self.simulator.resolve_deadlocks = orig_rd
            else:
                self.simulator.step()
            if twin is not None:
                twin.on_tick(self.simulator.dt)

            for rid, mover in self.simulator.movers.items():
                if rid not in self.coordinator.routes or mover.finished:
                    self._last_progress_index.pop(rid, None)
                    continue
                marker = (mover.node_ids, mover.index)
                if self._last_progress_index.get(rid) != marker:
                    self._last_progress_index[rid] = marker
                    self.coordinator.report_progress(
                        rid,
                        eta_seconds=round(self._remaining_eta(mover), 2),
                        t=self.simulator.time,
                    )

            after = self._discrete_signature()
            if self.service is not None:
                if after != before:
                    self.service._persist()
                elif hasattr(self.service, "record_shift_frame"):
                    self.service.record_shift_frame()

    def step_many(self, steps: int = 1) -> None:
        for _ in range(steps):
            self.step_once()

    def seed_demo_orders(self) -> list[dict[str, Any]]:
        if self.service is None:
            return []
        with self.service._lock:
            self._demo_seq += 1
            seq = self._demo_seq
            specs = [
                (
                    f"demo-move-{seq}a",
                    f"demo:{seq}:a",
                    "move_pallet",
                    ("navigation.autonomous", "traffic.route_following"),
                    "pick_1",
                    "drop_1",
                    1,
                ),
                (
                    f"demo-move-{seq}b",
                    f"demo:{seq}:b",
                    "move_pallet",
                    ("navigation.autonomous", "traffic.route_following"),
                    "pick_2",
                    "drop_2",
                    1,
                ),
                (
                    f"demo-cap-{seq}c",
                    f"demo:{seq}:c",
                    "replenish_shelf",
                    ("payload.pick_place",),
                    "pick_1",
                    "drop_2",
                    0,
                ),
            ]
            created: list[dict[str, Any]] = []
            for oid, key, task, caps, pnode, dnode, prio in specs:
                req = OrderRequest(
                    order_id=oid,
                    idempotency_key=key,
                    task_type=task,
                    required_capabilities=caps,
                    pickup_node=pnode,
                    dropoff_node=dnode,
                    priority=prio,
                )
                order = self.coordinator.submit(req, self.clock())
                self.service._keys[key] = order.order_id
                created.append(self.coordinator.order_snapshot(order))
            self.coordinator.assign_pending(self.clock())
            self.service._persist()
            return created

    def robot_pose(self, robot_id: str) -> tuple[dict[str, float], float] | None:
        mover = self.simulator.movers.get(robot_id)
        if (
            mover is None
            or mover.finished
            or mover.index >= len(mover.edge_ids)
            or robot_id not in self.coordinator.routes
        ):
            return None
        edge = self.simulator.facility.edges[mover.edge_ids[mover.index]]
        u = mover.node_ids[mover.index]
        v = mover.node_ids[mover.index + 1]
        p1 = self.simulator.facility.nodes[u].pose
        p2 = self.simulator.facility.nodes[v].pose
        length = max(1e-6, self.simulator.facility.edge_length(edge))
        frac = min(1.0, max(0.0, mover.travelled_on_edge / length))
        x = p1.x + (p2.x - p1.x) * frac
        y = p1.y + (p2.y - p1.y) * frac
        theta = math.atan2(p2.y - p1.y, p2.x - p1.x)
        return (
            {"x": round(x, 4), "y": round(y, 4), "theta": round(theta, 4)},
            frac,
        )

    def status(self) -> dict[str, Any]:
        return {
            "enabled": True,
            "running": self.running,
            "sim_time": round(self.simulator.time, 3),
            "speed": self.speed,
            "dt": self.simulator.dt,
        }

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if self.running:
                try:
                    self.step_once()
                except Exception:
                    pass
                delay = max(0.025, self.simulator.dt / max(0.25, self.speed))
            else:
                delay = 0.1
            self._stop_event.wait(delay)
