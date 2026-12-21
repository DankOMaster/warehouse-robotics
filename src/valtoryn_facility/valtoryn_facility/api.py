#!/usr/bin/env python3
"""WMS-facing task/order API skeleton over the fleet coordinator (FR-F7).

The facility layer so far had no external task surface: orders could only be
submitted by importing the coordinator. This module adds the smallest honest
one:

* ``OrderService`` — transport-agnostic order intake, query, dispatch,
  outcome/verification reporting and robot execution callbacks over a
  ``FleetCoordinator``. All rules (default-deny dispatch, whole-route
  reservation, idempotency, ``NEEDS_VERIFICATION`` parking, store-and-forward
  after comms loss) stay in the coordinator; this layer maps requests and
  errors onto a JSON contract.
* ``FleetApiServer`` / ``make_server`` — a JSON/HTTP binding of that service on
  the Python standard library. No third-party web framework was added.

Contract (all under ``/api/v1``):

============================  =================================================
``GET  /health``              Liveness and facility map version.
``GET  /facility``            Facility summary (version, frame, counts).
``GET  /facility/map``        Full facility graph (nodes, edges, zones, assets).
``GET  /dashboard/state``     Combined live dashboard view (poses, routes, holds).
``GET  /analytics``           Live fleet KPI and lane/node bottleneck analytics.
``GET  /audit``               Recent HTTP request audit entries (operator/admin).
``POST /sim/control``         Control optional ``--sim`` runner (operator/admin).
``POST /orders``              Submit an order; requires ``Idempotency-Key``.
``GET  /orders``              List orders, optional ``?state=`` filter and
                              ``?limit=`` (1-1000) / ``?offset=`` paging.
``GET  /orders/{id}``         One order.
``POST /orders/{id}/outcome`` Report a pick/drop outcome (true|false|null).
``POST /orders/{id}/verification``
                              Resolve an ambiguous outcome (true|false).
``POST /dispatch``            Dispatch every order that can start now.
``GET  /robots``              Robot roster with capability status.
``GET  /robots/{id}``         One robot.
``POST /robots/{id}/position``
                              Robot gateway callback: reached a route node.
``POST /robots/{id}/progress``
                              Robot gateway callback: timestamped progress/ETA
                              report for the current route (``eta_seconds``,
                              optional ``delay_reason``). Adds no time window
                              and does not reorder or cancel work.
``POST /robots/{id}/completed``
                              Robot gateway callback: route finished (409
                              ROUTE_NOT_FINISHED until the final node is reported).
``POST /robots/{id}/connectivity``
                              Robot gateway callback: link lost/restored.
``POST /robots/{id}/telemetry``
                              Robot gateway callback: reported battery state
                              of charge (``battery`` 0..1); drives charge
                              dispatch and return to service.
``POST /robots/{id}/hold/clear``
                              Operator/gateway: confirm the position of a
                              robot held after a mid-route failed/ambiguous
                              outcome (``node``, optional ``force``).
``GET  /snapshot``            Full coordinator snapshot.
============================  =================================================

Status: implemented software prototype (unit-tested offline over real HTTP on
loopback). Optional bearer-token authentication, TLS, per-client rate limiting,
audit logging and restart-safe single-file JSON persistence are available via
``make_server``/``serve_fleet_api``. Named credentials carry scopes (``wms``,
``operator``, ``gateway:<robot_id>``, ``admin``) and each request is audited
with its credential name. It is **not** a production service and makes no WMS
interoperability claim: there is no distributed/transactional database, clock
synchronization or WMS adapter.
Progress reports are runtime-only: they are stored per robot, are not
persisted and are dropped when the route ends. ``GET /orders/{id}`` shows the
report of an in-progress order's robot as ``progress``, and a lower-bound
``wait_estimate`` for a pending order. Neither field is an arrival promise.
The contract has not been validated with an actual WMS. The VDA 5050 MQTT
gateway is a separate module (``vda_mqtt.py``), and full horizon semantics
and live-master interoperability remain unverified.
"""
from __future__ import annotations

import functools
import hmac
import json
import math
import os
import re
import ssl
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlparse

from .coordinator import FleetCoordinator, IdempotencyConflict, Order, OrderState
from .dispatch import OrderRequest, RobotState
from .facility_model import FacilityMap
from .state_io import coordinator_from_dict, coordinator_to_dict, save_state
from .telemetry_store import ShiftRecorder

API_PREFIX = "/api/v1"
API_VERSION = "v1"
MAX_BODY_BYTES = 1 << 20
DASHBOARD_DIR = Path(__file__).resolve().parent / "dashboard"
TWIN_DIST_DIR = Path(__file__).resolve().parent / "digital_twin"
WMS_DASHBOARD_FILE = Path(__file__).resolve().parents[3] / "tools" / "wms_dashboard.html"
DASHBOARD_ASSETS: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard": ("index.html", "text/html; charset=utf-8"),
    "/dashboard/index.html": ("index.html", "text/html; charset=utf-8"),
    "/dashboard/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/dashboard/app.js": ("app.js", "application/javascript; charset=utf-8"),
}
# Client-chosen order ids appear in URL paths, logs and state files, so they are
# restricted to a conservative, URL-safe alphabet.
ORDER_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
ROBOT_NOT_FOUND = "ROBOT_NOT_FOUND"

# Authorization scopes (issue #52). ``admin`` grants every scope; ``wms`` covers
# order intake and dispatch; ``operator`` covers human interventions; and
# ``gateway:<robot_id>`` lets one robot report only its own callbacks.
ADMIN_SCOPE = "admin"
WMS_SCOPE = "wms"
OPERATOR_SCOPE = "operator"
GATEWAY_SCOPE_PREFIX = "gateway:"


@dataclass(frozen=True)
class Credential:
    """One bearer-token holder: an audit name and the scopes it may use."""

    name: str
    token: str
    scopes: frozenset = frozenset({ADMIN_SCOPE})

    def allows(self, *required: str) -> bool:
        """True when the credential satisfies at least one required scope."""
        if not required:
            return True
        return ADMIN_SCOPE in self.scopes or any(r in self.scopes for r in required)


def normalize_scopes(values) -> frozenset:
    """Validate and normalise a scope list, fail closed on unknown values."""
    scopes = set()
    for value in values:
        scope = str(value).strip()
        if scope in (ADMIN_SCOPE, WMS_SCOPE, OPERATOR_SCOPE):
            scopes.add(scope)
        elif scope.startswith(GATEWAY_SCOPE_PREFIX) and len(scope) > len(GATEWAY_SCOPE_PREFIX):
            scopes.add(scope)
        else:
            raise ValueError(f"unknown authorization scope {scope!r}")
    if not scopes:
        raise ValueError("a credential needs at least one scope")
    return frozenset(scopes)


def validate_credentials(credentials) -> tuple:
    """Check a credential set: unique names, unique tokens, valid scopes."""
    checked = []
    names, tokens = set(), set()
    for credential in credentials:
        name = str(credential.name).strip()
        token = str(credential.token)
        if not name:
            raise ValueError("a credential needs a non-empty name")
        if not token:
            raise ValueError(f"credential {name!r} has an empty token")
        if name in names:
            raise ValueError(f"duplicate credential name {name!r}")
        if token in tokens:
            raise ValueError(f"credential {name!r} reuses another credential's token")
        names.add(name)
        tokens.add(token)
        checked.append(
            Credential(name=name, token=token, scopes=normalize_scopes(credential.scopes))
        )
    if not checked:
        raise ValueError("at least one credential is required")
    return tuple(checked)


def load_credentials_file(path) -> tuple:
    """Load credentials from JSON: ``{"credentials": [{name, token, scopes}]}``."""
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read credentials file {path}: {exc}") from exc
    entries = document.get("credentials") if isinstance(document, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("credentials file needs a non-empty 'credentials' list")
    loaded = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("each credential must be an object")
        if not isinstance(entry.get("scopes"), list):
            raise ValueError("each credential needs a 'scopes' list")
        loaded.append(
            Credential(
                name=entry.get("name", ""),
                token=entry.get("token", ""),
                scopes=frozenset(str(s) for s in entry["scopes"]),
            )
        )
    return validate_credentials(loaded)


# Scope required per route. Robot callbacks are resolved from the path.
ROUTE_SCOPES = {
    "post_order": (WMS_SCOPE,),
    "post_dispatch": (WMS_SCOPE,),
    "post_outcome": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_verification": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_cancel_order": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_clear_hold": (OPERATOR_SCOPE,),
    "get_audit": (OPERATOR_SCOPE,),
    "post_sim_control": (OPERATOR_SCOPE,),
    # ---- Warehouse Robotics AI 2.0 digital twin (/v2) ----
    # Control plane: emergency stop, fleet size, simulation, plant model, scenarios,
    # maintenance, snapshots and the assistant (which can issue all of the above).
    # Same scope as post_sim_control; a robot gateway credential must never reach these.
    "post_v2_sim_reset": (OPERATOR_SCOPE,),
    "post_v2_robot_add": (OPERATOR_SCOPE,),
    "post_v2_robot_remove": (OPERATOR_SCOPE,),
    "post_v2_robot_estop": (OPERATOR_SCOPE,),
    "post_v2_estop": (OPERATOR_SCOPE,),
    "post_v2_estop_release": (OPERATOR_SCOPE,),
    "post_v2_tasks_clear": (OPERATOR_SCOPE,),
    "post_v2_routing_algorithm": (OPERATOR_SCOPE,),
    "post_v2_obstacle_add": (OPERATOR_SCOPE,),
    "delete_v2_obstacle": (OPERATOR_SCOPE,),
    "post_v2_scenario_run": (OPERATOR_SCOPE,),
    "post_v2_snapshot_save": (OPERATOR_SCOPE,),
    "post_v2_snapshot_restore": (OPERATOR_SCOPE,),
    "delete_v2_snapshot": (OPERATOR_SCOPE,),
    "post_v2_coordination_reassign": (OPERATOR_SCOPE,),
    "post_v2_maintenance_fault": (OPERATOR_SCOPE,),
    "post_v2_maintenance_schedule": (OPERATOR_SCOPE,),
    "post_v2_maintenance_start": (OPERATOR_SCOPE,),
    "post_v2_maintenance_complete": (OPERATOR_SCOPE,),
    "post_v2_optimization_apply": (OPERATOR_SCOPE,),
    "post_v2_builder_save": (OPERATOR_SCOPE,),
    "post_v2_builder_run": (OPERATOR_SCOPE,),
    "delete_v2_builder_item": (OPERATOR_SCOPE,),
    "post_v2_assistant": (OPERATOR_SCOPE,),
    # Order and inventory flow: the same audience as post_order / post_cancel_order,
    # plus operators.
    "post_v2_auto_assign": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_task_create": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_tasks_generate": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_inventory_add": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_inventory_replenish": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_oms_create": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_oms_cancel": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_oms_retry": (WMS_SCOPE, OPERATOR_SCOPE),
}
# State-changing routes that deliberately need no scope: they only compute an answer.
# tests/test_v2_authorization.py fails if any other POST/DELETE route lacks a scope.
UNSCOPED_COMPUTE_ROUTES = frozenset({"post_v2_routing_compare"})
ROBOT_GATEWAY_ROUTES = {
    "post_position",
    "post_progress",
    "post_completed",
    "post_connectivity",
    "post_telemetry",
}


def required_scopes(route: str, robot_id: str | None) -> tuple[str, ...]:
    """Return the scopes that allow ``route``, using the path's robot id."""
    gateway = f"{GATEWAY_SCOPE_PREFIX}{robot_id}" if robot_id else GATEWAY_SCOPE_PREFIX
    if route in ROBOT_GATEWAY_ROUTES:
        return (gateway,)
    if route in ("post_clear_hold", "post_pause_robot", "post_resume_robot"):
        return (OPERATOR_SCOPE, gateway)
    return ROUTE_SCOPES.get(route, ())
ORDER_NOT_FOUND = "ORDER_NOT_FOUND"


class ApiError(Exception):
    """A request the API refuses, with the HTTP status and stable code."""

    def __init__(self, status: int, code: str, detail: str) -> None:
        self.status = status
        self.code = code
        self.detail = detail
        super().__init__(f"{status} {code}: {detail}")

    def payload(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "detail": self.detail}}


def _bad_request(detail: str) -> ApiError:
    return ApiError(400, "INVALID_REQUEST", detail)


def _int_value(value: Any, name: str, *, low: int | None = None, high: int | None = None) -> int:
    """Coerce an untrusted JSON/query value to an int or raise a 400."""
    if isinstance(value, bool) or isinstance(value, (list, dict)) or value is None:
        raise _bad_request(f"'{name}' must be a whole number")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise _bad_request(f"'{name}' must be a whole number") from None
    if (low is not None and number < low) or (high is not None and number > high):
        raise _bad_request(f"'{name}' must be between {low} and {high}")
    return number


def _float_value(value: Any, name: str) -> float:
    """Coerce an untrusted JSON/query value to a finite float or raise a 400."""
    if isinstance(value, bool) or isinstance(value, (list, dict)) or value is None:
        raise _bad_request(f"'{name}' must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise _bad_request(f"'{name}' must be a number") from None
    if not math.isfinite(number):
        raise _bad_request(f"'{name}' must be a finite number")
    return number


def _optional_text(value: Any, name: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise _bad_request(f"'{name}' must be a string")
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class PersistenceFailed(Exception):
    """Writing the state file failed after the in-memory state changed."""


def _mutating(method):
    """Run a state-changing service method atomically w.r.t. persistence.

    If persisting fails the in-memory coordinator is rolled back to its state
    before the call and the client gets ``503 PERSISTENCE_FAILED``: the change
    is neither visible nor durable, so a retry (idempotent for orders) is safe.
    Without a state file nothing can fail to persist and no snapshot is taken."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            snapshot = None
            if self._state_path is not None:
                snapshot = (
                    coordinator_to_dict(self.coordinator),
                    dict(self._keys),
                    self._order_seq,
                )
            try:
                return method(self, *args, **kwargs)
            except PersistenceFailed:
                restored = coordinator_from_dict(self.facility, snapshot[0])
                self.coordinator.__dict__.update(restored.__dict__)
                self._keys = snapshot[1]
                self._order_seq = snapshot[2]
                raise ApiError(
                    503,
                    "PERSISTENCE_FAILED",
                    "the change could not be saved and was rolled back; retry later",
                ) from None

    return wrapper


class OrderService:
    """Order intake and execution service over one coordinator.

    Every public method is thread-safe: the HTTP server is threaded and the
    coordinator is not. State lives in the coordinator's dictionaries;
    when ``state_path`` is given, every mutating call also writes the full
    coordinator state to that file atomically (see ``state_io``), so a
    restart preserves orders, idempotency keys, reservations and charge
    tasks. Without it the service is in-memory only.
    """

    def __init__(
        self,
        facility: FacilityMap,
        coordinator: FleetCoordinator,
        clock: Callable[[], float] | None = None,
        order_prefix: str = "ord",
        state_path: str | None = None,
        allow_client_time: bool = True,
        max_terminal_orders: int | None = None,
        sim_controller: Any = None,
        history_db: str | Path | None = None,
    ) -> None:
        # Retention: keep at most this many finished orders in memory and in
        # the state file (None keeps everything).
        self.max_terminal_orders = max_terminal_orders
        # ``allow_client_time`` keeps the simulator/test contract where callers
        # supply ``time``. Deployments that face untrusted clients should pass
        # False so every timestamp comes from the server clock.
        self.allow_client_time = allow_client_time
        self.facility = facility
        self.coordinator = coordinator
        self._clock = clock or time.monotonic
        self._order_prefix = order_prefix
        self._state_path = state_path
        self._sim_controller = sim_controller
        self.recorder = ShiftRecorder(history_db)
        self._lock = threading.RLock()
        self._order_seq = 0
        self._twin: Any = None
        # Rebuild the key index from the coordinator so a service restored
        # from a state file still recognises idempotent replays.
        self._keys: dict[str, str] = {
            order.idempotency_key: order.order_id
            for order in coordinator.orders
        }

    @property
    def twin(self) -> Any:
        if self._twin is None:
            from .twin_engine import TwinEngine

            self._twin = TwinEngine(self)
        return self._twin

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

    # ---- helpers ------------------------------------------------------
    def now(self) -> float:
        return self._clock()

    def _time(self, body: dict[str, Any]) -> float:
        if "time" not in body:
            return self.now()
        if not self.allow_client_time:
            raise ApiError(
                400,
                "INVALID_REQUEST",
                "'time' is not accepted; timestamps come from the server clock",
            )
        value = body["time"]
        if not _is_number(value) or not math.isfinite(value):
            raise ApiError(
                400, "INVALID_REQUEST", "'time' must be a finite number"
            )
        return float(value)

    def _order(self, order_id: str) -> Order:
        try:
            return self.coordinator.order(order_id)
        except KeyError:
            raise ApiError(404, ORDER_NOT_FOUND, f"unknown order {order_id!r}") from None

    def _robot(self, robot_id: str) -> RobotState:
        robot = self.coordinator.robots.get(robot_id)
        if robot is None:
            raise ApiError(404, ROBOT_NOT_FOUND, f"unknown robot {robot_id!r}")
        return robot

    def _next_order_id(self) -> str:
        while True:
            self._order_seq += 1
            candidate = f"{self._order_prefix}-{self._order_seq:04d}"
            if not self.coordinator.has_order(candidate):
                return candidate

    @staticmethod
    def _string(body: dict[str, Any], name: str, required: bool = True) -> str:
        value = body.get(name)
        if value is None:
            if required:
                raise ApiError(400, "INVALID_REQUEST", f"'{name}' is required")
            return ""
        if not isinstance(value, str) or not value.strip():
            raise ApiError(400, "INVALID_REQUEST", f"'{name}' must be a non-empty string")
        return value.strip()

    # ---- read-only ----------------------------------------------------
    def health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "api_version": API_VERSION,
            "facility_map_version": self.facility.facility_map_version,
            "orders": len(self.coordinator.orders),
        }

    def facility_summary(self) -> dict[str, Any]:
        return {
            "name": self.facility.name,
            "frame": self.facility.frame,
            "facility_map_version": self.facility.facility_map_version,
            "schema_version": self.facility.schema_version,
            "default_speed": self.facility.default_speed,
            "counts": {
                "nodes": len(self.facility.nodes),
                "edges": len(self.facility.edges),
                "zones": len(self.facility.zones),
                "assets": len(self.facility.assets),
            },
            "nodes": sorted(self.facility.nodes),
        }

    def facility_map(self) -> dict[str, Any]:
        """Full facility topology, zones and assets for visualization."""
        return self.facility.to_dict()

    def _robot_pose_view(self, robot: RobotState) -> tuple[dict[str, float], float]:
        """Return (pose_dict, edge_progress) using simulator interpolation when active."""
        if self._sim_controller is not None:
            pose_info = self._sim_controller.robot_pose(robot.robot_id)
            if pose_info is not None:
                return pose_info
        node = self.facility.nodes[robot.at_node]
        return (
            {
                "x": round(node.pose.x, 4),
                "y": round(node.pose.y, 4),
                "theta": round(node.pose.theta, 4),
            },
            0.0,
        )

    def dashboard_state(self) -> dict[str, Any]:
        """Combined runtime snapshot tailored for the fleet dashboard."""
        with self._lock:
            now = self.now()
            robots = []
            for robot_id in sorted(self.coordinator.robots):
                robot = self.coordinator.robots[robot_id]
                view = self._robot_view(robot)
                pose, edge_progress = self._robot_pose_view(robot)
                yaw = float(pose.get("theta", 0.0))
                pose = {**pose, "yaw": round(yaw, 4)}
                active = self.coordinator.active_order(robot_id)
                charge = self.coordinator.charge_tasks.get(robot_id)
                yielding_to = self.coordinator.yield_tasks.get(robot_id)
                if yielding_to is not None:
                    robot_status = "YIELDING"
                elif charge is not None:
                    robot_status = "CHARGING"
                elif not robot.available or active is not None:
                    robot_status = "ACTIVE"
                else:
                    robot_status = "IDLE"
                view["pose"] = pose
                view["status"] = robot_status
                view["yield_target"] = yielding_to
                view["edge_progress"] = round(edge_progress, 4)
                view["route_nodes"] = list(self.coordinator.routes.get(robot_id, ()))
                view["route_edges"] = list(self.coordinator.route_edges.get(robot_id, ()))
                view["route_index"] = self.coordinator.route_index.get(robot_id)
                view["active_order_id"] = None if active is None else active.order_id
                view["charge_task"] = (
                    None
                    if charge is None
                    else {
                        "charge_node": charge.charge_node,
                        "docked": charge.docked,
                        "started_at": round(charge.started_at, 3),
                        "docked_at": (
                            None if charge.docked_at is None else round(charge.docked_at, 3)
                        ),
                    }
                )
                robots.append(view)

            orders = []
            for order in self.coordinator.orders:
                snap = self.coordinator.order_snapshot(order, now)
                snap["priority"] = order.request.priority
                snap["history"] = list(order.history[-12:])
                orders.append(snap)

            holds = {
                robot_id: self._hold_view(robot_id)
                for robot_id in sorted(self.coordinator.holds)
            }
            sim_status = (
                self._sim_controller.status()
                if self._sim_controller is not None
                else {"enabled": False, "running": False, "sim_time": None, "speed": 1.0}
            )
            return {
                "facility": {
                    "name": self.facility.name,
                    "frame": self.facility.frame,
                    "facility_map_version": self.facility.facility_map_version,
                },
                "coordinator_time": round(float(now), 3),
                "server_time": round(time.time(), 3),
                "sim": sim_status,
                "robots": robots,
                "orders": orders,
                "reservations": {
                    "nodes": dict(sorted(self.coordinator.node_owner.items())),
                    "edges": dict(sorted(self.coordinator.edge_owner.items())),
                },
                "holds": holds,
                "analytics": self.coordinator.analytics(now),
                "events": list(self.coordinator.events[-200:]),
            }

    def analytics(self) -> dict[str, Any]:
        """Return live fleet KPIs and lane/node bottleneck metrics."""
        with self._lock:
            return self.coordinator.analytics(self.now())

    def record_shift_frame(self, force: bool = False) -> bool:
        """Sample current coordinator telemetry into the SQLite shift log."""
        with self._lock:
            dash = self.dashboard_state()
            return self.recorder.record_snapshot(
                t=float(dash["coordinator_time"]),
                robots=dash["robots"],
                reservations=dash["reservations"],
                orders=dash["orders"],
                analytics=dash["analytics"],
                holds=dash["holds"],
                coordinator_events=list(self.coordinator.events),
                force=force,
            )

    def history_frames(
        self,
        *,
        limit: int = 400,
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        """Return recorded shift replay frames and discrete event markers."""
        with self._lock:
            if self.recorder.get_history(limit=1)["count"] == 0:
                self.record_shift_frame(force=True)
            return self.recorder.get_history(limit=limit, from_t=from_t, to_t=to_t)

    def history_export(self, fmt: str = "json") -> tuple[bytes, str, str]:
        """Export full shift KPIs, orders, bottlenecks, and events as JSON or CSV."""
        with self._lock:
            if self.recorder.get_history(limit=1)["count"] == 0:
                self.record_shift_frame(force=True)
            now = self.now()
            analytics = self.coordinator.analytics(now)
            orders = []
            for o in self.coordinator.orders:
                snap = self.coordinator.order_snapshot(o, now)
                snap["priority"] = o.request.priority
                orders.append(snap)
            if fmt == "csv":
                csv_text = self.recorder.export_csv(
                    facility_name=self.facility.name,
                    analytics=analytics,
                    orders=orders,
                )
                return (
                    csv_text.encode("utf-8"),
                    "text/csv; charset=utf-8",
                    "valtoryn-shift-report.csv",
                )
            doc = self.recorder.export_report(
                facility_name=self.facility.name,
                analytics=analytics,
                orders=orders,
            )
            return (
                (json.dumps(doc, indent=2, default=str) + "\n").encode("utf-8"),
                "application/json; charset=utf-8",
                "valtoryn-shift-report.json",
            )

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
            if not _is_number(speed) or not math.isfinite(speed) or not 0.25 <= float(speed) <= 10.0:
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

    def _robot_view(self, robot: RobotState) -> dict[str, Any]:
        return {
            "robot_id": robot.robot_id,
            "at_node": robot.at_node,
            "available": robot.available,
            "battery": round(robot.battery, 4),
            "offline": robot.robot_id in self.coordinator.offline,
            "paused": robot.robot_id in self.coordinator.paused,
            "charging": robot.robot_id in self.coordinator.charge_tasks,
            "charge_docked": (
                self.coordinator.charge_tasks[robot.robot_id].docked
                if robot.robot_id in self.coordinator.charge_tasks
                else False
            ),
            "hold": self._hold_view(robot.robot_id),
            "progress": self.coordinator.progress_view(robot.robot_id),
            "capabilities": [
                {
                    "name": capability.name,
                    "kind": capability.kind,
                    "verified": capability.verified,
                    "verification_ref": capability.verification_ref,
                }
                for capability in sorted(
                    robot.capabilities.values(), key=lambda c: c.name
                )
            ],
        }

    def _hold_view(self, robot_id: str) -> dict[str, Any] | None:
        hold = self.coordinator.holds.get(robot_id)
        if hold is None:
            return None
        return {
            "reason": hold.reason,
            "since": round(hold.since, 3),
            "order_id": hold.order_id,
            "held_nodes": list(hold.node_ids),
            "held_edges": list(hold.edge_ids),
        }

    def robots(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                self._robot_view(self.coordinator.robots[robot_id])
                for robot_id in sorted(self.coordinator.robots)
            ]

    def robot(self, robot_id: str) -> dict[str, Any]:
        with self._lock:
            return self._robot_view(self._robot(robot_id))

    def orders(self, state: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if state is not None:
                if state not in {value.value for value in OrderState}:
                    raise ApiError(
                        400,
                        "INVALID_REQUEST",
                        f"unknown order state {state!r}; expected one of "
                        f"{sorted(value.value for value in OrderState)}",
                    )
                return [
                    self.coordinator.order_snapshot(order)
                    for order in self.coordinator.orders
                    if order.state.value == state
                ]
            return [
                self.coordinator.order_snapshot(order)
                for order in self.coordinator.orders
            ]

    def order(self, order_id: str) -> dict[str, Any]:
        with self._lock:
            return self.coordinator.order_snapshot(self._order(order_id))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "facility": {
                    "name": self.facility.name,
                    "facility_map_version": self.facility.facility_map_version,
                },
                **self.coordinator.snapshot(),
            }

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
                not _is_number(eta) or not math.isfinite(eta) or eta < 0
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
            if not _is_number(level) or not math.isfinite(level) or not 0.0 <= level <= 1.0:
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


# ---- HTTP binding ------------------------------------------------------
_PREFIX = re.escape(API_PREFIX)


class FleetApiHandler(BaseHTTPRequestHandler):
    """JSON handler for :class:`OrderService`."""

    server_version = "ValtorynFleetAPI/0.1"
    protocol_version = "HTTP/1.1"
    # Idle/slow clients must not pin a thread forever (slow-loris). This is
    # the socket timeout applied by StreamRequestHandler.setup(); it covers
    # the TLS handshake, header and body reads.
    timeout = 30.0

    def setup(self) -> None:
        if isinstance(self.request, ssl.SSLSocket):
            # The handshake runs here, in the per-connection thread, so one
            # client that connects and stays silent cannot block accept().
            self.request.settimeout(self.timeout)
            self.request.do_handshake()
        super().setup()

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
        # ---- Warehouse Robotics AI 2.0 Digital Twin routes ----
        ("GET", rf"{_PREFIX}/v2/state$", "get_v2_state"),
        ("GET", rf"{_PREFIX}/v2/analytics$", "get_v2_analytics"),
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
        # ---- Phases 6-12: Advanced Warehouse Robotics AI routes ----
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
        ("GET", rf"{_PREFIX}/v2/builder/scenarios$", "get_v2_builder_list"),
        ("POST", rf"{_PREFIX}/v2/builder/scenarios$", "post_v2_builder_save"),
        ("POST", rf"{_PREFIX}/v2/builder/run$", "post_v2_builder_run"),
        ("DELETE", rf"{_PREFIX}/v2/builder/scenarios/(?P<sid>[^/]+)$", "delete_v2_builder_item"),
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
        ("GET", rf"{_PREFIX}/snapshot$", "get_snapshot"),
    )

    @property
    def service(self) -> OrderService:
        return self.server.service  # type: ignore[attr-defined]

    @property
    def auth_token(self) -> str | None:
        return getattr(self.server, "auth_token", None)  # type: ignore[attr-defined]

    def _rate_limited(self) -> bool:
        limit = getattr(self.server, "rate_limit", None)
        if limit is None:
            return False
        now = time.monotonic()
        key = self.client_address[0]
        with self.server._buckets_lock:  # type: ignore[attr-defined]
            tokens, last = self.server._buckets.get(key, (float(limit), now))  # type: ignore[attr-defined]
            tokens = min(float(limit), tokens + (now - last) * float(limit))
            limited = tokens < 1.0
            self.server._buckets[key] = (tokens if limited else tokens - 1.0, now)  # type: ignore[attr-defined]
            self.server._evict_buckets(now)  # type: ignore[attr-defined]
            self.server._flush_buckets(now)  # type: ignore[attr-defined]
            return limited

    def _audit(self, status: int) -> None:
        """Record each request in memory and append to the audit log file, if configured.

        Every outcome is recorded (2xx, 4xx, 401, 403, 429, 5xx) with the
        authentication result, the credential name and a request id, so failed
        authentication, refused scopes and rate limiting leave a trace. The
        query string and the token itself are never logged."""
        entry = {
            "ts": round(time.time(), 3),
            "request_id": getattr(self, "_request_id", ""),
            "client": self.client_address[0],
            "method": self.command,
            "path": urlparse(self.path).path,
            "status": status,
            "auth": getattr(self, "_auth_state", "unknown"),
            "credential": getattr(getattr(self, "_credential", None), "name", ""),
        }
        path = getattr(self.server, "audit_log_path", None)
        try:
            with self.server._audit_lock:  # type: ignore[attr-defined]
                self.server._audit_entries.append(entry)  # type: ignore[attr-defined]
                if path is not None:
                    with open(path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    def _authenticated(self) -> bool:
        credentials = getattr(self.server, "credentials", ())  # type: ignore[attr-defined]
        if not credentials:
            self._auth_state = "disabled"
            self._credential = None
            return True
        path = urlparse(self.path).path
        if path.rstrip("/") == f"{API_PREFIX}/health":
            self._auth_state = "exempt"
            self._credential = None
            return True  # liveness stays open for load balancers/probes
        header = self.headers.get("Authorization", "")
        # Compare bytes: hmac.compare_digest raises TypeError for str operands
        # containing non-ASCII characters, which a client controls.
        presented = header.encode("utf-8", "surrogateescape")
        self._credential = None
        for credential in credentials:
            expected = f"Bearer {credential.token}".encode("utf-8", "surrogateescape")
            if hmac.compare_digest(presented, expected):
                self._credential = credential
                self._auth_state = "ok"
                return True
        self._auth_state = "denied"
        return False

    # ---- plumbing -----------------------------------------------------
    def log_message(self, format: str, *args: Any) -> None:
        log = getattr(self.server, "log", None)
        if log is not None:
            log(format % args)

    def _request_body_unread(self) -> bool:
        """True if the client announced a body that has not been consumed."""
        if getattr(self, "_body_read", False):
            return False
        length = (self.headers.get("Content-Length") or "").strip()
        has_length = length not in ("", "0")
        return has_length or self.headers.get("Transfer-Encoding") is not None

    def _send_raw(
        self,
        status: int,
        body: bytes,
        content_type: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        hdrs = dict(headers or {})
        request_id = getattr(self, "_request_id", "")
        if request_id:
            hdrs["X-Request-Id"] = request_id
        if self._request_body_unread():
            self.close_connection = True
            hdrs["Connection"] = "close"
        self._audit(status)
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in hdrs.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send(
        self,
        status: int,
        payload: dict[str, Any] | list[Any],
        headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, indent=2, default=str).encode("utf-8") + b"\n"
        self._send_raw(status, body, "application/json; charset=utf-8", headers)

    def _read_json(self) -> dict[str, Any]:
        if self.headers.get("Transfer-Encoding") is not None:
            raise ApiError(
                411,
                "LENGTH_REQUIRED",
                "chunked/transfer-encoded request bodies are not supported; "
                "send a Content-Length",
            )
        raw_length = self.headers.get("Content-Length")
        if not raw_length:
            return {}
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ApiError(
                400, "INVALID_REQUEST", "invalid Content-Length header"
            ) from exc
        if length < 0 or length > MAX_BODY_BYTES:
            raise ApiError(
                413,
                "PAYLOAD_TOO_LARGE",
                f"request body exceeds {MAX_BODY_BYTES} bytes",
            )
        raw = self.rfile.read(length)
        self._body_read = True
        if not raw.strip():
            return {}
        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ApiError(400, "INVALID_JSON", str(exc)) from exc
        if not isinstance(document, dict):
            raise ApiError(
                400, "INVALID_REQUEST", "request body must be a JSON object"
            )
        return document

    def _send_twin_static(self, raw_path: str) -> bool:
        if not TWIN_DIST_DIR.is_dir():
            return False
        rel = raw_path[len("/twin"):].lstrip("/")
        if not rel or rel == "/":
            rel = "index.html"
        target = (TWIN_DIST_DIR / rel).resolve()
        try:
            target.relative_to(TWIN_DIST_DIR.resolve())
        except ValueError:
            return False
        if not target.is_file():
            # SPA fallback for client routes under /twin/*
            target = (TWIN_DIST_DIR / "index.html").resolve()
            if not target.is_file():
                return False
        ext = target.suffix.lower()
        mime_map = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".mjs": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".woff2": "font/woff2",
        }
        data = target.read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", mime_map.get(ext, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache" if ext == ".html" else "public, max-age=3600")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    def _send_static(self, asset_name: str, content_type: str) -> bool:
        asset_path = (DASHBOARD_DIR / asset_name).resolve()
        try:
            asset_path.relative_to(DASHBOARD_DIR.resolve())
        except ValueError:
            return False
        if not asset_path.is_file():
            return False
        data = asset_path.read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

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
            credential = getattr(self, "_credential", None)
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
                log = getattr(self.server, "log", None)
                if log is not None:
                    log(
                        f"request {self._request_id} failed: "
                        f"{type(exc).__name__}: {exc}"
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

    @staticmethod
    def _param(match: re.Match[str], name: str) -> str:
        """Path parameter with percent-escapes decoded (after route splitting)."""
        return unquote(match.group(name))

    def _idempotency_key(self) -> str | None:
        return self.headers.get("Idempotency-Key")

    # ---- route handlers ------------------------------------------------
    def get_health(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.health()

    def get_whoami(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        credentials = getattr(self.server, "credentials", ())  # type: ignore[attr-defined]
        credential = getattr(self, "_credential", None)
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

        with self.server._audit_lock:  # type: ignore[attr-defined]
            entries = list(self.server._audit_entries)  # type: ignore[attr-defined]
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
        log_path = getattr(self.server, "audit_log_path", None)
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

    # ---- Warehouse Robotics AI 2.0 handlers ----------------------------
    def get_v2_state(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.v2_state()

    def get_v2_analytics(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.v2_analytics()

    def post_v2_sim_reset(self, match, body, query) -> dict[str, Any]:
        count = _int_value(body.get("robot_count", len(self.service.coordinator.robots)), "robot_count", low=1, high=24)
        return self.service.twin.reset_simulation(robot_count=count)

    def post_v2_auto_assign(self, match, body, query) -> dict[str, Any]:
        self.service.twin.auto_assign = bool(body.get("enabled", True))
        return {"auto_assign": self.service.twin.auto_assign}

    def post_v2_robot_add(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.add_v2_robot(
                robot_id=body.get("robot_id") or None,
                at_node=body.get("at_node") or None,
                battery=_float_value(body.get("battery", 0.95), "battery"),
            )
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_robot_remove(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.remove_v2_robot(body.get("robot_id") or None)
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_robot_estop(self, match, body, query) -> dict[str, Any]:
        rid = self._param(match, "robot_id")
        try:
            return self.service.twin.set_robot_estop(rid, bool(body.get("active", True)))
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc

    def post_v2_estop(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.trigger_estop(str(body.get("reason") or "Operator Emergency Stop"))

    def post_v2_estop_release(self, match, body, query) -> dict[str, Any]:
        return self.service.twin.release_estop()

    def post_v2_task_create(self, match, body, query) -> tuple[int, dict[str, Any]]:
        try:
            order = self.service.twin.create_v2_task(
                pickup_node=str(body["pickup_node"]),
                dropoff_node=str(body["dropoff_node"]),
                priority=int(body.get("priority", 1)),
                robot_id=body.get("robot_id") or None,
                sku=body.get("sku") or None,
                task_type=str(body.get("task_type") or "move_pallet"),
                auto_dispatch=body.get("auto_dispatch"),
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
        try:
            obs = self.service.twin.add_obstacle(body)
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
        try:
            item = self.service.twin.inventory.add_item(
                sku=str(body["sku"]),
                name=str(body.get("name", body["sku"])),
                category=str(body.get("category", "General")),
                location_node=str(body.get("location_node", "pick_1")),
                shelf_code=str(body.get("shelf_code", "Shelf A1")),
                quantity=_int_value(body.get("quantity", 20), "quantity"),
                min_threshold=_int_value(body.get("min_threshold", 8), "min_threshold"),
                max_capacity=_int_value(body.get("max_capacity", 100), "max_capacity"),
                unit_weight_kg=_float_value(body.get("unit_weight_kg", 2.5), "unit_weight_kg"),
                barcode=_optional_text(body.get("barcode"), "barcode"),
                timestamp=self.service.twin.now(),
            )
            return 201, {"item": item}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_inventory_replenish(self, match, body, query) -> dict[str, Any]:
        try:
            return self.service.twin.inventory.replenish(
                sku=str(body["sku"]),
                quantity=_int_value(body.get("quantity", 20), "quantity"),
                timestamp=self.service.twin.now(),
                note=str(body.get("note") or "Operator replenishment"),
            )
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def get_v2_inventory_movements(self, match, body, query) -> dict[str, Any]:
        limit = min(200, max(1, _int_value(query.get("limit", ["60"])[0], "limit")))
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

    # ---- Phases 6-12 handlers ------------------------------------------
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

    def post_v2_maintenance_fault(self, match, body, query) -> dict[str, Any]:
        try:
            rid = str(body["robot_id"])
            kind = str(body.get("fault_kind") or "motor_overtemp")
            prof = self.service.twin.maintenance.simulate_fault(rid, kind, self.service.twin.now())
            self.service.twin.coordination.emit_maintenance_alert(self.service.twin.now(), rid, f"Simulated fault: {kind}")
            return {"profile": prof}
        except (KeyError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def post_v2_maintenance_schedule(self, match, body, query) -> tuple[int, dict[str, Any]]:
        try:
            job = self.service.twin.maintenance.schedule_service(
                str(body["robot_id"]),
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

    def post_v2_maintenance_complete(self, match, body, query) -> dict[str, Any]:
        rid = self._param(match, "robot_id")
        try:
            return {"profile": self.service.twin.complete_robot_maintenance(rid)}
        except KeyError as exc:
            raise ApiError(404, ROBOT_NOT_FOUND, str(exc)) from exc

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

    def get_snapshot(
        self, match: re.Match[str], body: dict[str, Any], query: dict[str, list[str]]
    ) -> dict[str, Any]:
        return self.service.snapshot()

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


class FleetApiServer(ThreadingHTTPServer):
    """Threaded JSON server carrying the order service."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        service: OrderService,
        log: Callable[[str], None] | None = None,
        auth_token: str | None = None,
        rate_limit: float | None = None,
        credentials=None,
    ) -> None:
        self.service = service
        self.log = log
        self.auth_token = auth_token
        # Authorization (issue #52): an explicit credential set, or the single
        # legacy token as an admin credential so existing deployments still work.
        if credentials:
            self.credentials = validate_credentials(credentials)
        elif auth_token is not None:
            self.credentials = (
                Credential(name="legacy", token=auth_token, scopes=frozenset({ADMIN_SCOPE})),
            )
        else:
            self.credentials = ()
        # Token bucket per client address: ``rate_limit`` requests/second.
        # None disables limiting (development default).
        self.rate_limit = rate_limit
        self._buckets: dict[str, tuple[float, float]] = {}
        self._buckets_lock = threading.Lock()
        self._bucket_path = None
        self._bucket_flush_at = 0.0
        self._bucket_evict_at = 0.0
        self.audit_log_path = None
        self._audit_lock = threading.Lock()
        self._audit_entries: deque[dict[str, Any]] = deque(maxlen=500)
        self.ssl_context: ssl.SSLContext | None = None
        super().__init__(server_address, FleetApiHandler)

    def get_request(self):  # type: ignore[no-untyped-def]
        conn, addr = super().get_request()
        if self.ssl_context is not None:
            # Wrap per connection without handshaking here: the handshake is
            # performed (with a timeout) in the handler thread.
            conn = self.ssl_context.wrap_socket(
                conn, server_side=True, do_handshake_on_connect=False
            )
        return conn, addr

    def handle_error(self, request, client_address) -> None:  # type: ignore[no-untyped-def]
        exc = sys.exc_info()[1]
        if isinstance(exc, (ssl.SSLError, OSError, TimeoutError)):
            # Failed handshakes, resets and timeouts are routine client
            # behaviour, not server faults: log one line, no traceback.
            if self.log is not None:
                self.log(f"connection from {client_address[0]} dropped: {exc}")
            return
        super().handle_error(request, client_address)

    # Rate-limit buckets: an entry whose bucket has refilled to full carries no
    # information, so it can be dropped; the table is also capped so many
    # distinct source addresses (e.g. IPv6) cannot grow memory without bound.
    MAX_BUCKETS = 10_000
    BUCKET_EVICT_INTERVAL = 60.0

    def _evict_buckets(self, now: float) -> None:
        """Drop refilled (and, over the cap, the oldest) buckets. Caller holds the lock."""
        limit = float(self.rate_limit or 0.0)
        if limit <= 0:
            return
        if len(self._buckets) <= self.MAX_BUCKETS and (
            now - self._bucket_evict_at < self.BUCKET_EVICT_INTERVAL
        ):
            return
        self._bucket_evict_at = now
        for key in [
            k
            for k, (tokens, last) in self._buckets.items()
            if tokens + (now - last) * limit >= limit
        ]:
            del self._buckets[key]
        if len(self._buckets) > self.MAX_BUCKETS:
            oldest_first = sorted(self._buckets.items(), key=lambda kv: kv[1][1])
            for key, _value in oldest_first[: len(self._buckets) - self.MAX_BUCKETS]:
                del self._buckets[key]

    def load_rate_buckets(self, path: str | Path) -> None:
        """Restore persisted rate-limit buckets (best effort).

        The file stores wall-clock times: ``time.monotonic()`` is meaningless
        across restarts or reboots, so each bucket's age is rebuilt from the
        wall clock (never negative) and re-expressed on this process's
        monotonic clock. Files in the old format (raw monotonic stamps) are
        ignored."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict) or data.get("version") != 2:
            return
        buckets = data.get("buckets")
        if not isinstance(buckets, dict):
            return
        wall, mono = time.time(), time.monotonic()
        for key, pair in buckets.items():
            if not (isinstance(pair, list) and len(pair) == 2):
                continue
            try:
                tokens, saved_wall = float(pair[0]), float(pair[1])
            except (TypeError, ValueError):
                continue
            if not (math.isfinite(tokens) and math.isfinite(saved_wall)):
                continue
            age = max(0.0, wall - saved_wall)
            self._buckets[str(key)] = (tokens, mono - age)

    def _flush_buckets(self, now: float) -> None:
        """Persist rate-limit buckets at most once per second."""
        path = self._bucket_path
        if path is None or now - self._bucket_flush_at < 1.0:
            return
        self._bucket_flush_at = now
        wall = time.time()
        try:
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(
                json.dumps(
                    {
                        "version": 2,
                        "buckets": {
                            key: [t, wall - (now - last)]
                            for key, (t, last) in self._buckets.items()
                        },
                    }
                ),
                encoding="utf-8",
            )
            os.replace(tmp, path)
        except OSError:
            pass


def make_server(
    service: OrderService,
    host: str = "127.0.0.1",
    port: int = 8080,
    log: Callable[[str], None] | None = None,
    auth_token: str | None = None,
    certfile: str | None = None,
    keyfile: str | None = None,
    rate_limit: float | None = None,
    rate_limit_path: str | Path | None = None,
    audit_log_path: str | Path | None = None,
    credentials=None,
) -> FleetApiServer:
    """Bind a server without serving; call ``serve_forever()`` (or a thread).

    ``auth_token`` enables bearer-token auth on every route except
    ``/api/v1/health``. ``credentials`` replaces that single token with named
    credentials and scopes (``wms``, ``operator``, ``gateway:<robot_id>``, or
    ``admin``); a valid credential without the route's scope gets HTTP 403.
    ``certfile``/``keyfile`` wrap the listening socket in TLS (both must be
    given together). ``rate_limit`` (requests/second per client) enables a
    token-bucket limiter returning HTTP 429.
    """
    server = FleetApiServer(
        (host, port),
        service,
        log,
        auth_token=auth_token,
        rate_limit=rate_limit,
        credentials=credentials,
    )
    if rate_limit_path is not None:
        server._bucket_path = Path(rate_limit_path)
        server.load_rate_buckets(rate_limit_path)
    if audit_log_path is not None:
        server.audit_log_path = Path(audit_log_path)
        server.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        if server.audit_log_path.is_file():
            try:
                lines = server.audit_log_path.read_text(encoding="utf-8").splitlines()[-500:]
                for line in lines:
                    if not line.strip():
                        continue
                    try:
                        parsed = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(parsed, dict):
                        server._audit_entries.append(parsed)
            except OSError:
                pass
    if certfile is not None or keyfile is not None:
        if not certfile or not keyfile:
            server.server_close()
            raise ValueError("certfile and keyfile must be given together")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certfile, keyfile)
        server.ssl_context = context
    return server


def stderr_log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)
