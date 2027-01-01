# Enterprise Warehouse Operations, SLA Management, and Incident Resolution

> **Evidence boundary:** Software-side implementation verified on unit,
> integration, API, and deterministic smoke tests (`E1` software simulation).
> No physical robot, hardware safety channel, or live production warehouse
> deployment has been validated.

## 1. Architecture and Language Choice

This layer extends `src/valtoryn_facility/valtoryn_facility/` in **Python 3.10+
(stdlib + existing `PyYAML` dependency)** with the existing **vanilla JS /
HTML / CSS control room (`dashboard/`)**:

- Zero new runtime dependencies (aligned with ADR and Dependabot rules).
- Zero changes to `FleetCoordinator` or `TwinEngine` MROs (preserves pinned
  facade/mixin tests).
- Integrates directly with existing reassignment, recovery, deadlock/traffic,
  charging, inventory consistency, and analytics modules.
- Uses deterministic scoring and bounded retry policies rather than
  unexplained ML models.

### Modules

| Module | Responsibility |
|---|---|
| `sla_management.py` | Configurable `CRITICAL`/`HIGH`/`NORMAL`/`LOW` SLA policies (YAML-loaded), response & completion deadlines, ETA risk prediction, breach & escalation grace tracking, real compliance metrics (returns `None` when empty). |
| `ops_notifications.py` | In-process deduplicated notification hub (works with zero external credentials), optional error-isolated `NotificationSink` protocol, acknowledgment, and bounded escalation rules. |
| `ops_scheduler.py` | Deterministic SLA-aware task prioritization (critical-order protection over aged low tasks, bounded starvation prevention, recovery requeue boost), multi-factor robot scoring respecting safety/battery/payload/congestion, and Jain fairness reporting. |
| `ops_models.py` | Incident categories, severities, lifecycle FSM, `OperationalIncident`, and `DetectionThresholds`. |
| `ops_detection.py` | Read-only detectors across all 11 operational incident categories. |
| `enterprise_ops.py` | Unified SLA tracking, deduplicated incident management, bounded backoff recovery, real uptime/downtime tracking, and filtered analytics overview. |
| `ops_service.py` | Lazy facade attaching `EnterpriseOpsManager` to `OrderService` under `service._lock`. |
| `api_routes_v2_ops.py` | Authenticated `/api/v1/v2/ops/*` handlers with strict query-parameter validation and operator-scoped mutations. |

### Bug Fixes Included from Audit

- `fault_recovery_engine.py`: maps `COMMUNICATION_LOSS` → `COMMS_LOSS`, `NAVIGATION_FAILURE` → `NAV_FAILURE`, `ROBOT_STUCK` → `STUCK_DETECTED` so `mark_robot_unavailable()` updates `coord.offline`.
- `reliability_alerts.py`: prevents severity downgrades on dedup, guards `resolve()` against overwriting already-resolved alerts, bounds `_by_id` to history eviction, and reports cumulative `total_raised`.
- `recovery_service.py`: syncs `detector.thresholds` when `update_recovery_policy()` updates timeout values.

## 2. Configuration (`config/ops/sla-policies.yaml`)

Configure priority-based SLA targets (`response_target_s`, `completion_target_s`,
`warning_ratio`, `risk_margin_s`, `escalation_grace_s`,
`max_retries_before_escalate`), incident detection thresholds, and bounded
escalation rules without code changes. All shipped defaults are `[REC]`
software defaults.

No external notification credentials are required; the in-app ring buffer runs
out of the box. External sinks (email, Slack, webhooks) may be attached via
`NotificationDispatcher.register_sink(sink)` when credentials are provided.

## 3. Incident Categories & Lifecycle

Categories: `ROBOT_UNAVAILABLE`, `TASK_TIMEOUT`, `REPEATED_NAV_FAILURE`,
`FLEET_CONGESTION`, `DEADLOCK`, `CHARGING_DELAY`, `INVENTORY_MISMATCH`,
`ORDER_DELAY`, `SLA_BREACH`, `COMMUNICATION_FAILURE`, `LOW_THROUGHPUT`.

Lifecycle:

`DETECTED → INVESTIGATING → RECOVERY_IN_PROGRESS → RESOLVED` (or `ESCALATED`,
with controlled return to `INVESTIGATING`/`RECOVERY_IN_PROGRESS`/`RESOLVED`).
Automated recovery respects E-stop and `NEEDS_VERIFICATION` holds, uses bounded
retries with exponential backoff, and escalates with notifications when
exhausted.

## 4. API Endpoints (`/api/v1/v2/ops/*`)

| Method & Path | Scope | Purpose |
|---|---|---|
| `GET /v2/ops/overview` | any valid credential | SLA compliance, incidents, severity distribution, availability, downtime, throughput, recovery rate, hotspots |
| `GET /v2/ops/sla` | any valid credential | Policies, metrics, filtered order SLA records, policy history |
| `POST /v2/ops/sla/policies` | `operator` / `admin` | Update SLA policy for a priority tier |
| `GET /v2/ops/incidents` | any valid credential | Filtered incident list (`status`, `severity`, `category`, `robot_id`, `order_id`, `zone`, `from_t`, `to_t`, `limit`) |
| `GET /v2/ops/incidents/{id}` | any valid credential | Single incident with notes, impact, and recovery history |
| `POST /v2/ops/incidents/evaluate` | `operator` / `admin` | Run detection, bounded recovery, SLA evaluation, and escalations |
| `POST /v2/ops/incidents/{id}/action` | `operator` / `admin` | `acknowledge`, `assign`, `note`, `resolve`, `escalate`, `investigate`, `retry_recovery` |
| `GET /v2/ops/priorities` | any valid credential | SLA-aware ranked task queue with score breakdown |
| `GET /v2/ops/notifications` | any valid credential | Filtered notifications (`severity`, `kind`, `acknowledged`, `from_t`, `to_t`, `limit`) |
| `POST /v2/ops/notifications/{id}/ack` | `operator` / `admin` | Acknowledge a notification |

Read (`GET`) endpoints never trigger recovery mutations.

## 5. Dashboard Usage

Open the authenticated control room at `/` → **Operator** tab → **Enterprise
SLA & Incident Operations**:

- Filter by severity, category, robot ID, task/order ID, zone, and time window.
- Click **Run Detection & Recovery** to execute an evaluation/recovery cycle.
- Use inline **Ack**, **Resolve**, and **Esc** buttons on incidents and **Ack**
  on notifications.
- Unavailable metrics render as `—` rather than fabricated numbers.

## 6. Testing & Verification

```bash
python tools/run_ops_check.py --out generated/ops_check_report.json
python -m unittest tests.test_sla_management tests.test_ops_notifications tests.test_ops_scheduler tests.test_enterprise_ops tests.test_api_modules tests.test_v2_authorization
```

## 7. Limitations

- Incident history, SLA records, downtime counters, and notifications are kept
  in memory (not yet persisted inside `state_io.py` across restarts).
- `INVENTORY_MISMATCH` checks run only when a live `ReservationLedger` is
  attached on `service.twin.fulfillment.reservations`.
- `incident_rca.py` retains its existing `DEGRADED`/`WARNING` score thresholds (`< 82` vs `< 65`) for compatibility with `tests/test_incident_rca.py`; reconciling it with `health_scoring.py` requires a coordinated contract update.
- External email/Slack/webhook delivery requires caller-supplied sinks and
  credentials.
- Background periodic ticking is driven explicitly via
  `POST /api/v1/v2/ops/incidents/evaluate` or `EnterpriseOpsManager.run_cycle(now)`
  so read-only polls remain side-effect-free.
