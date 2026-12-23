#!/usr/bin/env python3
"""Unified 3D fleet view runtime engine.

Wraps the repository's existing ``FleetCoordinator``, ``LiveSimController``,
and ``OrderService`` with modular Warehouse 2.0 subsystems:
  - Multi-algorithm pathfinding (A*, Dijkstra, Congestion-Aware A*)
  - Dynamic obstacle injection & rerouting telemetry
  - Inventory and barcode pickup/delivery verification
  - 12-state AMR lifecycle tracking & energy/load physics (software-simulated)
  - 20+ robot dynamic fleet scaling (add/remove/estop/auto-assign)
  - 7 predefined operational scenarios
  - Rule-based warehouse command assistant
"""
from __future__ import annotations

import csv
import io
import math
import random
import threading
import time
from collections import Counter, deque
from typing import Any

from .assistant import WarehouseAssistant
from .coordination import FleetCoordinationEngine
from .coordinator import ChargeTask, FleetCoordinator, Order, OrderState
from .dispatch import Capability, OrderRequest, RobotState
from .inventory import InventoryManager
from .maintenance import MaintenanceManager
from .optimization import analyze_warehouse
from .orders_oms import PRIORITY_MAP, OrderLineItem, OrderManagementSystem
from .pathfinding import (
    VALID_ALGORITHMS,
    AlgorithmMode,
    ObstacleManager,
    aisle_label_for_node,
    compare_algorithms,
    detect_deadlock_cycles,
    find_path,
)
from .scenario_builder import ScenarioBuilderStore
from .scenarios import get_scenario, list_scenarios
from .snapshots import SnapshotManager

DEFAULT_ROBOT_CAPS: dict[str, Capability] = {
    "navigation.autonomous": Capability(
        name="navigation.autonomous",
        kind="software",
        verified=True,
        verification_ref="sim:warehouse-ai-2",
    ),
    "traffic.route_following": Capability(
        name="traffic.route_following",
        kind="software",
        verified=True,
        verification_ref="sim:warehouse-ai-2",
    ),
}

# Illustrative energy model, not measured: the pack size and the per-metre and standby
# constants below are placeholders [EST] and are not taken from any robot's datasheet.
BATTERY_CAPACITY_WH = 1920.0
ENERGY_WH_PER_M_EMPTY = 1.4
ENERGY_WH_PER_M_LOADED = 2.25
ENERGY_WH_PER_S_IDLE = 0.08
NEAR_MISS_DIST_M = 1.05


class TwinEngine:
    """Thread-safe 3D fleet view overlay attached to ``OrderService``."""

    def __init__(self, service: Any) -> None:
        self.service = service
        self._lock = threading.RLock()
        self.algorithm: AlgorithmMode = "astar"
        self.auto_assign: bool = True
        self.global_estop: bool = False
        self.estop_reason: str = ""
        self.robot_estops: set[str] = set()
        # Robots that were already paused (operator pause, VDA startPause, maintenance) when an
        # e-stop took hold of them: clearing the e-stop must not resume those.
        self._paused_before_estop: set[str] = set()
        # Dynamic blocks this engine wrote to the coordinator, with any pre-existing entry it
        # shadowed, so syncing obstacles never wipes blocks that came from elsewhere.
        self._synced_blocks: dict[str, dict[str, str | None]] = {"edges": {}, "nodes": {}}
        self.active_scenario: str = "normal"

        self.obstacles = ObstacleManager(service.facility)
        self.inventory = InventoryManager(available_nodes=set(service.facility.nodes))
        self.assistant = WarehouseAssistant(self)
        self.snapshots = SnapshotManager()
        self.coordination = FleetCoordinationEngine(service.facility)
        self.maintenance = MaintenanceManager()
        self.oms = OrderManagementSystem()
        self.builder = ScenarioBuilderStore()
        self.custom_shelves: list[dict[str, Any]] = []
        self.warehouse_dims: dict[str, float] = {"width_m": 32.0, "depth_m": 22.0}

        # Per-robot extended telemetry
        self._trails: dict[str, deque[tuple[float, float]]] = {}
        self._prev_dist: dict[str, float] = {}
        self._energy_wh: dict[str, float] = {}
        self._idle_energy_wh: dict[str, float] = {}
        self._charged_wh: dict[str, float] = {}
        self._last_battery: dict[str, float] = {}
        self._last_pose: dict[str, tuple[float, float, float]] = {}
        self._order_sku: dict[str, str] = {}
        self._order_pickup_node_done: set[str] = set()
        self._order_delivered_done: set[str] = set()
        self._order_planned_dist: dict[str, float] = {}
        self._order_actual_dist: dict[str, float] = {}
        self._robot_history: dict[str, deque[dict[str, Any]]] = {}
        self._robot_last_completed_at: dict[str, float] = {}
        self._robot_avoiding_until: dict[str, float] = {}
        self._robot_load_cap: dict[str, float] = {}

        # Global metrics & event feeds
        self._edge_traversals: Counter[str] = Counter()
        self._aisle_waits: Counter[str] = Counter()
        self._collision_events: deque[dict[str, Any]] = deque(maxlen=120)
        self._deadlock_events: deque[dict[str, Any]] = deque(maxlen=120)
        self._activity_log: deque[dict[str, Any]] = deque(maxlen=120)
        self._last_near_miss_pair: dict[tuple[str, str], float] = {}
        self._throughput_buckets: Counter[int] = Counter()
        self._task_seq = 0
        self._robot_seq = 0
        self._last_tick_time = 0.0
        self._rng = random.Random(42)

        self._init_existing_robots()
        self._log("system", "3D fleet view initialized.")

    # ---- convenience proxies for Assistant -----------------------------
    @property
    def facility(self):
        return self.service.facility

    def now(self) -> float:
        return float(self.service._clock())

    def _log(self, kind: str, message: str, robot_id: str = "") -> None:
        self._activity_log.appendleft(
            {
                "t": round(self.now(), 2),
                "ts": round(time.time(), 2),
                "kind": kind,
                "robot_id": robot_id,
                "message": message,
            }
        )

    def _init_existing_robots(self) -> None:
        coord: FleetCoordinator = self.service.coordinator
        for rid, robot in coord.robots.items():
            self._ensure_robot_meta(rid, robot.battery)
            # Extract highest numeric suffix so add_robot never collides.
            digits = "".join(ch for ch in rid if ch.isdigit())
            if digits:
                self._robot_seq = max(self._robot_seq, int(digits))

    def _ensure_robot_meta(self, rid: str, battery: float = 1.0) -> None:
        self._trails.setdefault(rid, deque(maxlen=40))
        self._prev_dist.setdefault(rid, 0.0)
        self._energy_wh.setdefault(rid, 0.0)
        self._idle_energy_wh.setdefault(rid, 0.0)
        self._charged_wh.setdefault(rid, 0.0)
        self._last_battery.setdefault(rid, float(battery))
        self._robot_history.setdefault(rid, deque(maxlen=25))
        self._robot_load_cap.setdefault(rid, 100.0)

    def _current_pose(self, rid: str) -> dict[str, float]:
        sim = self.service._sim_controller
        if sim is not None:
            dyn = sim.robot_pose(rid)
            if dyn is not None:
                return dyn[0]
        node_id = self.service.coordinator.robots[rid].at_node
        if node_id in self.facility.nodes:
            p = self.facility.nodes[node_id].pose
            return {"x": round(p.x, 4), "y": round(p.y, 4), "theta": round(p.theta, 4)}
        return {"x": 0.0, "y": 0.0, "theta": 0.0}

    # ---- tick hook called from LiveSimController -----------------------
    def on_tick(self, dt: float) -> None:
        """Advance telemetry, energy, collision detection, and obstacle checks."""
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            sim = self.service._sim_controller
            t = self.now()
            elapsed = max(0.0, t - self._last_tick_time) if self._last_tick_time > 0 else dt
            self._last_tick_time = t

            active_orders_by_robot: dict[str, Order] = {
                o.robot_id: o
                for o in coord.orders
                if o.state == OrderState.IN_PROGRESS and o.robot_id
            }

            blocked_edges = self.obstacles.active_blocked_edges()
            poses_now: dict[str, tuple[float, float]] = {}

            for rid, robot in coord.robots.items():
                self._ensure_robot_meta(rid, robot.battery)
                pose = self._current_pose(rid)
                poses_now[rid] = (pose["x"], pose["y"])
                trail = self._trails[rid]
                if not trail or math.hypot(pose["x"] - trail[-1][0], pose["y"] - trail[-1][1]) >= 0.25:
                    trail.append((pose["x"], pose["y"]))

                # Distance & energy accounting
                mover = sim.simulator.movers.get(rid) if sim is not None else None
                cur_dist = mover.distance if mover is not None else self._prev_dist[rid]
                delta_d = max(0.0, cur_dist - self._prev_dist[rid])
                self._prev_dist[rid] = cur_dist

                order = active_orders_by_robot.get(rid)
                carrying = False
                if order is not None:
                    self._order_actual_dist[order.order_id] = (
                        self._order_actual_dist.get(order.order_id, 0.0) + delta_d
                    )
                    route = coord.routes.get(rid, ())
                    r_idx = coord.route_index.get(rid, 0)
                    # Determine whether robot has reached pickup node
                    if order.request.pickup_node in route:
                        pickup_pos = route.index(order.request.pickup_node)
                        if r_idx >= pickup_pos or robot.at_node == order.request.pickup_node:
                            carrying = True
                            if order.order_id not in self._order_pickup_node_done:
                                self._order_pickup_node_done.add(order.order_id)
                                sku = self._order_sku.get(order.order_id)
                                mov = self.inventory.record_pickup_verification(
                                    order_id=order.order_id,
                                    robot_id=rid,
                                    pickup_node=order.request.pickup_node,
                                    sku=sku,
                                    timestamp=t,
                                )
                                if mov:
                                    self._order_sku[order.order_id] = mov.sku
                                    self._log(
                                        "inventory",
                                        f"{rid} verified pickup {mov.sku} ({mov.barcode_scanned}) at {order.request.pickup_node}",
                                        rid,
                                    )

                if delta_d > 1e-6:
                    rate = ENERGY_WH_PER_M_LOADED if carrying else ENERGY_WH_PER_M_EMPTY
                    self._energy_wh[rid] += delta_d * rate
                    # Track edge utilization for congestion analytics
                    if mover is not None and mover.index < len(mover.edge_ids):
                        self._edge_traversals[mover.edge_ids[mover.index]] += 1
                else:
                    standby_wh = elapsed * ENERGY_WH_PER_S_IDLE
                    self._energy_wh[rid] += standby_wh
                    self._idle_energy_wh[rid] += standby_wh

                # Track charging energy recovered
                prev_b = self._last_battery.get(rid, robot.battery)
                if robot.battery > prev_b + 1e-6:
                    self._charged_wh[rid] += (robot.battery - prev_b) * BATTERY_CAPACITY_WH
                self._last_battery[rid] = robot.battery

                # Simulated robot health model tick
                maint_alerts = self.maintenance.update_tick(
                    rid,
                    delta_dist_m=delta_d,
                    carrying=carrying,
                    charging=rid in coord.charge_tasks,
                    estopped=(self.global_estop or rid in self.robot_estops),
                    dt=elapsed,
                )
                for ma in maint_alerts:
                    self._log("maintenance", ma, rid)
                    self.coordination.emit_maintenance_alert(t, rid, ma)

                # Check if active route intersects a dynamic obstacle
                if blocked_edges and rid in coord.route_edges:
                    r_idx = coord.route_index.get(rid, 0)
                    remaining = coord.route_edges[rid][r_idx:]
                    if any(eid in blocked_edges for eid in remaining):
                        if self._robot_avoiding_until.get(rid, 0.0) < t:
                            self._robot_avoiding_until[rid] = t + 3.0
                            self._log(
                                "obstacle",
                                f"{rid} detected dynamic obstacle on remaining route — avoiding/rerouting",
                                rid,
                            )

                # Track wait events for aisle congestion
                if order is None and not robot.available and rid not in coord.charge_tasks:
                    aisle = aisle_label_for_node(robot.at_node)
                    self._aisle_waits[aisle] += 1

            # Track newly completed orders -> verify delivery & robot task history
            for order in coord.orders:
                if order.state == OrderState.COMPLETED and order.order_id not in self._order_delivered_done:
                    self._order_delivered_done.add(order.order_id)
                    rid = order.robot_id or ""
                    if rid:
                        self._ensure_robot_meta(rid)
                        self._robot_last_completed_at[rid] = t
                        planned_d = self._order_planned_dist.get(order.order_id, 0.0)
                        actual_d = self._order_actual_dist.get(order.order_id, planned_d)
                        eff = (
                            round(min(100.0, (planned_d / max(actual_d, 1e-6)) * 100.0), 1)
                            if planned_d > 0
                            else 100.0
                        )
                        self._robot_history[rid].appendleft(
                            {
                                "order_id": order.order_id,
                                "sku": self._order_sku.get(order.order_id, ""),
                                "pickup_node": order.request.pickup_node,
                                "dropoff_node": order.request.dropoff_node,
                                "duration_s": round(order.duration or 0.0, 2),
                                "distance_m": round(actual_d, 2),
                                "efficiency_pct": eff,
                                "completed_at": round(t, 2),
                                "state": "COMPLETED",
                            }
                        )
                    mov = self.inventory.record_delivery_verification(
                        order_id=order.order_id,
                        robot_id=rid,
                        dropoff_node=order.request.dropoff_node,
                        sku=self._order_sku.get(order.order_id),
                        timestamp=t,
                    )
                    bucket = int(t // 60)
                    self._throughput_buckets[bucket] += 1
                    sku_txt = f" [{mov.sku}]" if mov else ""
                    self._log(
                        "delivery",
                        f"Order {order.order_id}{sku_txt} delivered by {rid or '-'} to {order.request.dropoff_node}",
                        rid,
                    )

            # Near-miss proximity / collision detection
            rids = sorted(poses_now)
            for i in range(len(rids)):
                for j in range(i + 1, len(rids)):
                    a, b = rids[i], rids[j]
                    ax, ay = poses_now[a]
                    bx, by = poses_now[b]
                    d = math.hypot(ax - bx, ay - by)
                    if d < NEAR_MISS_DIST_M:
                        last_t = self._last_near_miss_pair.get((a, b), -99.0)
                        if t - last_t >= 5.0:
                            self._last_near_miss_pair[(a, b)] = t
                            evt = {
                                "t": round(t, 2),
                                "robot_a": a,
                                "robot_b": b,
                                "distance_m": round(d, 2),
                                "x": round((ax + bx) / 2.0, 2),
                                "y": round((ay + by) / 2.0, 2),
                                "severity": "collision_alert" if d < 0.6 else "near_miss",
                            }
                            self._collision_events.appendleft(evt)
                            self._log(
                                "safety",
                                f"Proximity alert ({d:.2f}m) between {a} and {b}",
                                a,
                            )

            # Deadlock wait-for graph sampling
            if int(t * 4) % 8 == 0:
                self._check_deadlocks(t)

            # Capture robot wait events for pending orders
            for order in coord.pending_orders():
                aisle = aisle_label_for_node(order.request.pickup_node)
                self._aisle_waits[aisle] += 1

            # Cooperative horizon, intersection monitor and simulated robot-to-robot messages
            priorities = {
                rid: active_orders_by_robot[rid].request.priority
                for rid in active_orders_by_robot
            }
            self.coordination.step(
                t,
                coord.routes,
                coord.route_index,
                priorities,
                coord.node_owner,
            )

            # Sync customer OMS orders with robot task states
            task_states = {o.order_id: o.state.value for o in coord.orders}
            self.oms.sync_with_tasks(task_states, t)

            # Record a replay frame periodically
            if int(t * 4) % 3 == 0:
                self.snapshots.record_frame(self.v2_state(), min_interval_s=0.75)

    def _check_deadlocks(self, t: float) -> None:
        coord: FleetCoordinator = self.service.coordinator
        wait_for: dict[str, set[str]] = {}
        for rid, route in coord.routes.items():
            idx = coord.route_index.get(rid, 0)
            if idx + 1 >= len(route):
                continue
            next_node = route[idx + 1]
            owner = coord.node_owner.get(next_node)
            if owner and owner != rid:
                wait_for.setdefault(rid, set()).add(owner)
        cycles = detect_deadlock_cycles(wait_for)
        for cycle in cycles:
            if not self._deadlock_events or (t - self._deadlock_events[0]["t"]) > 4.0:
                self._deadlock_events.appendleft(
                    {
                        "t": round(t, 2),
                        "cycle": cycle,
                        "action": "yield_to_siding",
                    }
                )
                self._log("deadlock", f"Wait-for cycle detected: {' → '.join(cycle)} — yielding", cycle[0])

    # ---- routing & obstacles -------------------------------------------
    def set_routing_algorithm(self, algorithm: str) -> dict[str, Any]:
        alg = algorithm.strip().lower()
        if alg not in VALID_ALGORITHMS:
            raise ValueError(f"unknown algorithm {algorithm!r}; expected {VALID_ALGORITHMS}")
        with self._lock:
            self.algorithm = alg  # type: ignore[assignment]
            self._log("routing", f"Routing planner switched to {alg}")
            return {"algorithm": self.algorithm}

    def edge_congestion_map(self) -> dict[str, float]:
        coord: FleetCoordinator = self.service.coordinator
        cong: dict[str, float] = {}
        for eid, count in self._edge_traversals.items():
            cong[eid] = min(3.0, count * 0.08)
        for eid in coord.edge_owner:
            cong[eid] = cong.get(eid, 0.0) + 1.5
        return cong

    def node_congestion_map(self) -> dict[str, float]:
        coord: FleetCoordinator = self.service.coordinator
        cong: dict[str, float] = {}
        for nid in coord.node_owner:
            cong[nid] = cong.get(nid, 0.0) + 1.0
        for rid, robot in coord.robots.items():
            if robot.at_node:
                cong[robot.at_node] = cong.get(robot.at_node, 0.0) + 0.5
        return cong

    def compare_routes(self, start: str, goal: str) -> dict[str, Any]:
        with self._lock:
            return compare_algorithms(
                self.facility,
                start,
                goal,
                blocked_nodes=self.obstacles.active_blocked_nodes(),
                blocked_edges=self.obstacles.active_blocked_edges(),
                edge_congestion=self.edge_congestion_map(),
                node_congestion=self.node_congestion_map(),
            )

    def add_obstacle(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            edge_ids = payload.get("edge_ids") or []
            if isinstance(edge_ids, str):
                edge_ids = [edge_ids]
            node_ids = payload.get("node_ids") or []
            if isinstance(node_ids, str):
                node_ids = [node_ids]
            if not edge_ids and not node_ids:
                # Default to a prominent central lane that exists in this facility
                for cand in ("e_bmid_bme", "e_bmw_bmid", "e_cmid_cme", "e_aislewc_cmid"):
                    if cand in self.facility.edges:
                        edge_ids = [cand]
                        break
            self.obstacles.add(
                label=str(payload.get("label") or "Dynamic Hazard"),
                kind=str(payload.get("kind") or "pallet_spill"),
                edge_ids=edge_ids,
                node_ids=node_ids,
                radius=float(payload.get("radius", 0.9)),
                active=bool(payload.get("active", True)),
                created_at=self.now(),
            )
            self._sync_obstacles_to_coordinator()
            obs = list(self.obstacles._obstacles.values())[-1]
            self._log("obstacle", f"Added obstacle '{obs.label}' ({', '.join(obs.edge_ids or obs.node_ids)})")
            return obs.to_dict()

    def remove_obstacle(self, obstacle_id: str) -> bool:
        with self._lock:
            ok = self.obstacles.remove(obstacle_id)
            if ok:
                self._sync_obstacles_to_coordinator()
                self._log("obstacle", f"Removed obstacle {obstacle_id}")
            return ok

    def _sync_obstacles_to_coordinator(self) -> None:
        coord: FleetCoordinator = self.service.coordinator
        targets = {"edges": coord.dynamic_blocked_edges, "nodes": coord.dynamic_blocked_nodes}
        wanted: dict[str, dict[str, str]] = {"edges": {}, "nodes": {}}
        for obs in self.obstacles._obstacles.values():
            if not obs.active:
                continue
            for eid in obs.edge_ids:
                wanted["edges"][eid] = obs.obstacle_id
            for nid in obs.node_ids:
                wanted["nodes"][nid] = obs.obstacle_id
        for kind, blocks in targets.items():
            written = self._synced_blocks[kind]
            # Take back only what this engine wrote, restoring an entry it had shadowed.
            for key, shadowed in list(written.items()):
                if key in wanted[kind]:
                    continue
                del written[key]
                if shadowed is None:
                    blocks.pop(key, None)
                else:
                    blocks[key] = shadowed
            for key, reason in wanted[kind].items():
                if key not in written:
                    written[key] = blocks.get(key)  # None when nothing was there
                blocks[key] = reason
        if coord.dynamic_blocked_edges or coord.dynamic_blocked_nodes:
            rerouted = coord.reroute_impacted(self.now())
            for rid in rerouted:
                self._robot_avoiding_until[rid] = self.now() + 3.0
                self._log("obstacle", f"{rid} dynamically rerouted around active obstacle", rid)

    # ---- fleet management (20+ robots) ---------------------------------
    def _next_free_spawn_node(self) -> str:
        coord: FleetCoordinator = self.service.coordinator
        occupied = {r.at_node for r in coord.robots.values()} | set(coord.node_owner)
        # Prefer charging bays, junctions, waypoints, then any node
        ordered = sorted(
            self.facility.nodes.values(),
            key=lambda n: (
                0 if n.id not in occupied else 1,
                0 if n.node_type == "charging" else (1 if n.node_type == "junction" else (2 if n.node_type == "waypoint" else 3)),
                n.id,
            ),
        )
        return ordered[0].id

    def add_v2_robot(
        self,
        *,
        robot_id: str | None = None,
        at_node: str | None = None,
        battery: float = 0.95,
    ) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if len(coord.robots) >= 30:
                    raise ValueError("maximum fleet size of 30 robots reached")
                if robot_id is None:
                    while True:
                        self._robot_seq += 1
                        cand = f"amr_{self._robot_seq:02d}"
                        if cand not in coord.robots:
                            robot_id = cand
                            break
                elif robot_id in coord.robots:
                    raise ValueError(f"robot {robot_id!r} already exists")
                spawn = (
                    at_node
                    if at_node is not None and at_node in self.facility.nodes
                    else self._next_free_spawn_node()
                )
                batt = max(0.05, min(1.0, float(battery)))
                coord.robots[robot_id] = RobotState(
                    robot_id=robot_id,
                    at_node=spawn,
                    capabilities=dict(DEFAULT_ROBOT_CAPS),
                    available=True,
                    battery=batt,
                )
                self._ensure_robot_meta(robot_id, batt)
                if self.global_estop:
                    # A robot that joins during a global e-stop is stopped like the rest.
                    coord.paused.add(robot_id)
                    self.robot_estops.add(robot_id)
                self._log("fleet", f"Added robot {robot_id} at {spawn} ({round(batt * 100)}% battery)", robot_id)
                return {"robot_id": robot_id, "at_node": spawn, "battery": batt, "fleet_size": len(coord.robots)}

    def remove_v2_robot(self, robot_id: str | None = None) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if len(coord.robots) <= 1:
                    raise ValueError("cannot remove the last robot from the fleet")
                target = robot_id
                if not target:
                    # Remove the idle robot with the highest ID. Never pick a busy one
                    # implicitly: that would cancel a customer's delivery by accident.
                    idle = [
                        rid for rid, r in sorted(coord.robots.items(), reverse=True)
                        if r.available and coord.active_order(rid) is None
                        and rid not in coord.routes and rid not in coord.charge_tasks
                    ]
                    if not idle:
                        raise ValueError(
                            "no idle robot to remove; name a robot_id to remove a busy one "
                            "(its current order is cancelled)"
                        )
                    target = idle[0]
                if target not in coord.robots:
                    raise KeyError(f"unknown robot {target!r}")
                # An order in flight on this robot is cancelled through the coordinator's own
                # path, so it ends CANCELLED with a reason instead of staying IN_PROGRESS on a
                # robot that no longer exists.
                active = coord.active_order(target)
                if active is not None:
                    coord.cancel_order(active.order_id, self.now(), reason=f"robot {target} removed from fleet")
                coord.progress.pop(target, None)
                coord.yield_tasks.pop(target, None)
                coord.offline.discard(target)
                self._paused_before_estop.discard(target)
                self._robot_avoiding_until.pop(target, None)
                # Release any reservations held by this robot cleanly
                coord.paused.discard(target)
                coord.routes.pop(target, None)
                coord.route_edges.pop(target, None)
                coord.route_index.pop(target, None)
                coord.charge_tasks.pop(target, None)
                coord.holds.pop(target, None)
                for nid in [k for k, v in coord.node_owner.items() if v == target]:
                    coord.node_owner.pop(nid, None)
                for eid in [k for k, v in coord.edge_owner.items() if v == target]:
                    coord.edge_owner.pop(eid, None)
                if self.service._sim_controller is not None:
                    self.service._sim_controller.simulator.movers.pop(target, None)
                coord.robots.pop(target, None)
                self.robot_estops.discard(target)
                self._log("fleet", f"Removed robot {target}", target)
                return {"removed": target, "fleet_size": len(coord.robots)}

    # ---- safety / emergency stop ---------------------------------------
    def _engage_robot_estop(self, coord: FleetCoordinator, rid: str) -> None:
        if rid not in self.robot_estops and rid in coord.paused:
            self._paused_before_estop.add(rid)
        coord.paused.add(rid)
        self.robot_estops.add(rid)

    def _clear_robot_estop(self, coord: FleetCoordinator, rid: str) -> None:
        self.robot_estops.discard(rid)
        if rid in self._paused_before_estop:
            self._paused_before_estop.discard(rid)  # someone else's pause: leave it in place
        else:
            coord.paused.discard(rid)

    def trigger_estop(self, reason: str = "Operator Emergency Stop") -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                self.global_estop = True
                self.estop_reason = reason
                for rid in coord.robots:
                    self._engage_robot_estop(coord, rid)
                self._log("safety", f"GLOBAL EMERGENCY STOP: {reason}")
                return {"global_estop": True, "reason": reason, "robots_halted": len(coord.robots)}

    def release_estop(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                self.global_estop = False
                self.estop_reason = ""
                for rid in list(self.robot_estops):
                    self._clear_robot_estop(coord, rid)
                self._log("safety", "Emergency stop released — fleet resumed.")
                return {"global_estop": False, "robots_active": len(coord.robots)}

    def set_robot_estop(self, robot_id: str, active: bool) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                if robot_id not in coord.robots:
                    raise KeyError(f"unknown robot {robot_id!r}")
                if active:
                    self._engage_robot_estop(coord, robot_id)
                    self._log("safety", f"E-Stop engaged for {robot_id}", robot_id)
                elif self.global_estop:
                    # The global e-stop owns every robot until it is released.
                    self._log("safety", f"E-Stop for {robot_id} stays engaged: global e-stop active", robot_id)
                    return {"robot_id": robot_id, "estop": True, "detail": "global e-stop is active"}
                else:
                    self._clear_robot_estop(coord, robot_id)
                    self._log("safety", f"E-Stop cleared for {robot_id}", robot_id)
                return {"robot_id": robot_id, "estop": active}

    # ---- task creation & generation ------------------------------------
    def _pick_and_drop_nodes(self) -> tuple[list[str], list[str]]:
        picks = [a.parent_node for a in self.facility.assets_of_type("pick_station") if a.parent_node in self.facility.nodes]
        drops = [a.parent_node for a in self.facility.assets_of_type("drop_station") if a.parent_node in self.facility.nodes]
        all_nodes = sorted(self.facility.nodes)
        if not picks:
            picks = all_nodes[: max(1, len(all_nodes) // 2)]
        if not drops:
            drops = all_nodes[len(all_nodes) // 2 :] or all_nodes
        return picks, drops

    def create_v2_task(
        self,
        *,
        pickup_node: str,
        dropoff_node: str,
        priority: int = 1,
        robot_id: str | None = None,
        sku: str | None = None,
        task_type: str = "move_pallet",
        auto_dispatch: bool | None = None,
    ) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                self._task_seq += 1
                oid = f"task-{self._task_seq:04d}"
                key = f"v2:{oid}:{time.time_ns()}"
                req = OrderRequest(
                    order_id=oid,
                    idempotency_key=key,
                    task_type=task_type,
                    required_capabilities=("navigation.autonomous", "traffic.route_following"),
                    pickup_node=pickup_node,
                    dropoff_node=dropoff_node,
                    priority=int(priority),
                    robot_id=robot_id or "",
                )
                order = self.service.coordinator.submit(req, self.now())
                self.service._keys[key] = order.order_id
                if sku:
                    self._order_sku[order.order_id] = sku.upper()
                else:
                    found = self.inventory.find_by_node(pickup_node)
                    if found:
                        self._order_sku[order.order_id] = found.sku
                # Estimate planned route distance using selected algorithm
                res = find_path(
                    self.facility,
                    pickup_node,
                    dropoff_node,
                    algorithm=self.algorithm,
                    blocked_nodes=self.obstacles.active_blocked_nodes(),
                    blocked_edges=self.obstacles.active_blocked_edges(),
                    edge_congestion=self.edge_congestion_map(),
                    node_congestion=self.node_congestion_map(),
                )
                if res.route:
                    self._order_planned_dist[order.order_id] = res.route.length
                do_dispatch = self.auto_assign if auto_dispatch is None else auto_dispatch
                if do_dispatch and not self.global_estop:
                    self.service.coordinator.assign_pending(self.now())
                snap = self.service.coordinator.order_snapshot(order)
                snap["sku"] = self._order_sku.get(order.order_id, "")
                self._log(
                    "task",
                    f"Created {order.order_id} ({pickup_node} → {dropoff_node}, P{priority})",
                    order.robot_id or "",
                )
                return snap

    def generate_tasks(self, count: int = 5) -> list[dict[str, Any]]:
        count = max(1, min(30, int(count)))
        picks, drops = self._pick_and_drop_nodes()
        skus = list(self.inventory.items.values())
        created: list[dict[str, Any]] = []
        for _ in range(count):
            p = self._rng.choice(picks)
            d = self._rng.choice([x for x in drops if x != p] or drops)
            prio = self._rng.choice([0, 1, 1, 2, 3])
            matching = [s.sku for s in skus if s.location_node == p]
            sku = self._rng.choice(matching) if matching else (skus[0].sku if skus else None)
            created.append(
                self.create_v2_task(
                    pickup_node=p,
                    dropoff_node=d,
                    priority=prio,
                    sku=sku,
                    auto_dispatch=False,
                )
            )
        with self.service._lock:
            if self.auto_assign and not self.global_estop:
                self.service.coordinator.assign_pending(self.now())
        return created

    def clear_pending_tasks(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                cancelled = 0
                for o in coord.orders:
                    if o.state == OrderState.PENDING:
                        o.state = OrderState.CANCELLED
                        o.completed_at = self.now()
                        o.history.append(f"t={self.now():.2f}: cancelled by operator")
                        cancelled += 1
                self._log("task", f"Cleared {cancelled} pending task(s)")
                return {"cancelled": cancelled}

    # ---- reset & scenarios ---------------------------------------------
    def reset_simulation(self, robot_count: int = 6) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                robot_count = max(1, min(24, int(robot_count)))
                spawn_order = sorted(
                    self.facility.nodes.values(),
                    key=lambda n: (
                        0 if n.node_type == "charging" else (1 if n.node_type == "junction" else 2),
                        n.id,
                    ),
                )
                new_robots: dict[str, RobotState] = {}
                self._robot_seq = 0
                for idx in range(robot_count):
                    self._robot_seq += 1
                    rid = f"amr_{self._robot_seq:02d}"
                    node = spawn_order[idx % len(spawn_order)].id
                    batt = round(0.75 + 0.25 * ((idx % 5) / 4.0), 2)
                    new_robots[rid] = RobotState(
                        robot_id=rid,
                        at_node=node,
                        capabilities=dict(DEFAULT_ROBOT_CAPS),
                        available=True,
                        battery=batt,
                    )

                fresh_coord = FleetCoordinator(
                    self.facility,
                    new_robots,
                    avoid_occupied_nodes=robot_count <= 4 and robot_count >= 3,
                )
                self.service.coordinator = fresh_coord
                self.service._keys.clear()
                self.service._order_seq = 0

                self.global_estop = False
                self.estop_reason = ""
                self.robot_estops.clear()
                self._paused_before_estop.clear()
                self._synced_blocks = {"edges": {}, "nodes": {}}
                self.obstacles.clear()
                self._trails.clear()
                self._prev_dist.clear()
                self._energy_wh.clear()
                self._idle_energy_wh.clear()
                self._charged_wh.clear()
                self._last_battery.clear()
                self._order_sku.clear()
                self._order_pickup_node_done.clear()
                self._order_delivered_done.clear()
                self._order_planned_dist.clear()
                self._order_actual_dist.clear()
                self._robot_history.clear()
                self._robot_last_completed_at.clear()
                self._robot_avoiding_until.clear()
                self._edge_traversals.clear()
                self._aisle_waits.clear()
                self._collision_events.clear()
                self._deadlock_events.clear()
                self._throughput_buckets.clear()
                self._last_near_miss_pair.clear()
                self._task_seq = 0
                self._last_tick_time = 0.0

                for rid, r in new_robots.items():
                    self._ensure_robot_meta(rid, r.battery)

                if self.service._sim_controller is not None:
                    sim = self.service._sim_controller
                    sim.coordinator = fresh_coord
                    sim.simulator.coordinator = fresh_coord
                    sim.simulator.movers.clear()
                    sim.simulator.violations.clear()
                    sim.simulator.time = 0.0
                    sim._last_progress_index.clear()
                    sim._obstacle_paused.clear()
                    sim.running = True

                self.inventory.reset_tracking(set(self.facility.nodes))
                self.snapshots.clear_frames()
                self.coordination.reset()
                self.maintenance.reset()
                self.oms.reset()
                self.custom_shelves = []
                self._log("system", f"Simulation reset with {robot_count} AMRs")
                return {"robot_count": robot_count, "sim_time": 0.0}

    def run_scenario(self, scenario_id: str) -> dict[str, Any]:
        spec = get_scenario(scenario_id)
        self.reset_simulation(robot_count=spec.robot_count)
        with self.service._lock:
            with self._lock:
                self.active_scenario = spec.id
                self.algorithm = spec.algorithm  # type: ignore[assignment]
                if self.service._sim_controller is not None:
                    self.service._sim_controller.set_speed(min(10.0, max(0.25, spec.sim_speed)))
                coord: FleetCoordinator = self.service.coordinator

                if spec.low_battery_robots > 0:
                    rids = sorted(coord.robots)
                    for i, rid in enumerate(rids[: spec.low_battery_robots]):
                        low_b = round(0.16 + 0.03 * i, 2)
                        coord.robots[rid].battery = min(0.27, low_b)
                        self._last_battery[rid] = coord.robots[rid].battery
                        coord.maybe_send_to_charge(rid, self.now())

                if spec.inject_obstacle:
                    cand_edges = [e for e in ("e_bmid_bme", "e_bmw_bmid", "e_aislewc_cmid") if e in self.facility.edges]
                    if cand_edges:
                        self.add_obstacle(
                            {
                                "label": "Spilled Pallet — Central Lane",
                                "kind": "pallet_spill",
                                "edge_ids": [cand_edges[0]],
                                "radius": 1.1,
                            }
                        )

        self.generate_tasks(spec.task_count)

        if spec.trigger_estop:
            self.trigger_estop(reason="Emergency Stop Scenario Active")

        self._log("scenario", f"Started scenario: {spec.name}")
        return {"scenario": spec.to_dict(), "state": self.v2_state()}

    # ---- 12-state robot status derivation ------------------------------
    def _derive_robot_status(
        self,
        rid: str,
        robot: RobotState,
        active_order: Order | None,
        charge_task: ChargeTask | None,
        speed: float,
    ) -> str:
        coord: FleetCoordinator = self.service.coordinator
        t = self.now()
        if self.global_estop or rid in self.robot_estops:
            return "EMERGENCY_STOP"
        if rid in coord.holds:
            return "ERROR"
        if charge_task is not None and (charge_task.docked or speed <= 0.01):
            return "CHARGING"
        if charge_task is not None:
            return "NAVIGATING"
        if self._robot_avoiding_until.get(rid, 0.0) >= t:
            return "OBSTACLE_AVOIDANCE"
        if rid in coord.paused:
            return "WAITING"
        if active_order is not None:
            route = coord.routes.get(rid, ())
            r_idx = coord.route_index.get(rid, 0)
            if r_idx == 0 and speed <= 0.01:
                return "ASSIGNED"
            if robot.at_node == active_order.request.pickup_node and r_idx <= max(1, len(route) // 2):
                return "PICKING"
            if active_order.order_id in self._order_pickup_node_done:
                if r_idx >= max(0, len(route) - 2):
                    return "DELIVERING"
                return "TRANSPORTING"
            return "NAVIGATING"
        if not robot.available:
            return "WAITING"
        last_done = self._robot_last_completed_at.get(rid, -99.0)
        if t - last_done < 2.5 and t > 0:
            return "COMPLETED"
        return "IDLE"

    # ---- rich state & analytics snapshots ------------------------------
    def v2_analytics(self) -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            t = max(1.0, self.now())
            orders = coord.orders
            completed = [o for o in orders if o.state == OrderState.COMPLETED]
            durations = [o.duration for o in completed if o.duration is not None]
            avg_delivery_s = round(sum(durations) / len(durations), 2) if durations else 0.0
            throughput_per_hr = round((len(completed) / t) * 3600.0, 1) if len(completed) else 0.0

            total_dist = round(sum(self._prev_dist.values()), 2)
            avg_dist = round(total_dist / max(1, len(coord.robots)), 2)
            total_energy_wh = round(sum(self._energy_wh.values()), 2)
            idle_energy_wh = round(sum(self._idle_energy_wh.values()), 2)
            traction_energy_wh = round(max(0.0, total_energy_wh - idle_energy_wh), 2)
            total_charged_wh = round(sum(self._charged_wh.values()), 2)

            eff_samples = []
            for o in completed:
                pd = self._order_planned_dist.get(o.order_id, 0.0)
                ad = self._order_actual_dist.get(o.order_id, pd)
                if pd > 0 and ad > 0:
                    eff_samples.append(min(100.0, (pd / ad) * 100.0))
            # No completed trip means no measurement: report None, never a default 100%.
            route_efficiency = round(sum(eff_samples) / len(eff_samples), 1) if eff_samples else None

            active_count = sum(1 for o in orders if o.state == OrderState.IN_PROGRESS)
            charging_count = len(coord.charge_tasks)
            utilization = round(
                min(100.0, ((active_count + charging_count * 0.25) / max(1, len(coord.robots))) * 100.0),
                1,
            )

            # Congestion by aisle
            aisle_active: Counter[str] = Counter()
            for r in coord.robots.values():
                if not r.available and r.at_node:
                    aisle_active[aisle_label_for_node(r.at_node)] += 1
            aisle_traversals: Counter[str] = Counter()
            for eid, cnt in self._edge_traversals.items():
                edge = self.facility.edges.get(eid)
                if edge:
                    aisle_traversals[aisle_label_for_node(edge.start_node)] += cnt

            all_aisles = sorted(
                set(aisle_active) | set(aisle_traversals) | set(self._aisle_waits)
                | {aisle_label_for_node(n) for n in self.facility.nodes}
            )
            congestion_by_aisle: list[dict[str, Any]] = []
            for a in all_aisles:
                act = aisle_active[a]
                waits = self._aisle_waits[a]
                trav = aisle_traversals[a]
                score = round(min(100.0, act * 14.0 + waits * 2.5 + trav * 0.8), 1)
                congestion_by_aisle.append(
                    {
                        "aisle": a,
                        "active_robots": act,
                        "wait_events": waits,
                        "traversals": trav,
                        "score": score,
                    }
                )
            congestion_by_aisle.sort(key=lambda x: x["score"], reverse=True)

            # Throughput timeline (last 10 minute-buckets)
            max_bucket = int(t // 60)
            timeline = [
                {"label": f"m{b}", "completed": self._throughput_buckets.get(b, 0)}
                for b in range(max(0, max_bucket - 9), max_bucket + 1)
            ]

            # Per-robot performance comparison and uptime %
            maint_snap = self.maintenance.snapshot(sorted(coord.robots))
            maint_by_id = {p["robot_id"]: p for p in maint_snap["profiles"]}
            robot_comparison = []
            for rid in sorted(coord.robots):
                mp = maint_by_id[rid]
                uptime = round(max(0.0, min(100.0, ((t - mp["downtime_s"]) / t) * 100.0)), 1)
                done_count = sum(1 for o in completed if o.robot_id == rid)
                dist_m = round(self._prev_dist.get(rid, 0.0), 2)
                robot_comparison.append(
                    {
                        "robot_id": rid,
                        "completed_tasks": done_count,
                        "distance_m": dist_m,
                        "energy_wh": round(self._energy_wh.get(rid, 0.0), 2),
                        "avg_speed_mps": round(dist_m / t, 2),
                        "health_score": mp["health_score"],
                        "battery_pct": round(coord.robots[rid].battery * 100.0, 1),
                        "downtime_s": round(mp["downtime_s"], 1),
                        "uptime_pct": uptime,
                    }
                )
            avg_uptime = round(
                sum(r["uptime_pct"] for r in robot_comparison) / max(1, len(robot_comparison)),
                1,
            )
            failed_count = sum(1 for o in orders if o.state in (OrderState.FAILED, OrderState.REJECTED))
            delivery_success_pct = round(
                (len(completed) / max(1, len(completed) + failed_count)) * 100.0, 1
            ) if (completed or failed_count) else None
            oms_sum = self.oms.summary()

            # Historical trend from recorded frames
            frames = self.snapshots.get_frames(limit=24)
            historical_trends = [
                {
                    "sim_time": f["sim_time"],
                    "efficiency_pct": f["analytics"]["warehouse_efficiency_pct"],
                    "utilization_pct": f["analytics"]["fleet_utilization_pct"],
                    "energy_wh": f["analytics"]["total_energy_wh"],
                    "throughput_per_hr": f["analytics"]["throughput_per_hour"],
                }
                for f in frames
            ]

            return {
                "sim_time": round(self.now(), 2),
                "tasks_completed": len(completed),
                "tasks_pending": sum(1 for o in orders if o.state == OrderState.PENDING),
                "tasks_active": active_count,
                "throughput_per_hour": throughput_per_hr,
                "avg_delivery_time_s": avg_delivery_s,
                "fleet_utilization_pct": utilization,
                "avg_uptime_pct": avg_uptime,
                "delivery_success_rate_pct": delivery_success_pct,
                "order_fulfillment_efficiency_pct": oms_sum["fulfillment_rate_pct"],
                "total_distance_m": total_dist,
                "avg_distance_m": avg_dist,
                "total_energy_wh": total_energy_wh,
                "traction_energy_wh": traction_energy_wh,
                "idle_energy_wh": idle_energy_wh,
                "total_charged_wh": total_charged_wh,
                "route_efficiency_pct": route_efficiency,
                "warehouse_efficiency_pct": (
                    None
                    if route_efficiency is None
                    else round(
                        min(100.0, 0.5 * route_efficiency + 0.3 * max(0.0, 100.0 - len(self._collision_events) * 2.0) + 0.2 * max(0.0, 100.0 - len(self._deadlock_events) * 5.0)),
                        1,
                    )
                ),
                "collision_events_count": len(self._collision_events),
                "deadlock_events_count": len(self._deadlock_events),
                "charging_queue_size": sum(1 for ct in coord.charge_tasks.values() if not ct.docked),
                "congestion_by_aisle": congestion_by_aisle,
                "throughput_timeline": timeline,
                "robot_comparison": robot_comparison,
                "historical_trends": historical_trends,
                "edge_heat": {eid: cnt for eid, cnt in self._edge_traversals.most_common(40)},
            }

    def v2_state(self) -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            sim = self.service._sim_controller
            active_by_robot: dict[str, Order] = {
                o.robot_id: o
                for o in coord.orders
                if o.state == OrderState.IN_PROGRESS and o.robot_id
            }

            robots_out: list[dict[str, Any]] = []
            status_counts: Counter[str] = Counter()
            for rid in sorted(coord.robots):
                robot = coord.robots[rid]
                self._ensure_robot_meta(rid, robot.battery)
                pose = self._current_pose(rid)
                order = active_by_robot.get(rid)
                ct = coord.charge_tasks.get(rid)
                mover = sim.simulator.movers.get(rid) if sim is not None else None
                speed = 0.0
                if (
                    mover is not None
                    and not mover.finished
                    and rid not in coord.paused
                    and mover.index < len(mover.edge_ids)
                ):
                    edge = self.facility.edges[mover.edge_ids[mover.index]]
                    speed = round(self.facility.effective_speed(edge), 2)
                status = self._derive_robot_status(rid, robot, order, ct, speed)
                status_counts[status] += 1

                carried_sku = ""
                load_kg = 0.0
                destination = ""
                if order is not None:
                    carried_sku = self._order_sku.get(order.order_id, "")
                    if order.order_id in self._order_pickup_node_done and carried_sku in self.inventory.items:
                        load_kg = self.inventory.items[carried_sku].unit_weight_kg * 4.0
                    destination = order.request.dropoff_node
                elif ct is not None:
                    destination = ct.charge_node

                route_nodes = list(coord.routes.get(rid, ()))
                planned_points = [
                    [self.facility.nodes[nid].pose.x, self.facility.nodes[nid].pose.y]
                    for nid in route_nodes
                    if nid in self.facility.nodes
                ]
                prog = coord.progress.get(rid)
                eta = prog.eta_seconds if prog and prog.eta_seconds is not None else None

                robots_out.append(
                    {
                        "robot_id": rid,
                        "status": status,
                        "at_node": robot.at_node,
                        "pose": pose,
                        "speed_mps": speed,
                        "battery": round(robot.battery, 4),
                        "battery_pct": round(robot.battery * 100.0, 1),
                        "low_battery": robot.battery < coord.charge_threshold,
                        "available": robot.available,
                        "estop": self.global_estop or rid in self.robot_estops,
                        "load_kg": round(load_kg, 1),
                        "load_capacity_kg": self._robot_load_cap.get(rid, 100.0),
                        "carried_sku": carried_sku,
                        "destination": destination,
                        "current_order_id": order.order_id if order else None,
                        "charging": ct is not None,
                        "charging_docked": bool(ct and ct.docked),
                        "distance_traveled_m": round(self._prev_dist.get(rid, 0.0), 2),
                        "energy_consumed_wh": round(self._energy_wh.get(rid, 0.0), 2),
                        "eta_seconds": eta,
                        "route_nodes": route_nodes,
                        "planned_points": planned_points,
                        "actual_trail": [[p[0], p[1]] for p in self._trails.get(rid, ())],
                        "task_history": list(self._robot_history.get(rid, ()))[:8],
                    }
                )

            orders_out: list[dict[str, Any]] = []
            for o in reversed(coord.orders[-80:]):
                snap = o.snapshot()
                snap["priority"] = o.request.priority
                snap["sku"] = self._order_sku.get(o.order_id, "")
                snap["verification"] = self.inventory.verification_status(o.order_id)
                orders_out.append(snap)

            analytics = self.v2_analytics()
            inv_summary = self.inventory.summary()
            active_scenarios = list_scenarios()

            return {
                "sim": sim.status() if sim is not None else {"enabled": False, "running": False, "sim_time": round(self.now(), 2), "speed": 1.0, "dt": 0.25},
                "facility": self.facility.to_dict(),
                "algorithm": self.algorithm,
                "auto_assign": self.auto_assign,
                "global_estop": self.global_estop,
                "estop_reason": self.estop_reason,
                "active_scenario": self.active_scenario,
                "scenarios": active_scenarios,
                "robots": robots_out,
                "orders": orders_out,
                "obstacles": self.obstacles.list(),
                "inventory_summary": inv_summary,
                "analytics": analytics,
                "overview": {
                    "total_robots": len(robots_out),
                    "active_robots": sum(
                        status_counts[s]
                        for s in ("ASSIGNED", "NAVIGATING", "PICKING", "TRANSPORTING", "DELIVERING", "OBSTACLE_AVOIDANCE")
                    ),
                    "idle_robots": status_counts["IDLE"],
                    "charging_robots": status_counts["CHARGING"],
                    "estop_robots": status_counts["EMERGENCY_STOP"],
                    "waiting_robots": status_counts["WAITING"],
                    "pending_tasks": analytics["tasks_pending"],
                    "completed_tasks": analytics["tasks_completed"],
                    "total_packages_transported": inv_summary["verified_deliveries"],
                    "warehouse_efficiency_pct": analytics["warehouse_efficiency_pct"],
                },
                "events": {
                    "collisions": list(self._collision_events)[:20],
                    "deadlocks": list(self._deadlock_events)[:20],
                    "activity": list(self._activity_log)[:30],
                },
                "custom_shelves": list(self.custom_shelves),
                "warehouse_dims": dict(self.warehouse_dims),
                "coordination": self.coordination.snapshot(),
                "maintenance_summary": self.maintenance.snapshot(sorted(coord.robots))["summary"],
                "oms_summary": self.oms.summary(),
                "snapshots_count": len(self.snapshots.list_snapshots()),
                "replay_frames_count": len(self.snapshots.get_frames(limit=360)),
                "assistant_mode": self.assistant.mode,
                "disclaimer": "Deterministic software simulation — not physical hardware validation or ML-trained control.",
            }

    # ---- Snapshots & Replay -----------------------------------
    def save_snapshot(self, name: str = "") -> dict[str, Any]:
        with self._lock:
            coord: FleetCoordinator = self.service.coordinator
            payload = {
                "sim_time": self.now(),
                "algorithm": self.algorithm,
                "active_scenario": self.active_scenario,
                "auto_assign": self.auto_assign,
                "global_estop": self.global_estop,
                "warehouse_dims": dict(self.warehouse_dims),
                "custom_shelves": list(self.custom_shelves),
                "robots": [
                    {"robot_id": rid, "at_node": r.at_node, "battery": r.battery}
                    for rid, r in sorted(coord.robots.items())
                ],
                "orders": [
                    {
                        "pickup_node": o.request.pickup_node,
                        "dropoff_node": o.request.dropoff_node,
                        "priority": o.request.priority,
                        "sku": self._order_sku.get(o.order_id, ""),
                    }
                    for o in coord.orders
                    if o.state in (OrderState.PENDING, OrderState.IN_PROGRESS)
                ],
                "obstacles": self.obstacles.list(),
            }
            meta = self.snapshots.save_snapshot(name, payload)
            self._log("snapshot", f"Saved snapshot '{meta['name']}' at t={meta['sim_time']}s")
            return meta

    def restore_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        snap = self.snapshots.get_snapshot(snapshot_id)
        p = snap.payload
        self.reset_simulation(robot_count=max(1, len(p.get("robots", []))))
        with self.service._lock:
            with self._lock:
                self.algorithm = p.get("algorithm", "astar")
                self.active_scenario = p.get("active_scenario", "normal")
                self.auto_assign = bool(p.get("auto_assign", True))
                self.warehouse_dims = dict(p.get("warehouse_dims", self.warehouse_dims))
                self.custom_shelves = list(p.get("custom_shelves", []))
                coord: FleetCoordinator = self.service.coordinator
                coord.robots.clear()
                for r in p.get("robots", []):
                    nid = r["at_node"] if r["at_node"] in self.facility.nodes else self._next_free_spawn_node()
                    coord.robots[r["robot_id"]] = RobotState(
                        robot_id=r["robot_id"],
                        at_node=nid,
                        capabilities=dict(DEFAULT_ROBOT_CAPS),
                        available=True,
                        battery=float(r.get("battery", 0.9)),
                    )
                    self._ensure_robot_meta(r["robot_id"], float(r.get("battery", 0.9)))
                for obs in p.get("obstacles", []):
                    if obs.get("edge_ids") or obs.get("node_ids"):
                        self.add_obstacle(obs)
                if self.service._sim_controller is not None:
                    self.service._sim_controller.simulator.time = float(p.get("sim_time", 0.0))
        for o in p.get("orders", []):
            self.create_v2_task(
                pickup_node=o["pickup_node"],
                dropoff_node=o["dropoff_node"],
                priority=int(o.get("priority", 1)),
                sku=o.get("sku") or None,
            )
        if p.get("global_estop"):
            self.trigger_estop("Restored from snapshot")
        self._log("snapshot", f"Restored snapshot '{snap.name}'")
        return {"restored": snap.meta(), "state": self.v2_state()}

    # ---- Dynamic Task Reassignment ----------------------------
    def reassign_stalled_tasks(self) -> dict[str, Any]:
        with self.service._lock:
            with self._lock:
                coord: FleetCoordinator = self.service.coordinator
                idle_bots = [
                    rid for rid, r in sorted(coord.robots.items())
                    if r.available and rid not in coord.routes and r.battery >= coord.charge_threshold
                    and not self.maintenance.ensure_robot(rid).in_maintenance
                ]
                reassigned = []
                for o in list(coord.orders):
                    if o.state == OrderState.PENDING and o.request.robot_id and o.request.robot_id not in idle_bots and idle_bots:
                        old_rid = o.request.robot_id
                        new_rid = idle_bots.pop(0)
                        o.request = OrderRequest(
                            order_id=o.order_id,
                            idempotency_key=o.idempotency_key,
                            task_type=o.request.task_type,
                            required_capabilities=o.request.required_capabilities,
                            pickup_node=o.request.pickup_node,
                            dropoff_node=o.request.dropoff_node,
                            require_verified=o.request.require_verified,
                            priority=o.request.priority,
                            robot_id=new_rid,
                        )
                        self.coordination.record_reassignment(self.now(), o.order_id, old_rid, new_rid, "original robot unavailable")
                        reassigned.append({"order_id": o.order_id, "from": old_rid, "to": new_rid})
                coord.assign_pending(self.now())
                return {"reassigned": reassigned, "count": len(reassigned)}

    # ---- Maintenance Actions ----------------------------------
    def maintenance_snapshot(self) -> dict[str, Any]:
        return self.maintenance.snapshot(sorted(self.service.coordinator.robots))

    def start_robot_maintenance(self, robot_id: str) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            if robot_id not in coord.robots:
                raise KeyError(f"unknown robot {robot_id!r}")
            # A robot may enter the bay mid-shift, even holding an order: like an operator pause it
            # stops in place with its reservations. Completion below only makes it available again
            # if it holds no order, so it can never be handed a second one.
            coord.paused.add(robot_id)
            coord.robots[robot_id].available = False
            prof = self.maintenance.start_maintenance(robot_id, self.now())
            self._log("maintenance", f"{robot_id} entered maintenance bay", robot_id)
            return prof

    def complete_robot_maintenance(self, robot_id: str) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            if robot_id not in coord.robots:
                raise KeyError(f"unknown robot {robot_id!r}")
            # An e-stop that arrived during maintenance still holds the robot.
            if not self.global_estop and robot_id not in self.robot_estops:
                coord.paused.discard(robot_id)
            idle = (
                coord.active_order(robot_id) is None
                and robot_id not in coord.charge_tasks
                and robot_id not in coord.yield_tasks
            )
            if idle:
                coord.robots[robot_id].available = True
            prof = self.maintenance.complete_maintenance(robot_id, self.now())
            self._log("maintenance", f"{robot_id} returned to service after maintenance", robot_id)
            return prof

    # ---- Optimization -----------------------------------------
    def optimization_report(self) -> dict[str, Any]:
        an = self.v2_analytics()
        avg_h = self.maintenance_snapshot()["summary"]["avg_health_score"]
        return analyze_warehouse(
            self.facility,
            self.inventory,
            self.service.coordinator.orders,
            an,
            avg_health_score=avg_h,
        )

    def apply_priority_optimization(self) -> dict[str, Any]:
        with self.service._lock:
            coord: FleetCoordinator = self.service.coordinator
            pending = [o for o in coord.orders if o.state == OrderState.PENDING]
            # Sort pending by priority desc, then oldest created_at first.
            pending.sort(key=lambda o: (-o.request.priority, o.created_at))
            coord._pending = list(pending)
            self.set_routing_algorithm("congestion_astar")
            coord.assign_pending(self.now())
            self._log("optimization", f"Applied priority optimization & congestion_astar to {len(pending)} pending task(s)")
            return {"optimized_pending": len(pending), "algorithm": self.algorithm}

    # ---- Customer Order Management (OMS) ---------------------
    def create_customer_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        customer = str(payload.get("customer_name") or "Customer")
        prio_str = str(payload.get("priority") or "NORMAL").upper()
        prio_int = PRIORITY_MAP.get(prio_str, 1)
        default_drop = str(payload.get("dropoff_node") or ("drop_1" if "drop_1" in self.facility.nodes else sorted(self.facility.nodes)[-1]))
        raw_items = payload.get("items") or []
        if not isinstance(raw_items, list) or not raw_items:
            raise ValueError("order must include at least one item")
        # First pass: validate every line item before creating anything, so a bad later item
        # cannot leave tasks running for an order that is then rejected.
        planned: list[tuple[str, Any, str, str, int]] = []
        for position, entry in enumerate(raw_items, start=1):
            if not isinstance(entry, dict):
                raise ValueError(f"item {position} must be an object")
            sku = str(entry.get("sku") or "").strip().upper()
            if not sku:
                raise ValueError(f"item {position}: sku is required")
            inv = self.inventory.items.get(sku)
            pickup = str(entry.get("pickup_node") or (inv.location_node if inv else "pick_1"))
            drop = str(entry.get("dropoff_node") or default_drop)
            for label, node in (("pickup_node", pickup), ("dropoff_node", drop)):
                if node not in self.facility.nodes:
                    raise ValueError(f"item {position}: unknown {label} {node!r}")
            try:
                qty = max(1, int(entry.get("quantity", 1)))
            except (TypeError, ValueError):
                raise ValueError(f"item {position}: quantity must be a whole number") from None
            planned.append((sku, inv, pickup, drop, qty))
        # Second pass: create the tasks; undo the ones already created if one of them fails.
        line_items: list[OrderLineItem] = []
        try:
            for sku, inv, pickup, drop, qty in planned:
                task = self.create_v2_task(
                    pickup_node=pickup,
                    dropoff_node=drop,
                    priority=prio_int,
                    sku=sku,
                    task_type="customer_order",
                )
                line_items.append(
                    OrderLineItem(
                        sku=sku,
                        name=inv.name if inv else sku,
                        quantity=qty,
                        pickup_node=pickup,
                        dropoff_node=drop,
                        task_id=task["order_id"],
                    )
                )
        except Exception:
            for made in line_items:
                try:
                    self.service.coordinator.cancel_order(
                        made.task_id, self.now(), reason="customer order rejected"
                    )
                except (KeyError, ValueError):
                    pass
            raise
        co = self.oms.create_order(
            customer_name=customer,
            priority=prio_str,
            dropoff_node=default_drop,
            items=line_items,
            sim_time=self.now(),
            notes=str(payload.get("notes") or ""),
        )
        self._log("oms", f"Customer order {co.customer_order_id} created for {co.customer_name} ({len(line_items)} item(s))")
        return co.to_dict()

    def cancel_customer_order(self, coid: str) -> dict[str, Any]:
        with self.service._lock:
            order = self.oms.orders.get(coid)
            if order is None:
                raise KeyError(f"unknown customer order {coid!r}")
            for item in order.items:
                if item.status == "PENDING":
                    item.status = "CANCELLED"
                    for t in self.service.coordinator.orders:
                        if t.order_id == item.task_id and t.state == OrderState.PENDING:
                            t.state = OrderState.CANCELLED
                            t.completed_at = self.now()
            order.status = "CANCELLED"
            order.history.append(f"t={self.now():.1f}s: Cancelled by operator")
            self._log("oms", f"Cancelled customer order {coid}")
            return order.to_dict()

    def retry_customer_order(self, coid: str) -> dict[str, Any]:
        order = self.oms.orders.get(coid)
        if order is None:
            raise KeyError(f"unknown customer order {coid!r}")
        retried = 0
        for item in order.items:
            if item.status in ("FAILED", "CANCELLED"):
                new_task = self.create_v2_task(
                    pickup_node=item.pickup_node,
                    dropoff_node=item.dropoff_node,
                    priority=min(3, PRIORITY_MAP.get(order.priority, 1) + 1),
                    sku=item.sku,
                    task_type="customer_order_retry",
                )
                item.task_id = new_task["order_id"]
                item.status = "PENDING"
                retried += 1
        order.retry_count += 1
        order.status = "CREATED" if retried else order.status
        order.history.append(f"t={self.now():.1f}s: Recovered/retried {retried} item(s)")
        self._log("oms", f"Retried {retried} failed/cancelled item(s) for {coid}")
        return order.to_dict()

    # ---- Analytics CSV Export --------------------------------
    def export_analytics_csv(self) -> bytes:
        an = self.v2_analytics()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["section", "metric_or_robot", "value_1", "value_2", "value_3", "value_4"])
        for key in (
            "sim_time", "tasks_completed", "tasks_pending", "throughput_per_hour",
            "avg_delivery_time_s", "fleet_utilization_pct", "avg_uptime_pct",
            "delivery_success_rate_pct", "order_fulfillment_efficiency_pct",
            "total_distance_m", "total_energy_wh", "traction_energy_wh", "idle_energy_wh", "route_efficiency_pct",
            "warehouse_efficiency_pct",
        ):
            writer.writerow(["kpi", key, an.get(key, ""), "", "", ""])
        for rc in an.get("robot_comparison", []):
            writer.writerow([
                "robot", rc["robot_id"], f"tasks={rc['completed_tasks']}",
                f"dist_m={rc['distance_m']}", f"energy_wh={rc['energy_wh']}",
                f"uptime_pct={rc['uptime_pct']}",
            ])
        for a in an.get("congestion_by_aisle", []):
            writer.writerow([
                "aisle", a["aisle"], f"score={a['score']}",
                f"active={a['active_robots']}", f"traversals={a['traversals']}",
                f"waits={a['wait_events']}",
            ])
        return buf.getvalue().encode("utf-8")

    # ---- Custom Scenario Runner ------------------------------
    def run_custom_scenario(self, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self.builder.validate(payload)
        self.reset_simulation(robot_count=len(spec["robots"]))
        with self.service._lock:
            with self._lock:
                self.active_scenario = spec["name"]
                self.algorithm = spec["algorithm"]  # type: ignore[assignment]
                self.warehouse_dims = {"width_m": spec["width_m"], "depth_m": spec["depth_m"]}
                self.custom_shelves = list(spec["shelves"])
                if self.service._sim_controller is not None:
                    self.service._sim_controller.set_speed(spec["sim_speed"])
                coord: FleetCoordinator = self.service.coordinator
                coord.robots.clear()
                spawn_nodes = sorted(self.facility.nodes)
                for idx, r in enumerate(spec["robots"]):
                    nid = r["at_node"] if r["at_node"] in self.facility.nodes else spawn_nodes[idx % len(spawn_nodes)]
                    coord.robots[r["robot_id"]] = RobotState(
                        robot_id=r["robot_id"],
                        at_node=nid,
                        capabilities=dict(DEFAULT_ROBOT_CAPS),
                        available=True,
                        battery=r["battery"],
                    )
                    self._ensure_robot_meta(r["robot_id"], r["battery"])
                for obs in spec["obstacles"]:
                    if obs.get("edge_ids") or obs.get("node_ids"):
                        self.add_obstacle(obs)
        for task in spec["tasks"]:
            p = task["pickup_node"] if task["pickup_node"] in self.facility.nodes else next(iter(self.facility.nodes))
            d = task["dropoff_node"] if task["dropoff_node"] in self.facility.nodes else next(iter(reversed(list(self.facility.nodes))))
            self.create_v2_task(
                pickup_node=p,
                dropoff_node=d,
                priority=task["priority"],
                sku=task["sku"] or None,
            )
        self._log("scenario", f"Launched custom scenario '{spec['name']}'")
        return {"scenario": spec, "state": self.v2_state()}
