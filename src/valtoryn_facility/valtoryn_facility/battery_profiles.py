"""Configurable robot battery profiles, CC/CV charging curves, and runtime estimators.

Extends ``battery_energy.py`` and ``charging_scheduler.py`` without duplicating
``BatteryMonitor`` or ``ChargingScheduler``. All calculations are deterministic
software models (not calibrated hardware BMS predictions).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


def _finite_range(value: float, name: str, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    num = float(value)
    if not math.isfinite(num) or not (lo <= num <= hi):
        raise ValueError(f"{name} must be in [{lo}, {hi}], got {value!r}")
    return num


@dataclass(frozen=True)
class RobotBatteryProfile:
    """Per-model battery capacity, discharge, and CC/CV charge curve parameters."""

    profile_id: str
    nominal_capacity_wh: float = 1200.0
    nominal_power_draw_w: float = 180.0
    loaded_power_multiplier: float = 1.35
    safety_reserve_soc: float = 0.12
    low_threshold_soc: float = 0.25
    critical_threshold_soc: float = 0.15
    nominal_charge_rate_per_s: float = 0.008  # 0.8%/s in sim-accelerated CC phase
    taper_start_soc: float = 0.80
    min_taper_factor: float = 0.20
    battery_health_soh: float = 1.0

    def __post_init__(self) -> None:
        if not self.profile_id:
            raise ValueError("profile_id must be non-empty")
        if not math.isfinite(self.nominal_capacity_wh) or self.nominal_capacity_wh <= 0.0:
            raise ValueError("nominal_capacity_wh must be > 0")
        if not math.isfinite(self.nominal_power_draw_w) or self.nominal_power_draw_w <= 0.0:
            raise ValueError("nominal_power_draw_w must be > 0")
        if not math.isfinite(self.loaded_power_multiplier) or self.loaded_power_multiplier < 1.0:
            raise ValueError("loaded_power_multiplier must be >= 1.0")
        _finite_range(self.safety_reserve_soc, "safety_reserve_soc", 0.0, 0.5)
        _finite_range(self.low_threshold_soc, "low_threshold_soc", 0.05, 0.9)
        _finite_range(self.critical_threshold_soc, "critical_threshold_soc", 0.01, 0.5)
        if not math.isfinite(self.nominal_charge_rate_per_s) or self.nominal_charge_rate_per_s <= 0.0:
            raise ValueError("nominal_charge_rate_per_s must be > 0")
        _finite_range(self.taper_start_soc, "taper_start_soc", 0.5, 1.0)
        _finite_range(self.min_taper_factor, "min_taper_factor", 0.05, 1.0)
        _finite_range(self.battery_health_soh, "battery_health_soh", 0.1, 1.0)

    @property
    def effective_capacity_wh(self) -> float:
        return self.nominal_capacity_wh * self.battery_health_soh

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["effective_capacity_wh"] = round(self.effective_capacity_wh, 2)
        return data


DEFAULT_BATTERY_PROFILES: dict[str, RobotBatteryProfile] = {
    "standard_amr": RobotBatteryProfile(
        profile_id="standard_amr",
        nominal_capacity_wh=1200.0,
        nominal_power_draw_w=180.0,
        loaded_power_multiplier=1.35,
        safety_reserve_soc=0.12,
    ),
    "heavy_deck_amr": RobotBatteryProfile(
        profile_id="heavy_deck_amr",
        nominal_capacity_wh=2400.0,
        nominal_power_draw_w=320.0,
        loaded_power_multiplier=1.55,
        safety_reserve_soc=0.15,
        nominal_charge_rate_per_s=0.006,
    ),
    "compact_runner": RobotBatteryProfile(
        profile_id="compact_runner",
        nominal_capacity_wh=700.0,
        nominal_power_draw_w=110.0,
        loaded_power_multiplier=1.25,
        safety_reserve_soc=0.10,
        nominal_charge_rate_per_s=0.012,
    ),
}


class BatteryProfileRegistry:
    """Maps robot IDs to per-model battery profiles with safe default fallback."""

    def __init__(self, profiles: dict[str, RobotBatteryProfile] | None = None) -> None:
        self._profiles: dict[str, RobotBatteryProfile] = dict(DEFAULT_BATTERY_PROFILES)
        if profiles:
            self._profiles.update(profiles)
        self._robot_map: dict[str, str] = {}

    def register(self, profile: RobotBatteryProfile) -> None:
        self._profiles[profile.profile_id] = profile

    def assign_robot(self, robot_id: str, profile_id: str) -> None:
        if profile_id not in self._profiles:
            raise KeyError(f"unknown battery profile {profile_id!r}")
        self._robot_map[robot_id] = profile_id

    def for_robot(self, robot_id: str) -> RobotBatteryProfile:
        pid = self._robot_map.get(robot_id, "standard_amr")
        return self._profiles[pid]

    def list_profiles(self) -> list[dict[str, Any]]:
        return [p.to_dict() for p in sorted(self._profiles.values(), key=lambda x: x.profile_id)]


def compute_cc_cv_charge_step(
    soc: float,
    dt_s: float,
    *,
    nominal_rate_per_s: float = 0.008,
    taper_start_soc: float = 0.80,
    min_taper_factor: float = 0.20,
    target_soc: float = 1.0,
) -> float:
    """Advance ``soc`` over ``dt_s`` using a deterministic CC/CV taper curve.

    - Below ``taper_start_soc``: constant-current at ``nominal_rate_per_s``.
    - At/above ``taper_start_soc``: linear taper down to ``min_taper_factor`` at 100%.
    - Never jumps instantaneously to 100% and strictly clamps to ``[0.0, target_soc]``.
    """
    cur = _finite_range(soc, "soc", 0.0, 1.0)
    target = _finite_range(target_soc, "target_soc", 0.0, 1.0)
    if dt_s <= 0.0 or cur >= target:
        return cur
    if cur < taper_start_soc:
        factor = 1.0
    else:
        span = max(1e-6, 1.0 - taper_start_soc)
        progress = min(1.0, max(0.0, (cur - taper_start_soc) / span))
        factor = 1.0 - progress * (1.0 - min_taper_factor)
    return min(target, cur + nominal_rate_per_s * factor * float(dt_s))


def estimate_charge_time_s(
    soc: float,
    target_soc: float = 1.0,
    *,
    nominal_rate_per_s: float = 0.008,
    taper_start_soc: float = 0.80,
    min_taper_factor: float = 0.20,
    step_s: float = 0.5,
) -> float:
    """Deterministically estimate seconds to charge from ``soc`` to ``target_soc``."""
    cur = _finite_range(soc, "soc", 0.0, 1.0)
    target = _finite_range(target_soc, "target_soc", 0.0, 1.0)
    if cur >= target:
        return 0.0
    elapsed = 0.0
    max_iters = 50_000
    for _ in range(max_iters):
        nxt = compute_cc_cv_charge_step(
            cur,
            step_s,
            nominal_rate_per_s=nominal_rate_per_s,
            taper_start_soc=taper_start_soc,
            min_taper_factor=min_taper_factor,
            target_soc=target,
        )
        elapsed += step_s
        if nxt >= target or nxt <= cur:
            break
        cur = nxt
    return round(elapsed, 2)


def estimate_remaining_runtime_s(
    soc: float,
    profile: RobotBatteryProfile,
    *,
    carrying: bool = False,
) -> float:
    """Estimate usable remaining runtime in seconds above ``safety_reserve_soc``."""
    cur = _finite_range(soc, "soc", 0.0, 1.0)
    usable_soc = max(0.0, cur - profile.safety_reserve_soc)
    usable_wh = usable_soc * profile.effective_capacity_wh
    draw_w = profile.nominal_power_draw_w * (profile.loaded_power_multiplier if carrying else 1.0)
    if draw_w <= 0.0:
        return 0.0
    return round((usable_wh / draw_w) * 3600.0, 2)


def evaluate_partial_charge_target(
    current_soc: float,
    required_soc: float,
    *,
    resume_soc: float = 0.80,
    min_buffer: float = 0.05,
) -> dict[str, Any]:
    """Compute an opportunity partial-charge target for an urgent mission."""
    cur = _finite_range(current_soc, "current_soc", 0.0, 1.0)
    req = _finite_range(required_soc, "required_soc", 0.0, 1.0)
    target = min(1.0, max(resume_soc, req + min_buffer))
    if cur >= req + min_buffer:
        return {
            "needs_charge": False,
            "current_soc": round(cur, 4),
            "target_soc": round(cur, 4),
            "reason": "sufficient energy for mission and buffer",
        }
    return {
        "needs_charge": True,
        "current_soc": round(cur, 4),
        "target_soc": round(target, 4),
        "reason": f"charge to {target:.0%} to cover required {req:.0%} plus {min_buffer:.0%} buffer",
    }
