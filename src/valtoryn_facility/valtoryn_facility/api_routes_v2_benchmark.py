"""HTTP route mixin for digital twin analytics and simulation benchmarking."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from . import twin_benchmarking
from .api_common import ApiError, _float_value, _int_value
from .twin_benchmark_analytics import compute_performance_metrics, detect_bottlenecks
from .twin_benchmarking import (
    BENCHMARK_HISTORY,
    BENCHMARK_SLOT,
    MAX_CONFIGS,
    BenchmarkBudgetError,
    BenchmarkConfig,
    compare_benchmarks,
    export_report_csv,
    export_report_json,
    run_simulation_benchmark,
    strategy_suite,
)

if TYPE_CHECKING:
    from .api_handler_base import FleetApiHandlerBase as _Host
else:
    _Host = object


def _parse_config(raw: Any, default_name: str = "custom") -> BenchmarkConfig:
    if not isinstance(raw, dict):
        raise ApiError(400, "INVALID_REQUEST", "each benchmark configuration must be an object")
    values: dict[str, Any] = {"name": default_name, "max_sim_time_s": 120.0}
    for key in (
        "name",
        "facility_path",
        "allocation_algorithm",
        "routing_algorithm",
        "charging_strategy",
        "traffic_strategy",
    ):
        if key in raw:
            if not isinstance(raw[key], str) or not raw[key].strip():
                raise ApiError(400, "INVALID_REQUEST", f"'{key}' must be a non-empty string")
            values[key] = raw[key]
    values["name"] = values["name"][:60]
    for key in ("robot_count", "task_count"):
        if key in raw:
            values[key] = _int_value(raw[key], key)
    if "seed" in raw:
        values["seed"] = _int_value(raw["seed"], "seed", low=0, high=1_000_000)
    for key in ("sim_dt_s", "max_sim_time_s"):
        if key in raw:
            values[key] = _float_value(raw[key], key)
    return BenchmarkConfig(**values)


def _run_benchmark(job: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Run one benchmark at a time and turn its errors into HTTP answers."""
    if not BENCHMARK_SLOT.acquire(blocking=False):
        raise ApiError(409, "BENCHMARK_BUSY", "another benchmark is running; try again when it is done")
    try:
        return job()
    except BenchmarkBudgetError as exc:
        raise ApiError(400, "BENCHMARK_TOO_LARGE", str(exc)) from exc
    except ValueError as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc
    finally:
        BENCHMARK_SLOT.release()


class V2BenchmarkRoutesMixin(_Host):
    """Digital twin analytics and benchmarking routes under ``/api/v1/v2/benchmark``."""

    def get_v2_benchmark_analytics(self, match: Any, body: Any, query: Any) -> dict[str, Any]:
        with self.service._lock:  # one moment of one fleet, also while the simulation runs
            metrics = compute_performance_metrics(self.service)
        bottlenecks = detect_bottlenecks(metrics)
        clean_metrics = {k: v for k, v in metrics.items() if k != "raw_bottlenecks"}
        return {
            "metrics": clean_metrics,
            "bottlenecks": bottlenecks,
            "bottleneck_count": len(bottlenecks),
        }

    def get_v2_benchmark_reports(self, match: Any, body: Any, query: Any) -> dict[str, Any]:
        reports = BENCHMARK_HISTORY.list_reports(limit=25)
        return {"reports": reports, "count": len(reports)}

    def post_v2_benchmark_run(self, match: Any, body: Any, query: Any) -> tuple[int, dict[str, Any]]:
        report = _run_benchmark(
            lambda: run_simulation_benchmark(
                _parse_config(body), wall_budget_s=twin_benchmarking.HTTP_WALL_BUDGET_S
            )
        )
        BENCHMARK_HISTORY.add(report)
        return 201, {"report": report}

    def post_v2_benchmark_compare(self, match: Any, body: Any, query: Any) -> dict[str, Any]:
        def job() -> dict[str, Any]:
            if "configs" not in body:
                cfgs = strategy_suite(
                    facility_path="facilities/warehouse_ai2.yaml", robot_count=4, task_count=8, sim_dt_s=0.5
                )
            else:
                raw = body["configs"]
                if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_CONFIGS:
                    raise ValueError(f"'configs' must be a list of 1 to {MAX_CONFIGS} configurations")
                cfgs = [_parse_config(item, default_name=f"cfg_{i + 1}") for i, item in enumerate(raw)]
            return compare_benchmarks(cfgs, wall_budget_s=twin_benchmarking.HTTP_WALL_BUDGET_S)

        suite = _run_benchmark(job)
        BENCHMARK_HISTORY.add(*suite["reports"])
        return suite

    def get_v2_benchmark_export(self, match: Any, body: Any, query: Any) -> None:
        fmt = query.get("format", ["json"])[0].strip().lower()
        if fmt not in ("csv", "json"):
            raise ApiError(400, "INVALID_REQUEST", "'format' must be csv or json")
        reports = BENCHMARK_HISTORY.list_reports(limit=25)
        if fmt == "csv":
            payload = export_report_csv(reports).encode("utf-8")
            self._send_raw(
                200,
                payload,
                "text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="benchmark_reports.csv"'},
            )
            return None
        payload = export_report_json({"reports": reports, "count": len(reports)}).encode("utf-8")
        self._send_raw(
            200,
            payload,
            "application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="benchmark_reports.json"'},
        )
        return None
