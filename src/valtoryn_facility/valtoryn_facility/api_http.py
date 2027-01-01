"""``FleetApiHandler``: the route table and dispatcher, composed from the handler parts.

Split out of ``api.py`` (roadmap step 4.1); the code is unchanged.
"""
from __future__ import annotations

import re
import traceback
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .api_auth import required_scopes
from .api_common import API_PREFIX, ApiError
from .api_handler_base import DASHBOARD_ASSETS, FleetApiHandlerBase
from .api_routes_v1 import V1RoutesMixin
from .api_routes_v2 import V2RoutesMixin
from .api_routes_v2_benchmark import V2BenchmarkRoutesMixin
from .api_routes_v2_predictive import V2PredictiveRoutesMixin


WMS_DASHBOARD_FILE = Path(__file__).resolve().parents[3] / "tools" / "wms_dashboard.html"
# ---- HTTP binding ------------------------------------------------------
_PREFIX = re.escape(API_PREFIX)


class FleetApiHandler(V1RoutesMixin, V2RoutesMixin, V2BenchmarkRoutesMixin, V2PredictiveRoutesMixin, FleetApiHandlerBase):
    """Handler for the fleet HTTP API."""

    ROUTES: tuple[tuple[str, str, str], ...] = (
        ("GET", rf"{_PREFIX}/health$", "get_health"),
        ("GET", rf"{_PREFIX}/auth/whoami$", "get_whoami"),
        ("GET", rf"{_PREFIX}/facility$", "get_facility"),
        ("GET", rf"{_PREFIX}/facility/map$", "get_facility_map"),
        ("GET", rf"{_PREFIX}/dashboard/state$", "get_dashboard_state"),
        ("GET", rf"{_PREFIX}/analytics$", "get_analytics"),
        ("GET", rf"{_PREFIX}/telemetry/history$", "get_history_frames"),
        ("GET", rf"{_PREFIX}/telemetry/export$", "get_history_export"),
        ("GET", rf"{_PREFIX}/history/frames$", "get_history_frames"),
        ("GET", rf"{_PREFIX}/history/export$", "get_history_export"),
        ("GET", rf"{_PREFIX}/audit$", "get_audit"),
        ("POST", rf"{_PREFIX}/sim/control$", "post_sim_control"),
        # ---- 3D fleet view routes ----
        ("GET", rf"{_PREFIX}/v2/state$", "get_v2_state"),
        ("GET", rf"{_PREFIX}/v2/analytics$", "get_v2_analytics"),
        ("GET", rf"{_PREFIX}/v2/benchmark/analytics$", "get_v2_benchmark_analytics"),
        ("GET", rf"{_PREFIX}/v2/benchmark/reports$", "get_v2_benchmark_reports"),
        ("POST", rf"{_PREFIX}/v2/benchmark/run$", "post_v2_benchmark_run"),
        ("POST", rf"{_PREFIX}/v2/benchmark/compare$", "post_v2_benchmark_compare"),
        ("GET", rf"{_PREFIX}/v2/benchmark/export$", "get_v2_benchmark_export"),
        ("POST", rf"{_PREFIX}/v2/sim/reset$", "post_v2_sim_reset"),
        ("POST", rf"{_PREFIX}/v2/auto-assign$", "post_v2_auto_assign"),
        ("POST", rf"{_PREFIX}/v2/robots/add$", "post_v2_robot_add"),
        ("POST", rf"{_PREFIX}/v2/robots/remove$", "post_v2_robot_remove"),
        ("POST", rf"{_PREFIX}/v2/robots/(?P<robot_id>[^/]+)/estop$", "post_v2_robot_estop"),
        ("POST", rf"{_PREFIX}/v2/estop$", "post_v2_estop"),
        ("POST", rf"{_PREFIX}/v2/estop/release$", "post_v2_estop_release"),
        ("POST", rf"{_PREFIX}/v2/tasks$", "post_v2_task_create"),
        ("POST", rf"{_PREFIX}/v2/tasks/generate$", "post_v2_tasks_generate"),
        ("POST", rf"{_PREFIX}/v2/tasks/clear$", "post_v2_tasks_clear"),
        ("POST", rf"{_PREFIX}/v2/routing/algorithm$", "post_v2_routing_algorithm"),
        ("POST", rf"{_PREFIX}/v2/routing/compare$", "post_v2_routing_compare"),
        ("GET", rf"{_PREFIX}/v2/obstacles$", "get_v2_obstacles"),
        ("POST", rf"{_PREFIX}/v2/obstacles$", "post_v2_obstacle_add"),
        ("DELETE", rf"{_PREFIX}/v2/obstacles/(?P<obstacle_id>[^/]+)$", "delete_v2_obstacle"),
        ("GET", rf"{_PREFIX}/v2/inventory$", "get_v2_inventory"),
        ("POST", rf"{_PREFIX}/v2/inventory/items$", "post_v2_inventory_add"),
        ("POST", rf"{_PREFIX}/v2/inventory/replenish$", "post_v2_inventory_replenish"),
        ("GET", rf"{_PREFIX}/v2/inventory/movements$", "get_v2_inventory_movements"),
        ("POST", rf"{_PREFIX}/v2/assistant$", "post_v2_assistant"),
        ("GET", rf"{_PREFIX}/v2/scenarios$", "get_v2_scenarios"),
        ("POST", rf"{_PREFIX}/v2/scenarios/run$", "post_v2_scenario_run"),
        # ---- Snapshots, coordination, maintenance, optimization, customer orders, scenario builder ----
        ("GET", rf"{_PREFIX}/v2/analytics/export$", "get_v2_analytics_export"),
        ("GET", rf"{_PREFIX}/v2/replay/frames$", "get_v2_replay_frames"),
        ("GET", rf"{_PREFIX}/v2/snapshots$", "get_v2_snapshots"),
        ("POST", rf"{_PREFIX}/v2/snapshots$", "post_v2_snapshot_save"),
        ("POST", rf"{_PREFIX}/v2/snapshots/(?P<snapshot_id>[^/]+)/restore$", "post_v2_snapshot_restore"),
        ("DELETE", rf"{_PREFIX}/v2/snapshots/(?P<snapshot_id>[^/]+)$", "delete_v2_snapshot"),
        ("GET", rf"{_PREFIX}/v2/coordination$", "get_v2_coordination"),
        ("POST", rf"{_PREFIX}/v2/coordination/reassign$", "post_v2_coordination_reassign"),
        ("GET", rf"{_PREFIX}/v2/maintenance$", "get_v2_maintenance"),
        ("POST", rf"{_PREFIX}/v2/maintenance/fault$", "post_v2_maintenance_fault"),
        ("POST", rf"{_PREFIX}/v2/maintenance/schedule$", "post_v2_maintenance_schedule"),
        ("POST", rf"{_PREFIX}/v2/maintenance/(?P<robot_id>[^/]+)/start$", "post_v2_maintenance_start"),
        ("POST", rf"{_PREFIX}/v2/maintenance/(?P<robot_id>[^/]+)/complete$", "post_v2_maintenance_complete"),
        ("GET", rf"{_PREFIX}/v2/optimization$", "get_v2_optimization"),
        ("POST", rf"{_PREFIX}/v2/optimization/apply-priority$", "post_v2_optimization_apply"),
        ("GET", rf"{_PREFIX}/v2/oms/orders$", "get_v2_oms_orders"),
        ("POST", rf"{_PREFIX}/v2/oms/orders$", "post_v2_oms_create"),
        ("POST", rf"{_PREFIX}/v2/oms/orders/(?P<coid>[^/]+)/cancel$", "post_v2_oms_cancel"),
        ("POST", rf"{_PREFIX}/v2/oms/orders/(?P<coid>[^/]+)/retry$", "post_v2_oms_retry"),
        ("GET", rf"{_PREFIX}/v2/platform/sync$", "get_v2_platform_sync"),
        ("GET", rf"{_PREFIX}/v2/platform/sessions$", "get_v2_platform_sessions"),
        ("POST", rf"{_PREFIX}/v2/platform/sessions/start$", "post_v2_platform_session_start"),
        ("POST", rf"{_PREFIX}/v2/platform/sessions/(?P<sid>[^/]+)/stop$", "post_v2_platform_session_stop"),
        ("GET", rf"{_PREFIX}/v2/platform/sessions/(?P<sid>[^/]+)/frames$", "get_v2_platform_session_frames"),
        ("GET", rf"{_PREFIX}/v2/platform/sessions/(?P<sid>[^/]+)/export$", "get_v2_platform_session_export"),
        ("POST", rf"{_PREFIX}/v2/platform/sessions/compare$", "post_v2_platform_sessions_compare"),
        ("GET", rf"{_PREFIX}/v2/platform/warehouses$", "get_v2_platform_warehouses"),
        ("POST", rf"{_PREFIX}/v2/platform/warehouses$", "post_v2_platform_warehouse_register"),
        ("GET", rf"{_PREFIX}/v2/platform/warehouses/compare$", "get_v2_platform_warehouses_compare"),
        ("GET", rf"{_PREFIX}/v2/platform/warehouses/(?P<wid>[^/]+)/state$", "get_v2_platform_warehouse_state"),
        ("POST", rf"{_PREFIX}/v2/platform/layout/validate$", "post_v2_platform_layout_validate"),
        ("GET", rf"{_PREFIX}/v2/platform/layout/export$", "get_v2_platform_layout_export"),
        ("GET", rf"{_PREFIX}/v2/platform/deployment$", "get_v2_platform_deployment"),
        ("GET", rf"{_PREFIX}/v2/intelligence/state$", "get_v2_intelligence_state"),
        ("GET", rf"{_PREFIX}/v2/intelligence/congestion$", "get_v2_intelligence_congestion"),
        ("GET", rf"{_PREFIX}/v2/intelligence/allocator$", "get_v2_intelligence_allocator"),
        ("GET", rf"{_PREFIX}/v2/intelligence/explain/(?P<order_id>[^/]+)$", "get_v2_intelligence_explain"),
        ("POST", rf"{_PREFIX}/v2/intelligence/allocate$", "post_v2_intelligence_allocate"),
        ("POST", rf"{_PREFIX}/v2/intelligence/strategy$", "post_v2_intelligence_strategy"),
        ("POST", rf"{_PREFIX}/v2/intelligence/route-recommend$", "post_v2_intelligence_route_recommend"),
        ("POST", rf"{_PREFIX}/v2/intelligence/assistant$", "post_v2_intelligence_assistant"),
        ("GET", rf"{_PREFIX}/v2/intelligence/scenarios$", "get_v2_intelligence_scenarios"),
        ("POST", rf"{_PREFIX}/v2/intelligence/scenarios/run$", "post_v2_intelligence_scenario_run"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/metrics$", "get_v2_fulfillment_metrics"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/orders$", "get_v2_fulfillment_orders"),
        ("POST", rf"{_PREFIX}/v2/fulfillment/orders$", "post_v2_fulfillment_order_create"),
        ("POST", rf"{_PREFIX}/v2/fulfillment/orders/(?P<coid>[^/]+)/cancel$", "post_v2_fulfillment_order_cancel"),
        ("POST", rf"{_PREFIX}/v2/fulfillment/orders/(?P<coid>[^/]+)/retry$", "post_v2_fulfillment_order_retry"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/reservations$", "get_v2_fulfillment_reservations"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/consistency$", "get_v2_fulfillment_consistency"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/slotting$", "get_v2_fulfillment_slotting"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/batches$", "get_v2_fulfillment_batches"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/packing$", "get_v2_fulfillment_packing"),
        ("POST", rf"{_PREFIX}/v2/fulfillment/packing/(?P<station_id>[^/]+)/availability$", "post_v2_fulfillment_station_availability"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/events$", "get_v2_fulfillment_events"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/scenarios$", "get_v2_fulfillment_scenarios"),
        ("POST", rf"{_PREFIX}/v2/fulfillment/scenarios/run$", "post_v2_fulfillment_scenario_run"),
        ("GET", rf"{_PREFIX}/v2/fulfillment/zones$", "get_v2_fulfillment_zones"),
        ("GET", rf"{_PREFIX}/v2/builder/scenarios$", "get_v2_builder_list"),
        ("POST", rf"{_PREFIX}/v2/builder/scenarios$", "post_v2_builder_save"),
        ("POST", rf"{_PREFIX}/v2/builder/run$", "post_v2_builder_run"),
        ("DELETE", rf"{_PREFIX}/v2/builder/scenarios/(?P<sid>[^/]+)$", "delete_v2_builder_item"),
        ("GET", rf"{_PREFIX}/v2/ops/overview$", "get_v2_ops_overview"),
        ("GET", rf"{_PREFIX}/v2/ops/sla$", "get_v2_ops_sla"),
        ("POST", rf"{_PREFIX}/v2/ops/sla/policies$", "post_v2_ops_sla_policy"),
        ("GET", rf"{_PREFIX}/v2/ops/incidents$", "get_v2_ops_incidents"),
        ("GET", rf"{_PREFIX}/v2/ops/incidents/(?P<incident_id>[^/]+)$", "get_v2_ops_incident"),
        ("POST", rf"{_PREFIX}/v2/ops/incidents/evaluate$", "post_v2_ops_incidents_evaluate"),
        ("POST", rf"{_PREFIX}/v2/ops/incidents/(?P<incident_id>[^/]+)/action$", "post_v2_ops_incident_action"),
        ("GET", rf"{_PREFIX}/v2/ops/priorities$", "get_v2_ops_priorities"),
        ("GET", rf"{_PREFIX}/v2/ops/notifications$", "get_v2_ops_notifications"),
        ("POST", rf"{_PREFIX}/v2/ops/notifications/(?P<notification_id>[^/]+)/ack$", "post_v2_ops_notification_ack"),
        ("GET", rf"{_PREFIX}/v2/predictive/overview$", "get_v2_predictive_overview"),
        ("GET", rf"{_PREFIX}/v2/predictive/forecasts$", "get_v2_predictive_forecasts"),
        ("POST", rf"{_PREFIX}/v2/predictive/forecasts/run$", "post_v2_predictive_forecasts_run"),
        ("GET", rf"{_PREFIX}/v2/predictive/capacity$", "get_v2_predictive_capacity"),
        ("GET", rf"{_PREFIX}/v2/predictive/bottlenecks$", "get_v2_predictive_bottlenecks"),
        ("GET", rf"{_PREFIX}/v2/predictive/anomalies$", "get_v2_predictive_anomalies"),
        ("POST", rf"{_PREFIX}/v2/predictive/anomalies/detect$", "post_v2_predictive_anomalies_detect"),
        ("GET", rf"{_PREFIX}/v2/predictive/recommendations$", "get_v2_predictive_recommendations"),
        ("POST", rf"{_PREFIX}/v2/predictive/recommendations/generate$", "post_v2_predictive_recommendations_generate"),
        ("POST", rf"{_PREFIX}/v2/predictive/recommendations/(?P<rec_id>[^/]+)/transition$", "post_v2_predictive_recommendation_transition"),
        ("GET", rf"{_PREFIX}/v2/predictive/evaluations$", "get_v2_predictive_evaluations"),
        ("GET", rf"{_PREFIX}/v2/predictive/warehouses/compare$", "get_v2_predictive_warehouses_compare"),
        ("GET", rf"{_PREFIX}/orders$", "get_orders"),
        ("POST", rf"{_PREFIX}/orders$", "post_order"),
        ("GET", rf"{_PREFIX}/orders/(?P<order_id>[^/]+)$", "get_order"),
        (
            "POST",
            rf"{_PREFIX}/orders/(?P<order_id>[^/]+)/outcome$",
            "post_outcome",
        ),
        (
            "POST",
            rf"{_PREFIX}/orders/(?P<order_id>[^/]+)/verification$",
            "post_verification",
        ),
        (
            "POST",
            rf"{_PREFIX}/orders/(?P<order_id>[^/]+)/cancel$",
            "post_cancel_order",
        ),
        ("POST", rf"{_PREFIX}/dispatch$", "post_dispatch"),
        ("GET", rf"{_PREFIX}/robots$", "get_robots"),
        ("GET", rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)$", "get_robot"),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/position$",
            "post_position",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/progress$",
            "post_progress",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/completed$",
            "post_completed",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/connectivity$",
            "post_connectivity",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/telemetry$",
            "post_telemetry",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/hold/clear$",
            "post_clear_hold",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/pause$",
            "post_pause_robot",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/resume$",
            "post_resume_robot",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/unavailable$",
            "post_robot_unavailable",
        ),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/recover$",
            "post_robot_recover",
        ),
        ("GET", rf"{_PREFIX}/reassignment$", "get_reassignment"),
        ("POST", rf"{_PREFIX}/reassignment/reconcile$", "post_reassignment_reconcile"),
        ("GET", rf"{_PREFIX}/recovery/status$", "get_recovery_status"),
        ("GET", rf"{_PREFIX}/recovery/history$", "get_recovery_history"),
        ("POST", rf"{_PREFIX}/recovery/policy$", "post_recovery_policy"),
        ("POST", rf"{_PREFIX}/recovery/trigger$", "post_recovery_trigger"),
        ("GET", rf"{_PREFIX}/allocation/strategies$", "get_allocation_strategies"),
        ("POST", rf"{_PREFIX}/allocation/batch$", "post_allocation_batch"),
        ("POST", rf"{_PREFIX}/allocation/optimize$", "post_allocation_optimize"),
        ("POST", rf"{_PREFIX}/allocation/benchmark$", "post_allocation_benchmark"),
        ("GET", rf"{_PREFIX}/traffic$", "get_traffic"),
        ("POST", rf"{_PREFIX}/traffic/resolve$", "post_traffic_resolve"),
        ("POST", rf"{_PREFIX}/traffic/reservations$", "post_traffic_reservation"),
        ("POST", rf"{_PREFIX}/traffic/reservations/release$", "post_traffic_reservation_release"),
        ("GET", rf"{_PREFIX}/traffic/incidents$", "get_traffic_incidents"),
        ("POST", rf"{_PREFIX}/traffic/incidents$", "post_traffic_incident"),
        ("POST", rf"{_PREFIX}/traffic/policy$", "post_traffic_policy"),
        ("GET", rf"{_PREFIX}/health/fleet$", "get_fleet_health"),
        (
            "POST",
            rf"{_PREFIX}/robots/(?P<robot_id>[^/]+)/health$",
            "post_robot_health",
        ),
        ("POST", rf"{_PREFIX}/health/maintenance$", "post_health_maintenance"),
        ("GET", rf"{_PREFIX}/charging$", "get_charging"),
        ("POST", rf"{_PREFIX}/charging/stations$", "post_charging_station"),
        ("POST", rf"{_PREFIX}/charging/schedule$", "post_charging_schedule"),
        ("GET", rf"{_PREFIX}/charging/profiles$", "get_charging_profiles"),
        ("POST", rf"{_PREFIX}/charging/estimate$", "post_charging_estimate"),
        ("POST", rf"{_PREFIX}/charging/policy$", "post_charging_policy"),
        ("GET", rf"{_PREFIX}/snapshot$", "get_snapshot"),
    )

    def _route(self, method: str) -> None:
        self._body_read = False  # per-request (handler is reused on keep-alive)
        self._request_id = uuid.uuid4().hex[:16]
        self._auth_state = "none"
        self._credential = None
        if self._rate_limited():
            self._send(
                429,
                {
                    "error": {
                        "code": "RATE_LIMITED",
                        "detail": "too many requests; retry later",
                    }
                },
                headers={"Retry-After": "1"},
            )
            return
        raw_path = urlparse(self.path).path
        if method == "GET" and (raw_path in ("/twin", "/twin/") or raw_path.startswith("/twin/")):
            if self._send_twin_static(raw_path):
                return
        if method == "GET" and raw_path in ("/wms", "/wms_dashboard.html"):
            if WMS_DASHBOARD_FILE.is_file():
                data = WMS_DASHBOARD_FILE.read_bytes()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
        if method == "GET" and raw_path in DASHBOARD_ASSETS:
            asset_name, content_type = DASHBOARD_ASSETS[raw_path]
            if self._send_static(asset_name, content_type):
                return
        if not self._authenticated():
            self._send(
                401,
                {
                    "error": {
                        "code": "UNAUTHORIZED",
                        "detail": "missing or invalid bearer token",
                    }
                },
                headers={"WWW-Authenticate": "Bearer"},
            )
            return
        path = urlparse(self.path).path
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")
        query = parse_qs(urlparse(self.path).query)
        matched_path = False
        allowed: list[str] = []
        for route_method, pattern, name in self.ROUTES:
            match = re.match(pattern, path)
            if match is None:
                continue
            matched_path = True
            if route_method != method:
                allowed.append(route_method)
                continue
            robot_id = match.groupdict().get("robot_id")
            needed = required_scopes(name, robot_id)
            credential = self._credential
            if (
                self._auth_state == "ok"
                and credential is not None
                and not credential.allows(*needed)
            ):
                # Authenticated but not allowed: 403, not 401, because the
                # token is valid and repeating the request will not help.
                self._send(
                    403,
                    {
                        "error": {
                            "code": "FORBIDDEN",
                            "detail": "credential lacks a required scope: "
                            + (" or ".join(needed) if needed else "none"),
                        }
                    },
                )
                return
            try:
                body = self._read_json() if method in ("POST", "PUT", "PATCH") else {}
                handler = getattr(self, name)
                result = handler(match, body, query)
            except ApiError as exc:
                self._send(exc.status, exc.payload())
                return
            except Exception as exc:
                # Log the details server-side; the client only gets a generic
                # message and a correlation id (exception text can contain
                # filesystem paths or internal state).
                log = self.server.log
                if log is not None:
                    # Prefix every traceback line with the request id, so the
                    # lines stay tied to this request even if a log collector
                    # splits the message on newlines. chain=False: the outer
                    # error was already logged before, but a chained cause was
                    # not, and its text can carry values nobody meant to log.
                    # The file and line of the failure are still there.
                    tb = "".join(
                        traceback.format_exception(
                            type(exc), exc, exc.__traceback__, chain=False
                        )
                    )
                    log(
                        f"request {self._request_id} failed: "
                        f"{type(exc).__name__}: {exc}\n"
                        + "\n".join(
                            f"request {self._request_id} | {line}"
                            for line in tb.splitlines()
                        )
                    )
                self._send(
                    500,
                    {
                        "error": {
                            "code": "INTERNAL_ERROR",
                            "detail": "internal server error; quote request id "
                            f"{self._request_id} when reporting it",
                        }
                    },
                )
                return
            if result is None:
                return
            if isinstance(result, tuple) and len(result) == 2 and isinstance(result[0], int):
                status, payload = result
            else:
                status, payload = 200, result
            self._send(int(status), payload)
            return

        if matched_path:
            self._send(
                405,
                {
                    "error": {
                        "code": "METHOD_NOT_ALLOWED",
                        "detail": f"{method} is not allowed on {path}",
                    }
                },
                headers={"Allow": ", ".join(sorted(set(allowed) | {"HEAD"}))},
            )
            return
        self._send(
            404,
            {
                "error": {
                    "code": "NOT_FOUND",
                    "detail": f"no route for {path}; see GET {API_PREFIX}/health",
                }
            },
        )

    # ---- verbs ---------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        self._route("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._route("POST")

    def do_HEAD(self) -> None:  # noqa: N802
        self._route("GET")

    def do_PUT(self) -> None:  # noqa: N802
        self._route("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        self._route("DELETE")
