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


**Module layout (roadmap step 4.1).** This module is the stable import point. The code now lives in
``api_common`` (errors, constants, value coercion), ``api_auth`` (credentials, scopes), ``order_service``
(with ``order_queries`` and ``order_commands``), ``api_handler_base``, ``api_routes_v1`` and ``api_routes_v2``,
``api_http`` (``FleetApiHandler``) and ``api_server`` (``FleetApiServer``, ``make_server``).
Patch a name in the module that uses it, not here.
"""
from __future__ import annotations

from .api_common import (  # noqa: F401
    API_PREFIX,
    API_VERSION,
    ApiError,
    MAX_BODY_BYTES,
    ORDER_ID_PATTERN,
    ORDER_NOT_FOUND,
    PersistenceFailed,
    ROBOT_NOT_FOUND,
    stderr_log,
    _bad_request,
    _float_value,
    _int_value,
    _is_number,
    _mutating,
    _optional_text,
)
from .api_auth import (  # noqa: F401
    ADMIN_SCOPE,
    Credential,
    GATEWAY_SCOPE_PREFIX,
    load_credentials_file,
    normalize_scopes,
    OPERATOR_SCOPE,
    required_scopes,
    ROBOT_GATEWAY_ROUTES,
    ROUTE_SCOPES,
    UNSCOPED_COMPUTE_ROUTES,
    validate_credentials,
    WMS_SCOPE,
)
from .order_service import (  # noqa: F401
    OrderService,
)
from .api_handler_base import (  # noqa: F401
    DASHBOARD_ASSETS,
    DASHBOARD_DIR,
    TWIN_DIST_DIR,
)
from .api_http import (  # noqa: F401
    FleetApiHandler,
    WMS_DASHBOARD_FILE,
    _PREFIX,
)
from .api_server import (  # noqa: F401
    FleetApiServer,
    make_server,
)

__all__ = [
    "ADMIN_SCOPE",
    "API_PREFIX",
    "API_VERSION",
    "ApiError",
    "Credential",
    "DASHBOARD_ASSETS",
    "DASHBOARD_DIR",
    "FleetApiHandler",
    "FleetApiServer",
    "GATEWAY_SCOPE_PREFIX",
    "MAX_BODY_BYTES",
    "OPERATOR_SCOPE",
    "ORDER_ID_PATTERN",
    "ORDER_NOT_FOUND",
    "OrderService",
    "PersistenceFailed",
    "ROBOT_GATEWAY_ROUTES",
    "ROBOT_NOT_FOUND",
    "ROUTE_SCOPES",
    "TWIN_DIST_DIR",
    "UNSCOPED_COMPUTE_ROUTES",
    "WMS_DASHBOARD_FILE",
    "WMS_SCOPE",
    "load_credentials_file",
    "make_server",
    "normalize_scopes",
    "required_scopes",
    "stderr_log",
    "validate_credentials",
]
