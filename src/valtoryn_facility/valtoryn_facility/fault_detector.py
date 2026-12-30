#!/usr/bin/env python3
"""Modular fault detection, classification, and resilience metrics subsystem.

Complements ``FleetCoordinator``, ``robot_lifecycle.py``, and ``health_engine.py``
by classifying operational faults with configurable thresholds, anti-false-positive
debounce windows, structured fault records, and event-derived MTTD/MTTR metrics.
"""
from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from .coordinator import FleetCoordinator, OrderState

logger = logging.getLogger("valtoryn.fault_detector")


class FaultCategory(str, Enum):
    HEARTBEAT_TIMEOUT = "HEARTBEAT_TIMEOUT"
    COMMUNICATION_LOSS = "COMMUNICATION_LOSS"
    NAVIGATION_FAILURE = "NAVIGATION_FAILURE"
    REPEATED_PLANNING_FAILURE = "REPEATED_PLANNING_FAILURE"
    TASK_EXECUTION_TIMEOUT = "TASK_EXECUTION_TIMEOUT"
    BATTERY_CRITICAL = "BATTERY_CRITICAL"
    ROBOT_STUCK = "ROBOT_STUCK"
    UNEXPECTED_STATE_TRANSITION = "UNEXPECTED_STATE_TRANSITION"
    COORDINATOR_FAILURE = "COORDINATOR_FAILURE"


class FaultSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class FaultThresholds:
    """Configurable fault detection thresholds with anti-false-positive debounce."""

    heartbeat_timeout_s: float = 10.0
    comms_loss_timeout_s: float = 20.0
    task_timeout_s: float = 120.0
    battery_critical_pct: float = 20.0
    stuck_duration_s: float = 15.0
    max_planning_failures: int = 3
    debounce_samples: int = 2
    coordinator_stall_s: float = 30.0


@dataclass
class DetectedFault:
    """Structured record for a classified fault event."""

    fault_id: str
    robot_id: str
    category: FaultCategory
    detected_at: float
    severity: FaultSeverity
    robot_state: str
    task_id: str = ""
    recovery_status: str = "FAULT_DETECTED"
    detail: str = ""
    injected_at: float | None = None
    recovered_at: float | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["severity"] = self.severity.value
        data["detected_at"] = round(self.detected_at, 3)
        if self.injected_at is not None:
            data["injected_at"] = round(self.injected_at, 3)
        if self.recovered_at is not None:
            data["recovered_at"] = round(self.recovered_at, 3)
        return data


class FaultDetector:
    """Thread-safe fault detector with debounce suppression and real MTTD/MTTR tracking."""

    def __init__(self, thresholds: FaultThresholds | None = None, *, max_history: int = 500) -> None:
        self.thresholds = thresholds or FaultThresholds()
        self._lock = threading.RLock()
        self._seq = 0
        self._active: dict[tuple[str, FaultCategory], DetectedFault] = {}
        self._history: deque[DetectedFault] = deque(maxlen=max_history)
        self._debounce_counts: dict[tuple[str, FaultCategory], int] = {}
        self._planning_failures: dict[str, int] = {}
        self._detection_latencies_s: list[float] = []
        self._recovery_latencies_s: list[float] = []

    def _next_id(self) -> str:
        self._seq += 1
        return f"flt-{self._seq:05d}"

    def _record(
        self,
        robot_id: str,
        category: FaultCategory,
        severity: FaultSeverity,
        now: float,
        robot_state: str,
        *,
        task_id: str = "",
        detail: str = "",
        immediate: bool = False,
        injected_at: float | None = None,
    ) -> DetectedFault | None:
        key = (robot_id, category)
        with self._lock:
            if key in self._active:
                return self._active[key]
            if not immediate:
                cnt = self._debounce_counts.get(key, 0) + 1
                self._debounce_counts[key] = cnt
                if cnt < max(1, self.thresholds.debounce_samples):
                    return None
            self._debounce_counts.pop(key, None)
            fault = DetectedFault(
                fault_id=self._next_id(),
                robot_id=robot_id,
                category=category,
                detected_at=float(now),
                severity=severity,
                robot_state=robot_state,
                task_id=task_id,
                detail=detail,
                injected_at=injected_at,
            )
            self._active[key] = fault
            self._history.append(fault)
            if injected_at is not None and now >= injected_at:
                self._detection_latencies_s.append(float(now - injected_at))
            logger.warning(
                "fault_detected id=%s robot=%s category=%s severity=%s task=%s detail=%s",
                fault.fault_id,
                robot_id,
                category.value,
                severity.value,
                task_id,
                detail,
            )
            return fault

    def clear_debounce(self, robot_id: str, category: FaultCategory) -> None:
        with self._lock:
            self._debounce_counts.pop((robot_id, category), None)

    def mark_recovered(self, robot_id: str, category: FaultCategory, now: float) -> DetectedFault | None:
        with self._lock:
            fault = self._active.pop((robot_id, category), None)
            if fault is None:
                return None
            fault.recovery_status = "RECOVERED"
            fault.recovered_at = float(now)
            if now >= fault.detected_at:
                self._recovery_latencies_s.append(float(now - fault.detected_at))
            logger.info(
                "fault_recovered id=%s robot=%s category=%s mttr_s=%.2f",
                fault.fault_id,
                robot_id,
                category.value,
                now - fault.detected_at,
            )
            return fault

    def record_planning_failure(
        self, robot_id: str, now: float, *, robot_state: str = "BUSY", task_id: str = "", detail: str = ""
    ) -> DetectedFault | None:
        with self._lock:
            cnt = self._planning_failures.get(robot_id, 0) + 1
            self._planning_failures[robot_id] = cnt
            if cnt < self.thresholds.max_planning_failures:
                return None
        return self._record(
            robot_id,
            FaultCategory.REPEATED_PLANNING_FAILURE,
            FaultSeverity.HIGH,
            now,
            robot_state,
            task_id=task_id,
            detail=detail or f"{cnt} consecutive planning failures",
            immediate=True,
        )

    def reset_planning_failures(self, robot_id: str) -> None:
        with self._lock:
            self._planning_failures.pop(robot_id, None)

    def record_explicit_fault(
        self,
        robot_id: str,
        category: FaultCategory,
        severity: FaultSeverity,
        now: float,
        *,
        robot_state: str = "UNKNOWN",
        task_id: str = "",
        detail: str = "",
        injected_at: float | None = None,
    ) -> DetectedFault:
        """Record an immediate, explicitly classified fault (e.g. nav failure or coordinator stall)."""
        fault = self._record(
            robot_id,
            category,
            severity,
            now,
            robot_state,
            task_id=task_id,
            detail=detail,
            immediate=True,
            injected_at=injected_at,
        )
        assert fault is not None
        return fault

    def scan_coordinator(
        self,
        coord: FleetCoordinator,
        now: float,
        *,
        last_coordinator_tick_t: float | None = None,
    ) -> list[DetectedFault]:
        """Inspect live coordinator state and emit any newly confirmed faults."""
        th = self.thresholds
        found: list[DetectedFault] = []

        if last_coordinator_tick_t is not None and (now - last_coordinator_tick_t) >= th.coordinator_stall_s:
            flt = self._record(
                "coordinator",
                FaultCategory.COORDINATOR_FAILURE,
                FaultSeverity.CRITICAL,
                now,
                "STALLED",
                detail=f"no tick for {now - last_coordinator_tick_t:.1f}s",
                immediate=True,
            )
            if flt is not None:
                found.append(flt)

        for rid, robot in sorted(coord.robots.items()):
            lc = coord.robot_lifecycle_state(rid).value
            active_order = coord.active_order(rid)
            task_id = active_order.order_id if active_order is not None else ""

            # Heartbeat / communication loss
            last_hb = coord.last_heartbeat.get(rid)
            if last_hb is not None:
                age = now - last_hb
                if age >= th.comms_loss_timeout_s:
                    flt = self._record(
                        rid,
                        FaultCategory.COMMUNICATION_LOSS,
                        FaultSeverity.CRITICAL,
                        now,
                        lc,
                        task_id=task_id,
                        detail=f"comms silent for {age:.1f}s",
                    )
                    if flt is not None:
                        found.append(flt)
                elif age >= th.heartbeat_timeout_s:
                    flt = self._record(
                        rid,
                        FaultCategory.HEARTBEAT_TIMEOUT,
                        FaultSeverity.HIGH,
                        now,
                        lc,
                        task_id=task_id,
                        detail=f"heartbeat age {age:.1f}s >= {th.heartbeat_timeout_s:.1f}s",
                    )
                    if flt is not None:
                        found.append(flt)
                else:
                    self.clear_debounce(rid, FaultCategory.HEARTBEAT_TIMEOUT)
                    self.clear_debounce(rid, FaultCategory.COMMUNICATION_LOSS)

            # Battery critical
            batt_pct = robot.battery * 100.0
            if batt_pct <= th.battery_critical_pct:
                flt = self._record(
                    rid,
                    FaultCategory.BATTERY_CRITICAL,
                    FaultSeverity.HIGH,
                    now,
                    lc,
                    task_id=task_id,
                    detail=f"battery {batt_pct:.1f}% <= {th.battery_critical_pct:.1f}%",
                )
                if flt is not None:
                    found.append(flt)
            else:
                self.clear_debounce(rid, FaultCategory.BATTERY_CRITICAL)

            # Task execution timeout
            if (
                active_order is not None
                and active_order.state is OrderState.IN_PROGRESS
                and active_order.started_at is not None
            ):
                elapsed = now - active_order.started_at
                if elapsed >= th.task_timeout_s:
                    flt = self._record(
                        rid,
                        FaultCategory.TASK_EXECUTION_TIMEOUT,
                        FaultSeverity.HIGH,
                        now,
                        lc,
                        task_id=task_id,
                        detail=f"task {task_id} elapsed {elapsed:.1f}s >= {th.task_timeout_s:.1f}s",
                    )
                    if flt is not None:
                        found.append(flt)
                else:
                    self.clear_debounce(rid, FaultCategory.TASK_EXECUTION_TIMEOUT)

        return found

    def active_faults(self) -> list[dict[str, Any]]:
        with self._lock:
            return [f.to_dict() for f in self._active.values()]

    def fault_history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return [f.to_dict() for f in list(self._history)[-limit:]]

    def metrics(self, *, total_robots: int = 1, unavailable_robots: int = 0) -> dict[str, Any]:
        """Return real event-derived MTTD, MTTR, recovery rate, and fleet availability."""
        with self._lock:
            total = len(self._history)
            recovered = sum(1 for f in self._history if f.recovery_status == "RECOVERED")
            mttd = (
                round(sum(self._detection_latencies_s) / len(self._detection_latencies_s), 3)
                if self._detection_latencies_s
                else None
            )
            mttr = (
                round(sum(self._recovery_latencies_s) / len(self._recovery_latencies_s), 3)
                if self._recovery_latencies_s
                else None
            )
            avail = round(max(0.0, (total_robots - unavailable_robots) / max(1, total_robots)) * 100.0, 1)
            return {
                "total_faults_detected": total,
                "active_fault_count": len(self._active),
                "recovered_fault_count": recovered,
                "recovery_success_rate_pct": round((recovered / total) * 100.0, 1) if total else None,
                "mttd_s": mttd,
                "mttr_s": mttr,
                "fleet_availability_pct": avail,
            }
