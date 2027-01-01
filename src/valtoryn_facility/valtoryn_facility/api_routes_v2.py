"""The ``/api/v1/v2`` endpoints of the fleet API handler (the simulated 3D fleet view's engine).

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import api_routes_v2_ops as _ops_routes
from . import api_routes_v2_platform as _platform_routes
from .api_common import (ROBOT_NOT_FOUND, ApiError, _bool_value, _float_value, _int_value,
    _optional_id, _optional_text, _query_bool, _query_choice, _query_int, _required_text)
from .inventory import DuplicateSkuError
from .orders_oms import CUSTOMER_ORDER_STATUSES, PRIORITY_MAP
from .warehouse_events import EVENT_TYPES


if TYPE_CHECKING:
    from .api_handler_base import FleetApiHandlerBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class V2RoutesMixin(_Host):
    """Endpoint methods for ``/api/v1/v2``, mixed into ``FleetApiHandler``."""

    # ---- 3D fleet view handlers ----------------------------
    def get_v2_state(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.v2_state()

    def get_v2_analytics(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.v2_analytics()

    def post_v2_sim_reset(self, match, body, query) -> dict[str, Any]:
        count = _int_value(body.get("robot_count", len(self.service.coordinator.robots)), "robot_count", low=1, high=24)
        return self.service.twin.reset_simulation(robot_count=count)

    def post_v2_auto_assign(self, match, body, query) -> dict[str, Any]:
        self.service.twin.auto_assign = _bool_value(body.get("enabled", True), "enabled")
        return {"auto_assign": self.service.twin.auto_assign}

    def post_v2_robot_add(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.add_v2_robot(
                robot_id=_optional_id(body.get("robot_id"), "robot_id"),
                at_node=_optional_text(body.get("at_node"), "at_node"),
                battery=_float_value(body.get("battery", 0.95), "battery"),
            )
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_robot_remove(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.remove_v2_robot(_optional_text(body.get("robot_id"), "robot_id"))
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_robot_estop(self, match, body, query) -> dict[str, Any]:
        """Stop one robot (the default), or release it with an explicit ``"active": false``."""
        rid = self._param(match, "robot_id")
        active = _bool_value(body.get("active", True), "active")
        try:
            return self.service.twin.set_robot_estop(rid, active)
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc

    def post_v2_estop(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.trigger_estop(str(body.get("reason") or "Operator Emergency Stop"))

    def post_v2_estop_release(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.release_estop()

    def post_v2_task_create(self, match, body, query) -> tuple[int, dict[str, Any]]:
        # Without the field the fleet's auto-assign setting decides, which is not the same as false.
        auto_dispatch = _bool_value(body["auto_dispatch"], "auto_dispatch") if "auto_dispatch" in body else None
        try:
            order = self.service.twin.create_v2_task(
                pickup_node=str(body["pickup_node"]),
                dropoff_node=str(body["dropoff_node"]),
                priority=_int_value(body.get("priority", 1), "priority"),
                robot_id=_optional_text(body.get("robot_id"), "robot_id"),
                sku=_optional_text(body.get("sku"), "sku"),
                task_type=_optional_text(body.get("task_type"), "task_type") or "move_pallet",
                auto_dispatch=auto_dispatch,
            )
            return 201, {"order": order}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_tasks_generate(self, match, body, query) -> dict[str, Any]:
        count = _int_value(body.get("count", 5), "count", low=1, high=50)
        created = self.service.twin.generate_tasks(count)
        return {"created": created, "count": len(created)}

    def post_v2_tasks_clear(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.clear_pending_tasks()

    def post_v2_routing_algorithm(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.set_routing_algorithm(str(body.get("algorithm", "astar")))
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_routing_compare(self, match, body, query) -> dict[str, Any]:
        nodes = sorted(self.service.facility.nodes)
        start = str(body.get("start") or ("pick_1" if "pick_1" in self.service.facility.nodes else nodes[0]))
        goal = str(body.get("goal") or ("drop_4" if "drop_4" in self.service.facility.nodes else nodes[-1]))
        try:
            return self.service.twin.compare_routes(start, goal)
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def get_v2_obstacles(self, match, body, query) -> dict[str, Any]:
        items = self.service.twin.obstacles.list()
        return {"obstacles": items, "count": len(items)}

    def post_v2_obstacle_add(self, match, body, query) -> tuple[int, dict[str, Any]]:
        payload = dict(body)
        payload["active"] = _bool_value(body.get("active", True), "active")
        radius = _float_value(body.get("radius", 0.9), "radius")
        if radius <= 0:
            raise ApiError(400, "INVALID_REQUEST", "'radius' must be greater than 0")
        payload["radius"] = radius
        try:
            obs = self.service.twin.add_obstacle(payload)
            return 201, {"obstacle": obs}
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def delete_v2_obstacle(self, match, body, query) -> dict[str, Any]:
        oid = self._param(match, "obstacle_id")
        if not self.service.twin.remove_obstacle(oid):
            raise ApiError(404, "NOT_FOUND", f"unknown obstacle {oid!r}")
        return {"deleted": oid}

    def get_v2_inventory(self, match, body, query) -> dict[str, Any]:
        search = query.get("search", [""])[0]
        category = query.get("category", [""])[0]
        low_only = _query_bool(query, "low_stock")
        items = self.service.twin.inventory.list_items(
            search=search, category=category, low_stock_only=low_only
        )
        return {
            "items": items,
            "summary": self.service.twin.inventory.summary(),
            "alerts": self.service.twin.inventory.low_stock_alerts(),
            "movements": self.service.twin.inventory.recent_movements(50),
        }

    def post_v2_inventory_add(self, match, body, query) -> tuple[int, dict[str, Any]]:
        sku = _required_text(body.get("sku"), "sku")
        location = _required_text(body.get("location_node", "pick_1"), "location_node").strip()
        weight = _float_value(body.get("unit_weight_kg", 2.5), "unit_weight_kg")
        max_capacity = _int_value(body.get("max_capacity", 100), "max_capacity")
        quantity = _int_value(body["quantity"], "quantity") if "quantity" in body else None
        threshold = _int_value(body["min_threshold"], "min_threshold") if "min_threshold" in body else None
        try:
            if location not in self.service.facility.nodes:
                raise ValueError("location_node must be a node in the facility")
            item = self.service.twin.inventory.add_item(
                sku=sku,
                name=_required_text(body.get("name", sku), "name"),
                category=_required_text(body.get("category", "General"), "category"),
                location_node=location,
                shelf_code=_required_text(body.get("shelf_code", "Shelf A1"), "shelf_code"),
                quantity=quantity,
                min_threshold=threshold,
                max_capacity=max_capacity,
                unit_weight_kg=weight,
                barcode=_optional_text(body.get("barcode"), "barcode"),
                timestamp=self.service.twin.now(),
            )
            return 201, {"item": item}
        except DuplicateSkuError as exc:
            raise ApiError(409, "SKU_ALREADY_EXISTS", str(exc)) from exc
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_inventory_replenish(self, match, body, query) -> dict[str, Any]:
        sku = _required_text(body.get("sku"), "sku")
        quantity = _int_value(body.get("quantity", 20), "quantity")
        try:
            return self.service.twin.inventory.replenish(
                sku=sku,
                quantity=quantity,
                timestamp=self.service.twin.now(),
                note=str(body.get("note") or "Operator replenishment"),
            )
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def get_v2_inventory_movements(self, match, body, query) -> dict[str, Any]:
        limit = _query_int(query, "limit", default=60, low=1, high=200)
        return {"movements": self.service.twin.inventory.recent_movements(limit)}

    def post_v2_assistant(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.assistant.handle(str(body.get("prompt") or body.get("message") or ""))

    def get_v2_scenarios(self, match, body, query) -> dict[str, Any]:
        from .scenarios import list_scenarios

        return {"scenarios": list_scenarios(), "active": self.service.twin.active_scenario}

    def post_v2_scenario_run(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.run_scenario(str(body.get("scenario_id") or "normal"))
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    # ---- History, fleet, maintenance, order and analytics handlers -----
    def get_v2_analytics_export(self, match, body, query) -> None:
        # This route renders CSV only; any other format is refused rather than substituted.
        fmt = query.get("format", ["csv"])[0].strip().lower()
        if fmt != "csv":
            raise ApiError(400, "INVALID_REQUEST", "'format' must be 'csv'")
        data = self.service.twin.export_analytics_csv()
        self._send_raw(
            200,
            data,
            "text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="warehouse_analytics.csv"'},
        )
        return None

    def get_v2_replay_frames(self, match, body, query) -> dict[str, Any]:
        limit = _query_int(query, "limit", default=180, low=1, high=360)
        from_t = _float_value(query["from_t"][0], "from_t") if "from_t" in query else None
        to_t = _float_value(query["to_t"][0], "to_t") if "to_t" in query else None
        frames = self.service.twin.snapshots.get_frames(limit=limit, from_t=from_t, to_t=to_t)
        return {"frames": frames, "count": len(frames)}

    def get_v2_snapshots(self, match, body, query) -> dict[str, Any]:
        items = self.service.twin.snapshots.list_snapshots()
        return {"snapshots": items, "count": len(items)}

    def post_v2_snapshot_save(self, match, body, query) -> tuple[int, dict[str, Any]]:
        meta = self.service.twin.save_snapshot(str(body.get("name") or ""))
        return 201, {"snapshot": meta}

    def post_v2_snapshot_restore(self, match, body, query) -> dict[str, Any]:
        sid = self._param(match, "snapshot_id")
        try:
            return self.service.twin.restore_snapshot(sid)
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def delete_v2_snapshot(self, match, body, query) -> dict[str, Any]:
        sid = self._param(match, "snapshot_id")
        if not self.service.twin.snapshots.delete_snapshot(sid):
            raise ApiError(404, "NOT_FOUND", f"unknown snapshot {sid!r}")
        return {"deleted": sid}

    def get_v2_coordination(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.coordination.snapshot()

    def post_v2_coordination_reassign(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.reassign_stalled_tasks()

    def get_v2_maintenance(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.maintenance_snapshot()

    def _maintenance_robot_id(self, body: dict[str, Any]) -> str:
        rid = _required_text(body.get("robot_id"), "robot_id")
        self.service._robot(rid)
        return rid

    def post_v2_maintenance_fault(self, match, body, query) -> dict[str, Any]:
        """Inject a fault for one fleet robot. Omitting robot_id is a bad request (400)."""
        rid = self._maintenance_robot_id(body)
        try:
            kind = str(body.get("fault_kind") or "motor_overtemp")
            prof = self.service.twin.maintenance.simulate_fault(rid, kind, self.service.twin.now())
            self.service.twin.coordination.emit_maintenance_alert(self.service.twin.now(), rid, f"Simulated fault: {kind}")
            return {"profile": prof}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_maintenance_schedule(self, match, body, query) -> tuple[int, dict[str, Any]]:
        rid = self._maintenance_robot_id(body)
        try:
            job = self.service.twin.maintenance.schedule_service(
                rid,
                str(body.get("task_type") or "preventive_inspection"),
                str(body.get("note") or ""),
                self.service.twin.now(),
            )
            return 201, {"job": job}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_maintenance_start(self, match, body, query) -> dict[str, Any]:
        rid = self._param(match, "robot_id")
        try:
            return {"profile": self.service.twin.start_robot_maintenance(rid)}
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc
        except ValueError as exc:
            raise ApiError(409, "MAINTENANCE_CONFLICT", str(exc)) from exc

    def post_v2_maintenance_complete(self, match, body, query) -> dict[str, Any]:
        rid = self._param(match, "robot_id")
        try:
            return {"profile": self.service.twin.complete_robot_maintenance(rid)}
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc
        except ValueError as exc:
            raise ApiError(409, "MAINTENANCE_CONFLICT", str(exc)) from exc

    def get_v2_optimization(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.optimization_report()

    def post_v2_optimization_apply(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.apply_priority_optimization()

    def get_v2_oms_orders(self, match, body, query) -> dict[str, Any]:
        st = _query_choice(query, "status", CUSTOMER_ORDER_STATUSES)
        return {
            "orders": self.service.twin.oms.list_orders(st),
            "summary": self.service.twin.oms.summary(),
        }

    def post_v2_oms_create(self, match, body, query) -> tuple[int, dict[str, Any]]:
        try:
            co = self.service.twin.create_customer_order(body)
            return 201, {"order": co}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_oms_cancel(self, match, body, query) -> dict[str, Any]:
        coid = self._param(match, "coid")
        try:
            return {"order": self.service.twin.cancel_customer_order(coid)}
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def post_v2_oms_retry(self, match, body, query) -> dict[str, Any]:
        coid = self._param(match, "coid")
        try:
            return {"order": self.service.twin.retry_customer_order(coid)}
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def get_v2_builder_list(self, match, body, query) -> dict[str, Any]:
        return {"scenarios": self.service.twin.builder.list()}

    def post_v2_builder_save(self, match, body, query) -> tuple[int, dict[str, Any]]:
        try:
            saved = self.service.twin.builder.save(body)
            return 201, {"scenario": saved}
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_builder_run(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.run_custom_scenario(body)
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def delete_v2_builder_item(self, match, body, query) -> dict[str, Any]:
        sid = self._param(match, "sid")
        if not self.service.twin.builder.delete(sid):
            raise ApiError(404, "NOT_FOUND", f"unknown custom scenario {sid!r}")
        return {"deleted": sid}

    # ---- Multi-warehouse digital-twin platform routes (delegated to api_routes_v2_platform) ----
    def get_v2_platform_sync(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_sync(self, match, body, query)
    def get_v2_platform_sessions(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_sessions(self, match, body, query)
    def post_v2_platform_session_start(self, match, body, query) -> tuple[int, dict[str, Any]]:
        return _platform_routes.post_v2_platform_session_start(self, match, body, query)
    def post_v2_platform_session_stop(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.post_v2_platform_session_stop(self, match, body, query)
    def get_v2_platform_session_frames(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_session_frames(self, match, body, query)
    def get_v2_platform_session_export(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_session_export(self, match, body, query)
    def post_v2_platform_sessions_compare(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.post_v2_platform_sessions_compare(self, match, body, query)
    def get_v2_platform_warehouses(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_warehouses(self, match, body, query)
    def post_v2_platform_warehouse_register(self, match, body, query) -> tuple[int, dict[str, Any]]:
        return _platform_routes.post_v2_platform_warehouse_register(self, match, body, query)
    def get_v2_platform_warehouses_compare(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_warehouses_compare(self, match, body, query)
    def get_v2_platform_warehouse_state(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_warehouse_state(self, match, body, query)
    def post_v2_platform_layout_validate(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.post_v2_platform_layout_validate(self, match, body, query)
    def get_v2_platform_layout_export(self, match, body, query) -> None:
        return _platform_routes.get_v2_platform_layout_export(self, match, body, query)
    def get_v2_platform_deployment(self, match, body, query) -> dict[str, Any]:
        return _platform_routes.get_v2_platform_deployment(self, match, body, query)

    # ---- Fleet intelligence and optimization routes --------------------
    def get_v2_intelligence_state(self, match, body, query) -> dict[str, Any]:
        zone = query.get("zone", [""])[0]
        robot = query.get("robot", [""])[0]
        return self.service.twin.intelligence.snapshot(zone_filter=zone, robot_filter=robot)

    def get_v2_intelligence_congestion(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.intelligence.predictor.snapshot(
            blocked_nodes=self.service.twin.obstacles.active_blocked_nodes(),
            blocked_edges=self.service.twin.obstacles.active_blocked_edges(),
        )

    def get_v2_intelligence_allocator(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.intelligence.allocator.snapshot()

    def get_v2_intelligence_explain(self, match, body, query) -> dict[str, Any]:
        oid = self._param(match, "order_id")
        exp = self.service.twin.intelligence.allocator.explain(oid)
        if exp is None:
            raise ApiError(404, "NOT_FOUND", f"no allocation decision for {oid!r}")
        return {"allocation": exp}

    def post_v2_intelligence_allocate(self, match, body, query) -> tuple[int, dict[str, Any]]:
        pickup = _required_text(body.get("pickup_node"), "pickup_node")
        dropoff = _required_text(body.get("dropoff_node"), "dropoff_node")
        prio = _int_value(body.get("priority", 1), "priority")
        strategy = _optional_text(body.get("strategy"), "strategy")
        try:
            res = self.service.twin.intelligence.allocate_and_create_task(
                pickup_node=pickup,
                dropoff_node=dropoff,
                priority=prio,
                sku=_optional_text(body.get("sku"), "sku"),
                task_type=str(body.get("task_type") or "move_pallet"),
                strategy=strategy,
            )
            return 201, res
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_intelligence_strategy(self, match, body, query) -> dict[str, Any]:
        strat = _required_text(body.get("strategy"), "strategy")
        try:
            active = self.service.twin.intelligence.allocator.set_strategy(strat)
            return {"strategy": active}
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_intelligence_route_recommend(self, match, body, query) -> dict[str, Any]:
        nodes = sorted(self.service.facility.nodes)
        start = str(body.get("start") or ("pick_1" if "pick_1" in self.service.facility.nodes else nodes[0]))
        goal = str(body.get("goal") or ("drop_4" if "drop_4" in self.service.facility.nodes else nodes[-1]))
        try:
            return self.service.twin.intelligence.recommend_route(start, goal)
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_intelligence_assistant(self, match, body, query) -> dict[str, Any]:
        prompt = str(body.get("prompt") or body.get("message") or "")
        return self.service.twin.intelligence.assistant.ask(prompt)

    def get_v2_intelligence_scenarios(self, match, body, query) -> dict[str, Any]:
        from .intelligence_scenarios import list_intelligence_scenarios

        return {"scenarios": list_intelligence_scenarios()}

    def post_v2_intelligence_scenario_run(self, match, body, query) -> dict[str, Any]:
        from .intelligence_scenarios import run_intelligence_scenario

        scenario_id = _required_text(body.get("scenario_id"), "scenario_id")
        strategy = str(body.get("strategy") or "weighted_intelligent")
        algorithm = str(body.get("algorithm") or "congestion_astar")
        try:
            return run_intelligence_scenario(scenario_id, algorithm=algorithm, strategy=strategy)
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    # ---- Autonomous order fulfillment routes ----------------------------
    def get_v2_fulfillment_metrics(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.fulfillment.metrics()

    def get_v2_fulfillment_orders(self, match, body, query) -> dict[str, Any]:
        status = _query_choice(query, "status", CUSTOMER_ORDER_STATUSES)
        priority = _query_choice(query, "priority", frozenset(PRIORITY_MAP))
        min_t = _float_value(query["min_time"][0], "min_time") if "min_time" in query else None
        max_t = _float_value(query["max_time"][0], "max_time") if "max_time" in query else None
        orders = self.service.twin.oms.list_orders(
            status,
            priority_filter=priority,
            sku_filter=query.get("sku", [""])[0],
            zone_filter=query.get("zone", [""])[0],
            min_time=min_t,
            max_time=max_t,
        )
        return {"orders": orders, "count": len(orders), "summary": self.service.twin.oms.summary()}

    def post_v2_fulfillment_order_create(self, match, body, query) -> tuple[int, dict[str, Any]]:
        from .inventory_ops import InsufficientStockError

        use_opt = _bool_value(body.get("use_optimizer", True), "use_optimizer")
        auto_dispatch = _bool_value(body["auto_dispatch"], "auto_dispatch") if "auto_dispatch" in body else None
        try:
            order = self.service.twin.fulfillment.create_order(
                body, use_optimizer=use_opt, auto_dispatch=auto_dispatch
            )
            return 201, {"order": order}
        except InsufficientStockError as exc:
            raise ApiError(409, "INSUFFICIENT_STOCK", str(exc)) from exc
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_fulfillment_order_cancel(self, match, body, query) -> dict[str, Any]:
        coid = self._param(match, "coid")
        reason = str(body.get("reason") or "cancelled by operator")
        try:
            return {"order": self.service.twin.fulfillment.cancel_order(coid, reason=reason)}
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def post_v2_fulfillment_order_retry(self, match, body, query) -> dict[str, Any]:
        from .inventory_ops import InsufficientStockError

        coid = self._param(match, "coid")
        try:
            return {"order": self.service.twin.fulfillment.retry_order(coid)}
        except InsufficientStockError as exc:
            raise ApiError(409, "INSUFFICIENT_STOCK", str(exc)) from exc
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def get_v2_fulfillment_reservations(self, match, body, query) -> dict[str, Any]:
        status = query.get("status", [""])[0]
        sku = query.get("sku", [""])[0]
        items = self.service.twin.fulfillment.reservations.list_reservations(status=status, sku=sku)
        return {"reservations": items, "count": len(items)}

    def get_v2_fulfillment_consistency(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.fulfillment.reservations.check_consistency(set(self.service.facility.nodes))

    def get_v2_fulfillment_slotting(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.fulfillment.slotting_report()

    def get_v2_fulfillment_batches(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.fulfillment.batch_plan()

    def get_v2_fulfillment_packing(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.fulfillment.packing.snapshot(self.service.twin.now())

    def post_v2_fulfillment_station_availability(self, match, body, query) -> dict[str, Any]:
        station_id = self._param(match, "station_id")
        available = _bool_value(body.get("available", True), "available")
        try:
            return self.service.twin.fulfillment.toggle_packing_station(station_id, available)
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def get_v2_fulfillment_events(self, match, body, query) -> dict[str, Any]:
        limit = _query_int(query, "limit", default=80, low=1, high=500)
        event_type = _query_choice(query, "type", EVENT_TYPES)
        evts = self.service.twin.fulfillment.events.list_events(
            limit=limit,
            event_type=event_type,
            order_id=query.get("order_id", [""])[0],
        )
        return {"events": evts, "stats": self.service.twin.fulfillment.events.stats()}

    def get_v2_fulfillment_scenarios(self, match, body, query) -> dict[str, Any]:
        from .fulfillment_scenarios import list_fulfillment_scenarios

        return {"scenarios": list_fulfillment_scenarios()}

    def post_v2_fulfillment_scenario_run(self, match, body, query) -> dict[str, Any]:
        from .fulfillment_scenarios import run_fulfillment_scenario

        scenario_id = _required_text(body.get("scenario_id"), "scenario_id")
        use_opt = _bool_value(body.get("use_optimizer", True), "use_optimizer")
        try:
            return run_fulfillment_scenario(scenario_id, use_optimizer=use_opt)
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc

    def get_v2_fulfillment_zones(self, match, body, query) -> dict[str, Any]:
        return {"zones": self.service.twin.fulfillment.zone_occupancy(),
                "inventory_heatmap": self.service.twin.fulfillment.reservations.heatmap_by_node()}

    def get_v2_ops_overview(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_overview(self, m, b, q)
    def get_v2_ops_sla(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_sla(self, m, b, q)
    def post_v2_ops_sla_policy(self, m, b, q) -> dict[str, Any]: return _ops_routes.post_v2_ops_sla_policy(self, m, b, q)
    def get_v2_ops_incidents(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_incidents(self, m, b, q)
    def get_v2_ops_incident(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_incident(self, m, b, q)
    def post_v2_ops_incidents_evaluate(self, m, b, q) -> dict[str, Any]: return _ops_routes.post_v2_ops_incidents_evaluate(self, m, b, q)
    def post_v2_ops_incident_action(self, m, b, q) -> dict[str, Any]: return _ops_routes.post_v2_ops_incident_action(self, m, b, q)
    def get_v2_ops_priorities(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_priorities(self, m, b, q)
    def get_v2_ops_notifications(self, m, b, q) -> dict[str, Any]: return _ops_routes.get_v2_ops_notifications(self, m, b, q)
    def post_v2_ops_notification_ack(self, m, b, q) -> dict[str, Any]: return _ops_routes.post_v2_ops_notification_ack(self, m, b, q)
