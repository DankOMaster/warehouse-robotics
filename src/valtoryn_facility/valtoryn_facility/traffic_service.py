"""Service facade for traffic reservations, incidents, and right-of-way policy APIs.

Reuses ``OrderService._lock`` and ``FleetCoordinator.traffic_manager`` without
duplicating reservation or deadlock state.
"""
from __future__ import annotations

from typing import Any

from .api_common import ApiError
from .traffic_policies import RightOfWayPolicy, TrafficIncidentRegistry
from .traffic_recovery import TrafficPolicyConfig


def _ensure_incidents(service: Any) -> TrafficIncidentRegistry:
    reg = getattr(service, "_traffic_incidents", None)
    if reg is None:
        reg = TrafficIncidentRegistry()
        service._traffic_incidents = reg
    return reg


def request_reservation(service: Any, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    with service._lock:
        robot_id = str(body.get("robot_id", "")).strip()
        resource_id = str(body.get("resource_id", "")).strip()
        if not robot_id or robot_id not in service.coordinator.robots:
            raise ApiError(404, "ROBOT_NOT_FOUND", f"unknown robot {robot_id!r}")
        if not resource_id:
            raise ApiError(400, "INVALID_REQUEST", "'resource_id' is required")
        try:
            start_t = float(body.get("start_t", service._time(body)))
            end_t = float(body["end_t"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", "numeric 'end_t' (> 'start_t') is required") from exc
        if end_t <= start_t:
            raise ApiError(400, "INVALID_REQUEST", "'end_t' must be > 'start_t'")
        res_mgr = service.coordinator.traffic_manager.reservations
        res = res_mgr.reserve(
            robot_id,
            resource_id,
            start_t,
            end_t,
            is_edge=bool(body.get("is_edge", False)),
            order_id=str(body.get("order_id", "")),
            priority=int(body.get("priority", 0)),
            direction=str(body.get("direction", "")),
            idempotency_key=str(body.get("idempotency_key", "")),
        )
        if res is None:
            queued = res_mgr.enqueue_request(
                robot_id,
                resource_id,
                priority=int(body.get("priority", 0)),
                requested_at=start_t,
                order_id=str(body.get("order_id", "")),
            )
            return 409, {"granted": False, "queued": queued}
        return 201, {"granted": True, "reservation": res.to_dict()}


def release_reservation(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        robot_id = str(body.get("robot_id", "")).strip()
        resource_id = str(body.get("resource_id", "")).strip()
        if not robot_id or not resource_id:
            raise ApiError(400, "INVALID_REQUEST", "'robot_id' and 'resource_id' are required")
        expected_gen = body.get("expected_generation")
        gen_val = None if expected_gen is None else int(expected_gen)
        try:
            count = service.coordinator.traffic_manager.reservations.safe_release(
                robot_id,
                resource_id,
                expected_generation=gen_val,
                reason=str(body.get("reason", "api release")),
            )
        except ValueError as exc:
            raise ApiError(409, "STALE_GENERATION", str(exc)) from exc
        return {"released": count, "robot_id": robot_id, "resource_id": resource_id}


def get_traffic_incidents(service: Any) -> dict[str, Any]:
    with service._lock:
        now = service._time({})
        return _ensure_incidents(service).snapshot(now)


def post_traffic_incident(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        reg = _ensure_incidents(service)
        now = service._time(body)
        resolve_id = str(body.get("resolve_incident_id", "")).strip()
        if resolve_id:
            inc = reg.resolve(resolve_id)
            if inc is None:
                raise ApiError(404, "INCIDENT_NOT_FOUND", f"unknown incident {resolve_id!r}")
            return {"resolved": True, "incident": inc.to_dict()}
        resource_id = str(body.get("resource_id", "")).strip()
        if not resource_id:
            raise ApiError(400, "INVALID_REQUEST", "'resource_id' is required")
        expires_at = body.get("expires_at")
        inc = reg.report(
            resource_id,
            resource_kind=str(body.get("resource_kind", "edge")),
            severity=str(body.get("severity", "blocking")),
            reason=str(body.get("reason", "temporary obstacle")),
            now=now,
            expires_at=None if expires_at is None else float(expires_at),
            cost_penalty=float(body.get("cost_penalty", 10.0)),
        )
        return {"incident": inc.to_dict(), "created": True}


def update_traffic_policy(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        tm = service.coordinator.traffic_manager
        merged = {**tm.policy.to_dict(), **body}
        try:
            cfg = TrafficPolicyConfig.from_dict(merged)
        except (TypeError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", f"invalid traffic policy: {exc}") from exc
        tm.set_policy(cfg)
        raw_row = body.get("right_of_way_policy")
        row_policy = RightOfWayPolicy.AGING
        if raw_row is not None:
            try:
                row_policy = RightOfWayPolicy(str(raw_row).upper())
            except ValueError as exc:
                raise ApiError(400, "INVALID_REQUEST", f"invalid right_of_way_policy: {raw_row!r}") from exc
            service._right_of_way_policy = row_policy
        else:
            row_policy = getattr(service, "_right_of_way_policy", RightOfWayPolicy.AGING)
        return {
            "policy": cfg.to_dict(),
            "right_of_way_policy": row_policy.value,
            "updated": True,
        }
