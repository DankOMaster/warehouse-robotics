"""Thread-safe HTTP service helpers for battery monitoring and charging scheduling.

Kept separate from ``order_commands.py`` so every coordinator and API module
stays well within the repository module-size budget.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from .api_common import ApiError, _mutating
from .battery_profiles import (
    BatteryProfileRegistry,
    estimate_charge_time_s,
    estimate_remaining_runtime_s,
    evaluate_partial_charge_target,
)
from .charging_scheduler import QueuePolicy


def _ensure_profiles(service: Any) -> BatteryProfileRegistry:
    registry = getattr(service, "_battery_profiles", None)
    if registry is None:
        registry = BatteryProfileRegistry()
        service._battery_profiles = registry
    return registry


def get_charging_state(service: Any) -> dict[str, Any]:
    with service._lock:
        return service.coordinator.charging_snapshot(service.now())


@_mutating
def run_charging_schedule(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        t = service._time(body)
        res = service.coordinator.evaluate_charging_and_energy(t)
        service._persist()
        return {"result": res, "charging": service.coordinator.charging_snapshot(t)}


@_mutating
def charging_station_action(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    with service._lock:
        action = service._string(body, "action", required=True).lower()
        station_id = service._string(body, "station_id", required=True)
        t = service._time(body)
        try:
            if action == "register":
                node_id = service._string(body, "node_id", required=True)
                raw_rate = body.get("charge_rate")
                if raw_rate is not None and (isinstance(raw_rate, bool) or not isinstance(raw_rate, (int, float))):
                    raise ApiError(400, "INVALID_REQUEST", "'charge_rate' must be a number")
                rate = None if raw_rate is None else float(raw_rate)
                available = body.get("available", True)
                if not isinstance(available, bool):
                    raise ApiError(400, "INVALID_REQUEST", "'available' must be a boolean")
                res = service.coordinator.register_charging_station(
                    station_id, node_id, charge_rate=rate, available=available
                )
            elif action == "fail":
                reason = service._string(body, "reason", required=False) or "station fault"
                if station_id not in service.coordinator.charging_scheduler.stations:
                    raise ApiError(404, "NOT_FOUND", f"unknown charging station {station_id!r}")
                res = service.coordinator.fail_charging_station(station_id, t, reason=reason)
            elif action == "recover":
                if station_id not in service.coordinator.charging_scheduler.stations:
                    raise ApiError(404, "NOT_FOUND", f"unknown charging station {station_id!r}")
                res = service.coordinator.recover_charging_station(station_id, t)
            else:
                raise ApiError(400, "INVALID_REQUEST", "'action' must be 'register', 'fail', or 'recover'")
        except KeyError as exc:
            raise ApiError(404, "NOT_FOUND", str(exc)) from exc
        except (TypeError, ValueError) as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
        service._persist()
        return {"result": res, "charging": service.coordinator.charging_snapshot(t)}


def list_battery_profiles(service: Any) -> dict[str, Any]:
    """Return all registered robot battery profiles."""
    with service._lock:
        return {"profiles": _ensure_profiles(service).list_profiles()}


def estimate_energy_request(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    """Estimate CC/CV charge duration, runtime, and partial-charge target."""
    with service._lock:
        robot_id = str(body.get("robot_id", "")).strip()
        if not robot_id or robot_id not in service.coordinator.robots:
            raise ApiError(404, "ROBOT_NOT_FOUND", f"unknown robot {robot_id!r}")
        profile = _ensure_profiles(service).for_robot(robot_id)
        soc = float(body.get("soc", service.coordinator.robots[robot_id].battery))
        target_soc = float(body.get("target_soc", 1.0))
        required_soc = float(body.get("required_soc", profile.safety_reserve_soc + 0.15))
        carrying = bool(body.get("carrying", False))
        try:
            eta_s = estimate_charge_time_s(
                soc,
                target_soc,
                nominal_rate_per_s=profile.nominal_charge_rate_per_s,
                taper_start_soc=profile.taper_start_soc,
                min_taper_factor=profile.min_taper_factor,
            )
            runtime_s = estimate_remaining_runtime_s(soc, profile, carrying=carrying)
            partial = evaluate_partial_charge_target(soc, required_soc)
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
        return {
            "robot_id": robot_id,
            "profile": profile.profile_id,
            "soc": round(soc, 4),
            "remaining_runtime_s": runtime_s,
            "estimated_charge_time_s": eta_s,
            "partial_charge": partial,
            "evidence": "software_model",
        }


@_mutating
def update_charging_policy(service: Any, body: dict[str, Any]) -> dict[str, Any]:
    """Update charging queue policy and starvation age threshold."""
    with service._lock:
        sched = service.coordinator.charging_scheduler
        cfg = sched.config
        raw_policy = body.get("queue_policy", cfg.queue_policy)
        try:
            q_policy = QueuePolicy(str(raw_policy).lower())
        except ValueError as exc:
            raise ApiError(400, "INVALID_REQUEST", f"invalid queue_policy: {raw_policy!r}") from exc
        starvation_age = float(body.get("starvation_age_s", cfg.starvation_age_s))
        if starvation_age < 0.0:
            raise ApiError(400, "INVALID_REQUEST", "'starvation_age_s' must be >= 0")
        sched.config = replace(cfg, queue_policy=q_policy.value, starvation_age_s=starvation_age)
        service._persist()
        return {
            "queue_policy": sched.config.queue_policy,
            "starvation_age_s": sched.config.starvation_age_s,
            "updated": True,
        }
