#!/usr/bin/env python3
"""Rate-limit bucket eviction and restart-safe persistence (issues #49, #51)."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_tooling.run_fleet_sim import build_fleet  # noqa: E402
from valtoryn_facility import api_server  # noqa: E402
from valtoryn_facility.api import FleetApiServer, OrderService  # noqa: E402
from valtoryn_facility.coordinator import FleetCoordinator  # noqa: E402
from valtoryn_facility.facility_model import load_facility  # noqa: E402


def make_server(rate_limit=10.0):
    facility = load_facility()
    service = OrderService(
        facility, FleetCoordinator(facility, build_fleet()), clock=lambda: 0.0
    )
    server = FleetApiServer(("127.0.0.1", 0), service, rate_limit=rate_limit)
    return server


class EvictionTests(unittest.TestCase):
    def setUp(self):
        self.server = make_server(rate_limit=10.0)

    def tearDown(self):
        self.server.server_close()

    def test_refilled_buckets_are_evicted_and_active_ones_kept(self):
        now = 1000.0
        self.server._buckets = {
            "idle": (10.0, now - 5.0),      # full bucket: no information
            "refilled": (0.0, now - 5.0),   # 5 s * 10/s refills it
            "limited": (0.2, now - 0.01),   # still drained: must stay
        }
        self.server._bucket_evict_at = 0.0
        self.server._evict_buckets(now)
        self.assertEqual(set(self.server._buckets), {"limited"})

    def test_table_is_capped_by_dropping_the_oldest(self):
        self.server.MAX_BUCKETS = 50
        now = 1000.0
        self.server._buckets = {
            f"10.0.{i // 250}.{i % 250}": (0.0, now - 0.001 * (200 - i))
            for i in range(200)
        }
        self.server._evict_buckets(now)
        self.assertEqual(len(self.server._buckets), 50)
        # the newest 50 survive
        self.assertIn("10.0.0.199", self.server._buckets)
        self.assertNotIn("10.0.0.0", self.server._buckets)

    def test_eviction_is_throttled_between_passes(self):
        self.server._buckets = {"idle": (10.0, 0.0)}
        self.server._bucket_evict_at = 1000.0
        self.server._evict_buckets(1001.0)  # only 1 s since last pass, under the cap
        self.assertIn("idle", self.server._buckets)


class PersistenceClockTests(unittest.TestCase):
    def test_buckets_survive_a_restart_on_the_wall_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            first = make_server()
            first._bucket_path = path
            mono = time.monotonic()
            first._buckets["9.9.9.9"] = (0.0, mono)  # drained right now
            first._flush_buckets(mono + 5.0)
            first.server_close()

            data = json.loads(path.read_text())
            self.assertEqual(data["version"], 2)
            saved_wall = data["buckets"]["9.9.9.9"][1]
            self.assertAlmostEqual(saved_wall, time.time() - 5.0, delta=2.0)  # 5 s old

            second = make_server()
            second.load_rate_buckets(path)
            tokens, last = second._buckets["9.9.9.9"]
            second.server_close()
            self.assertEqual(tokens, 0.0)
            # age is small and non-negative on THIS process's monotonic clock,
            # not a stale value from the previous process/boot
            age = time.monotonic() - last
            self.assertGreaterEqual(age, 0.0)
            self.assertLess(age, 10.0)

    def test_old_monotonic_format_and_garbage_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            for content in (
                '{"1.2.3.4": [0.5, 123456.0]}',   # pre-fix format
                "not json",
                '{"version": 2, "buckets": {"a": [1, "x"], "b": [NaN, 1.0], "c": 5}}',
                "[]",
            ):
                path.write_text(content)
                server = make_server()
                server.load_rate_buckets(path)
                self.assertEqual(server._buckets, {}, content)
                server.server_close()

    def test_wall_clock_going_backwards_never_gives_a_future_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            path.write_text(
                json.dumps({"version": 2, "buckets": {"a": [0.0, time.time() + 3600]}})
            )
            server = make_server()
            server.load_rate_buckets(path)
            _tokens, last = server._buckets["a"]
            server.server_close()
            self.assertLessEqual(last, time.monotonic())


class ConcurrentWriterTests(unittest.TestCase):
    """Two API servers on one host share a rate-limit path (issue #300)."""

    def test_concurrent_writers_leave_readable_json_and_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            servers = [make_server() for _ in range(4)]
            for index, server in enumerate(servers):
                server._bucket_path = path
                server._buckets = {f"10.0.0.{index}": (0.0, time.monotonic())}
            start = threading.Barrier(len(servers))

            def flush(server):
                start.wait()
                for _ in range(20):
                    server._bucket_flush_at = 0.0
                    server._flush_buckets(time.monotonic() + 1.0)

            threads = [threading.Thread(target=flush, args=(s,)) for s in servers]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            for server in servers:
                server.server_close()

            json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(sorted(p.name for p in Path(tmp).glob("*.tmp")), [])

    def test_two_writers_never_share_a_temporary_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            first, second = make_server(), make_server()
            seen = []
            real_replace = os.replace

            def recording_replace(src, dst, *args, **kwargs):
                seen.append(Path(src))
                return real_replace(src, dst, *args, **kwargs)

            for server, address in ((first, "10.0.0.1"), (second, "10.0.0.2")):
                server._bucket_path = path
                server._buckets = {address: (0.0, time.monotonic())}
                server._bucket_flush_at = 0.0
            with mock.patch.object(api_server.os, "replace", recording_replace):
                first._flush_buckets(1000.0)
                second._flush_buckets(1000.0)
            first.server_close()
            second.server_close()

            self.assertEqual(len(seen), 2)
            self.assertNotEqual(seen[0], seen[1])

    @unittest.skipUnless(os.name == "posix", "file modes need POSIX")
    def test_the_bucket_file_keeps_the_mode_other_servers_need(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            path.write_text('{"version": 2, "buckets": {}}', encoding="utf-8")
            os.chmod(path, 0o640)
            server = make_server()
            server._bucket_path = path
            server._buckets = {"10.0.0.1": (0.0, time.monotonic())}
            server._bucket_flush_at = 0.0
            server._flush_buckets(1000.0)
            server.server_close()

            self.assertEqual(path.stat().st_mode & 0o777, 0o640)

    @unittest.skipUnless(os.name == "posix", "file modes need POSIX")
    def test_a_new_bucket_file_follows_the_umask(self):
        previous = os.umask(0o022)
        try:
            for umask, expected in ((0o022, 0o644), (0o077, 0o600)):
                with (
                    self.subTest(umask=oct(umask)),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    path = Path(tmp) / "buckets.json"
                    server = make_server()
                    server._bucket_path = path
                    server._buckets = {"10.0.0.1": (0.0, time.monotonic())}
                    server._bucket_flush_at = 0.0
                    os.umask(umask)
                    server._flush_buckets(1000.0)
                    server.server_close()

                    self.assertEqual(path.stat().st_mode & 0o777, expected)
        finally:
            os.umask(previous)

    def test_a_slow_flush_cannot_replace_a_newer_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "buckets.json"
            server = make_server()
            server._bucket_path = path
            server._buckets = {"10.0.0.1": (0.0, time.monotonic())}
            server._bucket_flush_at = 0.0
            written = []
            released = threading.Event()
            real_replace = os.replace

            def slow_first_replace(src, dst, *args, **kwargs):
                written.append(json.loads(Path(src).read_text(encoding="utf-8")))
                if len(written) == 1:
                    released.wait(5.0)
                return real_replace(src, dst, *args, **kwargs)

            with mock.patch.object(api_server.os, "replace", slow_first_replace):
                slow = threading.Thread(target=server._flush_buckets, args=(1000.0,))
                slow.start()
                for _ in range(500):
                    if written:
                        break
                    time.sleep(0.01)
                self.assertEqual(len(written), 1)
                server._buckets["10.0.0.2"] = (0.0, time.monotonic())
                server._bucket_flush_at = 0.0
                server._flush_buckets(2000.0)
                released.set()
                slow.join()
            server.server_close()

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), written[-1])


if __name__ == "__main__":
    unittest.main()
