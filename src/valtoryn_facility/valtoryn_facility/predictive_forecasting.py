"""Deterministic, explainable multi-horizon demand forecasting and evaluation.

Provides chronological train/test evaluation, baseline comparison, prediction
confidence intervals, zero-safe error metrics (MAE, RMSE, sMAPE, WAPE, bias,
interval coverage; MAPE omitted when actuals contain zero), trend and
seasonality detection, and transparent fallback when data is insufficient.
"""
from __future__ import annotations

import math
import statistics
import uuid
from typing import Any, Mapping, Sequence

from .predictive_pipeline import PreparedSeries

MODEL_VERSION = "stat-forecast-1.0.0"


def compute_error_metrics(
    actuals: Sequence[float],
    predicted: Sequence[float],
    lowers: Sequence[float] | None = None,
    uppers: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Compute forecast accuracy metrics with explicit zero-value safety."""
    n = min(len(actuals), len(predicted))
    if n == 0:
        return {
            "count": 0,
            "mae": None,
            "rmse": None,
            "smape_pct": None,
            "wape_pct": None,
            "mape_pct": None,
            "mape_note": "no evaluation samples",
            "bias": None,
            "interval_coverage": None,
        }
    acts = [float(actuals[i]) for i in range(n)]
    preds = [float(predicted[i]) for i in range(n)]
    errors = [preds[i] - acts[i] for i in range(n)]
    abs_err = [abs(e) for e in errors]
    mae = sum(abs_err) / n
    rmse = math.sqrt(sum(e * e for e in errors) / n)
    bias = sum(errors) / n

    denom_sum = sum(abs(a) for a in acts)
    wape = (sum(abs_err) / denom_sum * 100.0) if denom_sum > 0.0 else None

    smape_terms: list[float] = []
    for a, p in zip(acts, preds):
        denom = abs(a) + abs(p)
        if denom == 0.0:
            smape_terms.append(0.0)
        else:
            smape_terms.append(2.0 * abs(p - a) / denom * 100.0)
    smape = sum(smape_terms) / n

    has_zero = any(a == 0.0 for a in acts)
    if has_zero:
        mape: float | None = None
        mape_note = "omitted: actuals contain zero value(s); use MAE/RMSE/sMAPE/WAPE"
    else:
        mape = sum(abs(p - a) / abs(a) for a, p in zip(acts, preds)) / n * 100.0
        mape_note = "ok"

    coverage: float | None = None
    if lowers is not None and uppers is not None and len(lowers) >= n and len(uppers) >= n:
        hits = sum(1 for i in range(n) if lowers[i] <= acts[i] <= uppers[i])
        coverage = round(hits / n, 4)

    return {
        "count": n,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "smape_pct": round(smape, 3),
        "wape_pct": None if wape is None else round(wape, 3),
        "mape_pct": None if mape is None else round(mape, 3),
        "mape_note": mape_note,
        "bias": round(bias, 4),
        "interval_coverage": coverage,
    }


def _forecast_naive(values: Sequence[float], steps: int) -> list[float]:
    last = float(values[-1]) if values else 0.0
    return [last for _ in range(steps)]


def _forecast_moving_average(values: Sequence[float], steps: int, window: int) -> list[float]:
    if not values:
        return [0.0 for _ in range(steps)]
    w = max(1, min(window, len(values)))
    avg = sum(values[-w:]) / w
    return [avg for _ in range(steps)]


def _forecast_ewma(values: Sequence[float], steps: int, alpha: float) -> list[float]:
    if not values:
        return [0.0 for _ in range(steps)]
    level = float(values[0])
    for v in values[1:]:
        level = alpha * float(v) + (1.0 - alpha) * level
    return [level for _ in range(steps)]


def _forecast_holt_damped(
    values: Sequence[float],
    steps: int,
    alpha: float,
    beta: float,
    phi: float,
) -> list[float]:
    if not values:
        return [0.0 for _ in range(steps)]
    if len(values) < 2:
        return [float(values[-1]) for _ in range(steps)]
    level = float(values[0])
    trend = float(values[1]) - float(values[0])
    for v in values[1:]:
        prev_level = level
        level = alpha * float(v) + (1.0 - alpha) * (level + phi * trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * phi * trend
    out: list[float] = []
    damp = 0.0
    for _h in range(1, steps + 1):
        damp += phi**_h
        out.append(level + damp * trend)
    return out


def _forecast_seasonal_naive(values: Sequence[float], steps: int, period: int) -> list[float]:
    if not values or period <= 0 or len(values) < period:
        return _forecast_naive(values, steps)
    return [float(values[-period + (h % period)]) for h in range(steps)]


def _predict_model(
    model: str,
    values: Sequence[float],
    steps: int,
    cfg: Mapping[str, Any],
    seasonal_period: int,
    *,
    non_negative: bool = True,
) -> list[float]:
    if model == "naive_last":
        raw = _forecast_naive(values, steps)
    elif model == "moving_average":
        raw = _forecast_moving_average(values, steps, int(cfg.get("moving_average_window", 4)))
    elif model == "ewma":
        raw = _forecast_ewma(values, steps, float(cfg.get("ewma_alpha", 0.35)))
    elif model == "holt_damped":
        raw = _forecast_holt_damped(
            values,
            steps,
            float(cfg.get("holt_alpha", 0.40)),
            float(cfg.get("holt_beta", 0.20)),
            float(cfg.get("holt_damping", 0.90)),
        )
    elif model == "seasonal_naive":
        raw = _forecast_seasonal_naive(values, steps, seasonal_period)
    else:
        raise ValueError(f"unknown forecasting model: {model!r}")
    return [round(max(0.0, x) if non_negative else x, 4) for x in raw]


def detect_trend(values: Sequence[float]) -> tuple[str, float]:
    """Return ``(direction, slope_per_step)`` using ordinary least squares."""
    n = len(values)
    if n < 3:
        return "insufficient_data", 0.0
    xs = [float(i) for i in range(n)]
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    denom = sum((x - x_mean) ** 2 for x in xs)
    if denom == 0.0:
        return "stable", 0.0
    slope = sum((xs[i] - x_mean) * (values[i] - y_mean) for i in range(n)) / denom
    scale = max(abs(y_mean), 1.0)
    rel = slope / scale
    if rel > 0.03:
        return "rising", round(slope, 4)
    if rel < -0.03:
        return "falling", round(slope, 4)
    return "stable", round(slope, 4)


def detect_seasonality(values: Sequence[float], period: int) -> dict[str, Any]:
    """Compute lag-period autocorrelation to flag candidate seasonality."""
    if period <= 1 or len(values) < max(6, period * 2):
        return {
            "detected": False,
            "period": period,
            "autocorrelation": None,
            "reason": "insufficient history (< 2 full seasonal cycles)",
        }
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values)
    if var == 0.0:
        return {"detected": False, "period": period, "autocorrelation": 0.0, "reason": "constant series"}
    cov = sum((values[i] - mean) * (values[i - period] - mean) for i in range(period, len(values)))
    acf = cov / var
    return {
        "detected": acf >= 0.45,
        "period": period,
        "autocorrelation": round(acf, 4),
        "reason": "positive seasonal correlation" if acf >= 0.45 else "weak seasonal correlation",
    }


def _chronological_holdout(
    values: Sequence[float],
    model: str,
    cfg: Mapping[str, Any],
    seasonal_period: int,
    *,
    non_negative: bool,
) -> tuple[dict[str, Any], float, list[float]]:
    """Evaluate ``model`` on the final chronological tail (no future leakage)."""
    n = len(values)
    holdout_frac = float(cfg.get("holdout_fraction", 0.25))
    test_size = max(2, int(round(n * holdout_frac)))
    if n - test_size < 3:
        return compute_error_metrics([], []), 0.0, []
    train = values[: n - test_size]
    test = values[n - test_size :]
    preds = _predict_model(model, train, len(test), cfg, seasonal_period, non_negative=non_negative)
    residuals = [test[i] - preds[i] for i in range(len(test))]
    sigma = statistics.pstdev(residuals) if len(residuals) >= 2 else abs(residuals[0])
    z = float(cfg.get("confidence_z", 1.96))
    lowers = [max(0.0, preds[i] - z * sigma * math.sqrt(i + 1)) if non_negative else preds[i] - z * sigma * math.sqrt(i + 1) for i in range(len(test))]
    uppers = [preds[i] + z * sigma * math.sqrt(i + 1) for i in range(len(test))]
    metrics = compute_error_metrics(test, preds, lowers, uppers)
    return metrics, sigma, residuals


def generate_forecast(
    series: PreparedSeries,
    horizon: str,
    config: Mapping[str, Any],
    *,
    created_at: float | None = None,
    non_negative: bool = True,
) -> dict[str, Any]:
    """Produce a multi-step forecast with CI bounds, evaluation, and explainability."""
    horizons = config["horizons"]
    if horizon not in horizons:
        raise ValueError(f"unknown horizon {horizon!r}; expected one of {sorted(horizons)}")
    h_cfg = horizons[horizon]
    f_cfg = config["forecasting"]
    steps = int(h_cfg["steps"])
    bucket_s = float(h_cfg["bucket_seconds"])
    period = int(h_cfg.get("seasonal_period", steps))
    min_samples = int(f_cfg.get("min_samples_for_model", 6))
    min_cycles = int(f_cfg.get("min_samples_for_seasonal", 2))
    z = float(f_cfg.get("confidence_z", 1.96))

    values = series.values
    ts_created = series.as_of if created_at is None else float(created_at)
    last_ts = series.points[-1].bucket_ts if series.points else ts_created
    trend_dir, slope = detect_trend(values)
    seasonality = detect_seasonality(values, period)

    candidates = ["naive_last", "moving_average", "ewma", "holt_damped"]
    if len(values) >= period * min_cycles:
        candidates.append("seasonal_naive")

    insufficient = len(values) < min_samples
    baseline_eval, baseline_sigma, _ = _chronological_holdout(
        values, "naive_last", f_cfg, period, non_negative=non_negative
    )

    candidate_evals: dict[str, dict[str, Any]] = {}
    selected_model = "naive_last"
    selected_eval = baseline_eval
    sigma = baseline_sigma
    interval_basis = "insufficient_data_fallback"

    if insufficient:
        selected_model = "moving_average" if len(values) >= 2 else "naive_last"
        if len(values) >= 2:
            sigma = statistics.pstdev(values)
        elif len(values) == 1:
            sigma = max(1.0, abs(values[0]) * 0.5)
        else:
            sigma = 0.0
    else:
        best_rmse = float("inf")
        for model in candidates:
            metrics, mod_sigma, _ = _chronological_holdout(
                values, model, f_cfg, period, non_negative=non_negative
            )
            candidate_evals[model] = metrics
            rmse = metrics["rmse"]
            if rmse is not None and rmse < best_rmse:
                best_rmse = rmse
                selected_model = model
                selected_eval = metrics
                sigma = mod_sigma
        interval_basis = "chronological_holdout_residual_std" if selected_eval["count"] >= 2 else "empirical_spread_fallback"
        if sigma <= 0.0 and len(values) >= 2:
            sigma = statistics.pstdev(values) * 0.25

    point_preds = _predict_model(selected_model, values, steps, f_cfg, period, non_negative=non_negative)
    forecast_points: list[dict[str, Any]] = []
    for idx, pred in enumerate(point_preds, start=1):
        margin = z * sigma * math.sqrt(idx)
        lower = pred - margin
        if non_negative:
            lower = max(0.0, lower)
        upper = pred + margin
        forecast_points.append(
            {
                "step": idx,
                "bucket_ts": round(last_ts + idx * bucket_s, 3),
                "predicted": round(pred, 4),
                "lower": round(lower, 4),
                "upper": round(upper, 4),
            }
        )

    peak_point = max(forecast_points, key=lambda p: p["predicted"]) if forecast_points else None
    hist_mean = (sum(values) / len(values)) if values else None
    pred_mean = (sum(point_preds) / len(point_preds)) if point_preds else 0.0
    hist_delta_pct = (
        round((pred_mean - hist_mean) / hist_mean * 100.0, 2)
        if hist_mean is not None and hist_mean > 0.0
        else None
    )

    if insufficient:
        confidence = round(min(0.45, 0.15 + 0.05 * len(values)), 3)
        confidence_basis = "low: fewer samples than min_samples_for_model"
    else:
        wape = selected_eval.get("wape_pct")
        acc_part = max(0.1, min(0.95, 1.0 - (float(wape) / 100.0))) if wape is not None else 0.5
        comp_part = 0.5 + 0.5 * series.completeness_ratio
        confidence = round(min(0.95, acc_part * comp_part), 3)
        confidence_basis = f"derived from holdout accuracy (wape={wape}) and completeness ({series.completeness_ratio})"

    limitations: list[str] = [
        "Statistical baseline model only; no deep-learning or external calendar covariates.",
    ]
    if insufficient:
        limitations.append(
            f"Insufficient history ({len(values)} sample(s) < {min_samples}); fallback baseline emitted without validated accuracy."
        )
    if series.imputed_count > 0:
        limitations.append(f"{series.imputed_count} missing bucket(s) imputed; verify source telemetry gaps.")
    if series.outlier_count > 0:
        limitations.append(f"{series.outlier_count} outlier bucket(s) clipped via IQR filter.")
    if not seasonality["detected"]:
        limitations.append(f"Seasonality not applied ({seasonality['reason']}).")

    assumptions = [
        "Historical bucketed observations reflect future demand regime unless external events intervene.",
        f"Prediction intervals assume symmetric holdout residual spread scaled by sqrt(horizon) (z={z}).",
        f"Strict chronological cutoff applied at as_of={series.as_of}; zero future leakage.",
    ]

    forecast_id = f"fc-{uuid.uuid4().hex[:10]}"
    eval_id = f"ev-{uuid.uuid4().hex[:10]}"
    total_expected = round(sum(p["predicted"] for p in forecast_points), 4)
    total_upper = round(sum(p["upper"] for p in forecast_points), 4)

    evaluation = {
        "eval_id": eval_id,
        "forecast_id": forecast_id,
        "warehouse_id": series.warehouse_id,
        "metric": series.metric,
        "horizon": horizon,
        "model": selected_model,
        "model_version": MODEL_VERSION,
        "created_at": ts_created,
        "sample_count": len(values),
        "train_test_split": f"chronological tail holdout ({selected_eval['count']} test points)" if selected_eval["count"] else "none (insufficient history)",
        "metrics": selected_eval,
        "baseline_model": "naive_last",
        "baseline_metrics": baseline_eval,
        "candidate_metrics": candidate_evals,
        "beats_baseline_rmse": (
            selected_eval["rmse"] is not None
            and baseline_eval["rmse"] is not None
            and selected_eval["rmse"] <= baseline_eval["rmse"]
        ),
        "data_origin": series.data_origin,
    }

    explainability = {
        "why": (
            f"Selected '{selected_model}' using chronological holdout RMSE over {len(values)} observation(s)."
            if not insufficient
            else f"Used transparent fallback '{selected_model}' because only {len(values)} observation(s) were available."
        ),
        "data_influences": {
            "sample_count": len(values),
            "completeness_ratio": series.completeness_ratio,
            "trend_direction": trend_dir,
            "trend_slope_per_step": slope,
            "seasonality_detected": seasonality["detected"],
            "historical_mean": None if hist_mean is None else round(hist_mean, 4),
            "predicted_mean": round(pred_mean, 4),
            "delta_vs_history_pct": hist_delta_pct,
        },
        "assumptions": assumptions,
        "confidence_score": confidence,
        "confidence_basis": confidence_basis,
        "interval_basis": interval_basis,
        "limitations": limitations,
    }

    return {
        "forecast_id": forecast_id,
        "warehouse_id": series.warehouse_id,
        "metric": series.metric,
        "scope": series.scope,
        "horizon": horizon,
        "bucket_seconds": bucket_s,
        "steps": steps,
        "model": selected_model,
        "model_version": MODEL_VERSION,
        "created_at": ts_created,
        "as_of": series.as_of,
        "data_origin": series.data_origin,
        "insufficient_data": insufficient,
        "data_quality": series.to_dict(),
        "trend": {"direction": trend_dir, "slope_per_step": slope},
        "seasonality": seasonality,
        "points": forecast_points,
        "summary": {
            "total_expected": total_expected,
            "total_upper": total_upper,
            "avg_per_bucket": round(pred_mean, 4),
            "peak_period": peak_point,
            "historical_mean": None if hist_mean is None else round(hist_mean, 4),
            "delta_vs_history_pct": hist_delta_pct,
        },
        "confidence_score": confidence,
        "evaluation": evaluation,
        "explainability": explainability,
    }
