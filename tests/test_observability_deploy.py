#!/usr/bin/env python3
"""Unit and validation tests for observability, resilience, and deployment manifests."""
from __future__ import annotations

import unittest

from valtoryn_facility.observability import (
    AlertManager,
    CircuitBreaker,
    CircuitState,
    MetricAlertRule,
    MetricsRegistry,
    StructuredLogger,
    Tracer,
    readiness_report,
)
try:
    from valtoryn_tooling.validate_deploy import validate_all
except ModuleNotFoundError:
    from validate_deploy import validate_all  # type: ignore[no-redef]


class ObservabilityAndDeployTests(unittest.TestCase):
    def test_structured_logger_redacts_secrets_and_levels(self) -> None:
        log = StructuredLogger("svc", level="INFO")
        self.assertIsNone(log.log("DEBUG", "ignored"))
        rec = log.log(
            "INFO",
            "api_call",
            correlation_id="req-1",
            agent_id="agent_a",
            task_id="t-1",
            fields={"api_token": "super-secret", "path": "/api/v1/health"},
        )
        assert rec is not None
        self.assertEqual(rec["fields"]["api_token"], "[REDACTED]")
        self.assertEqual(rec["fields"]["path"], "/api/v1/health")
        self.assertIn("req-1", log.to_json_lines())

    def test_metrics_registry_and_prometheus_export(self) -> None:
        reg = MetricsRegistry()
        reg.inc("api_requests_total", 3)
        reg.set_gauge("fleet_available_robots", 5)
        for v in (10.0, 20.0, 30.0, 40.0):
            reg.observe("api_latency_ms", v)
        snap = reg.snapshot()
        self.assertEqual(snap["counters"]["api_requests_total"], 3.0)
        self.assertEqual(snap["gauges"]["fleet_available_robots"], 5.0)
        self.assertEqual(snap["latencies"]["api_latency_ms"]["p95"], 40.0)
        prom = reg.prometheus_text()
        self.assertIn("# TYPE api_requests_total counter", prom)
        self.assertIn('api_latency_ms{quantile="0.95"} 40.0', prom)

    def test_tracer_and_alert_manager(self) -> None:
        tracer = Tracer()
        sp = tracer.start_span("allocate_task", attributes={"token": "secret"})
        tracer.finish_span(sp, status="OK")
        self.assertEqual(sp.attributes["token"], "[REDACTED]")
        self.assertIsNotNone(sp.duration_ms)

        am = AlertManager([MetricAlertRule("high_lat", "api_p95_ms", "gt", 100.0, severity="CRITICAL")])
        self.assertEqual(am.evaluate({"api_p95_ms": 50.0}), [])
        fired = am.evaluate({"api_p95_ms": 150.0})
        self.assertEqual(len(fired), 1)
        self.assertEqual(fired[0]["severity"], "CRITICAL")
        # Clears when metric returns to healthy range.
        am.evaluate({"api_p95_ms": 40.0})
        self.assertEqual(am.snapshot()["active_count"], 0)

    def test_circuit_breaker_and_readiness_probe(self) -> None:
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout_s=10.0)
        for _ in range(2):
            with self.assertRaises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("boom")), now=0.0)
        self.assertEqual(cb.state, CircuitState.OPEN)
        with self.assertRaises(RuntimeError):
            cb.call(lambda: "ok", now=5.0)
        self.assertEqual(cb.call(lambda: "ok", now=12.0), "ok")
        self.assertEqual(cb.state, CircuitState.CLOSED)

        self.assertTrue(readiness_report({"VALTORYN_PROFILE": "sim"})["ready"])
        self.assertFalse(readiness_report({"VALTORYN_PROFILE": "prod"})["ready"])
        self.assertFalse(readiness_report({"VALTORYN_PROFILE": "sim"}, dependencies_ok=False)["ready"])

    def test_deployment_manifests_validate_cleanly(self) -> None:
        res = validate_all()
        self.assertTrue(res["valid"], res["errors"])

    def test_log_redaction_nested_and_whole_words(self) -> None:
        from valtoryn_facility.observability import StructuredLogger

        payload = {
            "monkey": "bananas",
            "api_key": "secret-1",
            "apiKey": "secret-2",
            "APIKey": "secret-3",
            "APIToken": "secret-4",
            "apikey": "secret-5",
            "tokens": ["t1"],
            "passwords": ["p1"],
            "request": {"token": "abc", "nested": [{"password": "pw", "label": "ok"}]},
        }
        snapshot = {
            "monkey": "bananas",
            "api_key": "secret-1",
            "apiKey": "secret-2",
            "APIKey": "secret-3",
            "APIToken": "secret-4",
            "apikey": "secret-5",
            "tokens": ["t1"],
            "passwords": ["p1"],
            "request": {"token": "abc", "nested": [{"password": "pw", "label": "ok"}]},
        }
        logger = StructuredLogger()
        entry = logger.log("INFO", "test", fields=payload)
        assert entry is not None
        redacted = entry["fields"]
        self.assertEqual(redacted["monkey"], "bananas")
        self.assertEqual(redacted["api_key"], "[REDACTED]")
        self.assertEqual(redacted["apiKey"], "[REDACTED]")
        self.assertEqual(redacted["APIKey"], "[REDACTED]")
        self.assertEqual(redacted["APIToken"], "[REDACTED]")
        self.assertEqual(redacted["apikey"], "[REDACTED]")
        self.assertEqual(redacted["tokens"], "[REDACTED]")
        self.assertEqual(redacted["passwords"], "[REDACTED]")
        self.assertEqual(redacted["request"]["token"], "[REDACTED]")
        self.assertEqual(redacted["request"]["nested"][0]["password"], "[REDACTED]")
        self.assertEqual(redacted["request"]["nested"][0]["label"], "ok")
        self.assertEqual(payload, snapshot)


if __name__ == "__main__":
    unittest.main()
