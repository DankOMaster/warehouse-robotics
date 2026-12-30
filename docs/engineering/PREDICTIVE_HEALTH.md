# Predictive fleet health and maintenance

> **Status:** Implemented, unit-tested, and synthetically benchmarked in software on Windows 11 / Python 3.14.3. Not validated on ROS 2 Jazzy / Gazebo Harmonic runtime on this host and **not physically validated**. All synthetic scores, anomaly detections, and maintenance recommendations carry explicit simulation provenance (`simulated_data` / `is_simulated`) and must never be treated as real hardware diagnostics or safety certifications.

## 1. Architecture and integration points

The predictive fleet health stack reuses existing repository interfaces instead of introducing a duplicate diagnostics daemon or wear database:

- **`health_telemetry.py`** (`RobotHealthSample`, `HealthTelemetryStore`, `ingest_ros_diagnostic_reports`, `sample_from_maintenance_profile`) normalizes 12 signals (`battery_voltage_v`, `battery_pct`, `charging_cycles`, `motor_temp_c`, `motor_current_a`, `cpu_utilization_pct`, `memory_utilization_pct`, `nav_failure_count`, `localization_quality`, `sensor_status`, `comm_latency_ms`, `uptime_s`). Missing values remain `None` rather than being fabricated. `ingest_ros_diagnostic_reports(...)` consumes `DiagnosticStatusReport` records from `valtoryn_lifecycle.lifecycle_supervisor` directly; `sample_from_maintenance_profile(...)` projects existing `RobotHealthProfile` records from `maintenance.py`.
- **`health_scoring.py`** (`HealthThresholds`, `HealthWeights`, `HealthStatus`, `HealthAssessment`, `compute_health_score`) produces a normalized `0–100` score and classifies each robot into `HEALTHY`, `WARNING`, `DEGRADED`, or `CRITICAL` with factor deductions, missing-signal lists, reasons, and confidence scaled by available signal weight.
- **`health_anomaly.py`** (`AnomalyDetector` protocol, `AnomalyAlert`, `AnomalyConfig`, `StatisticalAnomalyDetector`) provides a pluggable detector interface (allowing future ML detectors via `register_detector(...)`) plus a deterministic detector using rules, moving averages, z-scores, and least-squares slopes to flag:
  - `ABNORMAL_BATTERY_DISCHARGE`
  - `REPEATED_NAV_FAILURES`
  - `HIGH_MOTOR_TEMPERATURE`
  - `SENSOR_DEGRADATION`
  - `COMMUNICATION_INSTABILITY`
  - `PERFORMANCE_DETERIORATION`
- **`health_engine.py`** (`HealthPolicyConfig`, `MaintenanceRecommendation`, `FleetHealthEngine`) composes scoring, anomaly detection, evidence-backed recommendations (prefixed `[Simulated signal]` when `simulated=True`), maintenance scheduling/history (delegating to an attached `MaintenanceManager` when present), latency tracking, and JSON serialization.
- **`coordinator_health.py`** (`HealthMixin`) integrates `FleetHealthEngine` into `FleetCoordinator` and `state_io.py`.

## 2. Health scoring methodology

Each present telemetry signal maps onto `[0, 100]` using configurable warn/critical linear ramps (`HealthThresholds`). The final score is the weighted average across **present signals only** (`HealthWeights`); missing signals lower `confidence = present_weight / total_weight` instead of forcing a false critical score. Critical overrides (for example battery `<= 15%`, motor temperature `>= 75 C`, `nav_failure_count >= 5`, `localization_quality <= 0.35`, `sensor_status == ERROR`, or `comm_latency_ms >= 1200 ms`) cap the score below `degraded_min` and classify the robot `CRITICAL`.

A sample may carry only some signals, but at least one. Once a robot is `DEGRADED` or `CRITICAL`, the signals that lowered its score keep their last reported value until they are reported again, so a sample that leaves out the failing signal does not lift the restriction. `metadata` is limited to 2,048 characters of JSON per sample.

| Status | Default score range | Dispatch effect (`HealthPolicyConfig`) |
|---|---|---|
| `HEALTHY` | `>= 80` | Eligible; zero health penalty |
| `WARNING` | `[60, 80)` | Eligible; small preference penalty when `health_aware_selection=True` |
| `DEGRADED` | `[40, 60)` | Excluded from new tasks by default; optionally allowed for `priority <= degraded_max_priority` |
| `CRITICAL` | `< 40` (or critical trigger) | Excluded from new tasks; active tasks are **not** abruptly stopped unless `critical_triggers_reassignment=True` |

## 3. Maintenance workflow and Fleet Control Room

- **API endpoints (`/api/v1`):**
  - `GET /api/v1/health/fleet`: read-only fleet summary, per-robot assessments, score history, anomalies, recommendations, scheduled jobs, and maintenance history. (`GET /api/v1/health` remains the unauthenticated liveness endpoint.)
  - `POST /api/v1/robots/{robot_id}/health`: operator/admin-scoped ingestion of normalized telemetry samples.
  - `POST /api/v1/health/maintenance`: operator/admin-scoped `schedule`, `start`, or `complete` maintenance actions (returns `409 MAINTENANCE_CONFLICT` on duplicate start or completing an idle robot).
- **Dashboard (`/dashboard`, `Fleet Health` tab):** displays overview KPIs, simulated-data disclaimer, per-robot health scores and battery/availability status, an SVG health score trend chart, anomaly alerts, evidence-backed recommendations, and maintenance schedule/history with operator buttons.
- **Recovery:** completing maintenance restores dispatch eligibility only after telemetry conditions normalize; when `auto_degrade_lifecycle=True`, normalized telemetry transitions `HEALTH_DEGRADED` robots through `RECOVERING -> AVAILABLE`.

## 4. Simulation and test commands

Run without ROS 2 on Python 3.10+ (use `py` on Windows):

```bash
python -m unittest tests.test_predictive_health tests.test_battery_telemetry tests.test_api_maintenance_state
python tools/benchmark_health.py --samples 120 --orders 12
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6
```

`tests/test_predictive_health.py` covers healthy telemetry, abnormal battery discharge, repeated navigation failures, high motor temperature, missing telemetry, communication loss/sensor degradation, `CRITICAL` exclusion with safe active-task retention, `DEGRADED` dispatch restrictions, score recovery on normalization, task-reassignment integration with restart persistence, `DiagnosticStatusReport` ingestion, `MaintenanceManager` delegation, and API RBAC.

## 5. Synthetic benchmark results

Measured with `py tools/benchmark_health.py --samples 120 --orders 12` on Windows 11, Python 3.14.3 (2026-12-28). `[FACT]` All telemetry is synthetic; these numbers do **not** reflect field false-positive/false-negative rates on physical robots.

| Metric | Result | Tag |
|---|---|---|
| Detection samples / injected faults | 120 / 20 (`tp=20, fp=0, tn=100, fn=0`) | `[FACT]` |
| Synthetic false-positive / false-negative rate | `0.0` / `0.0` (`100.0%` accuracy) | `[FACT]` |
| Average health scoring latency | `12.76 us` | `[FACT]` |
| Average anomaly detection latency | `22.02 us` | `[FACT]` |
| Baseline allocation (4 robots, 12 orders) | `6/12` completed (`50.0%`), `7` assigned to unhealthy/degraded, `100.0%` availability | `[FACT]` |
| Health-aware allocation (4 robots, 12 orders) | `12/12` completed (`100.0%`), `0` assigned to unhealthy/degraded, `75.0%` availability (`CRITICAL` excluded) | `[FACT]` |

The baseline run marks every order given to the critical robot as failed. That outcome is an assumption written into the benchmark, not something the simulation produces, so the difference in completed orders shows that restricted robots receive no work, not how much a real fleet would gain.

## 6. Reliability intelligence, alert deduplication, and maintenance scheduling

Building on `health_engine.py` and `fault_detector.py`, two additional modules complete the reliability workflow without duplicating raw telemetry storage:

- **`reliability_alerts.py`** (`PredictiveAlertManager`, `PredictiveAlert`, `AlertSeverity`, `AlertStatus`): stateful alert manager with cooldown-based deduplication, severity levels (`NORMAL`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), history, operator acknowledgment, and resolution tracking.
- **`reliability_intelligence.py`** (`FleetReliabilityEngine`, `ReliabilityInputs`, `ReliabilityWeights`, `MaintenanceRiskLevel`, `MaintenanceScheduler`, `MaintenanceTaskStatus`):
  - Explainable `0–100` reliability score combining fault frequency, navigation reliability, recovery success rate, battery health, communication stability, uptime, and task reliability.
  - Guards against misleading scores when telemetry samples are below `min_samples` (`score=None`, `data_sufficient=False`) and explicitly disables Remaining Useful Life claims (`rul_estimate_hours=None`, `rul_status="insufficient_validated_data"`).
  - Capacity-aware maintenance scheduler (`PENDING`, `SCHEDULED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`) requiring explicit manual approval (`approved_by`), checking robot availability and active tasks before scheduling.
  - Event-derived fleet analytics: availability, uptime, risk distribution, MTBF (when `>= 2` failures recorded), and MTTR (when `>= 1` recovery recorded).

## 7. Known limitations

- `POST /api/v1/health/maintenance` only keeps new work away from the robot; it does not stop it. `POST /api/v1/v2/maintenance/{robot_id}/start`, used by the 3D fleet view, pauses the robot and keeps its own record. The two states are not linked yet.
- No live ROS 2 `/diagnostics` subscriber or Gazebo thermal/battery sensor stream was executed on this Windows host (ROS 2 Jazzy and Gazebo Harmonic are not installed).
- Statistical anomaly detection is deterministic and threshold/slope-based; ML detectors are supported only through the `AnomalyDetector` protocol extension point and are not trained or bundled.
- The synthetic benchmark separates fault and nominal samples cleanly and therefore reports `0.0` FPR/FNR; noisy real-world sensor streams require field calibration and empirical evaluation before operational use.
