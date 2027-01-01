#!/usr/bin/env python3
"""Deterministic smoke check for enterprise SLA, incidents, recovery, and prioritization."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from valtoryn_facility.api import OrderService
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.enterprise_ops import EnterpriseOpsManager, IncidentCategory, IncidentStatus
from valtoryn_facility.facility_model import load_facility
try:
    from valtoryn_tooling.run_fleet_sim import build_fleet
except ModuleNotFoundError:
    from run_fleet_sim import build_fleet  # type: ignore[no-redef]

REPO = Path(__file__).resolve().parents[1]


def run_ops_smoke() -> dict[str, Any]:
    fac = load_facility(REPO / "facilities" / "warehouse_ref.yaml")
    coord = FleetCoordinator(fac, build_fleet())
    svc = OrderService(fac, coord, clock=lambda: 0.0)
    mgr = EnterpriseOpsManager(svc)

    nodes = list(fac.nodes.keys())
    pickup, dropoff = nodes[0], nodes[-1]
    robots = sorted(coord.robots.keys())
    r_unavail = robots[0]

    # Submit one urgent order and one low-priority order.
    r1, _ = svc.submit_order({"idempotency_key": "ops-1", "task_type": "transport", "required_capabilities": ["navigation.autonomous"], "pickup_node": pickup, "dropoff_node": dropoff, "priority": 3, "time": 0.0})
    r2, _ = svc.submit_order({"idempotency_key": "ops-2", "task_type": "transport", "required_capabilities": ["navigation.autonomous"], "pickup_node": pickup, "dropoff_node": dropoff, "priority": 0, "time": 0.0})
    oid1 = r1["order_id"] if "order_id" in r1 else r1["order"]["order_id"]
    oid2 = r2["order_id"] if "order_id" in r2 else r2["order"]["order_id"]

    # Advance past critical SLA deadline and make first robot unavailable.
    svc.coordinator.mark_robot_unavailable(r_unavail, "COMMS_LOSS", 10.0, detail="smoke test loss")
    cycle = mgr.run_cycle(110.0)
    overview = mgr.overview(130.0)
    ranked = mgr.prioritized_tasks(130.0)

    # Verify SLA breach detected, incident deduplicated on second run, and critical stays ranked first.
    det_2 = mgr.detect_all(111.0)
    breaches = mgr.list_incidents(category=IncidentCategory.SLA_BREACH.value)
    resolved_ok = False
    if breaches:
        mgr.acknowledge_incident(breaches[0]["incident_id"], operator="smoke", now=112.0)
        mgr.transition_incident(breaches[0]["incident_id"], IncidentStatus.RESOLVED, now=113.0, note="smoke done")
        resolved_ok = mgr.get_incident(breaches[0]["incident_id"])["status"] == "RESOLVED"  # type: ignore[index]

    checks = {
        "sla_breach_detected": len(breaches) >= 1,
        "incident_deduplicated": len(det_2["created"]) == 0,
        "critical_ranked_above_low": ranked[0]["order_id"] == oid1 and any(r["order_id"] == oid2 for r in ranked),
        "operator_lifecycle_resolve": resolved_ok,
        "real_downtime_tracked": overview["fleet"]["total_downtime_s"] > 0.0,
        "notifications_emitted": overview["notifications"]["total_emitted"] >= 1,
    }
    return {
        "evidence": "software_simulation_smoke",
        "all_passed": all(checks.values()),
        "checks": checks,
        "cycle_summary": {
            "created": len(cycle["detection"]["created"]),
            "recovery_actions": len(cycle["recovery"]["actions"]),
        },
        "sla_counts": overview["sla"]["counts"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run enterprise ops/SLA smoke check.")
    parser.add_argument("--out", default=None, help="Optional JSON report path.")
    args = parser.parse_args(argv)
    report = run_ops_smoke()
    rendered = json.dumps(report, indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
