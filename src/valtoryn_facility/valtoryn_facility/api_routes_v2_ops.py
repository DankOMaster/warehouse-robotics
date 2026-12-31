"""``/api/v1/v2/ops/*`` route helpers (split out of ``api_routes_v2.py``)."""
from __future__ import annotations

from typing import Any

from .api_common import ApiError, _float_value, _query_bool, _query_choice, _query_int
from .enterprise_ops import IncidentCategory, IncidentSeverity, IncidentStatus
from .ops_notifications import NotificationKind, NotificationSeverity
from .ops_service import (
    ensure_ops_manager,
    evaluate_ops_cycle,
    get_ops_overview,
    get_ops_sla,
    handle_incident_action,
    update_sla_policy,
)
from .sla_management import SlaPriority, SlaState

_INC_STATUSES = frozenset(s.value for s in IncidentStatus)
_INC_SEVERITIES = frozenset(s.value for s in IncidentSeverity)
_INC_CATEGORIES = frozenset(c.value for c in IncidentCategory)
_SLA_PRIORITIES = frozenset(p.value for p in SlaPriority)
_SLA_STATES = frozenset(s.value for s in SlaState)
_NOTIF_SEVERITIES = frozenset(s.value for s in NotificationSeverity)
_NOTIF_KINDS = frozenset(k.value for k in NotificationKind)


def _opt_float_query(query: dict[str, list[str]], name: str) -> float | None:
    raw = query.get(name, [""])[0].strip()
    if not raw:
        return None
    return _float_value(raw, name)


def _opt_bool_query(query: dict[str, list[str]], name: str) -> bool | None:
    raw = query.get(name, [""])[0].strip()
    if not raw:
        return None
    return _query_bool(query, name, default=False)


def get_v2_ops_overview(host: Any, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
    return get_ops_overview(
        host.service,
        severity=_query_choice(query, "severity", _INC_SEVERITIES),
        category=_query_choice(query, "category", _INC_CATEGORIES),
        robot_id=query.get("robot_id", [""])[0],
        order_id=query.get("order_id", [""])[0],
        zone=query.get("zone", [""])[0],
        from_t=_opt_float_query(query, "from_t"),
        to_t=_opt_float_query(query, "to_t"),
    )


def get_v2_ops_sla(host: Any, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
    return get_ops_sla(
        host.service,
        priority=_query_choice(query, "priority", _SLA_PRIORITIES),
        state=_query_choice(query, "state", _SLA_STATES),
        zone=query.get("zone", [""])[0],
        order_id=query.get("order_id", [""])[0],
        from_t=_opt_float_query(query, "from_t"),
        to_t=_opt_float_query(query, "to_t"),
        limit=_query_int(query, "limit", default=100, low=1, high=500),
    )


def post_v2_ops_sla_policy(host: Any, match: Any, body: dict[str, Any], query: Any) -> dict[str, Any]:
    return update_sla_policy(host.service, body)


def get_v2_ops_incidents(host: Any, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
    with host.service._lock:
        mgr = ensure_ops_manager(host.service)
        items = mgr.list_incidents(
            status=_query_choice(query, "status", _INC_STATUSES),
            severity=_query_choice(query, "severity", _INC_SEVERITIES),
            category=_query_choice(query, "category", _INC_CATEGORIES),
            robot_id=query.get("robot_id", [""])[0],
            order_id=query.get("order_id", [""])[0],
            zone=query.get("zone", [""])[0],
            from_t=_opt_float_query(query, "from_t"),
            to_t=_opt_float_query(query, "to_t"),
            limit=_query_int(query, "limit", default=100, low=1, high=500),
        )
    return {"incidents": items, "count": len(items)}


def get_v2_ops_incident(host: Any, match: Any, body: Any, query: Any) -> dict[str, Any]:
    iid = host._param(match, "incident_id")
    with host.service._lock:
        mgr = ensure_ops_manager(host.service)
        inc = mgr.get_incident(iid)
    if inc is None:
        raise ApiError(404, "NOT_FOUND", f"unknown incident {iid!r}")
    return {"incident": inc}


def post_v2_ops_incidents_evaluate(host: Any, match: Any, body: dict[str, Any], query: Any) -> dict[str, Any]:
    return evaluate_ops_cycle(host.service, body)


def post_v2_ops_incident_action(host: Any, match: Any, body: dict[str, Any], query: Any) -> dict[str, Any]:
    return handle_incident_action(host.service, host._param(match, "incident_id"), body)


def get_v2_ops_priorities(host: Any, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
    limit = _query_int(query, "limit", default=100, low=1, high=500)
    with host.service._lock:
        mgr = ensure_ops_manager(host.service)
        now = float(getattr(host.service.coordinator, "last_t", 0.0) or host.service._clock())
        mgr._sync_orders_and_downtime(now)
        ranked = mgr.prioritized_tasks(now)
    return {"tasks": ranked[:limit], "count": len(ranked)}


def get_v2_ops_notifications(host: Any, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
    with host.service._lock:
        mgr = ensure_ops_manager(host.service)
        items = mgr.notifications.list_notifications(
            severity=_query_choice(query, "severity", _NOTIF_SEVERITIES),
            kind=_query_choice(query, "kind", _NOTIF_KINDS),
            acknowledged=_opt_bool_query(query, "acknowledged"),
            from_t=_opt_float_query(query, "from_t"),
            to_t=_opt_float_query(query, "to_t"),
            limit=_query_int(query, "limit", default=100, low=1, high=500),
        )
        summary = mgr.notifications.summary()
    return {"notifications": items, "summary": summary}


def post_v2_ops_notification_ack(host: Any, match: Any, body: dict[str, Any], query: Any) -> dict[str, Any]:
    nid = host._param(match, "notification_id")
    operator = str(body.get("operator") or body.get("actor") or "operator")
    note = str(body.get("note", ""))
    with host.service._lock:
        mgr = ensure_ops_manager(host.service)
        now = float(getattr(host.service.coordinator, "last_t", 0.0) or host.service._clock())
        try:
            entry = mgr.notifications.acknowledge(nid, operator=operator, now=now, note=note)
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
    return {"notification": entry.to_dict()}
