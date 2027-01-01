#!/usr/bin/env python3
"""Reproducible autonomous order fulfillment simulation scenarios.

Runs deterministic end-to-end simulations over ``TwinEngine`` and
``FulfillmentPipeline`` without modifying the 7 existing fleet-view scenarios
in ``scenarios.py`` (preserving legacy contract tests).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .coordinator import FleetCoordinator, OrderState
from .dispatch import RobotState
from .facility_model import load_facility
from .inventory_ops import InsufficientStockError
from .order_service import OrderService
from .orders_oms import OrderLineItem
from .sim import LiveSimController
from .twin_core import DEFAULT_ROBOT_CAPS

DEFAULT_FACILITY = Path(__file__).resolve().parents[3] / "facilities" / "warehouse_ai2.yaml"


@dataclass(frozen=True)
class FulfillmentScenario:
    scenario_id: str
    name: str
    description: str
    robot_count: int
    max_ticks: int = 420


FULFILLMENT_SCENARIOS: dict[str, FulfillmentScenario] = {
    "single_order_one_robot": FulfillmentScenario(
        "single_order_one_robot",
        "Single Order, One Robot",
        "One AMR fulfills a single SKU order end-to-end through picking, verification, and packing.",
        robot_count=1,
        max_ticks=400,
    ),
    "multi_order_multi_robot": FulfillmentScenario(
        "multi_order_multi_robot",
        "Multiple Orders, Multiple Robots",
        "Four AMRs concurrently fulfill multiple multi-item customer orders across docks.",
        robot_count=4,
        max_ticks=500,
    ),
    "high_volume": FulfillmentScenario(
        "high_volume",
        "High-Volume Order Fulfillment",
        "Eight AMRs process a burst of 12 customer orders with congestion-aware routing and optimization.",
        robot_count=8,
        max_ticks=1400,
    ),
    "low_inventory": FulfillmentScenario(
        "low_inventory",
        "Low Inventory Contention",
        "Concurrent orders compete for scarce stock; verifies atomic reservation prevents negative inventory.",
        robot_count=3,
        max_ticks=320,
    ),
    "congested_aisles": FulfillmentScenario(
        "congested_aisles",
        "Congested Picking Aisles",
        "Ten AMRs navigate through central aisles with an injected aisle obstacle.",
        robot_count=10,
        max_ticks=1200,
    ),
    "robot_failure_recovery": FulfillmentScenario(
        "robot_failure_recovery",
        "Robot Failure During Fulfillment",
        "An assigned AMR enters maintenance mid-shift; pending work is dynamically reassigned.",
        robot_count=3,
        max_ticks=500,
    ),
    "packing_station_overload": FulfillmentScenario(
        "packing_station_overload",
        "Packing Station Overload & Failover",
        "Target packing station goes offline mid-burst; queued deliveries fail over to healthy stations.",
        robot_count=4,
        max_ticks=1000,
    ),
    "priority_order_arrival": FulfillmentScenario(
        "priority_order_arrival",
        "Priority Order Arrival",
        "An URGENT order arrives behind LOW/NORMAL backlog and preempts the dispatch queue.",
        robot_count=2,
        max_ticks=1000,
    ),
}


def list_fulfillment_scenarios() -> list[dict[str, Any]]:
    return [asdict(s) for s in FULFILLMENT_SCENARIOS.values()]


def build_fulfillment_stack(
    robot_count: int = 4,
    *,
    facility_path: Path = DEFAULT_FACILITY,
    algorithm: str = "congestion_astar",
    pack_time_per_unit_s: float = 1.0,
) -> tuple[OrderService, LiveSimController, Any]:
    facility = load_facility(facility_path)
    spawns = sorted(
        facility.nodes.values(),
        key=lambda n: (0 if n.node_type == "charging" else 1, n.id),
    )
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.95,
        )
        for i in range(max(1, robot_count))
    }
    coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=2.0, resolve_deadlocks=True)
    service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(service)
    twin = service.twin
    twin.set_routing_algorithm(algorithm)  # type: ignore[arg-type]
    twin.fulfillment.packing.pack_time_per_unit_s = pack_time_per_unit_s
    twin.fulfillment.packing.reset()
    return service, sim, twin


def run_fulfillment_scenario(scenario_id: str, *, use_optimizer: bool = True) -> dict[str, Any]:
    """Execute one fulfillment scenario deterministically and return metrics + assertions."""
    key = scenario_id.strip().lower()
    if key not in FULFILLMENT_SCENARIOS:
        raise KeyError(f"unknown fulfillment scenario {scenario_id!r}; expected {list(FULFILLMENT_SCENARIOS)}")
    spec = FULFILLMENT_SCENARIOS[key]
    algo = "congestion_astar" if use_optimizer else "dijkstra"
    service, sim, twin = build_fulfillment_stack(spec.robot_count, algorithm=algo)
    fp = twin.fulfillment
    rejected_insufficient = 0

    if key == "single_order_one_robot":
        fp.create_order(
            {"customer_name": "Bench Single", "priority": "NORMAL", "dropoff_node": "drop_1", "items": [{"sku": "SKU-101", "quantity": 1}]},
            use_optimizer=use_optimizer,
        )
    elif key == "multi_order_multi_robot":
        orders = [
            ("drop_1", "HIGH", [{"sku": "SKU-101", "quantity": 1}, {"sku": "SKU-104", "quantity": 1}]),
            ("drop_2", "NORMAL", [{"sku": "SKU-102", "quantity": 1}]),
            ("drop_3", "URGENT", [{"sku": "SKU-106", "quantity": 1}]),
            ("drop_4", "NORMAL", [{"sku": "SKU-109", "quantity": 1}]),
        ]
        for idx, (drop, prio, items) in enumerate(orders, start=1):
            fp.create_order({"customer_name": f"Order-{idx}", "priority": prio, "dropoff_node": drop, "items": items}, use_optimizer=use_optimizer)
    elif key == "high_volume":
        skus = ["SKU-101", "SKU-102", "SKU-104", "SKU-106", "SKU-107", "SKU-108", "SKU-109", "SKU-110", "SKU-112"]
        drops = ["drop_1", "drop_2", "drop_3", "drop_4"]
        prios = ["LOW", "NORMAL", "HIGH", "URGENT"]
        for idx in range(12):
            fp.create_order(
                {
                    "customer_name": f"Bulk-{idx + 1}",
                    "priority": prios[idx % len(prios)],
                    "dropoff_node": drops[idx % len(drops)],
                    "items": [{"sku": skus[idx % len(skus)], "quantity": 1}],
                },
                use_optimizer=use_optimizer,
            )
    elif key == "low_inventory":
        # SKU-111 starts with 6 units in default catalog; try 4 orders of 3 units each.
        for idx in range(4):
            try:
                fp.create_order(
                    {"customer_name": f"Scarce-{idx + 1}", "priority": "HIGH", "dropoff_node": f"drop_{(idx % 4) + 1}", "items": [{"sku": "SKU-111", "quantity": 3}]},
                    use_optimizer=use_optimizer,
                )
            except InsufficientStockError:
                rejected_insufficient += 1
    elif key == "congested_aisles":
        if "e_bmid_bme" in twin.facility.edges:
            twin.add_obstacle({"label": "Central Lane Obstruction", "edge_ids": ["e_bmid_bme"]})
        skus = ["SKU-101", "SKU-102", "SKU-104", "SKU-106", "SKU-108", "SKU-110"]
        for idx in range(6):
            fp.create_order(
                {"customer_name": f"Cong-{idx + 1}", "priority": "NORMAL", "dropoff_node": f"drop_{(idx % 4) + 1}", "items": [{"sku": skus[idx], "quantity": 1}]},
                use_optimizer=use_optimizer,
            )
    elif key == "robot_failure_recovery":
        fp.create_order(
            {"customer_name": "Recovery-1", "priority": "HIGH", "dropoff_node": "drop_1", "items": [{"sku": "SKU-101", "quantity": 1}]},
            use_optimizer=use_optimizer,
        )
        # Queue a second targeted order pinned to amr_01, then put amr_01 in maintenance.
        twin.create_v2_task(pickup_node="pick_2", dropoff_node="drop_2", priority=2, robot_id="amr_01", sku="SKU-104", auto_dispatch=False)
        pending = [o for o in service.coordinator.orders if o.state is OrderState.PENDING]
        if pending:
            p0 = pending[0]
            fp._task_to_order[p0.order_id] = (
                "RECOVERY-TASK",
                OrderLineItem(
                    sku="SKU-104",
                    name="Industrial Wheel Hub",
                    quantity=1,
                    pickup_node="pick_2",
                    dropoff_node="drop_2",
                    task_id=p0.order_id,
                    status="PENDING",
                ),
            )
        twin.start_robot_maintenance("amr_01")
    elif key == "packing_station_overload":
        for idx in range(4):
            fp.create_order(
                {"customer_name": f"Pack-{idx + 1}", "priority": "HIGH", "dropoff_node": "drop_1", "items": [{"sku": "SKU-101", "quantity": 1}]},
                use_optimizer=use_optimizer,
            )
        fp.toggle_packing_station("drop_dock_1", False)
    elif key == "priority_order_arrival":
        fp.create_order({"customer_name": "Low-1", "priority": "LOW", "dropoff_node": "drop_4", "items": [{"sku": "SKU-107", "quantity": 1}]}, use_optimizer=use_optimizer)
        fp.create_order({"customer_name": "Low-2", "priority": "LOW", "dropoff_node": "drop_3", "items": [{"sku": "SKU-106", "quantity": 1}]}, use_optimizer=use_optimizer)
        for _ in range(5):
            sim.step_once()
        fp.create_order({"customer_name": "Urgent-VIP", "priority": "URGENT", "dropoff_node": "drop_1", "items": [{"sku": "SKU-101", "quantity": 1}]}, use_optimizer=use_optimizer)

    for _ in range(spec.max_ticks):
        sim.step_once()
        oms_sum = twin.oms.summary()
        pack = fp.packing.snapshot(sim.clock())
        if (
            oms_sum["total"] > 0
            and oms_sum["active"] == 0
            and pack["total_queue_depth"] == 0
            and pack["total_active"] == 0
            and not service.coordinator.pending_orders()
        ):
            break

    metrics = fp.metrics()
    cons = fp.reservations.check_consistency(set(twin.facility.nodes))
    return {
        "scenario": asdict(spec),
        "algorithm": algo,
        "rejected_insufficient_stock": rejected_insufficient,
        "metrics": metrics,
        "consistency_ok": cons["ok"],
        "violations": len(sim.simulator.violations),
        "orders": twin.oms.list_orders(),
        "total_distance_m": round(sum(twin._total_dist.values()), 2),
        "distance_per_completed_order_m": (
            round(sum(twin._total_dist.values()) / max(1, metrics["completed_orders"]), 2)
            if metrics["completed_orders"]
            else 0.0
        ),
        "slotting_preview": fp.slotting_report(),
    }
