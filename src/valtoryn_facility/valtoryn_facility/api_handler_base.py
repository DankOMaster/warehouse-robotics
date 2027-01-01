"""HTTP plumbing of the fleet API handler: auth, rate limiting, audit, reading and sending.

Split out of ``api.py`` (roadmap step 4.1); the methods are unchanged.
"""
from __future__ import annotations

import hmac
import json
import re
import ssl
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlparse

from .api_auth import Credential
from .api_common import API_PREFIX, MAX_BODY_BYTES, ApiError
from .order_service import OrderService

if TYPE_CHECKING:
    from .api_server import FleetApiServer


DASHBOARD_DIR = Path(__file__).resolve().parent / "dashboard"

TWIN_DIST_DIR = Path(__file__).resolve().parent / "digital_twin"

DASHBOARD_ASSETS: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard": ("index.html", "text/html; charset=utf-8"),
    "/dashboard/index.html": ("index.html", "text/html; charset=utf-8"),
    "/dashboard/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/dashboard/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class FleetApiHandlerBase(BaseHTTPRequestHandler):
    """Request handling shared by every route."""

    server_version = "ValtorynFleetAPI/0.1"
    protocol_version = "HTTP/1.1"
    # Idle/slow clients must not pin a thread forever (slow-loris). This is
    # the socket timeout applied by StreamRequestHandler.setup(); it covers
    # the TLS handshake, header and body reads.
    timeout = 30.0

    # The server this handler runs under (narrows ``BaseHTTPRequestHandler.server``).
    server: FleetApiServer
    # Per-request state, set by ``_route``; the defaults cover a request that fails before it.
    _request_id: str = ""
    _auth_state: str = "unknown"
    _credential: Credential | None = None
    _body_read: bool = False

    def setup(self) -> None:
        if isinstance(self.request, ssl.SSLSocket):
            # The handshake runs here, in the per-connection thread, so one
            # client that connects and stays silent cannot block accept().
            self.request.settimeout(self.timeout)
            self.request.do_handshake()
        super().setup()

    @property
    def service(self) -> OrderService:
        return self.server.service

    @property
    def auth_token(self) -> str | None:
        return self.server.auth_token

    def _rate_limited(self) -> bool:
        limit = self.server.rate_limit
        if limit is None:
            return False
        now = time.monotonic()
        key = self.client_address[0]
        with self.server._buckets_lock:
            tokens, last = self.server._buckets.get(key, (float(limit), now))
            tokens = min(float(limit), tokens + (now - last) * float(limit))
            limited = tokens < 1.0
            self.server._buckets[key] = (tokens if limited else tokens - 1.0, now)
            self.server._evict_buckets(now)
        # Outside the lock: the flush writes and fsyncs, and no other request
        # should wait behind that disk write.
        self.server._flush_buckets(now)
        return limited

    def _audit(self, status: int) -> None:
        """Record each request in memory and append to the audit log file, if configured.

        Every outcome is recorded (2xx, 4xx, 401, 403, 429, 5xx) with the
        authentication result, the credential name and a request id, so failed
        authentication, refused scopes and rate limiting leave a trace. The
        query string and the token itself are never logged."""
        entry = {
            "ts": round(time.time(), 3),
            "request_id": self._request_id,
            "client": self.client_address[0],
            "method": self.command,
            "path": urlparse(self.path).path,
            "status": status,
            "auth": self._auth_state,
            "credential": self._credential.name if self._credential is not None else "",
        }
        path = self.server.audit_log_path
        try:
            with self.server._audit_lock:
                self.server._audit_entries.append(entry)
                if path is not None:
                    with open(path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    def _authenticated(self) -> bool:
        credentials = self.server.credentials
        if not credentials:
            self._auth_state = "disabled"
            self._credential = None
            return True
        path = urlparse(self.path).path
        if path.rstrip("/") == f"{API_PREFIX}/health":
            self._auth_state = "exempt"
            self._credential = None
            return True  # liveness stays open for load balancers/probes
        header = self.headers.get("Authorization", "")
        # Compare bytes: hmac.compare_digest raises TypeError for str operands
        # containing non-ASCII characters, which a client controls.
        presented = header.encode("utf-8", "surrogateescape")
        self._credential = None
        for credential in credentials:
            expected = f"Bearer {credential.token}".encode("utf-8", "surrogateescape")
            if hmac.compare_digest(presented, expected):
                self._credential = credential
                self._auth_state = "ok"
                return True
        self._auth_state = "denied"
        return False

    # ---- plumbing -----------------------------------------------------
    def log_message(self, format: str, *args: Any) -> None:
        log = self.server.log
        if log is not None:
            log(format % args)

    def _request_body_unread(self) -> bool:
        """True if the client announced a body that has not been consumed."""
        if self._body_read:
            return False
        length = (self.headers.get("Content-Length") or "").strip()
        has_length = length not in ("", "0")
        return has_length or self.headers.get("Transfer-Encoding") is not None

    def _send_raw(
        self,
        status: int,
        body: bytes,
        content_type: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        hdrs = dict(headers or {})
        request_id = self._request_id
        if request_id:
            hdrs["X-Request-Id"] = request_id
        if self._request_body_unread():
            self.close_connection = True
            hdrs["Connection"] = "close"
        self._audit(status)
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in hdrs.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send(
        self,
        status: int,
        payload: dict[str, Any] | list[Any],
        headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, indent=2, default=str).encode("utf-8") + b"\n"
        self._send_raw(status, body, "application/json; charset=utf-8", headers)

    def _read_json(self) -> dict[str, Any]:
        if self.headers.get("Transfer-Encoding") is not None:
            raise ApiError(
                411,
                "LENGTH_REQUIRED",
                "chunked/transfer-encoded request bodies are not supported; "
                "send a Content-Length",
            )
        raw_length = self.headers.get("Content-Length")
        if not raw_length:
            return {}
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ApiError(
                400, "INVALID_REQUEST", "invalid Content-Length header"
            ) from exc
        if length < 0 or length > MAX_BODY_BYTES:
            raise ApiError(
                413,
                "PAYLOAD_TOO_LARGE",
                f"request body exceeds {MAX_BODY_BYTES} bytes",
            )
        raw = self.rfile.read(length)
        self._body_read = True
        if not raw.strip():
            return {}
        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ApiError(400, "INVALID_JSON", str(exc)) from exc
        if not isinstance(document, dict):
            raise ApiError(
                400, "INVALID_REQUEST", "request body must be a JSON object"
            )
        return document

    def _send_twin_static(self, raw_path: str) -> bool:
        if not TWIN_DIST_DIR.is_dir():
            return False
        rel = raw_path[len("/twin"):].lstrip("/")
        if not rel or rel == "/":
            rel = "index.html"
        target = (TWIN_DIST_DIR / rel).resolve()
        try:
            target.relative_to(TWIN_DIST_DIR.resolve())
        except ValueError:
            return False
        if not target.is_file():
            # SPA fallback for client routes under /twin/*
            target = (TWIN_DIST_DIR / "index.html").resolve()
            if not target.is_file():
                return False
        ext = target.suffix.lower()
        mime_map = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".mjs": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".woff2": "font/woff2",
        }
        data = target.read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", mime_map.get(ext, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache" if ext == ".html" else "public, max-age=3600")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    def _send_static(self, asset_name: str, content_type: str) -> bool:
        asset_path = (DASHBOARD_DIR / asset_name).resolve()
        try:
            asset_path.relative_to(DASHBOARD_DIR.resolve())
        except ValueError:
            return False
        if not asset_path.is_file():
            return False
        data = asset_path.read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    @staticmethod
    def _param(match: re.Match[str], name: str) -> str:
        """Path parameter with percent-escapes decoded (after route splitting)."""
        return unquote(match.group(name))

    def _idempotency_key(self) -> str | None:
        return self.headers.get("Idempotency-Key")
