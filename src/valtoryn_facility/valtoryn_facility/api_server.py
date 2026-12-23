"""``FleetApiServer`` and ``make_server``: the threaded HTTP server for the fleet API.

Split out of ``api.py`` (roadmap step 4.1); the code is unchanged.
"""
from __future__ import annotations

import json
import math
import os
import socket
import ssl
import sys
import threading
import time
from collections import deque
from collections.abc import Iterable
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from .api_auth import ADMIN_SCOPE, Credential, validate_credentials
from .api_http import FleetApiHandler
from .order_service import OrderService


class FleetApiServer(ThreadingHTTPServer):
    """Threaded JSON server carrying the order service."""

    daemon_threads = True
    allow_reuse_address = True

    # Everything the request handler reads from its server, declared in one place.
    service: OrderService
    log: Callable[[str], None] | None
    auth_token: str | None
    credentials: tuple[Credential, ...]
    rate_limit: float | None
    audit_log_path: Path | None
    ssl_context: ssl.SSLContext | None

    def __init__(
        self,
        server_address: tuple[str, int],
        service: OrderService,
        log: Callable[[str], None] | None = None,
        auth_token: str | None = None,
        rate_limit: float | None = None,
        credentials: Iterable[Any] | None = None,
    ) -> None:
        self.service = service
        self.log = log
        self.auth_token = auth_token
        # Authorization (issue #52): an explicit credential set, or the single
        # legacy token as an admin credential so existing deployments still work.
        if credentials:
            self.credentials = validate_credentials(credentials)
        elif auth_token is not None:
            self.credentials = (
                Credential(name="legacy", token=auth_token, scopes=frozenset({ADMIN_SCOPE})),
            )
        else:
            self.credentials = ()
        # Token bucket per client address: ``rate_limit`` requests/second.
        # None disables limiting (development default).
        self.rate_limit = rate_limit
        self._buckets: dict[str, tuple[float, float]] = {}
        self._buckets_lock = threading.Lock()
        self._bucket_path: Path | None = None
        self._bucket_flush_at = 0.0
        self._bucket_evict_at = 0.0
        self.audit_log_path = None
        self._audit_lock = threading.Lock()
        self._audit_entries: deque[dict[str, Any]] = deque(maxlen=500)
        self.ssl_context = None
        super().__init__(server_address, FleetApiHandler)

    def get_request(self) -> tuple[socket.socket, Any]:
        conn, addr = super().get_request()
        if self.ssl_context is not None:
            # Wrap per connection without handshaking here: the handshake is
            # performed (with a timeout) in the handler thread.
            conn = self.ssl_context.wrap_socket(
                conn, server_side=True, do_handshake_on_connect=False
            )
        return conn, addr

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (ssl.SSLError, OSError, TimeoutError)):
            # Failed handshakes, resets and timeouts are routine client
            # behaviour, not server faults: log one line, no traceback.
            if self.log is not None:
                self.log(f"connection from {client_address[0]} dropped: {exc}")
            return
        super().handle_error(request, client_address)

    # Rate-limit buckets: an entry whose bucket has refilled to full carries no
    # information, so it can be dropped; the table is also capped so many
    # distinct source addresses (e.g. IPv6) cannot grow memory without bound.
    MAX_BUCKETS = 10_000
    BUCKET_EVICT_INTERVAL = 60.0

    def _evict_buckets(self, now: float) -> None:
        """Drop refilled (and, over the cap, the oldest) buckets. Caller holds the lock."""
        limit = float(self.rate_limit or 0.0)
        if limit <= 0:
            return
        if len(self._buckets) <= self.MAX_BUCKETS and (
            now - self._bucket_evict_at < self.BUCKET_EVICT_INTERVAL
        ):
            return
        self._bucket_evict_at = now
        for key in [
            k
            for k, (tokens, last) in self._buckets.items()
            if tokens + (now - last) * limit >= limit
        ]:
            del self._buckets[key]
        if len(self._buckets) > self.MAX_BUCKETS:
            oldest_first = sorted(self._buckets.items(), key=lambda kv: kv[1][1])
            for key, _value in oldest_first[: len(self._buckets) - self.MAX_BUCKETS]:
                del self._buckets[key]

    def load_rate_buckets(self, path: str | Path) -> None:
        """Restore persisted rate-limit buckets (best effort).

        The file stores wall-clock times: ``time.monotonic()`` is meaningless
        across restarts or reboots, so each bucket's age is rebuilt from the
        wall clock (never negative) and re-expressed on this process's
        monotonic clock. Files in the old format (raw monotonic stamps) are
        ignored."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict) or data.get("version") != 2:
            return
        buckets = data.get("buckets")
        if not isinstance(buckets, dict):
            return
        wall, mono = time.time(), time.monotonic()
        for key, pair in buckets.items():
            if not (isinstance(pair, list) and len(pair) == 2):
                continue
            try:
                tokens, saved_wall = float(pair[0]), float(pair[1])
            except (TypeError, ValueError):
                continue
            if not (math.isfinite(tokens) and math.isfinite(saved_wall)):
                continue
            age = max(0.0, wall - saved_wall)
            self._buckets[str(key)] = (tokens, mono - age)

    def _flush_buckets(self, now: float) -> None:
        """Persist rate-limit buckets at most once per second."""
        path = self._bucket_path
        if path is None or now - self._bucket_flush_at < 1.0:
            return
        self._bucket_flush_at = now
        wall = time.time()
        try:
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(
                json.dumps(
                    {
                        "version": 2,
                        "buckets": {
                            key: [t, wall - (now - last)]
                            for key, (t, last) in self._buckets.items()
                        },
                    }
                ),
                encoding="utf-8",
            )
            os.replace(tmp, path)
        except OSError:
            pass


def make_server(
    service: OrderService,
    host: str = "127.0.0.1",
    port: int = 8080,
    log: Callable[[str], None] | None = None,
    auth_token: str | None = None,
    certfile: str | None = None,
    keyfile: str | None = None,
    rate_limit: float | None = None,
    rate_limit_path: str | Path | None = None,
    audit_log_path: str | Path | None = None,
    credentials: Iterable[Any] | None = None,
) -> FleetApiServer:
    """Bind a server without serving; call ``serve_forever()`` (or a thread).

    ``auth_token`` enables bearer-token auth on every route except
    ``/api/v1/health``. ``credentials`` replaces that single token with named
    credentials and scopes (``wms``, ``operator``, ``gateway:<robot_id>``, or
    ``admin``); a valid credential without the route's scope gets HTTP 403.
    ``certfile``/``keyfile`` wrap the listening socket in TLS (both must be
    given together). ``rate_limit`` (requests/second per client) enables a
    token-bucket limiter returning HTTP 429.
    """
    server = FleetApiServer(
        (host, port),
        service,
        log,
        auth_token=auth_token,
        rate_limit=rate_limit,
        credentials=credentials,
    )
    if rate_limit_path is not None:
        server._bucket_path = Path(rate_limit_path)
        server.load_rate_buckets(rate_limit_path)
    if audit_log_path is not None:
        server.audit_log_path = Path(audit_log_path)
        server.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        if server.audit_log_path.is_file():
            try:
                lines = server.audit_log_path.read_text(encoding="utf-8").splitlines()[-500:]
                for line in lines:
                    if not line.strip():
                        continue
                    try:
                        parsed = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(parsed, dict):
                        server._audit_entries.append(parsed)
            except OSError:
                pass
    if certfile is not None or keyfile is not None:
        if not certfile or not keyfile:
            server.server_close()
            raise ValueError("certfile and keyfile must be given together")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certfile, keyfile)
        server.ssl_context = context
    return server
