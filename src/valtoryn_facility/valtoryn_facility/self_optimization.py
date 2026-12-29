"""Autonomous warehouse self-optimization engine with closed-loop learning.

Coordinates a controlled feedback loop:
  collect metrics -> identify opportunities -> generate candidates ->
  evaluate via simulator/callback -> enforce safety constraints ->
  approve/deploy versioned strategy -> monitor outcomes -> auto-rollback on
  regression -> update learning memory.

Reuses existing strategy names from ``fleet_optimizer.py``,
``charging_scheduler.py``, and ``order_orchestrator.py`` without bypassing
coordinator safety, reservation, battery, or e-stop rules.
"""
from __future__ import annotations

import enum
import math
import random
import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Sequence


class DeploymentMode(str, enum.Enum):
    """Controls how validated optimization strategies may be promoted."""

    SIMULATION_ONLY = "SIMULATION_ONLY"
    OFFLINE_EVALUATION = "OFFLINE_EVALUATION"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    CONTROLLED_AUTONOMOUS = "CONTROLLED_AUTONOMOUS"


class ExperimentStatus(str, enum.Enum):
    """Lifecycle status of an optimization experiment."""

    EVALUATED = "EVALUATED"
    REJECTED_SAFETY = "REJECTED_SAFETY"
    REJECTED_REGRESSION = "REJECTED_REGRESSION"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    DEPLOYED = "DEPLOYED"
    ROLLED_BACK = "ROLLED_BACK"
    FAILED = "FAILED"


@dataclass(frozen=True)
class SafetyConstraints:
    """Hard non-negotiable constraints enforced before approval or deployment."""

    max_safety_violations: int = 0
    min_battery_reserve_soc: float = 0.08
    max_throughput_drop_pct: float = 5.0
    max_energy_increase_pct: float = 10.0
    max_cycle_time_increase_pct: float = 15.0
    max_congestion_increase_pct: float = 20.0
    require_inventory_consistency: bool = True
    require_estop_respected: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OperationalMetrics:
    """Normalized KPI snapshot collected from simulation or telemetry."""

    throughput_per_hr: float | None = None
    avg_cycle_time_s: float | None = None
    travel_distance_m: float | None = None
    robot_utilization_pct: float | None = None
    congestion_events: float | None = None
    energy_per_task_wh: float | None = None
    order_completion_rate_pct: float | None = None
    reliability_score_pct: float | None = None
    min_battery_soc: float | None = None
    safety_violations: int = 0
    inventory_consistent: bool | None = None
    estop_respected: bool | None = None
    data_complete: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CandidateStrategy:
    """Versioned optimization strategy configuration."""

    strategy_id: str
    version: int
    algorithm: str  # heuristic | simulated_annealing | multi_objective | bandit
    allocation_policy: str = "multi_objective"
    charging_queue_policy: str = "urgency"
    order_scheduling_policy: str = "weighted"
    w_distance: float = 0.38
    w_battery: float = 0.22
    w_congestion: float = 0.14
    w_workload: float = 0.18
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SafetyCheckResult:
    """Result from ``OptimizationSafetyGate.check``."""

    allowed: bool
    violations: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "violations": list(self.violations)}


class OptimizationSafetyGate:
    """Fail-closed guard preventing unsafe or regressive strategies from deploying."""

    def __init__(self, constraints: SafetyConstraints | None = None) -> None:
        self.constraints = constraints or SafetyConstraints()

    def check(
        self,
        candidate: OperationalMetrics,
        baseline: OperationalMetrics,
    ) -> SafetyCheckResult:
        c = self.constraints
        violations: list[str] = []

        if not candidate.data_complete:
            violations.append("candidate_data_incomplete")
        if all(
            v is None
            for v in (
                candidate.throughput_per_hr,
                candidate.energy_per_task_wh,
                candidate.avg_cycle_time_s,
                candidate.congestion_events,
                candidate.min_battery_soc,
            )
        ):
            violations.append("no_metrics_provided")
        if not math.isfinite(candidate.safety_violations):
            violations.append("safety_violations_non_finite")
        elif candidate.safety_violations > c.max_safety_violations:
            violations.append(
                f"safety_violations={candidate.safety_violations} > {c.max_safety_violations}"
            )
        if candidate.order_completion_rate_pct is not None and not math.isfinite(candidate.order_completion_rate_pct):
            violations.append("order_completion_rate_pct_non_finite")
        if c.require_inventory_consistency and candidate.inventory_consistent is not True:
            violations.append(
                "inventory_consistency_missing"
                if candidate.inventory_consistent is None
                else "inventory_consistency_failed"
            )
        if c.require_estop_respected and candidate.estop_respected is not True:
            violations.append(
                "estop_status_missing"
                if candidate.estop_respected is None
                else "estop_constraint_violated"
            )
        if candidate.min_battery_soc is None:
            violations.append("min_battery_soc_missing")
        elif (
            not math.isfinite(candidate.min_battery_soc)
            or candidate.min_battery_soc < c.min_battery_reserve_soc
        ):
            violations.append(
                f"min_battery_soc={candidate.min_battery_soc:.3f} < {c.min_battery_reserve_soc:.3f}"
            )
        for field_name in (
            "throughput_per_hr",
            "energy_per_task_wh",
            "avg_cycle_time_s",
            "congestion_events",
        ):
            cand_val = getattr(candidate, field_name)
            base_val = getattr(baseline, field_name)
            if cand_val is None:
                violations.append(f"candidate_{field_name}_missing")
            elif not math.isfinite(cand_val):
                violations.append(f"candidate_{field_name}_non_finite")
            if base_val is None:
                violations.append(f"baseline_{field_name}_missing")
            elif not math.isfinite(base_val):
                violations.append(f"baseline_{field_name}_non_finite")
        if (
            baseline.throughput_per_hr is not None
            and math.isfinite(baseline.throughput_per_hr)
            and candidate.throughput_per_hr is not None
            and math.isfinite(candidate.throughput_per_hr)
            and baseline.throughput_per_hr > 1e-6
        ):
            drop = (baseline.throughput_per_hr - candidate.throughput_per_hr) / baseline.throughput_per_hr * 100.0
            if drop > c.max_throughput_drop_pct:
                violations.append(f"throughput_drop={drop:.1f}% > {c.max_throughput_drop_pct:.1f}%")
        if (
            baseline.energy_per_task_wh is not None
            and math.isfinite(baseline.energy_per_task_wh)
            and candidate.energy_per_task_wh is not None
            and math.isfinite(candidate.energy_per_task_wh)
            and baseline.energy_per_task_wh > 1e-6
        ):
            inc = (candidate.energy_per_task_wh - baseline.energy_per_task_wh) / baseline.energy_per_task_wh * 100.0
            if inc > c.max_energy_increase_pct:
                violations.append(f"energy_increase={inc:.1f}% > {c.max_energy_increase_pct:.1f}%")
        if (
            baseline.avg_cycle_time_s is not None
            and math.isfinite(baseline.avg_cycle_time_s)
            and candidate.avg_cycle_time_s is not None
            and math.isfinite(candidate.avg_cycle_time_s)
            and baseline.avg_cycle_time_s > 1e-6
        ):
            inc = (candidate.avg_cycle_time_s - baseline.avg_cycle_time_s) / baseline.avg_cycle_time_s * 100.0
            if inc > c.max_cycle_time_increase_pct:
                violations.append(f"cycle_time_increase={inc:.1f}% > {c.max_cycle_time_increase_pct:.1f}%")
        if (
            baseline.congestion_events is not None
            and math.isfinite(baseline.congestion_events)
            and candidate.congestion_events is not None
            and math.isfinite(candidate.congestion_events)
            and baseline.congestion_events > 1e-6
        ):
            inc = (candidate.congestion_events - baseline.congestion_events) / baseline.congestion_events * 100.0
            if inc > c.max_congestion_increase_pct:
                violations.append(f"congestion_increase={inc:.1f}% > {c.max_congestion_increase_pct:.1f}%")

        return SafetyCheckResult(allowed=not violations, violations=tuple(violations))


def compute_improvement_score(
    candidate: OperationalMetrics,
    baseline: OperationalMetrics,
) -> tuple[float, dict[str, float]]:
    """Compute multi-objective relative improvement score (positive = better)."""
    deltas: dict[str, float] = {}

    def _rel(base: float | None, cand: float | None, *, higher_better: bool) -> float | None:
        if base is None or cand is None or not math.isfinite(base) or not math.isfinite(cand):
            return None
        if abs(base) < 1e-6:
            return 0.0
        raw = (cand - base) / abs(base)
        return raw if higher_better else -raw

    weights = (
        ("throughput", 0.25, _rel(baseline.throughput_per_hr, candidate.throughput_per_hr, higher_better=True)),
        ("cycle_time", 0.20, _rel(baseline.avg_cycle_time_s, candidate.avg_cycle_time_s, higher_better=False)),
        ("energy", 0.20, _rel(baseline.energy_per_task_wh, candidate.energy_per_task_wh, higher_better=False)),
        ("distance", 0.10, _rel(baseline.travel_distance_m, candidate.travel_distance_m, higher_better=False)),
        ("congestion", 0.10, _rel(baseline.congestion_events, candidate.congestion_events, higher_better=False)),
        ("completion", 0.10, _rel(baseline.order_completion_rate_pct, candidate.order_completion_rate_pct, higher_better=True)),
        ("reliability", 0.05, _rel(baseline.reliability_score_pct, candidate.reliability_score_pct, higher_better=True)),
    )
    used_w = 0.0
    total = 0.0
    for name, w, val in weights:
        if val is not None:
            clamped = max(-1.0, min(1.0, val))
            deltas[name] = round(clamped * 100.0, 2)
            total += w * clamped
            used_w += w
    score = (total / used_w) if used_w > 0.0 else 0.0
    return round(score, 4), deltas


class StrategyMemory:
    """Tracks past experiment outcomes to guide future candidate selection."""

    def __init__(self, ema_alpha: float = 0.4) -> None:
        self.ema_alpha = max(0.05, min(1.0, float(ema_alpha)))
        self.stats: dict[str, dict[str, Any]] = {}

    def record(self, strategy_id: str, reward: float, *, succeeded: bool) -> None:
        st = self.stats.setdefault(
            strategy_id,
            {"trials": 0, "wins": 0, "failures": 0, "ema_reward": 0.0, "last_reward": 0.0},
        )
        st["trials"] += 1
        if succeeded:
            st["wins"] += 1
        else:
            st["failures"] += 1
        st["last_reward"] = round(reward, 4)
        if st["trials"] == 1:
            st["ema_reward"] = round(reward, 4)
        else:
            st["ema_reward"] = round(
                (1.0 - self.ema_alpha) * st["ema_reward"] + self.ema_alpha * reward, 4
            )

    def ucb_score(self, strategy_id: str, total_trials: int) -> float:
        st = self.stats.get(strategy_id)
        if st is None or st["trials"] == 0:
            return 1.0  # encourage exploring untested strategies
        explore = math.sqrt(2.0 * math.log(max(2, total_trials)) / st["trials"])
        return float(st["ema_reward"]) + 0.25 * explore

    def snapshot(self) -> dict[str, Any]:
        return {k: dict(v) for k, v in sorted(self.stats.items())}


@dataclass
class OptimizationExperiment:
    """Full audit record for one candidate strategy evaluation."""

    experiment_id: str
    objective: str
    strategy: CandidateStrategy
    baseline_strategy_id: str
    scenario: str
    seed: int
    status: ExperimentStatus
    improvement_score: float = 0.0
    kpi_deltas_pct: dict[str, float] = field(default_factory=dict)
    baseline_metrics: dict[str, Any] = field(default_factory=dict)
    candidate_metrics: dict[str, Any] = field(default_factory=dict)
    safety_result: dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    approved_by: str = ""
    rollback_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


def generate_annealed_candidates(
    base: CandidateStrategy,
    *,
    count: int = 3,
    seed: int = 42,
    temperature: float = 0.35,
) -> list[CandidateStrategy]:
    """Generate deterministic simulated-annealing weight perturbations."""
    rng = random.Random(seed)
    candidates: list[CandidateStrategy] = []
    allocs = ("multi_objective", "energy_aware", "battery_aware", "congestion_aware")
    queues = ("urgency", "lowest_battery", "energy_aware", "priority_aware")
    orders = ("weighted", "deadline_aware", "priority")

    for idx in range(1, count + 1):
        def _jitter(v: float) -> float:
            return round(max(0.05, min(0.70, v + rng.uniform(-temperature, temperature) * 0.25)), 3)

        candidates.append(
            CandidateStrategy(
                strategy_id=f"{base.strategy_id}-sa-{idx}",
                version=base.version + idx,
                algorithm="simulated_annealing",
                allocation_policy=rng.choice(allocs),
                charging_queue_policy=rng.choice(queues),
                order_scheduling_policy=rng.choice(orders),
                w_distance=_jitter(base.w_distance),
                w_battery=_jitter(base.w_battery),
                w_congestion=_jitter(base.w_congestion),
                w_workload=_jitter(base.w_workload),
                risk_level="LOW" if idx == 1 else "MEDIUM",
            )
        )
    return candidates


class SelfOptimizationEngine:
    """Orchestrates bounded closed-loop optimization cycles with safe rollout."""

    def __init__(
        self,
        initial_strategy: CandidateStrategy | None = None,
        *,
        mode: DeploymentMode = DeploymentMode.APPROVAL_REQUIRED,
        constraints: SafetyConstraints | None = None,
        min_improvement_score: float = 0.01,
    ) -> None:
        self._lock = threading.RLock()
        self.mode = mode
        self.safety_gate = OptimizationSafetyGate(constraints)
        self.min_improvement_score = float(min_improvement_score)
        self.memory = StrategyMemory()
        self.active_strategy = initial_strategy or CandidateStrategy(
            strategy_id="baseline",
            version=1,
            algorithm="heuristic",
            allocation_policy="shortest_distance",
            charging_queue_policy="fcfs",
            order_scheduling_policy="fifo",
        )
        self.previous_strategy: CandidateStrategy | None = None
        self.experiments: dict[str, OptimizationExperiment] = {}
        self.deployment_history: list[dict[str, Any]] = []
        self._last_baseline_metrics: OperationalMetrics | None = None
        self._cycle_count = 0
        self._exp_seq = 0

    def identify_opportunities(self, metrics: OperationalMetrics) -> list[str]:
        """Flag concrete operational inefficiencies from current telemetry."""
        opps: list[str] = []
        if not metrics.data_complete:
            opps.append("incomplete_telemetry_data")
        if metrics.congestion_events is not None and metrics.congestion_events > 20:
            opps.append("high_congestion_consider_congestion_aware_routing")
        if metrics.energy_per_task_wh is not None and metrics.energy_per_task_wh > 500:
            opps.append("high_energy_per_task_consider_energy_aware_allocation")
        if metrics.robot_utilization_pct is not None and metrics.robot_utilization_pct < 40.0:
            opps.append("low_utilization_consider_balanced_dispatch")
        if metrics.order_completion_rate_pct is not None and metrics.order_completion_rate_pct < 90.0:
            opps.append("suboptimal_completion_rate_consider_priority_tuning")
        return opps

    def run_cycle(
        self,
        *,
        objective: str,
        scenario: str,
        baseline_metrics: OperationalMetrics,
        candidates: Sequence[CandidateStrategy],
        evaluator: Callable[[CandidateStrategy], OperationalMetrics],
        seed: int = 42,
    ) -> dict[str, Any]:
        """Run one bounded evaluate -> safety-gate -> learn -> select cycle."""
        with self._lock:
            self._cycle_count += 1
            self._last_baseline_metrics = baseline_metrics
            opportunities = self.identify_opportunities(baseline_metrics)
            cycle_exps: list[OptimizationExperiment] = []
            best_exp: OptimizationExperiment | None = None

            for strat in candidates:
                self._exp_seq += 1
                eid = f"OPT-{self._exp_seq:04d}"
                try:
                    cand_metrics = evaluator(strat)
                except Exception as exc:  # isolate failed experiments cleanly
                    exp = OptimizationExperiment(
                        experiment_id=eid,
                        objective=objective,
                        strategy=strat,
                        baseline_strategy_id=self.active_strategy.strategy_id,
                        scenario=scenario,
                        seed=seed,
                        status=ExperimentStatus.FAILED,
                        baseline_metrics=baseline_metrics.to_dict(),
                        reason=f"evaluation error: {exc}",
                    )
                    self.experiments[eid] = exp
                    self.memory.record(strat.strategy_id, -1.0, succeeded=False)
                    cycle_exps.append(exp)
                    continue

                safety = self.safety_gate.check(cand_metrics, baseline_metrics)
                score, deltas = compute_improvement_score(cand_metrics, baseline_metrics)
                if not safety.allowed:
                    status = ExperimentStatus.REJECTED_SAFETY
                    reason = f"blocked by safety gate: {', '.join(safety.violations)}"
                    self.memory.record(strat.strategy_id, -0.5, succeeded=False)
                elif score < self.min_improvement_score:
                    status = ExperimentStatus.REJECTED_REGRESSION
                    reason = f"improvement {score:.4f} below threshold {self.min_improvement_score:.4f}"
                    self.memory.record(strat.strategy_id, score, succeeded=False)
                else:
                    status = (
                        ExperimentStatus.EVALUATED
                        if self.mode in (DeploymentMode.SIMULATION_ONLY, DeploymentMode.OFFLINE_EVALUATION)
                        else ExperimentStatus.PENDING_APPROVAL
                    )
                    reason = f"passed safety gate with multi-objective score {score:+.4f}"
                    self.memory.record(strat.strategy_id, score, succeeded=True)

                exp = OptimizationExperiment(
                    experiment_id=eid,
                    objective=objective,
                    strategy=strat,
                    baseline_strategy_id=self.active_strategy.strategy_id,
                    scenario=scenario,
                    seed=seed,
                    status=status,
                    improvement_score=score,
                    kpi_deltas_pct=deltas,
                    baseline_metrics=baseline_metrics.to_dict(),
                    candidate_metrics=cand_metrics.to_dict(),
                    safety_result=safety.to_dict(),
                    reason=reason,
                )
                self.experiments[eid] = exp
                cycle_exps.append(exp)
                if status in (ExperimentStatus.EVALUATED, ExperimentStatus.PENDING_APPROVAL):
                    if best_exp is None or exp.improvement_score > best_exp.improvement_score:
                        best_exp = exp

            deployed_id: str | None = None
            if (
                best_exp is not None
                and self.mode == DeploymentMode.CONTROLLED_AUTONOMOUS
                and best_exp.strategy.risk_level == "LOW"
            ):
                self._deploy_locked(best_exp, actor="autonomous")
                deployed_id = best_exp.experiment_id

            return {
                "cycle": self._cycle_count,
                "mode": self.mode.value,
                "opportunities": opportunities,
                "evaluated_count": len(cycle_exps),
                "best_experiment_id": None if best_exp is None else best_exp.experiment_id,
                "deployed_experiment_id": deployed_id,
                "experiments": [e.to_dict() for e in cycle_exps],
            }

    def approve_experiment(self, experiment_id: str, *, approver: str = "operator") -> OptimizationExperiment:
        with self._lock:
            exp = self.experiments[experiment_id]
            if exp.status != ExperimentStatus.PENDING_APPROVAL:
                raise ValueError(f"experiment {experiment_id!r} cannot be approved from {exp.status.value}")
            exp.status = ExperimentStatus.APPROVED
            exp.approved_by = approver
            return exp

    def _deploy_locked(self, exp: OptimizationExperiment, *, actor: str) -> None:
        self.previous_strategy = self.active_strategy
        self.active_strategy = exp.strategy
        exp.status = ExperimentStatus.DEPLOYED
        self.deployment_history.append(
            {
                "action": "DEPLOY",
                "experiment_id": exp.experiment_id,
                "strategy_id": exp.strategy.strategy_id,
                "previous_strategy_id": self.previous_strategy.strategy_id,
                "actor": actor,
            }
        )

    def deploy_experiment(self, experiment_id: str, *, actor: str = "operator") -> OptimizationExperiment:
        with self._lock:
            exp = self.experiments[experiment_id]
            if exp.status not in (ExperimentStatus.APPROVED, ExperimentStatus.EVALUATED):
                raise ValueError(f"experiment {experiment_id!r} must be APPROVED before deployment (got {exp.status.value})")
            self._deploy_locked(exp, actor=actor)
            return exp

    def monitor_and_rollback_if_regressed(
        self,
        observed_metrics: OperationalMetrics,
    ) -> dict[str, Any]:
        """Automatically roll back active strategy if live metrics breach safety."""
        with self._lock:
            if self.previous_strategy is None or self._last_baseline_metrics is None:
                return {"rolled_back": False, "reason": "no previous strategy to roll back to"}
            check = self.safety_gate.check(observed_metrics, self._last_baseline_metrics)
            if check.allowed:
                return {"rolled_back": False, "reason": "active strategy within constraints"}
            reason = f"automatic rollback: {', '.join(check.violations)}"
            self.rollback(reason=reason, actor="safety_monitor")
            return {"rolled_back": True, "reason": reason, "violations": list(check.violations)}

    def rollback(self, *, reason: str = "operator rollback", actor: str = "operator") -> CandidateStrategy:
        with self._lock:
            if self.previous_strategy is None:
                raise ValueError("no previous strategy available for rollback")
            rolled_from = self.active_strategy
            self.active_strategy = self.previous_strategy
            self.previous_strategy = None
            for exp in reversed(list(self.experiments.values())):
                if exp.strategy.strategy_id == rolled_from.strategy_id and exp.status == ExperimentStatus.DEPLOYED:
                    exp.status = ExperimentStatus.ROLLED_BACK
                    exp.rollback_reason = reason
                    break
            self.deployment_history.append(
                {
                    "action": "ROLLBACK",
                    "from_strategy_id": rolled_from.strategy_id,
                    "to_strategy_id": self.active_strategy.strategy_id,
                    "reason": reason,
                    "actor": actor,
                }
            )
            return self.active_strategy

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": self.mode.value,
                "cycles_completed": self._cycle_count,
                "active_strategy": self.active_strategy.to_dict(),
                "previous_strategy": None if self.previous_strategy is None else self.previous_strategy.to_dict(),
                "constraints": self.safety_gate.constraints.to_dict(),
                "memory": self.memory.snapshot(),
                "experiments_count": len(self.experiments),
                "experiments": [e.to_dict() for e in list(self.experiments.values())[-20:]],
                "deployment_history": list(self.deployment_history[-20:]),
            }
