#!/usr/bin/env python3
"""``serve_fleet_api.py --self-check`` covers the web pages, not only /health.

The container smoke test in CI runs this self-check. ``/wms`` reads a file outside the
Python package (``tools/wms_dashboard.html``), so an image or checkout that leaves it
out would pass a /health check and then 404 for the user.
"""
from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_facility import api_http
from valtoryn_tooling import serve_fleet_api


def run_self_check(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = serve_fleet_api.main(["--self-check", "--port", "0", "--quiet", *args])
    return code, out.getvalue()


def make_certificate(directory: str, name: str, san: str) -> tuple[str, str]:
    """A self-signed certificate and key, written into ``directory``."""
    cert = str(Path(directory) / f"{name}.pem")
    key = str(Path(directory) / f"{name}-key.pem")
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", key, "-out", cert, "-days", "1",
            "-subj", f"/CN={name}",
            "-addext", f"subjectAltName={san}",
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


class SelfCheckTests(unittest.TestCase):
    def test_passes_and_names_health_and_every_page(self):
        code, output = run_self_check()
        self.assertEqual(code, 0, output)
        self.assertIn("/api/v1/health -> 200", output)
        for page in serve_fleet_api.SELF_CHECK_PAGES:
            self.assertRegex(output, rf"GET {page} -> 200 \(html\)")
        self.assertEqual(serve_fleet_api.SELF_CHECK_PAGES, ("/", "/wms", "/twin"))

    def test_fails_when_the_wms_page_file_is_missing_from_the_layout(self):
        with mock.patch.object(api_http, "WMS_DASHBOARD_FILE", Path("/nonexistent/wms_dashboard.html")):
            code, output = run_self_check()
        self.assertEqual(code, 1)
        self.assertIn("GET /wms -> 404 (NOT a page)", output)
        self.assertIn("GET / -> 200 (html)", output)  # the other pages are still reported

    def test_the_wms_page_file_is_where_the_container_puts_it(self):
        """The Dockerfile copies tools/ to /app/tools and installs the package editable."""
        self.assertTrue(api_http.WMS_DASHBOARD_FILE.is_file(), api_http.WMS_DASHBOARD_FILE)
        self.assertEqual(api_http.WMS_DASHBOARD_FILE.parent.name, "tools")

@unittest.skipUnless(shutil.which("openssl"), "openssl CLI not available")
class SelfCheckTlsTests(unittest.TestCase):
    """The self-check has to work with TLS on, not only over plain HTTP (issue #299).

    With ``--cert`` and ``--key`` the server used to answer the check's ``http://`` request
    with a closed connection, so the only way to see a green self-check was to leave TLS
    off. The check now uses ``https://`` and verifies the certificate against the file it
    was given, which means a certificate for another name fails it.
    """

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cert, cls.key = make_certificate(
            cls.tmp.name, "localhost", "DNS:localhost,IP:127.0.0.1"
        )
        cls.other_cert, cls.other_key = make_certificate(
            cls.tmp.name, "elsewhere.example", "DNS:elsewhere.example"
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_passes_with_tls_on(self):
        code, output = run_self_check("--cert", self.cert, "--key", self.key)
        self.assertEqual(code, 0, output)
        self.assertIn("/api/v1/health -> 200", output)
        for page in serve_fleet_api.SELF_CHECK_PAGES:
            self.assertRegex(output, rf"GET {page} -> 200 \(html\)")

    def test_still_passes_without_tls(self):
        code, output = run_self_check()
        self.assertEqual(code, 0, output)

    def test_a_certificate_for_another_name_fails_the_check(self):
        """Verification is on: the check cannot be made green by ignoring the certificate."""
        code, output = run_self_check("--cert", self.other_cert, "--key", self.other_key)
        self.assertEqual(code, 1, output)
        self.assertIn("certificate verify failed", output)

class StartupBannerTests(unittest.TestCase):
    """The banner describes the options in use rather than a fixed state (issue #299)."""

    def run_banner(self, *args: str) -> str:
        out = io.StringIO()
        with mock.patch.object(
            serve_fleet_api.FleetApiServer, "serve_forever", side_effect=KeyboardInterrupt
        ), contextlib.redirect_stdout(out):
            code = serve_fleet_api.main(["--port", "0", "--quiet", *args])
        self.assertEqual(code, 0)
        return out.getvalue()

    def test_says_when_auth_tls_and_persistence_are_off(self):
        banner = self.run_banner()
        self.assertIn("auth     : off (--token, --token-file or --credentials-file turn it on)", banner)
        self.assertIn("tls      : off (--cert and --key turn it on)", banner)
        self.assertIn("state    : in-memory only (--state-file persists it)", banner)

    def test_names_the_state_file_when_it_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            banner = self.run_banner("--state-file", str(path))
        self.assertIn(f"state    : persisted to {path}", banner)
        self.assertNotIn("in-memory only", banner)

class SelfCheckTrustAnchorTests(unittest.TestCase):
    """The check must not leave a server running when it cannot build its trust store."""

    class StubServer:
        server_address = ("127.0.0.1", 0)

        def __init__(self) -> None:
            self.started = False

        def serve_forever(self) -> None:  # pragma: no cover - must never run
            self.started = True

        def shutdown(self) -> None:
            pass

        def server_close(self) -> None:
            pass

    def test_an_unusable_certificate_fails_before_the_server_thread_starts(self):
        server = self.StubServer()
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent.pem"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = serve_fleet_api._self_check(server, cert=missing)
        self.assertEqual(code, 1)
        self.assertIn("cannot use", out.getvalue())
        self.assertFalse(server.started)

    def test_the_check_connects_to_the_configured_name_not_a_resolved_address(self):
        self.assertEqual(serve_fleet_api._self_check_host("localhost", "127.0.0.1"), "localhost")
        self.assertEqual(serve_fleet_api._self_check_host("0.0.0.0", "0.0.0.0"), "127.0.0.1")
        self.assertEqual(serve_fleet_api._self_check_host("::", "::"), "::1")
        self.assertEqual(serve_fleet_api._self_check_host("", "127.0.0.1"), "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
