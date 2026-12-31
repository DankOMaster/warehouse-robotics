# Predictive Warehouse Intelligence, Demand Forecasting & Predictive Operations

> **Evidence boundary:** Software-side implementation verified on unit, integration, API, and deterministic smoke tests (`E1` software simulation). All defaults are statistical engineering baselines (`[REC]`/`[EST]`), not trained deep-learning models or physically validated production forecasts.

## 1. Architecture and Language Choice

The predictive operations layer stays in **Python 3.10+** (standard library plus existing `PyYAML`) and vanilla HTML/JS/SVG for the control-room dashboard. No external ML dependencies were added because the repository requires explicit ADRs for new dependencies and deterministic statistical forecasting/anomaly models provide exact explainability, zero training instability, instant cold-start fallback, and full CI reproducibility.

### Modules

| Module | Responsibility |
|---|---|
| `src/valtoryn_facility/valtoryn_facility/predictive_pipeline.py` | Anti-leakage `as_of` time-series bucketing, missing-value & IQR outlier flagging, causal feature engineering (lags, rolling stats, deltas, cyclical sin/cos), raw extraction from live coordinator/OMS/telemetry/SLA/ops stores, and warehouse-scoped SQLite `PredictiveStore` |
| `src/valtoryn_facility/valtoryn_facility/predictive_forecasting.py` | Multi-horizon forecasting (`short_term`, `daily`, `weekly`) for 7 operational series using `naive_last`, `moving_average`, `ewma`, `holt_damped`, and `seasonal_naive`; chronological holdout model selection; zero-safe evaluation metrics; CI bounds; trend/seasonality detection; explainability |
| `src/valtoryn_facility/valtoryn_facility/predictive_planning.py` | Advisory fleet & charger capacity estimation, 8-category predictive bottleneck risk scoring, and 9-signal median/MAD robust anomaly detection with cooldown deduplication |
| `src/valtoryn_facility/valtoryn_facility/predictive_recommendations.py` | 9-category explainable recommendations with deduplication and strict lifecycle (`GENERATED -> REVIEWED -> ACCEPTED / REJECTED -> APPLIED / COMPLETED`) |
| `src/valtoryn_facility/valtoryn_facility/predictive_service.py` | Lazily attached per-warehouse `PredictiveIntelligenceManager` and isolated `multi_warehouse_intelligence()` cross-site comparison |
| `src/valtoryn_facility/valtoryn_facility/api_routes_v2_predictive.py` | `V2PredictiveRoutesMixin` exposing 12 `/api/v1/v2/predictive/*` endpoints |
| `tools/run_predictive_check.py` | Deterministic end-to-end smoke check (`E1` simulation) |

### Pre-Existing Defects Fixed During Audit

- `src/valtoryn_facility/valtoryn_facility/ops_detection.py`: read `bn.get("node_id") or bn.get("id", "")` so `FLEET_CONGESTION` incidents retain the bottleneck node ID emitted by `fleet_analytics.py`.
- `src/valtoryn_facility/valtoryn_facility/dashboard/app.js`: removed double JSON serialization (`JSON.stringify(...)` passed into `apiFetch`, which already serializes `options.body`) in `wireEnterpriseOps()`.

## 2. Configuration (`config/predictive/predictive-intelligence.yaml`)

Defaults are labeled `[REC]`/`[EST]`:

- **Horizons:** `short_term` (6 x 600s), `daily` (24 x 3600s), `weekly` (7 x 86400s) `[REC]`.
- **Forecasting:** `min_samples_for_model: 6`, `holdout_fraction: 0.25`, `confidence_z: 1.96` `[EST]`, `outlier_iqr_multiplier: 2.5`.
- **Capacity:** `target_utilization_pct: 75.0` `[REC]`, `charging_overhead_fraction: 0.15` `[EST]`, `downtime_buffer_fraction: 0.08` `[EST]`, `congestion_overhead_factor: 1.15` `[EST]`, `sla_headroom_multiplier: 1.10` `[REC]`.
- **Anomalies:** `min_baseline_samples: 5`, `modified_z_medium: 3.0`, `modified_z_high: 4.5`, `modified_z_critical: 6.0`, `cooldown_seconds: 120.0` `[REC]`.
- **Storage limits:** ring-bounded SQLite caps per warehouse `[REC]`.

## 3. Data Pipeline, Model Selection & Evaluation

1. `prepare_time_series()` drops non-finite/bool/negative values, enforces `ts <= as_of` (preventing future leakage), flags missing buckets (never silently fabricating records), and optionally clips outliers via IQR while retaining `raw_value` `[FACT]`.
2. `generate_forecast()` evaluates eligible deterministic candidates on the final chronological tail (`naive_last` baseline always included) and picks the lowest holdout RMSE `[CALC]`.
3. Metrics reported: `mae`, `rmse`, `smape_pct`, `wape_pct`, `bias`, `interval_coverage`, and `mape_pct` (explicitly omitted as `None` with explanation whenever actuals contain `0`) `[FACT]`.
4. When history is shorter than `min_samples_for_model`, a transparent fallback (`moving_average` or `naive_last`) is returned with `insufficient_data: true`, capped confidence (`<= 0.45`), and explicit limitations `[FACT]`.

## 4. API Endpoints (`/api/v1/v2/predictive/*`)

| Method & Path | Scope | Purpose |
|---|---|---|
| `GET /v2/predictive/overview` | authenticated | Aggregated forecasts, capacity, bottlenecks, anomalies, recommendations, and evaluations with filters (`warehouse_id`, `horizon`, `category`, `severity`, `robot_id`, `from_t`, `to_t`) |
| `GET /v2/predictive/forecasts` | authenticated | Paginated forecast history (`metric`, `horizon`, `limit`, `offset`) |
| `POST /v2/predictive/forecasts/run` | `operator` | Extract series, run forecasting & evaluation, persist results |
| `GET /v2/predictive/capacity` | authenticated | Advisory fleet & charger capacity projection (`operating_hours`) |
| `GET /v2/predictive/bottlenecks` | authenticated | Predictive bottleneck risk scores across 8 categories (`severity`, `limit`) |
| `GET /v2/predictive/anomalies` | authenticated | Paginated anomaly history (`metric`, `severity`, `robot_id`, `from_t`, `to_t`) |
| `POST /v2/predictive/anomalies/detect` | `operator` | Run robust statistical anomaly detection across all 9 signals |
| `GET /v2/predictive/recommendations` | authenticated | Paginated recommendations (`category`, `priority`, `status`) |
| `POST /v2/predictive/recommendations/generate` | `operator` | Generate deduplicated recommendations from live data |
| `POST /v2/predictive/recommendations/<rec_id>/transition` | `operator` | Transition lifecycle status (`REVIEWED`, `ACCEPTED`, `REJECTED`, `APPLIED`, `COMPLETED`) with audit trail |
| `GET /v2/predictive/evaluations` | authenticated | Historical model evaluation & baseline comparison metrics |
| `GET /v2/predictive/warehouses/compare` | authenticated | Cross-warehouse demand, capacity, utilization, and advisory comparison |

## 5. Dashboard Usage

Open the control room (`/`) and select the **AI Intelligence** tab. Operators can filter by warehouse, horizon, category, severity, robot ID, and time window; trigger forecast runs, anomaly scans, and recommendation generation; inspect SVG forecast bars with confidence intervals and explainability notes; review recommendation lifecycle transitions; inspect evaluation metrics; and view multi-warehouse comparisons. All outputs display the `SIMULATED / STATISTICAL BASELINE` label `[FACT]`.

## 6. Testing & Verification

```bash
python tools/run_predictive_check.py --out generated/predictive_check_report.json
python -m unittest tests.test_predictive_intelligence tests.test_predictive_api tests.test_api_modules tests.test_v2_authorization -v
ruff check .
python tools/check_docs.py
```

## 7. Known Limitations

- Statistical baselines only; no external calendar/weather covariates or trained deep-learning models are included `[UNRESOLVED]`.
- SQLite `PredictiveStore` defaults to `:memory:` when attached lazily to `OrderService`; file-backed persistence across process restarts requires passing a durable `db_path` `[FACT]`.
- Capacity and cross-warehouse outputs are strictly advisory and never execute automatic purchasing, deployment, safety-gate overrides, or physical robot/inventory transfers `[FACT]`.
- No physical warehouse dataset has been evaluated; accuracy figures reflect only synthetic/simulated inputs until real logs are supplied `[UNRESOLVED]`.
