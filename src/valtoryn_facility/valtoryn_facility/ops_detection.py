"""Read-only operational incident detectors inspecting live fleet/SLA state."""
from __future__ import annotations

from typing import Any, Callable

from .ops_models import DetectionThresholds, IncidentCategory, IncidentSeverity
from .sla_management import SlaManager, SlaState


def collect_detected_incidents(
    service: Any,
    sla: SlaManager,
    thresholds: DetectionThresholds,
    *,
    now: float,
    downtime_s: dict[str, float],
    zone_for_node: Callable[[str], str],
    is_estopped: Callable[[str], bool],
) -> list[dict[str, Any]]:
    """Return candidate incident dicts across all 11 operational categories."""
    ts = float(now)
    coord = service.coordinator
    findings: list[dict[str, Any]] = []

    def emit(
        cat: IncidentCategory,
        sev: IncidentSeverity,
        desc: str,
        *,
        robot_id: str = "",
        task_id: str = "",
        order_id: str = "",
        zone: str = "",
        impact_assessment: dict[str, Any] | None = None,
        recommended_action: str = "",
    ) -> None:
        findings.append(
            {
                "category": cat,
                "severity": sev,
                "description": desc,
                "robot_id": robot_id,
                "task_id": task_id,
                "order_id": order_id,
                "zone": zone,
                "impact_assessment": impact_assessment or {},
                "recommended_action": recommended_action,
            }
        )

    # 1 & 2. Robot unavailable / communication failure
    for rid, robot in sorted(coord.robots.items()):
        lc = coord.robot_lifecycle_state(rid).value
        zone = zone_for_node(robot.at_node)
        if lc == "UNAVAILABLE":
            down_s = downtime_s.get(rid, 0.0)
            if down_s >= thresholds.robot_unavailable_after_s or rid in coord.failure_records:
                emit(
                    IncidentCategory.ROBOT_UNAVAILABLE,
                    IncidentSeverity.CRITICAL if is_estopped(rid) else IncidentSeverity.HIGH,
                    f"Robot {rid} is unavailable ({lc}, downtime={down_s:.1f}s)",
                    robot_id=rid,
                    zone=zone,
                    impact_assessment={
                        "affected_robot": rid,
                        "downtime_s": round(down_s, 1),
                        "active_order": coord.active_order(rid),
                    },
                    recommended_action="reassign_tasks_and_verify_robot_health",
                )
        if rid in coord.offline:
            offline_since = float(getattr(coord, "_offline_since", {}).get(rid, ts))
            age = max(0.0, ts - offline_since)
            if age >= thresholds.comms_failure_after_s:
                emit(
                    IncidentCategory.COMMUNICATION_FAILURE,
                    IncidentSeverity.HIGH,
                    f"Robot {rid} offline for {age:.1f}s",
                    robot_id=rid,
                    zone=zone,
                    impact_assessment={"affected_robot": rid, "offline_age_s": round(age, 1)},
                    recommended_action="hold_released_route_and_reconcile_on_reconnect",
                )

    # 3. Task execution timeout
    for order in coord._by_id.values():
        if order.state.value == "IN_PROGRESS" and order.started_at is not None:
            elapsed = ts - order.started_at
            if elapsed > thresholds.task_timeout_s:
                emit(
                    IncidentCategory.TASK_TIMEOUT,
                    IncidentSeverity.HIGH,
                    f"Order {order.order_id} executing for {elapsed:.1f}s (> {thresholds.task_timeout_s:.1f}s)",
                    robot_id=order.robot_id or "",
                    order_id=order.order_id,
                    zone=zone_for_node(order.request.dropoff_node),
                    impact_assessment={"elapsed_s": round(elapsed, 1), "priority": order.request.priority},
                    recommended_action="reassign_or_escalate_if_held",
                )

    # 4. Repeated navigation / stuck failures
    re_snap = coord.reassignment_snapshot()
    fail_counts: dict[str, int] = {}
    for rec in re_snap.get("history", ()):
        if str(rec.get("reason", "")).upper() in ("NAV_FAILURE", "NAVIGATION_FAILURE", "STUCK_DETECTED"):
            fr = str(rec.get("from_robot", ""))
            if fr:
                fail_counts[fr] = fail_counts.get(fr, 0) + 1
    for rid, count in sorted(fail_counts.items()):
        if count >= thresholds.repeated_nav_failure_count:
            emit(
                IncidentCategory.REPEATED_NAV_FAILURE,
                IncidentSeverity.HIGH,
                f"Robot {rid} recorded {count} navigation/stuck failures",
                robot_id=rid,
                zone=zone_for_node(coord.robots[rid].at_node) if rid in coord.robots else "",
                impact_assessment={"failure_count": count},
                recommended_action="reroute_and_schedule_inspection",
            )

    # 5 & 6. Fleet congestion & deadlocks
    analytics = coord.analytics()
    for bn in analytics.get("bottlenecks", {}).get("nodes", ())[:5]:
        waits = int(bn.get("wait_events", 0))
        if waits >= thresholds.congestion_wait_threshold:
            nid = str(bn.get("node_id") or bn.get("id", ""))
            emit(
                IncidentCategory.FLEET_CONGESTION,
                IncidentSeverity.MEDIUM,
                f"Congestion at node {nid} ({waits} wait events)",
                zone=zone_for_node(nid) or nid,
                impact_assessment={"node_id": nid, "wait_events": waits, "wait_time_s": bn.get("wait_time_s", 0.0)},
                recommended_action="reroute_traffic_and_redistribute_tasks",
            )
    deadlocks = coord.detect_deadlocks()
    if deadlocks:
        emit(
            IncidentCategory.DEADLOCK,
            IncidentSeverity.CRITICAL,
            f"Detected {len(deadlocks)} deadlock/contention finding(s)",
            impact_assessment={"deadlock_count": len(deadlocks), "findings": deadlocks[:5]},
            recommended_action="resolve_deadlocks_via_yield_and_reroute",
        )

    # 7. Charging delays
    charging = coord.charging_scheduler.snapshot()
    for entry in charging.get("wait_queue", ()):
        rid = str(entry.get("robot_id", ""))
        wait_s = max(0.0, ts - float(entry.get("enqueued_at", ts)))
        if wait_s >= thresholds.charging_delay_s:
            emit(
                IncidentCategory.CHARGING_DELAY,
                IncidentSeverity.MEDIUM,
                f"Robot {rid} waited {wait_s:.1f}s for a charging station",
                robot_id=rid,
                impact_assessment={"wait_s": round(wait_s, 1)},
                recommended_action="reevaluate_charging_schedule_and_station_failover",
            )

    # 8. Inventory mismatch (only when real twin reservation ledger is attached)
    twin = getattr(service, "twin", None)
    fulfillment = getattr(twin, "fulfillment", None) if twin is not None else None
    reservations = getattr(fulfillment, "reservations", None) if fulfillment is not None else None
    if reservations is not None:
        cons = reservations.check_consistency(set(service.facility.nodes))
        for issue in cons.get("issues", ()):
            emit(
                IncidentCategory.INVENTORY_MISMATCH,
                IncidentSeverity.HIGH,
                f"Inventory mismatch: {issue.get('kind', 'unknown')} ({issue.get('sku', '')})",
                zone=str(issue.get("node", "")),
                impact_assessment=dict(issue),
                recommended_action="operator_inventory_audit_required",
            )

    # 9 & 10. SLA at-risk / breach
    for rec in sla.snapshot(limit=500)["records"]:
        if rec["state"] == SlaState.BREACHED.value and rec["completed_at"] is None:
            emit(
                IncidentCategory.SLA_BREACH,
                IncidentSeverity.CRITICAL if rec["priority"] == "CRITICAL" else IncidentSeverity.HIGH,
                f"SLA breached for order {rec['order_id']} ({rec['priority']})",
                order_id=rec["order_id"],
                zone=rec["zone"],
                impact_assessment={"priority": rec["priority"], "risk_score": rec["risk_score"]},
                recommended_action="elevate_priority_and_reassign_available_robot",
            )
        elif rec["state"] == SlaState.AT_RISK.value:
            emit(
                IncidentCategory.ORDER_DELAY,
                IncidentSeverity.HIGH if rec["priority"] in ("CRITICAL", "HIGH") else IncidentSeverity.MEDIUM,
                f"Order {rec['order_id']} at risk of SLA breach ({rec['risk_score']:.2f})",
                order_id=rec["order_id"],
                zone=rec["zone"],
                impact_assessment={"priority": rec["priority"], "risk_score": rec["risk_score"], "eta_s": rec["estimated_remaining_s"]},
                recommended_action="reprioritize_task_ahead_of_low_priority_work",
            )

    # 11. Low throughput (only after warmup when work exists)
    window_s = float(analytics.get("window_s", 0.0))
    throughput = float(analytics.get("completed_per_hour", 0.0))
    if (
        (len(coord._pending) > 0 or len(coord._active) > 0)
        and window_s >= thresholds.throughput_warmup_s
        and throughput < thresholds.min_throughput_orders_per_hour
    ):
        emit(
            IncidentCategory.LOW_THROUGHPUT,
            IncidentSeverity.MEDIUM,
            f"Throughput {throughput:.2f} orders/hr below floor {thresholds.min_throughput_orders_per_hour:.2f}",
            impact_assessment={"completed_per_hour": throughput, "floor": thresholds.min_throughput_orders_per_hour, "window_s": window_s},
            recommended_action="inspect_bottlenecks_and_rebalance_workload",
        )
    return findings
