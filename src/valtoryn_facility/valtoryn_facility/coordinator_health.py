"""Predictive fleet health and maintenance integration for ``FleetCoordinator``.

Mixed into ``FleetCoordinator`` to expose normalized telemetry ingestion,
ROS 2 ``DiagnosticStatusReport`` adaptation, configurable dispatch restrictions
for ``CRITICAL`` and ``DEGRADED`` robots, health-aware scoring penalties, and
maintenance lifecycle hooks without abruptly stopping active tasks unless the
policy explicitly opts in.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable

from .health_engine import HealthPolicyConfig
from .health_scoring import HealthStatus
from .health_telemetry import RobotHealthSample, ingest_ros_diagnostic_reports
from .robot_lifecycle import RobotLifecycleState

if TYPE_CHECKING:
    from .coordinator_core import FleetCoordinatorBase as _Host
else:  # at run time the mixin has no base: the class it is mixed into supplies everything
    _Host = object


class HealthMixin(_Host):
    """Predictive health monitoring and maintenance actions on ``FleetCoordinator``."""

    def set_health_policy(self, policy: HealthPolicyConfig) -> None:
        """Update the health scoring, restriction, and dispatch policy."""
        self.health_engine.policy = policy

    def robot_health_status(self, robot_id: str) -> HealthStatus:
        """Return the latest ``HealthStatus`` for ``robot_id`` (defaults to ``HEALTHY``)."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        return self.health_engine.robot_status(robot_id)

    def _health_restricted_robots(self, *, order_priority: int | None = None) -> set[str]:
        """Return robots restricted from receiving a new task assignment."""
        policy = self.health_engine.policy
        restricted: set[str] = set()
        for rid in self.robots:
            if self.health_engine.is_in_maintenance(rid):
                restricted.add(rid)
                continue
            status = self.health_engine.robot_status(rid)
            if status is HealthStatus.CRITICAL:
                restricted.add(rid)
            elif status is HealthStatus.DEGRADED:
                if not policy.allow_degraded_dispatch:
                    restricted.add(rid)
                elif order_priority is not None and order_priority > policy.degraded_max_priority:
                    restricted.add(rid)
        return restricted

    def _health_score_penalties(self) -> dict[str, float]:
        """Return unitless unhealthiness penalties for replacement scoring."""
        policy = self.health_engine.policy
        if not policy.health_aware_selection or policy.health_penalty_weight <= 0.0:
            return {}
        penalties: dict[str, float] = {}
        for rid, assessment in self.health_engine.assessments.items():
            if rid not in self.robots:
                continue
            unhealthy = max(0.0, min(1.0, (100.0 - assessment.score) / 100.0))
            if unhealthy > 0.0:
                penalties[rid] = unhealthy * policy.health_penalty_weight
        return penalties

    def _health_dispatch_penalties(self) -> dict[str, float]:
        """Return seconds-equivalent health penalties for primary ``select_robot``."""
        raw = self._health_score_penalties()
        return {rid: round(val * 20.0, 4) for rid, val in raw.items()}

    def record_health_telemetry(self, sample: RobotHealthSample) -> dict[str, Any]:
        """Ingest one normalized sample, evaluate health, and apply configured policy."""
        if sample.robot_id not in self.robots:
            raise KeyError(f"unknown robot {sample.robot_id!r}")
        now = self._touch_time(sample.timestamp)
        prev_status = self.health_engine.robot_status(sample.robot_id)
        result = self.health_engine.ingest(sample)
        new_status = HealthStatus(result["assessment"]["status"])
        policy = self.health_engine.policy

        if new_status != prev_status:
            self._log(
                now,
                f"health {sample.robot_id} {prev_status.value}->{new_status.value} "
                f"(score={result['assessment']['score']:.1f}, sim={sample.is_simulated})",
            )

        lifecycle = self.robot_lifecycle_state(sample.robot_id)
        f_rec = self.failure_records.get(sample.robot_id)

        if policy.auto_degrade_lifecycle:
            if new_status is HealthStatus.DEGRADED and lifecycle in (
                RobotLifecycleState.AVAILABLE,
                RobotLifecycleState.BUSY,
            ):
                self.mark_robot_degraded(
                    sample.robot_id,
                    "HEALTH_DEGRADED",
                    now,
                    detail="; ".join(result["assessment"]["reasons"]),
                )
            elif (
                new_status in (HealthStatus.HEALTHY, HealthStatus.WARNING)
                and lifecycle is RobotLifecycleState.DEGRADED
                and f_rec is not None
                and f_rec.reason_code == "HEALTH_DEGRADED"
                and not self.health_engine.is_in_maintenance(sample.robot_id)
            ):
                self.recover_robot(
                    sample.robot_id,
                    now,
                    health_ok=True,
                    comms_ok=sample.robot_id not in self.offline,
                    position_confirmed=sample.robot_id not in self.holds,
                    node_id=self.robots[sample.robot_id].at_node or None,
                    reason_code="HEALTH_NORMALIZED",
                )

        # Never abruptly stop an active robot unless policy explicitly opts in.
        if (
            new_status is HealthStatus.CRITICAL
            and policy.critical_triggers_reassignment
            and lifecycle is not RobotLifecycleState.UNAVAILABLE
        ):
            result["reassignment"] = self.mark_robot_unavailable(
                sample.robot_id,
                "HEALTH_CRITICAL",
                now,
                detail="; ".join(result["assessment"]["reasons"]),
                reassign_now=True,
            )

        return result

    def ingest_ros_diagnostics(
        self,
        robot_id: str,
        reports: Iterable[Any],
        t: float = 0.0,
        *,
        data_origin: str = "diagnostics",
        is_simulated: bool = False,
    ) -> dict[str, Any]:
        """Adapt ROS 2 ``DiagnosticStatusReport`` entries and ingest into health tracking."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        sample = ingest_ros_diagnostic_reports(
            robot_id,
            reports,
            self._touch_time(t),
            data_origin=data_origin,
            is_simulated=is_simulated,
        )
        return self.record_health_telemetry(sample)

    def sync_health_from_coordinator(self, t: float | None = None) -> list[dict[str, Any]]:
        """Project coordinator battery, heartbeat, and offline state into health samples."""
        now = self._now(t)
        results: list[dict[str, Any]] = []
        for rid in sorted(self.robots):
            robot = self.robots[rid]
            last_hb = self.last_heartbeat.get(rid)
            comm_ms = None
            if rid in self.offline:
                comm_ms = max(self.health_engine.policy.thresholds.comm_latency_critical_ms, 1500.0)
            elif last_hb is not None:
                comm_ms = max(0.0, (now - last_hb) * 1000.0)
            sensor_status = "STALE" if rid in self.offline else "OK"
            sample = RobotHealthSample(
                robot_id=rid,
                timestamp=now,
                battery_pct=round(max(0.0, min(100.0, robot.battery * 100.0)), 2),
                sensor_status=sensor_status,
                comm_latency_ms=None if comm_ms is None else round(comm_ms, 2),
                data_origin="simulated",
                is_simulated=True,
                metadata={"source": "coordinator_sync"},
            )
            results.append(self.record_health_telemetry(sample))
        return results

    def schedule_robot_maintenance(
        self,
        robot_id: str,
        task_type: str = "preventive_inspection",
        note: str = "",
        t: float = 0.0,
    ) -> dict[str, Any]:
        """Schedule preventive or corrective maintenance for ``robot_id``."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        job = self.health_engine.schedule_maintenance(robot_id, task_type, note, now)
        self._log(now, f"maintenance scheduled for {robot_id}: {job['task_type']} ({job['job_id']})")
        return job

    def start_robot_maintenance(self, robot_id: str, t: float = 0.0) -> dict[str, Any]:
        """Place ``robot_id`` into maintenance so new tasks exclude it."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        res = self.health_engine.start_maintenance(robot_id, now)
        self._log(now, f"maintenance started for {robot_id}")
        return res

    def complete_robot_maintenance(self, robot_id: str, t: float = 0.0) -> dict[str, Any]:
        """Finish maintenance for ``robot_id`` (active telemetry still governs scoring)."""
        if robot_id not in self.robots:
            raise KeyError(f"unknown robot {robot_id!r}")
        now = self._touch_time(t)
        res = self.health_engine.complete_maintenance(robot_id, now)
        self._log(now, f"maintenance completed for {robot_id}")
        return res

    def health_snapshot(self, now: float | None = None) -> dict[str, Any]:
        """Return fleet-wide health overview, scores, anomalies, and maintenance state."""
        _ = now
        snap = self.health_engine.snapshot(sorted(self.robots))
        for item in snap["robots"]:
            rid = item["robot_id"]
            if rid in self.robots:
                item["lifecycle_state"] = self.robot_lifecycle_state(rid).value
                item["available"] = self.robots[rid].available
                item["battery_pct_coord"] = round(self.robots[rid].battery * 100.0, 1)
                item["offline"] = rid in self.offline
        return snap
