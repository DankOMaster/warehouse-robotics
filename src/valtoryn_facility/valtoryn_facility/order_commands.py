"""Command side of ``OrderService``: orders, dispatch, outcomes and robot callbacks.

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

from typing import Any

from .coordinator import IdempotencyConflict, OrderState
from .dispatch import OrderRequest
from .state_io import save_state
from .order_views import OrderViewsMixin
from .api_common import ORDER_ID_PATTERN, ApiError, PersistenceFailed, _is_finite_number, _mutating


class OrderCommandsMixin(OrderViewsMixin):
    """State-changing operations, mixed into ``OrderService``."""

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

    def sim_control(self, body: dict[str, Any]) -> dict[str, Any]:
        """Control an attached background FleetSimulator runner."""
        if self._sim_controller is None:
            raise ApiError(
                409,
                "SIM_NOT_ENABLED",
                "simulation runner is not active; start server with --sim",
            )
        action = self._string(body, "action")
        if action == "pause":
            self._sim_controller.set_running(False)
        elif action == "resume":
            self._sim_controller.set_running(True)
        elif action == "step":
            steps = body.get("steps", 1)
            if not isinstance(steps, int) or isinstance(steps, bool) or not 1 <= steps <= 100:
                raise ApiError(400, "INVALID_REQUEST", "'steps' must be an integer between 1 and 100")
            self._sim_controller.step_many(steps)
        elif action == "set_speed":
            speed = body.get("speed")
            if not _is_finite_number(speed) or not 0.25 <= float(speed) <= 10.0:
                raise ApiError(400, "INVALID_REQUEST", "'speed' must be between 0.25 and 10.0")
            self._sim_controller.set_speed(float(speed))
        elif action == "seed_demo":
            self._sim_controller.seed_demo_orders()
        else:
            raise ApiError(
                400,
                "INVALID_REQUEST",
                f"unknown sim action {action!r}; expected pause, resume, step, set_speed, or seed_demo",
            )
        return self._sim_controller.status()

    # ---- order intake --------------------------------------------------
    @_mutating
    def submit_order(
        self, body: dict[str, Any], idempotency_key: str | None = None
    ) -> tuple[dict[str, Any], bool]:
        """Create (or replay) an order. Returns (snapshot, created)."""
        with self._lock:
            body_key = body.get("idempotency_key")
            if body_key is not None and not isinstance(body_key, str):
                raise ApiError(
                    400, "INVALID_REQUEST", "'idempotency_key' must be a string"
                )
            body_key = (body_key or "").strip()
            header_key = (idempotency_key or "").strip()
            if header_key and body_key and header_key != body_key:
                raise ApiError(
                    400,
                    "IDEMPOTENCY_KEY_MISMATCH",
                    "Idempotency-Key header and 'idempotency_key' field differ",
                )
            key = header_key or body_key
            if not key:
                raise ApiError(
                    400,
                    "MISSING_IDEMPOTENCY_KEY",
                    "POST /orders requires an Idempotency-Key header "
                    "(or an 'idempotency_key' field)",
                )

            task_type = self._string(body, "task_type")
            pickup_node = self._string(body, "pickup_node")
            dropoff_node = self._string(body, "dropoff_node")
            for label, node_id in (("pickup_node", pickup_node), ("dropoff_node", dropoff_node)):
                if node_id not in self.facility.nodes:
                    raise ApiError(
                        400, "INVALID_REQUEST", f"unknown {label} {node_id!r}"
                    )

            raw_capabilities = body.get("required_capabilities", [])
            if not isinstance(raw_capabilities, list) or any(
                not isinstance(item, str) or not item.strip()
                for item in raw_capabilities
            ):
                raise ApiError(
                    400,
                    "INVALID_REQUEST",
                    "'required_capabilities' must be a list of non-empty strings",
                )
            require_verified = body.get("require_verified", True)
            if not isinstance(require_verified, bool):
                raise ApiError(
                    400, "INVALID_REQUEST", "'require_verified' must be a boolean"
                )
            priority = body.get("priority", 0)
            if not isinstance(priority, int) or isinstance(priority, bool):
                raise ApiError(400, "INVALID_REQUEST", "'priority' must be an integer")

            target_robot = self._string(body, "robot_id", required=False)
            if target_robot and target_robot not in self.coordinator.robots:
                raise ApiError(400, "INVALID_REQUEST", f"unknown robot {target_robot!r}")
            order_id = self._string(body, "order_id", required=False)
            if order_id and not ORDER_ID_PATTERN.fullmatch(order_id):
                raise ApiError(
                    400,
                    "INVALID_REQUEST",
                    "'order_id' must be 1-64 characters from A-Z a-z 0-9 . _ : - "
                    "and start with a letter or digit",
                )
            created = key not in self._keys
            request = OrderRequest(
                order_id=order_id or self._next_order_id(),
                idempotency_key=key,
                task_type=task_type,
                required_capabilities=tuple(
                    item.strip() for item in raw_capabilities
                ),
                pickup_node=pickup_node,
                dropoff_node=dropoff_node,
                require_verified=require_verified,
                priority=priority,
                robot_id=target_robot,
            )
            existing_id = self._keys.get(key)
            if order_id and existing_id is not None and existing_id != order_id:
                raise ApiError(
                    409,
                    "IDEMPOTENCY_KEY_REUSED",
                    f"idempotency key {key!r} belongs to order {existing_id!r}, "
                    f"not {order_id!r}",
                )
            try:
                order = self.coordinator.submit(request, self._time(body))
            except IdempotencyConflict as exc:
                raise ApiError(409, "IDEMPOTENCY_KEY_REUSED", str(exc)) from exc
            except ValueError as exc:
                raise ApiError(409, "ORDER_CONFLICT", str(exc)) from exc
            if created:
                self._keys[key] = order.order_id
            self._persist()
            return self.coordinator.order_snapshot(order), created

    @_mutating
    def dispatch(self, body: dict[str, Any]) -> dict[str, Any]:
        """Dispatch every pending order that can start now."""
        with self._lock:
            t = self._time(body)
            started = self.coordinator.assign_pending(t)
            self._persist()
            return {
                "started": [
                    self.coordinator.order_snapshot(order) for order in started
                ],
                "pending": len(self.coordinator.pending_orders()),
                "orders": [
                    self.coordinator.order_snapshot(order)
                    for order in self.coordinator.orders
                ],
            }

    # ---- outcome reporting ---------------------------------------------
    @_mutating
    def report_outcome(self, order_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Report a pick/drop outcome: ``true``, ``false`` or ``null`` (ambiguous)."""
        with self._lock:
            self._order(order_id)
            if "confirmed" not in body:
                raise ApiError(
                    400,
                    "MISSING_OUTCOME",
                    "body needs 'confirmed': true, false, or null",
                )
            confirmed = body["confirmed"]
            if confirmed is not None and not isinstance(confirmed, bool):
                raise ApiError(
                    400, "INVALID_REQUEST", "'confirmed' must be true, false, or null"
                )
            try:
                order = self.coordinator.report_outcome(
                    order_id, confirmed, self._time(body)
                )
            except ValueError as exc:
                raise ApiError(409, "INVALID_ORDER_STATE", str(exc)) from exc
            self._persist()
            return self.coordinator.order_snapshot(order)

    @_mutating
    def resolve_verification(
        self, order_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        """Resolve an order parked in ``NEEDS_VERIFICATION``."""
        with self._lock:
            order = self._order(order_id)
            confirmed = body.get("confirmed")
            if not isinstance(confirmed, bool):
                raise ApiError(
                    400,
                    "INVALID_VERIFICATION",
                    "'confirmed' must be true or false; an ambiguous outcome "
                    "cannot itself resolve verification",
                )
            if order.state is not OrderState.NEEDS_VERIFICATION:
                raise ApiError(
                    409,
                    "INVALID_ORDER_STATE",
                    f"order {order_id!r} is {order.state.value}, not "
                    "NEEDS_VERIFICATION",
                )
            try:
                resolved = self.coordinator.report_outcome(
                    order_id, confirmed, self._time(body)
                )
            except ValueError as exc:
                raise ApiError(409, "INVALID_ORDER_STATE", str(exc)) from exc
            self._persist()
            return self.coordinator.order_snapshot(resolved)

    @_mutating
    def cancel_order(self, order_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Cancel a non-terminal order (WMS, operator, or VDA cancelOrder)."""
        with self._lock:
            self._order(order_id)
            reason = self._string(body, "reason", required=False) or "cancelled via API"
            try:
                order = self.coordinator.cancel_order(
                    order_id, self._time(body), reason=reason
                )
            except ValueError as exc:
                raise ApiError(409, "INVALID_ORDER_STATE", str(exc)) from exc
            self._persist()
            return self.coordinator.order_snapshot(order)

    @_mutating
    def pause_robot(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Pause a robot in place while keeping its route reservations."""
        with self._lock:
            robot = self._robot(robot_id)
            reason = self._string(body, "reason", required=False) or "paused via API"
            self.coordinator.pause_robot(robot_id, self._time(body), reason=reason)
            self._persist()
            return self._robot_view(robot)

    @_mutating
    def resume_robot(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Resume a paused robot."""
        with self._lock:
            robot = self._robot(robot_id)
            reason = self._string(body, "reason", required=False) or "resumed via API"
            self.coordinator.resume_robot(robot_id, self._time(body), reason=reason)
            self._persist()
            return self._robot_view(robot)

    # ---- robot execution callbacks -------------------------------------
    @_mutating
    def robot_position(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            robot = self._robot(robot_id)
            node_id = self._string(body, "node")
            if node_id not in self.facility.nodes:
                raise ApiError(400, "INVALID_REQUEST", f"unknown node {node_id!r}")
            if robot_id not in self.coordinator.routes:
                raise ApiError(
                    409,
                    "NO_ACTIVE_ROUTE",
                    f"robot {robot_id!r} holds no reserved route",
                )
            try:
                self.coordinator.advance_to(robot_id, node_id, self._time(body))
            except (KeyError, ValueError) as exc:
                raise ApiError(409, "INVALID_PROGRESS", str(exc)) from exc
            self._persist()
            return self._robot_view(robot)

    @_mutating
    def robot_completed(self, robot_id: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            robot = self._robot(robot_id)
            if self.coordinator.active_order(robot_id) is None:
                raise ApiError(
                    409,
                    "NO_ACTIVE_ORDER",
                    f"robot {robot_id!r} has no order in progress",
                )
            try:
                order = self.coordinator.complete_route(robot_id, self._time(body))
            except ValueError as exc:
                raise ApiError(409, "ROUTE_NOT_FINISHED", str(exc)) from exc
            self._persist()
            if order is None:
                # The released base completed while the robot is offline; the
                # order stays open until the robot reconnects (FR-F3).
                return 202, {
                    "state": "AWAITING_RECONCILIATION",
                    "order": None,
                    "robot": self._robot_view(robot),
                }
            return 200, {
                "state": order.state.value,
                "order": self.coordinator.order_snapshot(order),
            }

    @_mutating
    def robot_progress(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Robot gateway callback: timestamped progress/ETA for the route."""
        with self._lock:
            robot = self._robot(robot_id)
            eta = body.get("eta_seconds")
            if eta is not None and (
                not _is_finite_number(eta) or eta < 0
            ):
                raise ApiError(
                    400,
                    "INVALID_REQUEST",
                    "'eta_seconds' must be a finite number >= 0 or null",
                )
            reason = body.get("delay_reason", "")
            if not isinstance(reason, str):
                raise ApiError(
                    400, "INVALID_REQUEST", "'delay_reason' must be a string"
                )
            try:
                self.coordinator.report_progress(
                    robot_id,
                    eta_seconds=None if eta is None else float(eta),
                    delay_reason=reason,
                    t=self._time(body),
                )
            except KeyError as exc:
                raise ApiError(409, "NO_ACTIVE_ROUTE", str(exc)) from exc
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
            self._persist()
            return self._robot_view(robot)

    @_mutating
    def robot_telemetry(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Robot gateway callback: reported battery state of charge (0..1)."""
        with self._lock:
            robot = self._robot(robot_id)
            level = body.get("battery")
            if not _is_finite_number(level) or not 0.0 <= level <= 1.0:
                raise ApiError(
                    400, "INVALID_REQUEST", "'battery' must be a number between 0 and 1"
                )
            self.coordinator.set_battery(robot_id, float(level), self._time(body))
            self._persist()
            return self._robot_view(robot)

    @_mutating
    def robot_clear_hold(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Confirm where a held robot is and return it to service."""
        with self._lock:
            robot = self._robot(robot_id)
            node_id = self._string(body, "node")
            if node_id not in self.facility.nodes:
                raise ApiError(400, "INVALID_REQUEST", f"unknown node {node_id!r}")
            force = body.get("force", False)
            if not isinstance(force, bool):
                raise ApiError(400, "INVALID_REQUEST", "'force' must be a boolean")
            try:
                self.coordinator.clear_hold(robot_id, node_id, self._time(body), force)
            except KeyError:
                raise ApiError(
                    409, "NOT_HELD", f"robot {robot_id!r} is not held"
                ) from None
            except ValueError as exc:
                raise ApiError(409, "OUTSIDE_HELD_AREA", str(exc)) from exc
            self._persist()
            return self._robot_view(robot)

    @_mutating
    def robot_connectivity(
        self, robot_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        with self._lock:
            robot = self._robot(robot_id)
            online = body.get("online")
            if not isinstance(online, bool):
                raise ApiError(400, "INVALID_REQUEST", "'online' must be a boolean")
            t = self._time(body)
            if online:
                order = self.coordinator.go_online(robot_id, t)
            else:
                self.coordinator.go_offline(robot_id, t)
                order = self.coordinator.active_order(robot_id)
            self._persist()
            return {
                "robot": self._robot_view(robot),
                "order": (
                    None
                    if order is None
                    else self.coordinator.order_snapshot(order)
                ),
            }

    # ---- failure-aware dynamic task reassignment -----------------------
    def reassignment_state(self) -> dict[str, Any]:
        with self._lock:
            return self.coordinator.reassignment_snapshot(self.now())

    @_mutating
    def mark_robot_unavailable(
        self, robot_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        with self._lock:
            robot = self._robot(robot_id)
            reason_code = (
                self._string(body, "reason_code", required=False) or "ROBOT_OFFLINE"
            )
            detail = self._string(body, "detail", required=False)
            release_mode = body.get("release_reservations", "stale_only")
            reassign_now = body.get("reassign_now", True)
            if not isinstance(reassign_now, bool):
                raise ApiError(
                    400, "INVALID_REQUEST", "'reassign_now' must be a boolean"
                )
            try:
                result = self.coordinator.mark_robot_unavailable(
                    robot_id,
                    reason_code,
                    self._time(body),
                    detail=detail,
                    release_reservations=release_mode,
                    reassign_now=reassign_now,
                )
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
            self._persist()
            return {"result": result, "robot": self._robot_view(robot)}

    @_mutating
    def recover_robot(
        self, robot_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        with self._lock:
            robot = self._robot(robot_id)
            stage = (self._string(body, "stage", required=False) or "full").lower()
            t = self._time(body)
            health_ok = body.get("health_ok", True)
            comms_ok = body.get("comms_ok", True)
            position_confirmed = body.get("position_confirmed", False)
            force_position = body.get("force_position", False)
            for flag_name, flag_val in (
                ("health_ok", health_ok),
                ("comms_ok", comms_ok),
                ("position_confirmed", position_confirmed),
                ("force_position", force_position),
            ):
                if not isinstance(flag_val, bool):
                    raise ApiError(
                        400, "INVALID_REQUEST", f"'{flag_name}' must be a boolean"
                    )
            node_id = self._string(body, "node", required=False) or None
            if node_id is not None and node_id not in self.facility.nodes:
                raise ApiError(400, "INVALID_REQUEST", f"unknown node {node_id!r}")
            try:
                if stage == "begin":
                    result = self.coordinator.begin_robot_recovery(robot_id, t)
                elif stage == "complete":
                    result = self.coordinator.complete_robot_recovery(
                        robot_id,
                        t,
                        health_ok=health_ok,
                        comms_ok=comms_ok,
                        position_confirmed=position_confirmed,
                        node_id=node_id,
                        force_position=force_position,
                    )
                elif stage == "full":
                    result = self.coordinator.recover_robot(
                        robot_id,
                        t,
                        health_ok=health_ok,
                        comms_ok=comms_ok,
                        position_confirmed=position_confirmed,
                        node_id=node_id,
                        force_position=force_position,
                    )
                else:
                    raise ApiError(
                        400,
                        "INVALID_REQUEST",
                        "'stage' must be 'begin', 'complete', or 'full'",
                    )
            except ValueError as exc:
                raise ApiError(409, "INVALID_LIFECYCLE_STATE", str(exc)) from exc
            self._persist()
            return {"result": result, "robot": self._robot_view(robot)}

    @_mutating
    def reconcile_reassignments(self, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            t = self._time(body)
            check_health = body.get("check_health", True)
            if not isinstance(check_health, bool):
                raise ApiError(
                    400, "INVALID_REQUEST", "'check_health' must be a boolean"
                )
            detections = (
                self.coordinator.check_robot_health(t, auto_reassign=False)
                if check_health
                else []
            )
            reassigned = self.coordinator.reconcile_reassignments(t)
            self._persist()
            return {
                "detections": detections,
                "reassigned": reassigned,
                "reassignment": self.coordinator.reassignment_snapshot(t),
            }

    # ---- deadlock prevention & traffic recovery ------------------------
    def traffic_state(self) -> dict[str, Any]:
        with self._lock:
            return self.coordinator.traffic_snapshot(self.now())

    @_mutating
    def resolve_traffic_deadlocks(self, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            t = self._time(body)
            actions = self.coordinator.resolve_traffic_deadlocks(t)
            self._persist()
            return {
                "actions": actions,
                "traffic": self.coordinator.traffic_snapshot(t),
            }

    # ---- predictive fleet health & maintenance -------------------------
    def fleet_health_state(self) -> dict[str, Any]:
        with self._lock:
            return self.coordinator.health_snapshot(self.now())

    @_mutating
    def record_robot_health(self, robot_id: str, body: dict[str, Any]) -> dict[str, Any]:
        from .health_telemetry import RobotHealthSample

        with self._lock:
            robot = self._robot(robot_id)
            t = self._time(body)
            payload = dict(body)
            payload["robot_id"] = robot_id
            payload["timestamp"] = t
            payload.setdefault("data_origin", "diagnostics")
            payload.setdefault("is_simulated", payload["data_origin"] != "hardware")
            try:
                sample = RobotHealthSample.from_dict(payload)
                result = self.coordinator.record_health_telemetry(sample)
            except (KeyError, TypeError, ValueError) as exc:
                raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
            self._persist()
            return {"result": result, "robot": self._robot_view(robot)}

    @_mutating
    def health_maintenance_action(self, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            robot_id = self._string(body, "robot_id", required=True)
            self._robot(robot_id)
            action = (self._string(body, "action", required=True)).lower()
            t = self._time(body)
            try:
                if action == "schedule":
                    task_type = self._string(body, "task_type", required=False) or "preventive_inspection"
                    note = self._string(body, "note", required=False)
                    res = self.coordinator.schedule_robot_maintenance(robot_id, task_type, note, t)
                elif action == "start":
                    res = self.coordinator.start_robot_maintenance(robot_id, t)
                elif action == "complete":
                    res = self.coordinator.complete_robot_maintenance(robot_id, t)
                else:
                    raise ApiError(400, "INVALID_REQUEST", "'action' must be 'schedule', 'start', or 'complete'")
            except ValueError as exc:
                raise ApiError(409, "MAINTENANCE_CONFLICT", str(exc)) from exc
            self._persist()
            return {"result": res, "health": self.coordinator.health_snapshot(t)}
