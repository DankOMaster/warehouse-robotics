"""The v1 endpoints of the fleet API handler: health, dashboards, history, orders and robots.

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from .api_auth import ADMIN_SCOPE
from .api_common import ApiError


if TYPE_CHECKING:
    from .api_handler_base import FleetApiHandlerBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class V1RoutesMixin(_Host):
    """Endpoint methods for ``/api/v1``, mixed into ``FleetApiHandler``."""

    # ---- route handlers ------------------------------------------------
    def get_health(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.health()

    def get_whoami(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        credentials = self.server.credentials
        credential = self._credential
        if not credentials or credential is None:
            return {
                "auth_enabled": bool(credentials),
                "credential": None,
                "scopes": [ADMIN_SCOPE] if not credentials else [],
            }
        return {
            "auth_enabled": True,
            "credential": credential.name,
            "scopes": sorted(credential.scopes),
        }

    def get_facility(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.facility_summary()

    def get_facility_map(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.facility_map()

    def get_dashboard_state(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.dashboard_state()

    def get_analytics(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.analytics()

    def get_history_frames(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        raw_limit = query.get("limit", ["500"])[0]
        if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 2000:
            raise ApiError(400, "INVALID_REQUEST", "'limit' must be between 1 and 2000")
        from_t = None
        to_t = None
        if "from_t" in query:
            try:
                from_t = float(query["from_t"][0])
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", "'from_t' must be numeric") from exc
        if "to_t" in query:
            try:
                to_t = float(query["to_t"][0])
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", "'to_t' must be numeric") from exc
        return self.service.history_frames(limit=int(raw_limit), from_t=from_t, to_t=to_t)

    def get_history_export(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> None:
        fmt = query.get("format", ["json"])[0].lower()
        if fmt not in ("json", "csv"):
            raise ApiError(400, "INVALID_REQUEST", "'format' must be 'json' or 'csv'")
        data, ctype, fname = self.service.history_export(fmt=fmt)
        self._send_raw(
            200,
            data,
            ctype,
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
        return None

    def get_audit(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        raw_limit = query.get("limit", ["100"])[0]
        if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 500:
            raise ApiError(400, "INVALID_REQUEST", "'limit' must be between 1 and 500")
        limit = int(raw_limit)
        status_filter = query.get("status", [None])[0]
        method_filter = query.get("method", [None])[0]
        credential_filter = query.get("credential", [None])[0]

        with self.server._audit_lock:
            entries = list(self.server._audit_entries)
        total = len(entries)
        entries.reverse()  # newest first
        if status_filter:
            if status_filter.endswith("xx") and len(status_filter) == 3 and status_filter[0].isdigit():
                prefix = int(status_filter[0])
                entries = [e for e in entries if int(e.get("status", 0)) // 100 == prefix]
            elif status_filter.isdigit():
                code = int(status_filter)
                entries = [e for e in entries if int(e.get("status", 0)) == code]
            else:
                raise ApiError(400, "INVALID_REQUEST", "'status' must be an HTTP code or 2xx/4xx/5xx")
        if method_filter:
            target_method = method_filter.upper()
            entries = [e for e in entries if str(e.get("method", "")).upper() == target_method]
        if credential_filter:
            entries = [e for e in entries if str(e.get("credential", "")) == credential_filter]
        entries = entries[:limit]
        log_path = self.server.audit_log_path
        return {
            "entries": entries,
            "count": len(entries),
            "total": total,
            "audit_log_file": None if log_path is None else str(log_path),
        }

    def post_sim_control(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.sim_control(body)

    def get_orders(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        state = query.get("state", [None])[0]
        orders = self.service.orders(state)
        total = len(orders)

        def _page(name: str, default: int | None) -> int | None:
            raw = query.get(name, [None])[0]
            if raw is None:
                return default
            if not raw.isdigit():
                raise ApiError(400, "INVALID_REQUEST", f"'{name}' must be a non-negative integer")
            return int(raw)

        offset = _page("offset", 0) or 0
        limit = _page("limit", None)
        if limit is not None and not 1 <= limit <= 1000:
            raise ApiError(400, "INVALID_REQUEST", "'limit' must be between 1 and 1000")
        orders = orders[offset:] if limit is None else orders[offset : offset + limit]
        return {"orders": orders, "count": len(orders), "total": total, "offset": offset}

    def get_order(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.order(self._param(match, "order_id"))

    def post_order(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> tuple[int, dict[str, Any]]:
        order, created = self.service.submit_order(body, self._idempotency_key())
        return (201 if created else 200), {
            "order": order,
            "created": created,
            "idempotent_replay": not created,
        }

    def post_outcome(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.report_outcome(self._param(match, "order_id"), body)

    def post_verification(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.resolve_verification(self._param(match, "order_id"), body)

    def post_cancel_order(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.cancel_order(self._param(match, "order_id"), body)

    def post_dispatch(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.dispatch(body)

    def get_robots(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        robots = self.service.robots()
        return {"robots": robots, "count": len(robots)}

    def get_robot(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot(self._param(match, "robot_id"))

    def post_position(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot_position(self._param(match, "robot_id"), body)

    def post_progress(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot_progress(self._param(match, "robot_id"), body)

    def post_completed(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> tuple[int, dict[str, Any]]:
        return self.service.robot_completed(self._param(match, "robot_id"), body)

    def post_connectivity(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot_connectivity(self._param(match, "robot_id"), body)

    def post_telemetry(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot_telemetry(self._param(match, "robot_id"), body)

    def post_clear_hold(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.robot_clear_hold(self._param(match, "robot_id"), body)

    def post_pause_robot(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.pause_robot(self._param(match, "robot_id"), body)

    def post_resume_robot(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.resume_robot(self._param(match, "robot_id"), body)

    def get_reassignment(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.reassignment_state()

    def post_reassignment_reconcile(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.reconcile_reassignments(body)

    def get_recovery_status(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .recovery_service import get_recovery_status

        return get_recovery_status(self.service)

    def get_recovery_history(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .recovery_service import get_recovery_history

        raw_limit = query.get("limit", ["50"])[0]
        if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 500:
            raise ApiError(400, "INVALID_REQUEST", "'limit' must be between 1 and 500")
        return get_recovery_history(self.service, limit=int(raw_limit))

    def post_recovery_policy(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .recovery_service import update_recovery_policy

        return update_recovery_policy(self.service, body)

    def post_recovery_trigger(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .recovery_service import trigger_manual_recovery

        return trigger_manual_recovery(self.service, body)

    def get_allocation_strategies(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .allocation_service import list_allocation_strategies

        return list_allocation_strategies(self.service)

    def post_allocation_batch(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .allocation_service import create_order_batches

        return create_order_batches(self.service, body)

    def post_allocation_optimize(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .allocation_service import optimize_allocation

        return optimize_allocation(self.service, body)

    def post_allocation_benchmark(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .allocation_service import run_allocation_benchmark

        return run_allocation_benchmark(self.service, body)

    def post_robot_unavailable(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.mark_robot_unavailable(self._param(match, "robot_id"), body)

    def post_robot_recover(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.recover_robot(self._param(match, "robot_id"), body)

    def get_traffic(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.traffic_state()

    def post_traffic_resolve(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.resolve_traffic_deadlocks(body)

    def post_traffic_reservation(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> tuple[int, dict[str, Any]]:
        from .traffic_service import request_reservation

        return request_reservation(self.service, body)

    def post_traffic_reservation_release(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .traffic_service import release_reservation

        return release_reservation(self.service, body)

    def get_traffic_incidents(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .traffic_service import get_traffic_incidents

        return get_traffic_incidents(self.service)

    def post_traffic_incident(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .traffic_service import post_traffic_incident

        return post_traffic_incident(self.service, body)

    def post_traffic_policy(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .traffic_service import update_traffic_policy

        return update_traffic_policy(self.service, body)

    def get_fleet_health(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.fleet_health_state()

    def post_robot_health(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.record_robot_health(self._param(match, "robot_id"), body)

    def post_health_maintenance(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.health_maintenance_action(body)

    def get_charging(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import get_charging_state

        return get_charging_state(self.service)

    def post_charging_station(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import charging_station_action

        return charging_station_action(self.service, body)

    def post_charging_schedule(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import run_charging_schedule

        return run_charging_schedule(self.service, body)

    def get_charging_profiles(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import list_battery_profiles

        return list_battery_profiles(self.service)

    def post_charging_estimate(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import estimate_energy_request

        return estimate_energy_request(self.service, body)

    def post_charging_policy(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        from .charging_service import update_charging_policy

        return update_charging_policy(self.service, body)

    def get_snapshot(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.snapshot()
