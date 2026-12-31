"""Credentials, authorization scopes and the route-to-scope table of the fleet HTTP API.

Split out of ``api.py`` (roadmap step 4.1); the code is unchanged.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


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

def validate_credentials(credentials: Iterable[Any]) -> tuple[Credential, ...]:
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
    "post_robot_unavailable": (OPERATOR_SCOPE,),
    "post_robot_recover": (OPERATOR_SCOPE,),
    "post_reassignment_reconcile": (OPERATOR_SCOPE,),
    "post_recovery_policy": (OPERATOR_SCOPE,),
    "post_recovery_trigger": (OPERATOR_SCOPE,),
    "post_allocation_batch": (OPERATOR_SCOPE,),
    "post_allocation_optimize": (OPERATOR_SCOPE,),
    "post_allocation_benchmark": (OPERATOR_SCOPE,),
    "post_traffic_resolve": (OPERATOR_SCOPE,),
    "post_traffic_reservation": (OPERATOR_SCOPE,),
    "post_traffic_reservation_release": (OPERATOR_SCOPE,),
    "post_traffic_incident": (OPERATOR_SCOPE,),
    "post_traffic_policy": (OPERATOR_SCOPE,),
    "post_robot_health": (OPERATOR_SCOPE,),
    "post_health_maintenance": (OPERATOR_SCOPE,),
    "post_charging_station": (OPERATOR_SCOPE,),
    "post_charging_schedule": (OPERATOR_SCOPE,),
    "post_charging_estimate": (OPERATOR_SCOPE,),
    "post_charging_policy": (OPERATOR_SCOPE,),
    "get_audit": (OPERATOR_SCOPE,),
    "post_sim_control": (OPERATOR_SCOPE,),
    # ---- 3D fleet view (/v2) ----
    # Control plane: emergency stop, fleet size, simulation, plant model, scenarios,
    # maintenance, snapshots and the assistant (which can issue all of the above).
    # Same scope as post_sim_control; a robot gateway credential must never reach these.
    "post_v2_sim_reset": (OPERATOR_SCOPE,),
    "post_v2_benchmark_run": (OPERATOR_SCOPE,),
    "post_v2_benchmark_compare": (OPERATOR_SCOPE,),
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
    "post_v2_platform_session_start": (OPERATOR_SCOPE,),
    "post_v2_platform_session_stop": (OPERATOR_SCOPE,),
    "post_v2_platform_warehouse_register": (OPERATOR_SCOPE,),
    "post_v2_intelligence_allocate": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_intelligence_strategy": (OPERATOR_SCOPE,),
    "post_v2_intelligence_scenario_run": (OPERATOR_SCOPE,),
    "post_v2_fulfillment_order_create": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_fulfillment_order_cancel": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_fulfillment_order_retry": (WMS_SCOPE, OPERATOR_SCOPE),
    "post_v2_fulfillment_station_availability": (OPERATOR_SCOPE,),
    "post_v2_fulfillment_scenario_run": (OPERATOR_SCOPE,),
    "post_v2_ops_sla_policy": (OPERATOR_SCOPE,),
    "post_v2_ops_incidents_evaluate": (OPERATOR_SCOPE,),
    "post_v2_ops_incident_action": (OPERATOR_SCOPE,),
    "post_v2_ops_notification_ack": (OPERATOR_SCOPE,),
    "post_v2_predictive_forecasts_run": (OPERATOR_SCOPE,),
    "post_v2_predictive_anomalies_detect": (OPERATOR_SCOPE,),
    "post_v2_predictive_recommendations_generate": (OPERATOR_SCOPE,),
    "post_v2_predictive_recommendation_transition": (OPERATOR_SCOPE,),
}

# State-changing routes that deliberately need no scope: they only compute an answer.
# tests/test_v2_authorization.py fails if any other POST/DELETE route lacks a scope.
UNSCOPED_COMPUTE_ROUTES = frozenset({
    "post_v2_routing_compare",
    "post_v2_platform_sessions_compare",
    "post_v2_platform_layout_validate",
    "post_v2_intelligence_route_recommend",
    "post_v2_intelligence_assistant",
})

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
