#!/usr/bin/env python3
"""Simulated robot health model (wear, thermal drift, faults). Not hardware diagnostics.

Transparency notice:
  ALL health scores, battery State-of-Health (SoH) degradation, thermal curves,
  wear rates, fault detections, and Remaining Useful Life (RUL) estimates in
  this module are **simulated mathematical models**. They are NOT real hardware
  diagnostics and must never be used for physical safety decisions.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any

FAULT_KINDS = ("battery_cell_drift", "motor_overtemp", "lidar_degradation", "wheel_slip")


@dataclass
class RobotHealthProfile:
    robot_id: str
    battery_soh: float = 99.0  # 0..100 %
    motor_health: float = 98.5  # 0..100 %
    wheel_wear_pct: float = 3.0  # 0..100 % (higher = more worn)
    motor_temp_c: float = 34.0
    cycles_equiv: float = 0.0
    downtime_s: float = 0.0
    active_faults: list[str] = field(default_factory=list)
    in_maintenance: bool = False
    maintenance_started_at: float | None = None
    last_service_at: float = 0.0

    @property
    def health_score(self) -> float:
        fault_penalty = min(45.0, len(self.active_faults) * 18.0)
        temp_penalty = max(0.0, (self.motor_temp_c - 58.0) * 1.1)
        wear_component = max(0.0, 100.0 - self.wheel_wear_pct)
        raw = 0.4 * self.battery_soh + 0.4 * self.motor_health + 0.2 * wear_component
        return round(max(0.0, min(100.0, raw - fault_penalty - temp_penalty)), 1)

    @property
    def maintenance_status(self) -> str:
        if self.in_maintenance:
            return "IN_MAINTENANCE"
        if self.active_faults or self.health_score < 65.0:
            return "SERVICE_DUE"
        if self.health_score < 82.0 or self.motor_temp_c > 55.0:
            return "MONITOR"
        return "HEALTHY"

    @property
    def predicted_rul_hours(self) -> float:
        # Simple linear wear-to-threshold estimate [SIMULATED]: hours until 60% health.
        margin = max(0.0, self.health_score - 60.0)
        wear_rate_per_hr = 0.35 + (len(self.active_faults) * 1.5) + max(0.0, (self.motor_temp_c - 45.0) * 0.08)
        return round(margin / max(0.1, wear_rate_per_hr), 1)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["health_score"] = self.health_score
        d["maintenance_status"] = self.maintenance_status
        d["predicted_rul_hours"] = self.predicted_rul_hours
        d["simulated_model"] = True
        return d


class MaintenanceManager:
    """Thread-safe simulated health model for the AMR fleet."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.profiles: dict[str, RobotHealthProfile] = {}
        self.history: deque[dict[str, Any]] = deque(maxlen=120)
        self.scheduled: list[dict[str, Any]] = []
        self._seq = 0

    def ensure_robot(self, robot_id: str) -> RobotHealthProfile:
        with self._lock:
            if robot_id not in self.profiles:
                # Deterministic subtle initial spread so the fleet looks realistic.
                seed = sum(ord(c) for c in robot_id)
                self.profiles[robot_id] = RobotHealthProfile(
                    robot_id=robot_id,
                    battery_soh=round(94.0 + (seed % 6), 1),
                    motor_health=round(93.0 + ((seed * 3) % 7), 1),
                    wheel_wear_pct=round(2.0 + (seed % 10), 1),
                    motor_temp_c=round(31.0 + (seed % 7), 1),
                )
            return self.profiles[robot_id]

    def update_tick(
        self,
        robot_id: str,
        *,
        delta_dist_m: float,
        carrying: bool,
        charging: bool,
        estopped: bool,
        dt: float,
    ) -> list[str]:
        """Update simulated wear/thermal metrics; returns newly triggered alert strings."""
        alerts: list[str] = []
        with self._lock:
            p = self.ensure_robot(robot_id)
            prev_status = p.maintenance_status

            if p.in_maintenance or estopped:
                p.downtime_s += dt
                # Cool motor while halted or in maintenance
                p.motor_temp_c = max(24.0, round(p.motor_temp_c - dt * 0.25, 2))
                return alerts

            if delta_dist_m > 1e-6:
                load_factor = 1.65 if carrying else 1.0
                p.motor_health = max(20.0, round(p.motor_health - delta_dist_m * 0.015 * load_factor, 4))
                p.wheel_wear_pct = min(100.0, round(p.wheel_wear_pct + delta_dist_m * 0.025 * load_factor, 4))
                p.battery_soh = max(40.0, round(p.battery_soh - delta_dist_m * 0.008 * load_factor, 4))
                p.motor_temp_c = min(82.0, round(p.motor_temp_c + delta_dist_m * 0.08 * load_factor, 2))
                p.cycles_equiv = round(p.cycles_equiv + delta_dist_m / 400.0, 4)
            else:
                target_t = 38.0 if charging else 29.0
                if p.motor_temp_c > target_t:
                    p.motor_temp_c = max(target_t, round(p.motor_temp_c - dt * 0.12, 2))

            if p.motor_temp_c >= 68.0 and "motor_overtemp" not in p.active_faults:
                p.active_faults.append("motor_overtemp")
                alerts.append(f"{robot_id}: simulated motor over-temperature ({p.motor_temp_c:.1f}°C)")
            if p.maintenance_status == "SERVICE_DUE" and prev_status != "SERVICE_DUE":
                alerts.append(f"{robot_id}: service due, simulated health model (health {p.health_score}%)")
        return alerts

    def simulate_fault(self, robot_id: str, fault_kind: str, sim_time: float) -> dict[str, Any]:
        kind = fault_kind.strip().lower()
        if kind not in FAULT_KINDS:
            raise ValueError(f"unknown fault_kind {fault_kind!r}; expected {FAULT_KINDS}")
        with self._lock:
            p = self.ensure_robot(robot_id)
            if kind not in p.active_faults:
                p.active_faults.append(kind)
            if kind == "motor_overtemp":
                p.motor_temp_c = max(p.motor_temp_c, 71.5)
            elif kind == "battery_cell_drift":
                p.battery_soh = max(55.0, p.battery_soh - 12.0)
            elif kind == "wheel_slip":
                p.wheel_wear_pct = min(95.0, p.wheel_wear_pct + 22.0)
            self._seq += 1
            entry = {
                "event_id": f"FLT-{self._seq:04d}",
                "robot_id": robot_id,
                "kind": "SIMULATED_FAULT",
                "detail": f"Injected simulated fault: {kind}",
                "sim_time": round(sim_time, 2),
                "ts": round(time.time(), 2),
            }
            self.history.appendleft(entry)
            return p.to_dict()

    def schedule_service(self, robot_id: str, task_type: str, note: str, sim_time: float) -> dict[str, Any]:
        with self._lock:
            self.ensure_robot(robot_id)
            self._seq += 1
            job = {
                "job_id": f"MNT-{self._seq:04d}",
                "robot_id": robot_id,
                "task_type": task_type.strip() or "preventive_inspection",
                "note": note.strip() or "Scheduled service",
                "status": "SCHEDULED",
                "created_at": round(sim_time, 2),
            }
            self.scheduled.append(job)
            return job

    def remove_robot(self, robot_id: str) -> None:
        """Forget the health profile of a robot that left the fleet; its history stays."""
        with self._lock:
            self.profiles.pop(robot_id, None)

    def is_in_maintenance(self, robot_id: str) -> bool:
        with self._lock:
            p = self.profiles.get(robot_id)
            return bool(p and p.in_maintenance)

    def start_maintenance(self, robot_id: str, sim_time: float) -> dict[str, Any]:
        with self._lock:
            p = self.ensure_robot(robot_id)
            if p.in_maintenance:
                raise ValueError(f"robot {robot_id!r} is already in maintenance")
            p.in_maintenance = True
            p.maintenance_started_at = round(sim_time, 2)
            self._seq += 1
            self.history.appendleft(
                {
                    "event_id": f"MNT-{self._seq:04d}",
                    "robot_id": robot_id,
                    "kind": "MAINTENANCE_START",
                    "detail": "Robot pulled from service for maintenance bay inspection",
                    "sim_time": round(sim_time, 2),
                    "ts": round(time.time(), 2),
                }
            )
            return p.to_dict()

    def complete_maintenance(self, robot_id: str, sim_time: float) -> dict[str, Any]:
        with self._lock:
            p = self.ensure_robot(robot_id)
            if not p.in_maintenance:
                raise ValueError(f"robot {robot_id!r} is not in maintenance")
            p.in_maintenance = False
            p.maintenance_started_at = None
            p.last_service_at = round(sim_time, 2)
            p.active_faults.clear()
            p.motor_health = min(100.0, max(p.motor_health, 98.0))
            p.wheel_wear_pct = min(p.wheel_wear_pct, 2.0)
            p.battery_soh = min(100.0, max(p.battery_soh, 97.0))
            p.motor_temp_c = 28.0
            for job in self.scheduled:
                if job["robot_id"] == robot_id and job["status"] == "SCHEDULED":
                    job["status"] = "COMPLETED"
            self._seq += 1
            self.history.appendleft(
                {
                    "event_id": f"MNT-{self._seq:04d}",
                    "robot_id": robot_id,
                    "kind": "MAINTENANCE_COMPLETE",
                    "detail": "Completed maintenance: faults cleared, motor & wear restored (simulated)",
                    "sim_time": round(sim_time, 2),
                    "ts": round(time.time(), 2),
                }
            )
            return p.to_dict()

    def snapshot(self, robot_ids: list[str] | None = None) -> dict[str, Any]:
        with self._lock:
            ids = robot_ids if robot_ids is not None else sorted(self.profiles)
            items = [self.ensure_robot(rid).to_dict() for rid in sorted(ids)]
            alerts = [
                {
                    "robot_id": p["robot_id"],
                    "status": p["maintenance_status"],
                    "health_score": p["health_score"],
                    "faults": p["active_faults"],
                    "predicted_rul_hours": p["predicted_rul_hours"],
                }
                for p in items
                if p["maintenance_status"] in ("SERVICE_DUE", "MONITOR", "IN_MAINTENANCE")
            ]
            avg_health = round(sum(p["health_score"] for p in items) / max(1, len(items)), 1)
            total_downtime = round(sum(p["downtime_s"] for p in items), 1)
            return {
                "disclaimer": "Simulated health model — not real hardware diagnostics.",
                "summary": {
                    "avg_health_score": avg_health,
                    "healthy_count": sum(1 for p in items if p["maintenance_status"] == "HEALTHY"),
                    "monitor_count": sum(1 for p in items if p["maintenance_status"] == "MONITOR"),
                    "service_due_count": sum(1 for p in items if p["maintenance_status"] == "SERVICE_DUE"),
                    "in_maintenance_count": sum(1 for p in items if p["maintenance_status"] == "IN_MAINTENANCE"),
                    "total_downtime_s": total_downtime,
                },
                "profiles": items,
                "alerts": alerts,
                "scheduled": list(reversed(self.scheduled[-25:])),
                "history": list(self.history)[:30],
            }

    def reset(self) -> None:
        with self._lock:
            self.profiles.clear()
            self.history.clear()
            self.scheduled.clear()
            self._seq = 0
