"""Handlers for the ``/api/v1/v2/platform/*`` routes, split out of ``api_routes_v2.py``.

Kept under a separate module so ``api_routes_v2.py`` stays under the 600-line module
size limit enforced by ``tests/test_module_sizes.py``.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .api_common import (
    ApiError,
    _int_value,
    _required_text,
)


if TYPE_CHECKING:
    from .api_handler_base import FleetApiHandlerBase


def get_v2_platform_sync(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    return host.service.twin.platform.summary()


def get_v2_platform_sessions(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    wid = query.get("warehouse_id", [host.service.twin.platform.warehouse_id])[0]
    sessions = host.service.twin.platform.replays.list_sessions(wid)
    return {"warehouse_id": wid, "sessions": sessions, "count": len(sessions)}


def post_v2_platform_session_start(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> tuple[int, dict[str, Any]]:
    name = str(body.get("name") or "")
    wid = str(body.get("warehouse_id") or "")
    seed = _int_value(body["seed"], "seed") if "seed" in body and body["seed"] is not None else None
    try:
        meta = host.service.twin.platform.start_recording(name, seed=seed, warehouse_id=wid)
        return 201, {"session": meta}
    except (KeyError, ValueError) as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc


def post_v2_platform_session_stop(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    sid = host._param(match, "sid")
    wid = str(body.get("warehouse_id") or "")
    try:
        return {"session": host.service.twin.platform.stop_recording(sid, warehouse_id=wid)}
    except KeyError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


def get_v2_platform_session_frames(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    sid = host._param(match, "sid")
    wid = query.get("warehouse_id", [host.service.twin.platform.warehouse_id])[0]
    limit = _int_value(int(query["limit"][0]), "limit", low=1, high=1000) if "limit" in query and query["limit"][0].isdigit() else 200
    offset = _int_value(int(query["offset"][0]), "offset", low=0, high=100000) if "offset" in query and query["offset"][0].isdigit() else 0
    try:
        return host.service.twin.platform.replays.get_frames(sid, wid, limit=limit, offset=offset)
    except KeyError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


def get_v2_platform_session_export(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    sid = host._param(match, "sid")
    wid = query.get("warehouse_id", [host.service.twin.platform.warehouse_id])[0]
    try:
        return host.service.twin.platform.replays.export_session(sid, wid)
    except KeyError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


def post_v2_platform_sessions_compare(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    sa = _required_text(body.get("session_a"), "session_a")
    sb = _required_text(body.get("session_b"), "session_b")
    wid = str(body.get("warehouse_id") or host.service.twin.platform.warehouse_id)
    try:
        return host.service.twin.platform.replays.compare_sessions(sa, sb, wid)
    except KeyError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


def get_v2_platform_warehouses(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    items = host.service.twin.platform.registry.list_warehouses()
    return {"warehouses": items, "count": len(items)}


def post_v2_platform_warehouse_register(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> tuple[int, dict[str, Any]]:
    wid = _required_text(body.get("warehouse_id"), "warehouse_id")
    facility_path = _required_text(body.get("facility_path"), "facility_path")
    robots = _int_value(body.get("robot_count", 4), "robot_count", low=1, high=24)
    try:
        wh = host.service.twin.platform.registry.register_warehouse(
            warehouse_id=wid,
            name=str(body.get("name") or wid),
            facility_path=facility_path,
            robot_count=robots,
        )
        return 201, {"warehouse": wh}
    except ValueError as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc


def get_v2_platform_warehouses_compare(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    return host.service.twin.platform.registry.cross_warehouse_report()


def get_v2_platform_warehouse_state(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    wid = host._param(match, "wid")
    try:
        return host.service.twin.platform.registry.warehouse_state(wid)
    except KeyError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


def post_v2_platform_layout_validate(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    layout = body.get("layout", body)
    return host.service.twin.platform.validate_layout(layout)


def get_v2_platform_layout_export(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> None:
    fmt = query.get("format", ["json"])[0]
    text, ctype = host.service.twin.platform.export_active_layout(fmt=fmt)
    ext = "yaml" if fmt.strip().lower() == "yaml" else "json"
    host._send_raw(
        200,
        text.encode("utf-8"),
        ctype,
        headers={"Content-Disposition": f'attachment; filename="warehouse_layout.{ext}"'},
    )
    return None


def get_v2_platform_deployment(host: FleetApiHandlerBase, match: Any, body: Any, query: Any) -> dict[str, Any]:
    from .deployment_config import evaluate_deployment

    return evaluate_deployment()
