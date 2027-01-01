"""Autonomous charging decision engine and extended battery management primitives.

Builds on ``battery_energy.py`` and ``charging_scheduler.py`` without duplicating
their telemetry or station-registry logic. Separates simulated battery data from
physical hardware telemetry, tracks Wh capacity and active-task energy demand,
and provides explainable charging decisions with anti-oscillation hysteresis.
"""
from __future__ import annotations

import enum
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping

from .battery_energy import BatteryConfig, RobotBatteryRecord
from .facility_model import FacilityMap


class TelemetrySource(str, enum.Enum):
    """Explicitly separates simulated battery models from physical BMS telemetry."""

    SIMULATED = "SIMULATED"
    HARDWARE = "HARDWARE"
    UNKNOWN = "UNKNOWN"


class ChargeAction(str, enum.Enum):
    """Explainable decision returned by ``ChargingDecisionEngine``."""

    CONTINUE = "CONTINUE"
    DEFER = "DEFER"
    CHARGE_NOW = "CHARGE_NOW"
    CHARGE_URGENT = "CHARGE_URGENT"
    RETURN_TO_CHARGE = "RETURN_TO_CHARGE"


@dataclass(frozen=True)
class EnergyPolicyConfig:
    """Configurable policy parameters for autonomous charging decisions."""

    nominal_capacity_wh: float = 1200.0
    reserve_policy: str = "balanced"  # conservative | balanced | aggressive
    decision_cooldown_s: float = 15.0
    defer_max_queue: int = 2
    defer_min_soc_margin: float = 0.08
    future_task_horizon_m: float = 40.0
    max_concurrent_charging_ratio: float = 0.60
    travel_speed_mps: float = 1.5  # estimated travel speed for station ranking
    telemetry_source: TelemetrySource = TelemetrySource.SIMULATED

    def __post_init__(self) -> None:
        if not math.isfinite(self.nominal_capacity_wh) or self.nominal_capacity_wh <= 0.0:
            raise ValueError("nominal_capacity_wh must be finite and > 0")
        if self.reserve_policy not in ("conservative", "balanced", "aggressive"):
            raise ValueError("reserve_policy must be 'conservative', 'balanced', or 'aggressive'")
        if not math.isfinite(self.decision_cooldown_s) or self.decision_cooldown_s < 0.0:
            raise ValueError("decision_cooldown_s must be finite and >= 0")
        if self.defer_max_queue < 0:
            raise ValueError("defer_max_queue must be >= 0")
        if not 0.0 < self.max_concurrent_charging_ratio <= 1.0:
            raise ValueError("max_concurrent_charging_ratio must be in (0, 1]")
        if not math.isfinite(self.travel_speed_mps) or self.travel_speed_mps <= 0.0:
            raise ValueError("travel_speed_mps must be finite and > 0")

    def effective_reserve_soc(self, base_reserve: float) -> float:
        """Adjust emergency reserve according to configured policy."""
        scale = {"conservative": 1.35, "balanced": 1.0, "aggressive": 0.70}[self.reserve_policy]
        return max(0.02, min(0.45, base_reserve * scale))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["telemetry_source"] = self.telemetry_source.value
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> EnergyPolicyConfig:
        if not data:
            return cls()
        kwargs: dict[str, Any] = {}
        for name in cls.__dataclass_fields__:
            if name not in data:
                continue
            if name == "telemetry_source":
                try:
                    kwargs[name] = TelemetrySource(str(data[name]).upper())
                except ValueError:
                    kwargs[name] = TelemetrySource.UNKNOWN
            else:
                kwargs[name] = data[name]
        return cls(**kwargs)


@dataclass
class RobotEnergyContext:
    """Extended per-robot energy state separating source telemetry from task demand."""

    robot_id: str
    capacity_wh: float
    telemetry_source: TelemetrySource = TelemetrySource.SIMULATED
    current_task_id: str | None = None
    expected_task_energy_soc: float = 0.0
    charging_duration_s: float = 0.0
    last_charge_decision_t: float | None = None
    last_action: ChargeAction = ChargeAction.CONTINUE
    unnecessary_charge_trips: int = 0

    def remaining_wh(self, soc: float | None) -> float | None:
        if soc is None or not math.isfinite(soc):
            return None
        return round(max(0.0, min(1.0, soc)) * self.capacity_wh, 2)

    def to_dict(self, record: RobotBatteryRecord | None = None) -> dict[str, Any]:
        soc = None if record is None else record.soc
        consumed_soc = 0.0 if record is None else record.energy_consumed_soc
        charged_soc = 0.0 if record is None else record.energy_charged_soc
        return {
            "robot_id": self.robot_id,
            "capacity_wh": round(self.capacity_wh, 1),
            "remaining_wh": self.remaining_wh(soc),
            "energy_consumed_wh": round(consumed_soc * self.capacity_wh, 2),
            "energy_charged_wh": round(charged_soc * self.capacity_wh, 2),
            "telemetry_source": self.telemetry_source.value,
            "current_task_id": self.current_task_id,
            "expected_task_energy_soc": round(self.expected_task_energy_soc, 4),
            "charging_duration_s": round(self.charging_duration_s, 2),
            "last_action": self.last_action.value,
            "unnecessary_charge_trips": self.unnecessary_charge_trips,
        }


@dataclass(frozen=True)
class ChargingDecision:
    """Explainable output produced by ``ChargingDecisionEngine.evaluate_robot``."""

    robot_id: str
    action: ChargeAction
    urgent: bool
    recommended_station_id: str | None
    estimated_return_soc: float
    estimated_charge_duration_s: float
    effective_reserve_soc: float
    soc: float | None
    reason: str
    factors: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "robot_id": self.robot_id,
            "action": self.action.value,
            "urgent": self.urgent,
            "recommended_station_id": self.recommended_station_id,
            "estimated_return_soc": round(self.estimated_return_soc, 4),
            "estimated_charge_duration_s": round(self.estimated_charge_duration_s, 1),
            "effective_reserve_soc": round(self.effective_reserve_soc, 4),
            "soc": None if self.soc is None else round(self.soc, 4),
            "reason": self.reason,
            "factors": dict(self.factors),
        }


class ChargingDecisionEngine:
    """Explainable autonomous charging decision engine.

    Balances battery state, return-to-station energy, estimated future demand,
    station availability/queues, charging duration, fleet operational load, and
    anti-oscillation cooldowns.
    """

    def __init__(
        self,
        facility: FacilityMap,
        battery_config: BatteryConfig | None = None,
        policy: EnergyPolicyConfig | None = None,
    ) -> None:
        self.facility = facility
        self.battery_config = battery_config or BatteryConfig()
        self.policy = policy or EnergyPolicyConfig()
        self._last_decision_t: dict[str, float] = {}
        self.history: list[dict[str, Any]] = []

    def _record(
        self, t: float, decision: ChargingDecision, *, reset_cooldown: bool = True
    ) -> ChargingDecision:
        if reset_cooldown:
            self._last_decision_t[decision.robot_id] = float(t)
        self.history.append({"t": round(float(t), 2), **decision.to_dict()})
        if len(self.history) > 200:
            del self.history[:-200]
        return decision

    def evaluate_robot(
        self,
        robot_id: str,
        at_node: str,
        soc: float | None,
        *,
        t: float = 0.0,
        has_active_task: bool = False,
        remaining_task_energy_soc: float = 0.0,
        station_candidates: Iterable[Mapping[str, Any]] = (),
        pending_orders_count: int = 0,
        fleet_size: int = 1,
        robots_charging_count: int = 0,
        charge_rate: float = 0.01,
        data_valid: bool = True,
        telemetry_source: TelemetrySource | None = None,
    ) -> ChargingDecision:
        """Return an explainable charging action for ``robot_id``."""
        cfg = self.battery_config
        pol = self.policy
        eff_reserve = pol.effective_reserve_soc(cfg.emergency_reserve)
        src = telemetry_source or pol.telemetry_source

        if not data_valid or soc is None or not math.isfinite(soc):
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.RETURN_TO_CHARGE,
                    urgent=True,
                    recommended_station_id=None,
                    estimated_return_soc=0.0,
                    estimated_charge_duration_s=0.0,
                    effective_reserve_soc=eff_reserve,
                    soc=None,
                    reason="unreliable_or_missing_battery_telemetry",
                    factors={"telemetry_source": src.value, "data_valid": False},
                ),
            )

        soc = max(0.0, min(1.0, float(soc)))
        candidates = list(station_candidates)
        best_station_id: str | None = None
        best_return_soc = 0.0
        best_queue = 0
        best_free = False
        per_robot_wait_s = max(0.0, (cfg.charge_resume - cfg.low_threshold) / max(1e-6, charge_rate))
        if candidates:
            def _station_rank_key(c: Mapping[str, Any]) -> tuple[int, float, int, float, str]:
                dist_m = max(0.0, float(c.get("distance_m", 0.0)))
                ret_soc = dist_m * cfg.energy_per_m_empty
                reachable = 0 if (ret_soc + eff_reserve) <= soc else 1
                queue_len = max(0, int(c.get("queue_length", 0)))
                busy_slots = queue_len if queue_len > 0 else (0 if c.get("is_free") else 1)
                est_total_s = (dist_m / pol.travel_speed_mps) + (busy_slots * per_robot_wait_s)
                return (
                    reachable,
                    est_total_s,
                    0 if c.get("is_free") else 1,
                    dist_m,
                    str(c.get("station_id", "")),
                )

            ranked = sorted(candidates, key=_station_rank_key)
            best = ranked[0]
            best_return_soc = max(0.0, float(best.get("distance_m", 0.0)) * cfg.energy_per_m_empty)
            if (best_return_soc + eff_reserve) <= soc:
                best_station_id = str(best["station_id"])
                best_queue = int(best.get("queue_length", 0))
                best_free = bool(best.get("is_free", False))

        est_charge_s = (
            max(0.0, (cfg.charge_resume - soc) / max(1e-6, charge_rate))
            if soc < cfg.charge_resume
            else 0.0
        )
        future_demand_soc = (
            pol.future_task_horizon_m * cfg.energy_per_m_loaded
            if pending_orders_count > 0
            else 0.0
        )
        factors: dict[str, Any] = {
            "telemetry_source": src.value,
            "has_active_task": has_active_task,
            "remaining_task_energy_soc": round(remaining_task_energy_soc, 4),
            "pending_orders_count": pending_orders_count,
            "future_demand_soc": round(future_demand_soc, 4),
            "best_station_free": best_free,
            "best_station_queue": best_queue,
            "robots_charging_count": robots_charging_count,
            "fleet_size": fleet_size,
        }

        safe_with_future = soc >= (cfg.low_threshold + future_demand_soc + pol.defer_min_soc_margin)
        comfortable = soc >= cfg.low_threshold and safe_with_future
        no_reachable_station = best_station_id is None
        # 1. Critical, no reachable station when charging is needed, or cannot finish active task + reach station + reserve.
        if (
            soc <= cfg.critical_threshold
            or (no_reachable_station and not comfortable)
            or (has_active_task and soc < (remaining_task_energy_soc + best_return_soc + eff_reserve))
        ):
            if not candidates:
                urgent_reason = f"no charging station available (soc={soc:.0%}, reserve={eff_reserve:.2f})"
            elif no_reachable_station:
                urgent_reason = (
                    f"no reachable charging station within reserve "
                    f"(soc={soc:.0%}, min_return={best_return_soc:.2f}, reserve={eff_reserve:.2f})"
                )
            else:
                urgent_reason = (
                    f"soc {soc:.0%} breached critical/return margin "
                    f"(task={remaining_task_energy_soc:.2f}, return={best_return_soc:.2f}, reserve={eff_reserve:.2f})"
                )
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.CHARGE_URGENT,
                    urgent=True,
                    recommended_station_id=best_station_id,
                    estimated_return_soc=best_return_soc,
                    estimated_charge_duration_s=est_charge_s,
                    effective_reserve_soc=eff_reserve,
                    soc=soc,
                    reason=urgent_reason,
                    factors=factors,
                ),
            )

        # 2. Avoid unnecessary charging trips when comfortably above low_threshold.
        if comfortable:
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.CONTINUE,
                    urgent=False,
                    recommended_station_id=best_station_id,
                    estimated_return_soc=best_return_soc,
                    estimated_charge_duration_s=est_charge_s,
                    effective_reserve_soc=eff_reserve,
                    soc=soc,
                    reason=f"soc {soc:.0%} covers threshold and expected future demand",
                    factors=factors,
                ),
            )

        # 3. Anti-oscillation cooldown: avoid repeated charge/task toggles if non-urgent.
        last_t = self._last_decision_t.get(robot_id)
        if (
            last_t is not None
            and (t - last_t) < pol.decision_cooldown_s
            and soc > cfg.critical_threshold + pol.defer_min_soc_margin
        ):
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.DEFER,
                    urgent=False,
                    recommended_station_id=best_station_id,
                    estimated_return_soc=best_return_soc,
                    estimated_charge_duration_s=est_charge_s,
                    effective_reserve_soc=eff_reserve,
                    soc=soc,
                    reason="deferred by decision cooldown hysteresis",
                    factors={**factors, "cooldown_remaining_s": round(pol.decision_cooldown_s - (t - last_t), 2)},
                ),
                reset_cooldown=False,
            )

        # 4. If robot is finishing a safe active task, defer until task completes.
        if has_active_task:
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.RETURN_TO_CHARGE,
                    urgent=False,
                    recommended_station_id=best_station_id,
                    estimated_return_soc=best_return_soc,
                    estimated_charge_duration_s=est_charge_s,
                    effective_reserve_soc=eff_reserve,
                    soc=soc,
                    reason="active task can finish safely; return to charge immediately after",
                    factors=factors,
                ),
            )

        # 5. Defer briefly if stations are congested or fleet charging cap reached, and SoC is safe.
        fleet_cap = max(1, int(math.ceil(max(1, fleet_size) * pol.max_concurrent_charging_ratio)))
        can_defer_soc = soc >= (best_return_soc + eff_reserve + pol.defer_min_soc_margin)
        if can_defer_soc and (
            (not best_free and best_queue >= pol.defer_max_queue)
            or (robots_charging_count >= fleet_cap and pending_orders_count > 0)
        ):
            return self._record(
                t,
                ChargingDecision(
                    robot_id=robot_id,
                    action=ChargeAction.DEFER,
                    urgent=False,
                    recommended_station_id=best_station_id,
                    estimated_return_soc=best_return_soc,
                    estimated_charge_duration_s=est_charge_s,
                    effective_reserve_soc=eff_reserve,
                    soc=soc,
                    reason="deferred to avoid charging queue congestion or preserve fleet capacity",
                    factors={**factors, "fleet_charging_cap": fleet_cap},
                ),
            )

        # 6. Idle robot below threshold or needing headroom for upcoming demand -> charge now.
        return self._record(
            t,
            ChargingDecision(
                robot_id=robot_id,
                action=ChargeAction.CHARGE_NOW,
                urgent=False,
                recommended_station_id=best_station_id,
                estimated_return_soc=best_return_soc,
                estimated_charge_duration_s=est_charge_s,
                effective_reserve_soc=eff_reserve,
                soc=soc,
                reason=f"soc {soc:.0%} warrants autonomous charging at {best_station_id or 'nearest bay'}",
                factors=factors,
            ),
        )
