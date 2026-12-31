"""HTTP route mixin for predictive warehouse intelligence under ``/api/v1/v2/predictive/*``."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .api_common import ApiError, _float_value, _query_choice, _query_int
from .predictive_pipeline import ANOMALY_METRICS, FORECAST_METRICS
from .predictive_recommendations import ALLOWED_TRANSITIONS, RECOMMENDATION_CATEGORIES
from .predictive_service import (
    PredictiveIntelligenceManager,
    ensure_predictive_manager,
    multi_warehouse_intelligence,
)

if TYPE_CHECKING:
    from .api_handler_base import FleetApiHandlerBase as _Host
else:
    _Host = object

_HORIZONS = frozenset({"short_term", "daily", "weekly"})
_SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})
_REC_STATUSES = frozenset(ALLOWED_TRANSITIONS.keys())
_REC_CATEGORIES = frozenset(RECOMMENDATION_CATEGORIES)
_FORECAST_METRICS = frozenset(FORECAST_METRICS)
_ANOMALY_METRICS = frozenset(ANOMALY_METRICS)


def _opt_float(query: dict[str, list[str]], name: str) -> float | None:
    raw = query.get(name, [""])[0].strip()
    return None if not raw else _float_value(raw, name)


def _resolve_manager(host: Any, warehouse_id: str | None) -> tuple[str, PredictiveIntelligenceManager]:
    twin = getattr(host.service, "_twin", None)
    if twin is None and hasattr(host.service, "twin"):
        twin = host.service.twin
    platform = getattr(twin, "platform", None) if twin is not None else None
    default_wid = str(getattr(platform, "warehouse_id", "site_primary"))
    wid = (warehouse_id or "").strip() or default_wid
    if platform is not None and wid != default_wid:
        try:
            svc = platform.registry.get_service(wid)
        except KeyError as exc:
            raise ApiError(404, "WAREHOUSE_NOT_FOUND", f"unknown warehouse {wid!r}") from exc
        return wid, ensure_predictive_manager(svc, warehouse_id=wid)
    return default_wid, ensure_predictive_manager(host.service, warehouse_id=default_wid)


def _query_wid(query: dict[str, list[str]]) -> str:
    return query.get("warehouse_id", [""])[0].strip()


def _body_dict(body: Any) -> dict[str, Any]:
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise ApiError(400, "INVALID_REQUEST", "request body must be a JSON object")
    return body


def _query_upper_choice(query: dict[str, list[str]], name: str, allowed: frozenset[str]) -> str:
    raw = query.get(name, [""])[0].strip().upper()
    if not raw:
        return ""
    if raw not in allowed:
        raise ApiError(400, "INVALID_REQUEST", f"invalid {name} {raw!r}; expected one of {sorted(allowed)}")
    return raw


class V2PredictiveRoutesMixin(_Host):
    """Predictive forecasting, capacity, bottleneck, anomaly, and recommendation routes."""

    def get_v2_predictive_overview(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        _wid, mgr = _resolve_manager(self, _query_wid(query))
        horizon = _query_choice(query, "horizon", _HORIZONS) or "daily"
        category = _query_choice(query, "category", _REC_CATEGORIES)
        severity = _query_upper_choice(query, "severity", _SEVERITIES)
        robot_id = query.get("robot_id", [""])[0].strip()
        from_t = _opt_float(query, "from_t")
        to_t = _opt_float(query, "to_t")
        try:
            return mgr.overview(
                horizon=horizon,
                category=category,
                severity=severity,
                robot_id=robot_id,
                from_t=from_t,
                to_t=to_t,
            )
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    def get_v2_predictive_forecasts(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        wid, mgr = _resolve_manager(self, _query_wid(query))
        metric = _query_choice(query, "metric", _FORECAST_METRICS)
        horizon = _query_choice(query, "horizon", _HORIZONS)
        limit = _query_int(query, "limit", default=50, low=1, high=500)
        offset = _query_int(query, "offset", default=0, low=0, high=10000)
        items = mgr.store.list_forecasts(wid, metric=metric, horizon=horizon, limit=limit, offset=offset)
        return {"warehouse_id": wid, "count": len(items), "limit": limit, "offset": offset, "forecasts": items}

    def post_v2_predictive_forecasts_run(self, _match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        data = _body_dict(body)
        wid, mgr = _resolve_manager(self, str(data.get("warehouse_id") or _query_wid(query)))
        horizon = str(data.get("horizon") or "daily").strip()
        if horizon not in _HORIZONS:
            raise ApiError(400, "INVALID_REQUEST", f"invalid horizon {horizon!r}")
        raw_metrics = data.get("metrics")
        metrics: list[str] | None = None
        if raw_metrics is not None:
            if not isinstance(raw_metrics, list) or not all(isinstance(m, str) for m in raw_metrics):
                raise ApiError(400, "INVALID_REQUEST", "'metrics' must be a list of strings")
            bad = [m for m in raw_metrics if m not in _FORECAST_METRICS]
            if bad:
                raise ApiError(400, "INVALID_REQUEST", f"unknown forecast metric(s): {bad}")
            metrics = list(raw_metrics)
        include_features = bool(data.get("include_features", False))
        try:
            forecasts = mgr.run_forecasts(horizon=horizon, metrics=metrics, include_features=include_features)
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
        return {"warehouse_id": wid, "horizon": horizon, "count": len(forecasts), "forecasts": forecasts}

    def get_v2_predictive_capacity(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        _wid, mgr = _resolve_manager(self, _query_wid(query))
        horizon = _query_choice(query, "horizon", _HORIZONS) or "daily"
        op_hours = _opt_float(query, "operating_hours")
        if op_hours is not None and op_hours <= 0.0:
            raise ApiError(400, "INVALID_REQUEST", "operating_hours must be positive")
        return mgr.capacity_plan(horizon=horizon, operating_hours=op_hours)

    def get_v2_predictive_bottlenecks(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        wid, mgr = _resolve_manager(self, _query_wid(query))
        horizon = _query_choice(query, "horizon", _HORIZONS) or "daily"
        severity = _query_upper_choice(query, "severity", _SEVERITIES)
        limit = _query_int(query, "limit", default=50, low=1, high=200)
        items = mgr.bottlenecks(severity=severity, horizon=horizon, limit=limit)
        return {"warehouse_id": wid, "horizon": horizon, "count": len(items), "bottlenecks": items}

    def get_v2_predictive_anomalies(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        wid, mgr = _resolve_manager(self, _query_wid(query))
        metric = _query_choice(query, "metric", _ANOMALY_METRICS)
        severity = _query_upper_choice(query, "severity", _SEVERITIES)
        robot_id = query.get("robot_id", [""])[0].strip()
        from_t = _opt_float(query, "from_t")
        to_t = _opt_float(query, "to_t")
        limit = _query_int(query, "limit", default=50, low=1, high=500)
        offset = _query_int(query, "offset", default=0, low=0, high=10000)
        items = mgr.store.list_anomalies(
            wid,
            metric=metric,
            severity=severity,
            robot_id=robot_id,
            from_t=from_t,
            to_t=to_t,
            limit=limit,
            offset=offset,
        )
        return {"warehouse_id": wid, "count": len(items), "limit": limit, "offset": offset, "anomalies": items}

    def post_v2_predictive_anomalies_detect(self, _match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        data = _body_dict(body)
        wid, mgr = _resolve_manager(self, str(data.get("warehouse_id") or _query_wid(query)))
        robot_id = str(data.get("robot_id") or "").strip()
        task_id = str(data.get("task_id") or "").strip()
        found = mgr.detect_anomalies(robot_id=robot_id, task_id=task_id)
        return {"warehouse_id": wid, "count": len(found), "anomalies": found}

    def get_v2_predictive_recommendations(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        wid, mgr = _resolve_manager(self, _query_wid(query))
        category = _query_choice(query, "category", _REC_CATEGORIES)
        priority = _query_upper_choice(query, "priority", _SEVERITIES)
        status = _query_upper_choice(query, "status", _REC_STATUSES)
        limit = _query_int(query, "limit", default=50, low=1, high=500)
        offset = _query_int(query, "offset", default=0, low=0, high=10000)
        items = mgr.store.list_recommendations(
            wid,
            category=category,
            priority=priority,
            status=status,
            limit=limit,
            offset=offset,
        )
        return {"warehouse_id": wid, "count": len(items), "limit": limit, "offset": offset, "recommendations": items}

    def post_v2_predictive_recommendations_generate(self, _match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        data = _body_dict(body)
        wid, mgr = _resolve_manager(self, str(data.get("warehouse_id") or _query_wid(query)))
        horizon = str(data.get("horizon") or "daily").strip()
        if horizon not in _HORIZONS:
            raise ApiError(400, "INVALID_REQUEST", f"invalid horizon {horizon!r}")
        created = mgr.refresh_recommendations(horizon=horizon)
        return {"warehouse_id": wid, "horizon": horizon, "count": len(created), "recommendations": created}

    def post_v2_predictive_recommendation_transition(self, match: Any, body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        data = _body_dict(body)
        wid, mgr = _resolve_manager(self, str(data.get("warehouse_id") or _query_wid(query)))
        rec_id = str(match.group("rec_id"))
        target_status = str(data.get("status") or "").strip().upper()
        if not target_status:
            raise ApiError(400, "INVALID_REQUEST", "'status' is required")
        actor = str(data.get("actor") or "operator").strip()
        note = str(data.get("note") or "")
        try:
            rec = mgr.transition(rec_id, target_status, actor=actor, note=note)
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except ValueError as exc:
            raise ApiError(409, "INVALID_TRANSITION", str(exc)) from exc
        return {"warehouse_id": wid, "recommendation": rec}

    def get_v2_predictive_evaluations(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        wid, mgr = _resolve_manager(self, _query_wid(query))
        metric = _query_choice(query, "metric", _FORECAST_METRICS)
        horizon = _query_choice(query, "horizon", _HORIZONS)
        limit = _query_int(query, "limit", default=50, low=1, high=500)
        offset = _query_int(query, "offset", default=0, low=0, high=10000)
        items = mgr.store.list_evaluations(wid, metric=metric, horizon=horizon, limit=limit, offset=offset)
        return {"warehouse_id": wid, "count": len(items), "limit": limit, "offset": offset, "evaluations": items}

    def get_v2_predictive_warehouses_compare(self, _match: Any, _body: Any, query: dict[str, list[str]]) -> dict[str, Any]:
        horizon = _query_choice(query, "horizon", _HORIZONS) or "daily"
        return multi_warehouse_intelligence(self.service.twin.platform.registry, horizon=horizon)
