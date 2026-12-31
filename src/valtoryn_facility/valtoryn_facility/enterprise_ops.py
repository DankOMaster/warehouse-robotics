"""Enterprise warehouse operations: incident detection, lifecycle, and resolution.

Composes existing coordinator, reassignment, recovery, deadlock/traffic,
charging, inventory, analytics, SLA, scheduling, and notification modules
without duplicating them or modifying ``FleetCoordinator`` / ``TwinEngine`` MROs.

All automated recovery actions are bounded, idempotent, and safety-preserving:
they never clear emergency stops, bypass ``NEEDS_VERIFICATION`` holds, or force
motion on unavailable/paused-by-estop robots.
"""
from __future__ import annotations

import math
import threading
from collections import deque
from pathlib import Path
from typing import Any, Mapping

from .ops_detection import collect_detected_incidents
from .ops_models import (
    INC_SEV_RANK,
    VALID_INCIDENT_TRANSITIONS,
    DetectionThresholds,
    IncidentCategory,
    IncidentSeverity,
    IncidentStatus,
    OperationalIncident,
    notif_severity_for,
)
from .ops_notifications import (
    NotificationDispatcher,
    NotificationKind,
    NotificationSeverity,
    parse_escalation_rules,
)
from .ops_scheduler import rank_tasks, workload_fairness_report
from .sla_management import SlaManager, load_sla_config

DEFAULT_SLA_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "ops" / "sla-policies.yaml"

__all__ = [
    "DetectionThresholds",
    "EnterpriseOpsManager",
    "IncidentCategory",
    "IncidentSeverity",
    "IncidentStatus",
    "OperationalIncident",
    "VALID_INCIDENT_TRANSITIONS",
]


class EnterpriseOpsManager:
    """Unified SLA tracking, incident detection/lifecycle, and safe recovery."""

    def __init__(
        self,
        service: Any,
        *,
        config_path: Path | str | None = None,
        max_incidents: int = 500,
    ) -> None:
        self.service = service
        cfg_file = Path(config_path) if config_path is not None else (
            DEFAULT_SLA_CONFIG_PATH if DEFAULT_SLA_CONFIG_PATH.is_file() else None
        )
        policies, raw_detection, raw_escalations = load_sla_config(cfg_file)
        self.thresholds = DetectionThresholds.from_mapping(raw_detection)
        self.sla = SlaManager(policies)
        esc_rules = parse_escalation_rules(raw_escalations) if raw_escalations else None
        self.notifications = NotificationDispatcher(rules=esc_rules)

        self._lock = threading.RLock()
        self._seq = 0
        self._active_by_key: dict[str, OperationalIncident] = {}
        self._by_id: dict[str, OperationalIncident] = {}
        self._history: deque[OperationalIncident] = deque(maxlen=max(50, int(max_incidents)))
        self._last_downtime_t: float | None = None
        self._downtime_s: dict[str, float] = {}
        self._uptime_s: dict[str, float] = {}
        self._recovery_attempts_total = 0
        self._recovery_successes_total = 0
        self._recovery_failures_total = 0

    def _next_id(self) -> str:
        self._seq += 1
        return f"OPS-{self._seq:05d}"

    def _zone_for_node(self, node_id: str) -> str:
        if not node_id:
            return ""
        facility = getattr(self.service, "facility", None)
        if facility is None:
            return ""
        for zone in getattr(facility, "zones", {}).values():
            if node_id in getattr(zone, "nodes", ()):
                return str(zone.id)
        return ""

    def _is_robot_estopped(self, robot_id: str) -> bool:
        twin = getattr(self.service, "twin", None)
        if twin is None:
            return False
        if bool(getattr(twin, "global_estop", False)):
            return True
        estops = getattr(twin, "robot_estops", None) or {}
        return bool(estops.get(robot_id, False))

    def _sync_orders_and_downtime(self, now: float) -> list[dict[str, Any]]:
        coord = self.service.coordinator
        ts = float(now)

        if self._last_downtime_t is None or ts < self._last_downtime_t:
            self._last_downtime_t = ts
        else:
            dt = ts - self._last_downtime_t
            self._last_downtime_t = ts
            for rid in coord.robots:
                lc = coord.robot_lifecycle_state(rid).value
                down = (
                    rid in coord.offline
                    or rid in coord.paused
                    or lc in ("UNAVAILABLE", "MAINTENANCE")
                    or self._is_robot_estopped(rid)
                )
                if down:
                    self._downtime_s[rid] = self._downtime_s.get(rid, 0.0) + dt
                else:
                    self._uptime_s[rid] = self._uptime_s.get(rid, 0.0) + dt

        eta_by_order: dict[str, float | None] = {}
        for order in coord._by_id.values():
            zone = self._zone_for_node(order.request.dropoff_node or order.request.pickup_node)
            self.sla.register_order(
                order.order_id,
                order.request.priority,
                order.created_at,
                deadline_s=order.request.deadline_s,
                zone=zone,
            )
            if order.started_at is not None:
                self.sla.record_start(order.order_id, order.started_at)
            state_val = order.state.value
            if state_val == "COMPLETED" and order.completed_at is not None:
                self.sla.record_completion(order.order_id, order.completed_at)
            elif state_val in ("CANCELLED", "REJECTED"):
                self.sla.record_completion(order.order_id, order.completed_at or ts, cancelled=True)
            elif state_val == "FAILED":
                self.sla.record_completion(order.order_id, order.completed_at or ts)
            elif order.robot_id:
                prog = getattr(coord, "_progress", {}).get(order.robot_id)
                if isinstance(prog, Mapping) and prog.get("eta_s") is not None:
                    eta_val = float(prog["eta_s"])
                    if math.isfinite(eta_val):
                        eta_by_order[order.order_id] = max(0.0, eta_val)

        return self.sla.evaluate(ts, eta_by_order=eta_by_order)

    def _raise_or_refresh(
        self,
        category: IncidentCategory,
        severity: IncidentSeverity,
        description: str,
        *,
        now: float,
        robot_id: str = "",
        task_id: str = "",
        order_id: str = "",
        zone: str = "",
        impact_assessment: Mapping[str, Any] | None = None,
        recommended_action: str = "",
    ) -> tuple[OperationalIncident, bool]:
        key = f"{category.value}:{robot_id}:{task_id}:{order_id}:{zone}"
        ts = float(now)
        with self._lock:
            existing = self._active_by_key.get(key)
            if existing is not None:
                existing.occurrences += 1
                existing.updated_at = ts
                if INC_SEV_RANK[severity] > INC_SEV_RANK[existing.severity]:
                    existing.severity = severity
                existing.description = description
                if impact_assessment is not None:
                    existing.impact_assessment = dict(impact_assessment)
                return existing, False

            inc = OperationalIncident(
                incident_id=self._next_id(),
                category=category,
                severity=severity,
                status=IncidentStatus.DETECTED,
                description=description,
                dedup_key=key,
                detected_at=ts,
                updated_at=ts,
                robot_id=robot_id,
                task_id=task_id,
                order_id=order_id,
                zone=zone,
                impact_assessment=dict(impact_assessment or {}),
                recommended_action=recommended_action,
                max_attempts=self.thresholds.max_recovery_attempts,
                next_retry_at=ts,
            )
            if self._history.maxlen is not None and len(self._history) >= self._history.maxlen:
                evicted = self._history[0]
                if evicted.incident_id not in {i.incident_id for i in self._active_by_key.values()}:
                    self._by_id.pop(evicted.incident_id, None)
            self._active_by_key[key] = inc
            self._by_id[inc.incident_id] = inc
            self._history.append(inc)

        kind = NotificationKind.INCIDENT_DETECTED
        if category is IncidentCategory.SLA_BREACH:
            kind = NotificationKind.SLA_BREACH
        elif category is IncidentCategory.ORDER_DELAY:
            kind = NotificationKind.ORDER_DELAY
        elif category is IncidentCategory.ROBOT_UNAVAILABLE:
            kind = NotificationKind.ROBOT_DOWNTIME
        elif category is IncidentCategory.INVENTORY_MISMATCH:
            kind = NotificationKind.INVENTORY_MISMATCH
        self.notifications.emit(
            kind,
            notif_severity_for(severity),
            f"{category.value}: {inc.incident_id}",
            description,
            entity_key=key,
            now=ts,
            metadata={"incident_id": inc.incident_id, "robot_id": robot_id, "order_id": order_id, "zone": zone},
        )
        return inc, True

    def _auto_resolve_absent(self, seen_keys: set[str], now: float) -> list[str]:
        resolved: list[str] = []
        with self._lock:
            for key, inc in list(self._active_by_key.items()):
                if key in seen_keys:
                    continue
                inc.status = IncidentStatus.RESOLVED
                inc.resolved_at = float(now)
                inc.updated_at = float(now)
                inc.resolution_note = "condition cleared"
                inc.recovery_history.append({"timestamp": round(float(now), 3), "action": "auto_resolve", "ok": True, "detail": "condition cleared"})
                self._active_by_key.pop(key, None)
                resolved.append(inc.incident_id)
        return resolved

    def detect_all(self, now: float) -> dict[str, Any]:
        """Run full read-only detection against real coordinator/twin/SLA state."""
        ts = float(now)
        sla_events = self._sync_orders_and_downtime(ts)
        for evt in sla_events:
            if evt["event"] == "SLA_AT_RISK":
                self.notifications.emit(
                    NotificationKind.SLA_WARNING,
                    NotificationSeverity.WARNING,
                    f"SLA warning: {evt['order_id']}",
                    f"Order {evt['order_id']} ({evt['priority']}) is at risk (score={evt.get('risk_score')})",
                    entity_key=f"sla-warn:{evt['order_id']}",
                    now=ts,
                    metadata=evt,
                )

        findings = collect_detected_incidents(
            self.service,
            self.sla,
            self.thresholds,
            now=ts,
            downtime_s=self._downtime_s,
            zone_for_node=self._zone_for_node,
            is_estopped=self._is_robot_estopped,
        )
        seen_keys: set[str] = set()
        created: list[str] = []
        for f in findings:
            inc, is_new = self._raise_or_refresh(
                f["category"],
                f["severity"],
                f["description"],
                now=ts,
                robot_id=f["robot_id"],
                task_id=f["task_id"],
                order_id=f["order_id"],
                zone=f["zone"],
                impact_assessment=f["impact_assessment"],
                recommended_action=f["recommended_action"],
            )
            seen_keys.add(inc.dedup_key)
            if is_new:
                created.append(inc.incident_id)

        auto_resolved = self._auto_resolve_absent(seen_keys, ts)
        escalations = self.notifications.evaluate_escalations(self.list_incidents(), now=ts)
        return {
            "timestamp": round(ts, 3),
            "created": created,
            "auto_resolved": auto_resolved,
            "sla_events": sla_events,
            "escalations": escalations,
            "active_count": len(self._active_by_key),
        }

    def _execute_recovery(self, inc: OperationalIncident, now: float) -> tuple[bool, str]:
        """Run one safe, idempotent recovery step using existing subsystems."""
        coord = self.service.coordinator
        if inc.robot_id and self._is_robot_estopped(inc.robot_id):
            return False, "skipped: robot emergency stop is active (safety interlock preserved)"
        if inc.category in (
            IncidentCategory.ROBOT_UNAVAILABLE,
            IncidentCategory.COMMUNICATION_FAILURE,
            IncidentCategory.TASK_TIMEOUT,
            IncidentCategory.REPEATED_NAV_FAILURE,
        ):
            res = coord.reconcile_reassignments(now)
            reassigned = len(res.get("reassigned", ()) or ())
            return reassigned > 0, f"reconcile_reassignments reassigned={reassigned}"
        if inc.category in (IncidentCategory.DEADLOCK, IncidentCategory.FLEET_CONGESTION):
            res = coord.resolve_deadlocks(now)
            actions = len(res) if isinstance(res, list) else 0
            return actions > 0 or not coord.detect_deadlocks(), f"resolve_deadlocks actions={actions}"
        if inc.category is IncidentCategory.CHARGING_DELAY:
            res = coord.evaluate_charging_and_energy(now)
            return True, f"charging schedule re-evaluated: {list(res.keys())[:4]}"
        if inc.category in (IncidentCategory.SLA_BREACH, IncidentCategory.ORDER_DELAY):
            ranked = self.prioritized_tasks(now)
            assigned = coord.assign_pending()
            return bool(assigned), f"reprioritized {len(ranked)} task(s); assigned={len(assigned)}"
        return False, f"operator action required for {inc.category.value}"

    def resolve_incidents(self, now: float) -> dict[str, Any]:
        """Attempt bounded, backoff-gated recovery on eligible active incidents."""
        ts = float(now)
        actions: list[dict[str, Any]] = []
        with self._lock:
            candidates = list(self._active_by_key.values())
        for inc in candidates:
            if inc.status in (IncidentStatus.RESOLVED, IncidentStatus.ESCALATED):
                continue
            if inc.attempts >= inc.max_attempts:
                self.escalate_incident(inc.incident_id, reason="max automated recovery attempts reached", now=ts)
                continue
            if ts < inc.next_retry_at:
                continue

            inc.status = IncidentStatus.RECOVERY_IN_PROGRESS
            inc.attempts += 1
            inc.updated_at = ts
            self._recovery_attempts_total += 1
            try:
                ok, detail = self._execute_recovery(inc, ts)
            except Exception as exc:  # noqa: BLE001 - record failure and back off
                ok, detail = False, f"{type(exc).__name__}: {exc}"

            inc.recovery_history.append({"timestamp": round(ts, 3), "attempt": inc.attempts, "ok": ok, "detail": detail})
            if ok:
                self._recovery_successes_total += 1
                inc.status = IncidentStatus.INVESTIGATING
            else:
                self._recovery_failures_total += 1
                backoff = min(
                    self.thresholds.recovery_max_backoff_s,
                    self.thresholds.recovery_retry_delay_s
                    * (self.thresholds.recovery_backoff_multiplier ** max(0, inc.attempts - 1)),
                )
                inc.next_retry_at = ts + backoff
                if inc.attempts >= inc.max_attempts:
                    self.escalate_incident(inc.incident_id, reason=f"recovery failed after {inc.attempts} attempts: {detail}", now=ts)
                    self.notifications.emit(
                        NotificationKind.RECOVERY_FAILED,
                        NotificationSeverity.CRITICAL,
                        f"Recovery failed: {inc.incident_id}",
                        detail,
                        entity_key=f"rec-fail:{inc.incident_id}",
                        now=ts,
                        metadata={"incident_id": inc.incident_id, "attempts": inc.attempts},
                    )
                else:
                    inc.status = IncidentStatus.INVESTIGATING
            actions.append({"incident_id": inc.incident_id, "attempt": inc.attempts, "ok": ok, "detail": detail, "status": inc.status.value})
        return {"timestamp": round(ts, 3), "actions": actions}

    def run_cycle(self, now: float) -> dict[str, Any]:
        """Run detection, bounded autonomous recovery, and SLA refresh."""
        det = self.detect_all(now)
        rec = self.resolve_incidents(now)
        return {"detection": det, "recovery": rec}

    def transition_incident(self, incident_id: str, new_status: IncidentStatus, *, now: float, note: str = "", actor: str = "operator") -> OperationalIncident:
        with self._lock:
            inc = self._by_id.get(incident_id)
            if inc is None:
                raise KeyError(f"unknown incident {incident_id!r}")
            if new_status != inc.status and new_status not in VALID_INCIDENT_TRANSITIONS[inc.status]:
                raise ValueError(f"invalid incident transition {inc.status.value} -> {new_status.value}")
            inc.status = new_status
            inc.updated_at = float(now)
            if new_status is IncidentStatus.RESOLVED:
                inc.resolved_at = float(now)
                inc.resolution_note = note or inc.resolution_note or f"resolved by {actor}"
                self._active_by_key.pop(inc.dedup_key, None)
            if note:
                inc.notes.append({"timestamp": round(float(now), 3), "actor": actor, "note": note})
            return inc

    def acknowledge_incident(self, incident_id: str, *, operator: str = "operator", now: float, note: str = "") -> OperationalIncident:
        with self._lock:
            inc = self._by_id.get(incident_id)
            if inc is None:
                raise KeyError(f"unknown incident {incident_id!r}")
            inc.acknowledged_by = operator.strip() or "operator"
            inc.acknowledged_at = float(now)
            if inc.status is IncidentStatus.DETECTED:
                inc.status = IncidentStatus.INVESTIGATING
            inc.updated_at = float(now)
            if note:
                inc.notes.append({"timestamp": round(float(now), 3), "actor": inc.acknowledged_by, "note": note})
            return inc

    def assign_incident(self, incident_id: str, assignee: str, *, now: float, actor: str = "operator") -> OperationalIncident:
        with self._lock:
            inc = self._by_id.get(incident_id)
            if inc is None:
                raise KeyError(f"unknown incident {incident_id!r}")
            inc.assignee = assignee.strip()
            inc.updated_at = float(now)
            inc.notes.append({"timestamp": round(float(now), 3), "actor": actor, "note": f"assigned to {inc.assignee}"})
            return inc

    def add_incident_note(self, incident_id: str, note: str, *, actor: str = "operator", now: float) -> OperationalIncident:
        with self._lock:
            inc = self._by_id.get(incident_id)
            if inc is None:
                raise KeyError(f"unknown incident {incident_id!r}")
            inc.notes.append({"timestamp": round(float(now), 3), "actor": actor, "note": note})
            inc.updated_at = float(now)
            return inc

    def escalate_incident(self, incident_id: str, *, reason: str, now: float, actor: str = "system") -> OperationalIncident:
        with self._lock:
            inc = self._by_id.get(incident_id)
            if inc is None:
                raise KeyError(f"unknown incident {incident_id!r}")
            if inc.status is IncidentStatus.RESOLVED:
                return inc
            inc.status = IncidentStatus.ESCALATED
            inc.escalation_level += 1
            inc.updated_at = float(now)
            inc.notes.append({"timestamp": round(float(now), 3), "actor": actor, "note": f"escalated: {reason}"})
            return inc

    def get_incident(self, incident_id: str) -> dict[str, Any] | None:
        with self._lock:
            inc = self._by_id.get(incident_id)
            return None if inc is None else inc.to_dict()

    def list_incidents(
        self,
        *,
        status: str = "",
        severity: str = "",
        category: str = "",
        robot_id: str = "",
        order_id: str = "",
        zone: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        st_f, sev_f, cat_f = status.strip().upper(), severity.strip().upper(), category.strip().upper()
        rid_f, oid_f, zone_f = robot_id.strip().lower(), order_id.strip().lower(), zone.strip().lower()
        with self._lock:
            out: list[OperationalIncident] = []
            for inc in reversed(self._history):
                if st_f and inc.status.value != st_f:
                    continue
                if sev_f and inc.severity.value != sev_f:
                    continue
                if cat_f and inc.category.value != cat_f:
                    continue
                if rid_f and rid_f not in inc.robot_id.lower():
                    continue
                if oid_f and oid_f not in inc.order_id.lower() and oid_f not in inc.task_id.lower():
                    continue
                if zone_f and zone_f not in inc.zone.lower():
                    continue
                if from_t is not None and inc.detected_at < from_t:
                    continue
                if to_t is not None and inc.detected_at > to_t:
                    continue
                out.append(inc)
                if len(out) >= max(1, limit):
                    break
            return [i.to_dict() for i in out]

    def prioritized_tasks(self, now: float) -> list[dict[str, Any]]:
        coord = self.service.coordinator
        orders = list(coord._pending) + list(coord._active.values())
        sla_recs = {r.order_id: r for r in (self.sla.get_record(o.order_id) for o in orders) if r is not None}
        requeued = set(getattr(coord, "_requeued_from", {}).keys())
        return [r.to_dict() for r in rank_tasks(orders, sla_recs, now=now, starvation_age_s=self.thresholds.starvation_age_s, requeued_order_ids=requeued)]

    def overview(
        self,
        now: float,
        *,
        severity: str = "",
        category: str = "",
        robot_id: str = "",
        order_id: str = "",
        zone: str = "",
        from_t: float | None = None,
        to_t: float | None = None,
    ) -> dict[str, Any]:
        """Read-only enterprise operations overview computed strictly from real data."""
        self._sync_orders_and_downtime(now)
        coord = self.service.coordinator
        analytics = coord.analytics()
        incidents = self.list_incidents(
            severity=severity, category=category, robot_id=robot_id, order_id=order_id, zone=zone, from_t=from_t, to_t=to_t, limit=500
        )
        active = [i for i in incidents if i["status"] != IncidentStatus.RESOLVED.value]
        sev_dist = {s.value: 0 for s in IncidentSeverity}
        for inc in active:
            sev_dist[inc["severity"]] += 1

        total_up, total_down = sum(self._uptime_s.values()), sum(self._downtime_s.values())
        avail_pct = round((total_up / (total_up + total_down)) * 100.0, 2) if (total_up + total_down) > 0.0 else None
        rec_total = self._recovery_successes_total + self._recovery_failures_total
        rec_rate = round((self._recovery_successes_total / rec_total) * 100.0, 2) if rec_total > 0 else None
        workloads = {rid: float(info.get("orders_completed", 0)) for rid, info in analytics.get("robots", {}).items()}
        return {
            "evidence": "software_state",
            "timestamp": round(float(now), 3),
            "sla": self.sla.compliance_metrics(zone=zone, from_t=from_t, to_t=to_t),
            "incidents": {"active_count": len(active), "total_filtered": len(incidents), "severity_distribution": sev_dist, "active": active[:50]},
            "fleet": {
                "robot_count": len(coord.robots),
                "available_now": sum(1 for r in coord.robots.values() if r.available),
                "availability_pct": avail_pct,
                "total_downtime_s": round(total_down, 3),
                "downtime_by_robot_s": {k: round(v, 3) for k, v in sorted(self._downtime_s.items())},
                "fairness": workload_fairness_report(workloads),
            },
            "throughput": {
                "completed_per_hour": analytics.get("completed_per_hour"),
                "avg_task_execution_s": analytics.get("avg_cycle_time_s"),
                "avg_queue_wait_s": analytics.get("avg_queue_wait_s"),
                "orders_by_state": analytics.get("orders_by_state", {}),
            },
            "recovery": {
                "attempts": self._recovery_attempts_total,
                "successes": self._recovery_successes_total,
                "failures": self._recovery_failures_total,
                "success_rate_pct": rec_rate,
            },
            "congestion_hotspots": analytics.get("bottlenecks", {}),
            "notifications": self.notifications.summary(),
        }
