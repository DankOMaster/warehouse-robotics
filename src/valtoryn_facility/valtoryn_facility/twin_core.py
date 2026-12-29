"""``TwinEngineBase``: the state of the simulated warehouse twin, its constants and small accessors.

Split out of ``twin_engine.py`` (roadmap step 4.3). The behaviour is in the mixins that
``TwinEngine`` combines with this class.
"""
from __future__ import annotations


import random
import threading
import time
from collections import Counter, deque
from typing import TYPE_CHECKING, Any

from .assistant import WarehouseAssistant
from .coordination import FleetCoordinationEngine
from .coordinator import ChargeTask, FleetCoordinator, Order
from .dispatch import Capability, RobotState
from .fleet_intelligence import FleetIntelligence
from .fulfillment_pipeline import FulfillmentPipeline
from .inventory import InventoryManager
from .maintenance import MaintenanceManager
from .orders_oms import OrderManagementSystem
from .pathfinding import (
    AlgorithmMode,
    ObstacleManager,
)
from .scenario_builder import ScenarioBuilderStore
from .snapshots import SnapshotManager
from .twin_platform import TwinPlatformHub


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


class TwinEngineBase:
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
        # Robots that were already paused (operator pause, VDA startPause) before entering
        # maintenance: completing maintenance must keep that pause in place.
        self._paused_before_maintenance: set[str] = set()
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
        self.platform = TwinPlatformHub(self)
        self.intelligence = FleetIntelligence(self)
        self.fulfillment = FulfillmentPipeline(self)
        self.custom_shelves: list[dict[str, Any]] = []
        self.warehouse_dims: dict[str, float] = {"width_m": 32.0, "depth_m": 22.0}

        # Per-robot extended telemetry
        self._trails: dict[str, deque[tuple[float, float]]] = {}
        self._prev_dist: dict[str, float] = {}
        # Distance driven since the simulation started, summed over every
        # trip. The simulator's own counter restarts with each mission, so
        # _prev_dist holds only the current trip (issue #473).
        self._total_dist: dict[str, float] = {}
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
        self._total_dist.setdefault(rid, 0.0)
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

    if TYPE_CHECKING:
        # Methods that live in the other mixins, declared here so that each mixin can call them with
        # checked types. mypy verifies that each one matches the real definition.
        def v2_state(self) -> dict[str, Any]: ...
        def create_v2_task(self, *, pickup_node: str, dropoff_node: str, priority: int = 1, robot_id: str | None = None, sku: str | None = None, task_type: str = 'move_pallet', auto_dispatch: bool | None = None) -> dict[str, Any]: ...
        def add_obstacle(self, payload: dict[str, Any]) -> dict[str, Any]: ...
        def trigger_estop(self, reason: str = 'Operator Emergency Stop') -> dict[str, Any]: ...
        def v2_analytics(self) -> dict[str, Any]: ...
        def set_routing_algorithm(self, algorithm: str) -> dict[str, Any]: ...
        def reset_simulation(self, robot_count: int = 6) -> dict[str, Any]: ...
        def node_congestion_map(self) -> dict[str, float]: ...
        def generate_tasks(self, count: int = 5) -> list[dict[str, Any]]: ...
        def edge_congestion_map(self) -> dict[str, float]: ...
        def _next_free_spawn_node(self) -> str: ...
