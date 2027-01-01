"""Reset and scenarios (predefined and custom) in the twin.

Split out of ``twin_engine.py`` (roadmap step 4.3); the methods are unchanged.
"""
from __future__ import annotations


from typing import TYPE_CHECKING, Any

from .coordinator import FleetCoordinator
from .dispatch import RobotState
from .inventory import default_catalog_for_nodes
from .scenarios import get_scenario
from .twin_core import (
    DEFAULT_ROBOT_CAPS,
)


if TYPE_CHECKING:
    from .twin_core import TwinEngineBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class ScenarioMixin(_Host):
    """Resetting the simulation and running scenarios, mixed into ``TwinEngine``."""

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
                self._paused_before_maintenance.clear()
                self._synced_blocks = {"edges": {}, "nodes": {}}
                self.obstacles.clear()
                self._trails.clear()
                self._prev_dist.clear()
                self._total_dist.clear()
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
                self.platform.reset()
                self.intelligence.reset()
                self.fulfillment.reset()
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

    def run_custom_scenario(self, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self.builder.validate(
            payload,
            valid_nodes=self.facility.nodes,
            valid_edges=self.facility.edges,
        )
        # Before the reset, so that a refused scenario leaves the running simulation as it is.
        # The reset brings back the standard catalog, so items added later do not count.
        known = {item.sku for item in default_catalog_for_nodes(set(self.facility.nodes))}
        for index, task in enumerate(spec["tasks"]):
            if task["sku"] and task["sku"].strip().upper() not in known:
                raise ValueError(f"tasks[{index}].sku unknown sku {task['sku']!r}")
        with self.service._lock:
            with self._lock:
                self.reset_simulation(robot_count=len(spec["robots"]))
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
                    nid = r["at_node"] or spawn_nodes[idx % len(spawn_nodes)]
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
                    self.create_v2_task(
                        pickup_node=task["pickup_node"],
                        dropoff_node=task["dropoff_node"],
                        priority=task["priority"],
                        sku=task["sku"] or None,
                    )
        self._log("scenario", f"Launched custom scenario '{spec['name']}'")
        return {"scenario": spec, "state": self.v2_state()}
