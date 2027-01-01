"""Battery state monitoring and deterministic predictive energy estimation.

Reuses existing ``FacilityMap`` geometry/speed limits and ``RobotState.battery``
rather than creating a parallel telemetry daemon. Missing, stale, or invalid
battery measurements are represented explicitly without fabricating healthy
values. All models here are deterministic software estimates and are not
calibrated hardware BMS predictions.
"""
from __future__ import annotations

import enum
import math
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping

from .facility_model import FacilityMap, Route


class BatteryChargeState(str, enum.Enum):
    """Normalized charging/battery lifecycle state for one robot."""

    IDLE = "IDLE"
    CHARGING = "CHARGING"
    DISCHARGING = "DISCHARGING"
    LOW_BATTERY = "LOW_BATTERY"
    CRITICAL_BATTERY = "CRITICAL_BATTERY"
    FULLY_CHARGED = "FULLY_CHARGED"
    UNKNOWN = "UNKNOWN"


def _finite_float(value: Any, name: str, *, lo: float | None = None, hi: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name!r} must be a finite number, got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{name!r} must be finite, got {value!r}")
    if lo is not None and num < lo:
        raise ValueError(f"{name!r} must be >= {lo}, got {num}")
    if hi is not None and num > hi:
        raise ValueError(f"{name!r} must be <= {hi}, got {num}")
    return num


@dataclass(frozen=True)
class BatteryConfig:
    """Configurable thresholds and deterministic energy model parameters."""

    low_threshold: float = 0.30
    critical_threshold: float = 0.15
    charge_resume: float = 0.80
    full_threshold: float = 0.98
    emergency_reserve: float = 0.10
    battery_range_m: float = 400.0
    loaded_factor: float = 1.35
    idle_drain_per_s: float = 0.0
    task_overhead_soc: float = 0.01
    stale_after_s: float = 60.0
    avoid_cycle_margin: float = 0.05
    enforce_energy_checks: bool = False
    allow_emergency_reassignment: bool = True

    def __post_init__(self) -> None:
        _finite_float(self.critical_threshold, "critical_threshold", lo=0.0, hi=1.0)
        _finite_float(self.low_threshold, "low_threshold", lo=0.0, hi=1.0)
        _finite_float(self.charge_resume, "charge_resume", lo=0.0, hi=1.0)
        _finite_float(self.full_threshold, "full_threshold", lo=0.0, hi=1.0)
        _finite_float(self.emergency_reserve, "emergency_reserve", lo=0.0, hi=0.9)
        _finite_float(self.battery_range_m, "battery_range_m", lo=1.0)
        _finite_float(self.loaded_factor, "loaded_factor", lo=1.0)
        _finite_float(self.idle_drain_per_s, "idle_drain_per_s", lo=0.0)
        _finite_float(self.task_overhead_soc, "task_overhead_soc", lo=0.0, hi=0.5)
        _finite_float(self.stale_after_s, "stale_after_s", lo=0.0)
        _finite_float(self.avoid_cycle_margin, "avoid_cycle_margin", lo=0.0, hi=0.5)
        if not (self.critical_threshold <= self.low_threshold <= self.charge_resume <= self.full_threshold):
            raise ValueError(
                "thresholds must satisfy critical_threshold <= low_threshold <= charge_resume <= full_threshold"
            )

    @property
    def energy_per_m_empty(self) -> float:
        return 1.0 / self.battery_range_m

    @property
    def energy_per_m_loaded(self) -> float:
        return self.energy_per_m_empty * self.loaded_factor

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> BatteryConfig:
        if not data:
            return cls()
        known = {f.name: data[f.name] for f in cls.__dataclass_fields__.values() if f.name in data}
        return cls(**known)


@dataclass
class RobotBatteryRecord:
    """Tracked battery state, consumption totals, and data-quality flags."""

    robot_id: str
    soc: float | None = None
    soh_pct: float | None = None
    charge_state: BatteryChargeState = BatteryChargeState.UNKNOWN
    energy_consumed_soc: float = 0.0
    energy_charged_soc: float = 0.0
    last_updated: float | None = None
    stale: bool = False
    valid: bool = True
    eta_full_s: float | None = None
    last_error: str = ""

    def to_dict(self, *, now: float | None = None, stale_after_s: float = 60.0) -> dict[str, Any]:
        age = None if (now is None or self.last_updated is None) else round(max(0.0, now - self.last_updated), 3)
        is_stale = self.stale or (age is not None and stale_after_s > 0.0 and age > stale_after_s)
        return {
            "robot_id": self.robot_id,
            "soc": None if self.soc is None else round(self.soc, 4),
            "battery_pct": None if self.soc is None else round(self.soc * 100.0, 1),
            "soh_pct": None if self.soh_pct is None else round(self.soh_pct, 1),
            "charge_state": BatteryChargeState.UNKNOWN.value if (not self.valid or self.soc is None) else self.charge_state.value,
            "energy_consumed_soc": round(self.energy_consumed_soc, 4),
            "energy_charged_soc": round(self.energy_charged_soc, 4),
            "last_updated": None if self.last_updated is None else round(self.last_updated, 3),
            "age_s": age,
            "stale": is_stale,
            "valid": self.valid,
            "eta_full_s": None if self.eta_full_s is None else round(self.eta_full_s, 1),
            "last_error": self.last_error,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RobotBatteryRecord:
        raw_state = str(data.get("charge_state", BatteryChargeState.UNKNOWN.value))
        try:
            state = BatteryChargeState(raw_state)
        except ValueError:
            state = BatteryChargeState.UNKNOWN
        soc_val = data.get("soc")
        soh_val = data.get("soh_pct")
        return cls(
            robot_id=str(data["robot_id"]),
            soc=None if soc_val is None else float(soc_val),
            soh_pct=None if soh_val is None else float(soh_val),
            charge_state=state,
            energy_consumed_soc=float(data.get("energy_consumed_soc", 0.0)),
            energy_charged_soc=float(data.get("energy_charged_soc", 0.0)),
            last_updated=None if data.get("last_updated") is None else float(data["last_updated"]),
            stale=bool(data.get("stale", False)),
            valid=bool(data.get("valid", True)),
            eta_full_s=None if data.get("eta_full_s") is None else float(data["eta_full_s"]),
            last_error=str(data.get("last_error", "")),
        )


@dataclass(frozen=True)
class EnergyEstimate:
    """Deterministic feasibility and energy breakdown for a planned route/task."""

    sufficient: bool
    current_soc: float | None
    transit_energy: float
    task_energy: float
    charger_return_energy: float
    reserve_soc: float
    required_soc: float
    projected_after_task_soc: float | None
    nearest_charger_node: str | None
    estimated_duration_s: float
    reason: str
    simulated_model: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "sufficient": self.sufficient,
            "current_soc": None if self.current_soc is None else round(self.current_soc, 4),
            "transit_energy": round(self.transit_energy, 4),
            "task_energy": round(self.task_energy, 4),
            "charger_return_energy": round(self.charger_return_energy, 4),
            "reserve_soc": round(self.reserve_soc, 4),
            "required_soc": round(self.required_soc, 4),
            "projected_after_task_soc": (
                None if self.projected_after_task_soc is None else round(self.projected_after_task_soc, 4)
            ),
            "nearest_charger_node": self.nearest_charger_node,
            "estimated_duration_s": round(self.estimated_duration_s, 2),
            "reason": self.reason,
            "simulated_model": self.simulated_model,
        }


def classify_charge_state(
    soc: float | None,
    config: BatteryConfig,
    *,
    charging: bool = False,
    discharging: bool = False,
    valid: bool = True,
) -> BatteryChargeState:
    """Determine normalized ``BatteryChargeState`` from SoC and activity flags."""
    if not valid or soc is None or not math.isfinite(soc):
        return BatteryChargeState.UNKNOWN
    if soc <= config.critical_threshold:
        return BatteryChargeState.CHARGING if charging else BatteryChargeState.CRITICAL_BATTERY
    if charging:
        return BatteryChargeState.FULLY_CHARGED if soc >= config.full_threshold else BatteryChargeState.CHARGING
    if soc < config.low_threshold:
        return BatteryChargeState.LOW_BATTERY
    if soc >= config.full_threshold and not discharging:
        return BatteryChargeState.FULLY_CHARGED
    if discharging:
        return BatteryChargeState.DISCHARGING
    return BatteryChargeState.IDLE


def estimate_energy_for_route(
    current_soc: float | None,
    facility: FacilityMap,
    *,
    route_to_pickup: Route | None = None,
    route_to_dropoff: Route | None = None,
    remaining_route: Route | None = None,
    end_node: str | None = None,
    charger_nodes: Iterable[str] = (),
    config: BatteryConfig | None = None,
    carrying: bool = False,
    include_task_overhead: bool = True,
) -> EnergyEstimate:
    """Estimate whether ``current_soc`` covers transit, task, charger return, and reserve."""
    cfg = config or BatteryConfig()
    if current_soc is None or not isinstance(current_soc, (int, float)) or isinstance(current_soc, bool) or not math.isfinite(current_soc):
        return EnergyEstimate(
            sufficient=False,
            current_soc=None,
            transit_energy=0.0,
            task_energy=0.0,
            charger_return_energy=0.0,
            reserve_soc=cfg.emergency_reserve,
            required_soc=cfg.emergency_reserve,
            projected_after_task_soc=None,
            nearest_charger_node=None,
            estimated_duration_s=0.0,
            reason="missing_or_invalid_battery_data",
        )
    soc = max(0.0, min(1.0, float(current_soc)))
    transit_dist = 0.0
    task_dist = 0.0
    duration_s = 0.0
    final_node = end_node

    if remaining_route is not None:
        rate = cfg.energy_per_m_loaded if carrying else cfg.energy_per_m_empty
        task_dist = remaining_route.length
        duration_s = remaining_route.duration
        final_node = final_node or (remaining_route.node_ids[-1] if remaining_route.node_ids else None)
        task_energy = task_dist * rate + (cfg.task_overhead_soc if include_task_overhead and task_dist > 0 else 0.0)
        transit_energy = 0.0
    else:
        if route_to_pickup is not None:
            transit_dist = route_to_pickup.length
            duration_s += route_to_pickup.duration
            final_node = final_node or (route_to_pickup.node_ids[-1] if route_to_pickup.node_ids else None)
        if route_to_dropoff is not None:
            task_dist = route_to_dropoff.length
            duration_s += route_to_dropoff.duration
            final_node = route_to_dropoff.node_ids[-1] if route_to_dropoff.node_ids else final_node
        transit_energy = transit_dist * cfg.energy_per_m_empty
        task_energy = task_dist * cfg.energy_per_m_loaded + (
            cfg.task_overhead_soc if include_task_overhead and task_dist > 0 else 0.0
        )

    idle_energy = duration_s * cfg.idle_drain_per_s
    task_energy += idle_energy

    best_charger: str | None = None
    best_return_energy = 0.0
    chargers = [n for n in charger_nodes if n in facility.nodes]
    if final_node is not None and final_node in facility.nodes and chargers:
        best_dist: float | None = None
        for ch_node in chargers:
            path = facility.shortest_path(final_node, ch_node)
            if path is None:
                continue
            if best_dist is None or path.length < best_dist:
                best_dist = path.length
                best_charger = ch_node
        if best_dist is not None:
            best_return_energy = best_dist * cfg.energy_per_m_empty
        else:
            return EnergyEstimate(
                sufficient=False,
                current_soc=soc,
                transit_energy=transit_energy,
                task_energy=task_energy,
                charger_return_energy=0.0,
                reserve_soc=cfg.emergency_reserve,
                required_soc=transit_energy + task_energy + cfg.emergency_reserve,
                projected_after_task_soc=soc - transit_energy - task_energy,
                nearest_charger_node=None,
                estimated_duration_s=duration_s,
                reason="no_reachable_charging_station",
            )

    required = transit_energy + task_energy + best_return_energy + cfg.emergency_reserve
    projected_after = soc - transit_energy - task_energy
    sufficient = soc >= required
    reason = "ok" if sufficient else f"insufficient_energy({soc:.2f}<{required:.2f})"
    return EnergyEstimate(
        sufficient=sufficient,
        current_soc=soc,
        transit_energy=transit_energy,
        task_energy=task_energy,
        charger_return_energy=best_return_energy,
        reserve_soc=cfg.emergency_reserve,
        required_soc=required,
        projected_after_task_soc=projected_after,
        nearest_charger_node=best_charger,
        estimated_duration_s=duration_s,
        reason=reason,
    )


class BatteryMonitor:
    """Tracks per-robot battery state, energy totals, staleness, and charge ETA."""

    def __init__(self, config: BatteryConfig | None = None) -> None:
        self.config = config or BatteryConfig()
        self.records: dict[str, RobotBatteryRecord] = {}

    def ensure(self, robot_id: str, initial_soc: float | None = None, t: float | None = None) -> RobotBatteryRecord:
        rec = self.records.get(robot_id)
        if rec is None:
            valid = initial_soc is None or (
                not isinstance(initial_soc, bool)
                and isinstance(initial_soc, (int, float))
                and math.isfinite(float(initial_soc))
                and 0.0 <= float(initial_soc) <= 1.0
            )
            soc = None if (initial_soc is None or not valid) else float(initial_soc)
            rec = RobotBatteryRecord(
                robot_id=robot_id,
                soc=soc,
                charge_state=classify_charge_state(soc, self.config, valid=valid),
                last_updated=t,
                valid=valid,
                last_error="" if valid else "invalid_initial_soc",
            )
            self.records[robot_id] = rec
        return rec

    def record_level(
        self,
        robot_id: str,
        soc: float,
        t: float,
        *,
        charging: bool = False,
        discharging: bool = False,
        charge_rate: float = 0.0,
        target_soc: float | None = None,
        soh_pct: float | None = None,
    ) -> RobotBatteryRecord:
        rec = self.ensure(robot_id)
        prev = rec.soc
        clamped = max(0.0, min(1.0, float(soc)))
        rec.soc = clamped
        rec.valid = True
        rec.stale = False
        rec.last_error = ""
        rec.last_updated = float(t)
        if soh_pct is not None:
            rec.soh_pct = max(0.0, min(100.0, float(soh_pct)))
        if prev is not None:
            delta = clamped - prev
            if delta < 0.0:
                rec.energy_consumed_soc += -delta
            elif delta > 0.0:
                rec.energy_charged_soc += delta
        rec.charge_state = classify_charge_state(
            clamped, self.config, charging=charging, discharging=discharging, valid=True
        )
        goal = self.config.full_threshold if target_soc is None else target_soc
        if charging and charge_rate > 1e-9 and clamped < goal:
            rec.eta_full_s = (goal - clamped) / charge_rate
        else:
            rec.eta_full_s = 0.0 if (charging and clamped >= goal) else None
        return rec

    def record_invalid(self, robot_id: str, error: str, t: float | None = None) -> RobotBatteryRecord:
        rec = self.ensure(robot_id)
        rec.valid = False
        rec.charge_state = BatteryChargeState.UNKNOWN
        rec.last_error = error
        rec.eta_full_s = None
        if t is not None:
            rec.last_updated = float(t)
        return rec

    def mark_stale_if_needed(self, robot_id: str, now: float) -> bool:
        rec = self.records.get(robot_id)
        if rec is None or rec.last_updated is None:
            return False
        if self.config.stale_after_s > 0.0 and (now - rec.last_updated) > self.config.stale_after_s:
            rec.stale = True
            return True
        rec.stale = False
        return False

    def is_data_usable(self, robot_id: str, now: float) -> bool:
        rec = self.records.get(robot_id)
        if rec is None or not rec.valid or rec.soc is None or not math.isfinite(rec.soc):
            return False
        return not self.mark_stale_if_needed(robot_id, now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": self.config.to_dict(),
            "records": {rid: rec.to_dict() for rid, rec in sorted(self.records.items())},
        }

    def load_dict(self, data: Mapping[str, Any] | None) -> None:
        if not data:
            return
        if "config" in data:
            self.config = BatteryConfig.from_dict(data.get("config"))
        self.records.clear()
        for rid, raw in (data.get("records") or {}).items():
            if isinstance(raw, Mapping):
                self.records[str(rid)] = RobotBatteryRecord.from_dict(raw)
