"""The ``/api/v1/v2`` endpoints of the fleet API handler (the simulated 3D fleet view's engine).

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .api_common import (
    ROBOT_NOT_FOUND,
    ApiError,
    _bool_value,
    _float_value,
    _int_value,
    _optional_id,
    _optional_text,
    _required_text,
)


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
        low_only = query.get("low_stock", ["false"])[0].lower() in ("1", "true", "yes")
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
        raw_limit = query.get("limit", ["60"])[0]
        try:
            limit_value: Any = int(raw_limit)
        except (TypeError, ValueError):
            limit_value = raw_limit
        limit = min(200, max(1, _int_value(limit_value, "limit")))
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
        data = self.service.twin.export_analytics_csv()
        self._send_raw(
            200,
            data,
            "text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="warehouse_analytics.csv"'},
        )
        return None

    def get_v2_replay_frames(self, match, body, query) -> dict[str, Any]:
        raw_limit = query.get("limit", ["180"])[0]
        limit = min(360, max(1, int(raw_limit))) if raw_limit.isdigit() else 180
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
        st = query.get("status", [""])[0]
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
