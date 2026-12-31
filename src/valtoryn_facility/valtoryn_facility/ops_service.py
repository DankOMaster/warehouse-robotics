"""Service-level facade for enterprise SLA, incident ops, and notifications."""
from __future__ import annotations

from typing import Any

from .api_common import ApiError
from .enterprise_ops import EnterpriseOpsManager, IncidentStatus


def ensure_ops_manager(service: Any) -> EnterpriseOpsManager:
    """Lazily attach an ``EnterpriseOpsManager`` to an ``OrderService``."""
    mgr = getattr(service, "_ops_manager", None)
    if mgr is None:
        mgr = EnterpriseOpsManager(service)
        service._ops_manager = mgr
    return mgr


def _ops_now(service: Any, body: dict[str, Any] | None = None) -> float:
    if body is not None and "time" in body:
        return float(service._time(body))
    coord = service.coordinator
    return float(getattr(coord, "last_t", 0.0) or service._clock())


def get_ops_overview(
    service: Any,
    *,
    severity: str = "",
    category: str = "",
    robot_id: str = "",
    order_id: str = "",
    zone: str = "",
    from_t: float | None = None,
    to_t: float | None = None,
) -> dict[str, Any]:
    with service._lock:
        mgr = ensure_ops_manager(service)
        return mgr.overview(
            _ops_now(service),
            severity=severity,
            category=category,
            robot_id=robot_id,
            order_id=order_id,
            zone=zone,
            from_t=from_t,
            to_t=to_t,
        )


def get_ops_sla(
    service: Any,
    *,
    priority: str = "",
    state: str = "",
    zone: str = "",
    order_id: str = "",
    from_t: float | None = None,
    to_t: float | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    with service._lock:
        mgr = ensure_ops_manager(service)
        mgr._sync_orders_and_downtime(_ops_now(service))
        return mgr.sla.snapshot(
            priority=priority,
            state=state,
            zone=zone,
            order_id=order_id,
            from_t=from_t,
            to_t=to_t,
            limit=limit,
        )


def update_sla_policy(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        mgr = ensure_ops_manager(service)
        prio = body.get("priority")
        if not prio:
            raise ApiError(400, "INVALID_REQUEST", "'priority' is required")
        try:
            updated = mgr.sla.update_policy(
                str(prio),
                body,
                updated_by=str(body.get("updated_by", "operator")),
                now=_ops_now(service, body),
            )
        except (TypeError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
        return {"policy": updated.to_dict(), "updated": True}


def evaluate_ops_cycle(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        mgr = ensure_ops_manager(service)
        return mgr.run_cycle(_ops_now(service, body))


def handle_incident_action(service: Any, incident_id: str, body: dict[str, Any]) -> dict[str, Any]:
    action = str(body.get("action", "")).strip().lower()
    actor = str(body.get("actor") or body.get("operator") or "operator")
    note = str(body.get("note", ""))
    with service._lock:
        mgr = ensure_ops_manager(service)
        now = _ops_now(service, body)
        try:
            if action == "acknowledge":
                inc = mgr.acknowledge_incident(incident_id, operator=actor, now=now, note=note)
            elif action == "assign":
                assignee = str(body.get("assignee", "")).strip()
                if not assignee:
                    raise ApiError(400, "INVALID_REQUEST", "'assignee' is required")
                inc = mgr.assign_incident(incident_id, assignee, now=now, actor=actor)
            elif action == "note":
                if not note.strip():
                    raise ApiError(400, "INVALID_REQUEST", "'note' is required")
                inc = mgr.add_incident_note(incident_id, note, actor=actor, now=now)
            elif action == "resolve":
                inc = mgr.transition_incident(incident_id, IncidentStatus.RESOLVED, now=now, note=note, actor=actor)
            elif action == "escalate":
                inc = mgr.escalate_incident(incident_id, reason=note or "operator escalation", now=now, actor=actor)
            elif action == "investigate":
                inc = mgr.transition_incident(incident_id, IncidentStatus.INVESTIGATING, now=now, note=note, actor=actor)
            elif action == "retry_recovery":
                existing = mgr.get_incident(incident_id)
                if existing is None:
                    raise KeyError(f"unknown incident {incident_id!r}")
                raw = mgr._by_id[incident_id]
                raw.next_retry_at = now
                if raw.status is IncidentStatus.ESCALATED:
                    raw.status = IncidentStatus.INVESTIGATING
                    raw.attempts = min(raw.attempts, max(0, raw.max_attempts - 1))
                mgr.resolve_incidents(now)
                inc = raw
            else:
                raise ApiError(400, "INVALID_REQUEST", f"unknown incident action {action!r}")
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
        return {"incident": inc.to_dict()}
