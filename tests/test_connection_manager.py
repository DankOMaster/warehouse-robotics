#!/usr/bin/env python3
"""Unit tests for bounded hardware connection management and recovery."""
from __future__ import annotations

import unittest

from valtoryn_facility.connection_manager import (
    ConnectionConfig,
    ConnectionManager,
    ConnectionState,
)


class ConnectionManagerTests(unittest.TestCase):
    def test_config_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            ConnectionConfig(connect_timeout_s=0.0)
        with self.assertRaises(ValueError):
            ConnectionConfig(comm_timeout_s=float("nan"))
        with self.assertRaises(ValueError):
            ConnectionConfig(max_retries=-1)
        with self.assertRaises(ValueError):
            ConnectionConfig(initial_backoff_s=2.0, max_backoff_s=1.0)
        with self.assertRaises(ValueError):
            ConnectionConfig(backoff_multiplier=0.5)
        with self.assertRaises(ValueError):
            ConnectionConfig(max_error_history=0)

    def test_connect_heartbeat_timeout_and_degraded_recovery(self) -> None:
        cm = ConnectionManager("can_link", ConnectionConfig(comm_timeout_s=1.0, max_retries=2))
        self.assertEqual(cm.state, ConnectionState.DISCONNECTED)
        self.assertFalse(cm.is_healthy(now=0.0))

        cm.begin_connect(now=0.0)
        cm.mark_connected(now=0.1)
        self.assertTrue(cm.is_healthy(now=0.9))
        self.assertFalse(cm.check_timeout(now=1.0))

        self.assertTrue(cm.check_timeout(now=1.5))
        self.assertEqual(cm.state, ConnectionState.DEGRADED)
        self.assertFalse(cm.is_healthy(now=1.5))

        cm.record_heartbeat(now=1.6)
        self.assertEqual(cm.state, ConnectionState.CONNECTED)
        self.assertTrue(cm.is_healthy(now=1.8))

    def test_bounded_retries_backoff_and_fault_latch(self) -> None:
        cfg = ConnectionConfig(
            comm_timeout_s=1.0,
            max_retries=2,
            initial_backoff_s=0.5,
            max_backoff_s=2.0,
            backoff_multiplier=2.0,
            max_error_history=2,
        )
        cm = ConnectionManager("drive_tcp", cfg)
        cm.begin_connect(now=0.0)
        cm.mark_connected(now=0.0)

        s1 = cm.record_failure("err1", now=1.0)
        self.assertEqual(s1, ConnectionState.RECOVERING)
        self.assertFalse(cm.can_retry(now=1.2))
        self.assertTrue(cm.can_retry(now=1.5))

        s2 = cm.record_failure("err2", now=1.5)
        self.assertEqual(s2, ConnectionState.RECOVERING)
        self.assertTrue(cm.retries_exhausted)
        self.assertFalse(cm.can_retry(now=10.0))

        s3 = cm.record_failure("err3", now=2.0)
        self.assertEqual(s3, ConnectionState.FAULTED)
        with self.assertRaises(RuntimeError):
            cm.begin_connect(now=3.0)

        snap = cm.health_snapshot(now=3.0)
        self.assertEqual(len(snap["recent_errors"]), 2)
        self.assertEqual(snap["recent_errors"][-1]["error"], "err3")
        self.assertEqual(snap["total_failures"], 3)

        with self.assertRaises(ValueError):
            cm.reset(operator_confirmed=False)
        cm.reset(operator_confirmed=True)
        self.assertEqual(cm.state, ConnectionState.DISCONNECTED)
        self.assertEqual(cm.retry_count, 0)

    def test_attempt_recovery_succeeds_and_tracks_count(self) -> None:
        cm = ConnectionManager("bus", ConnectionConfig(max_retries=3, initial_backoff_s=0.1))
        attempts = 0

        def flaky() -> None:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise OSError("temporary drop")

        self.assertFalse(cm.attempt_recovery(flaky, now=0.0))
        self.assertEqual(cm.state, ConnectionState.DISCONNECTED)
        self.assertFalse(cm.attempt_recovery(flaky, now=0.05))
        self.assertTrue(cm.attempt_recovery(flaky, now=0.2))
        self.assertEqual(cm.state, ConnectionState.CONNECTED)
        self.assertEqual(cm.retry_count, 0)

    def test_shutdown_prevents_reconnect_until_reset(self) -> None:
        cm = ConnectionManager("bus")
        cm.begin_connect(now=0.0)
        cm.mark_connected(now=0.0)
        cm.shutdown(now=1.0)
        self.assertEqual(cm.state, ConnectionState.SHUTDOWN)
        with self.assertRaises(RuntimeError):
            cm.begin_connect(now=2.0)
        cm.reset()
        self.assertEqual(cm.state, ConnectionState.DISCONNECTED)


if __name__ == "__main__":
    unittest.main()
