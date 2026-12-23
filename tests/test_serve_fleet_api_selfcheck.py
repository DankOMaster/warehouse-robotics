#!/usr/bin/env python3
"""``serve_fleet_api.py --self-check`` covers the web pages, not only /health.

The container smoke test in CI runs this self-check. ``/wms`` reads a file outside the
Python package (``tools/wms_dashboard.html``), so an image or checkout that leaves it
out would pass a /health check and then 404 for the user.
"""
from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_facility import api_http
from valtoryn_tooling import serve_fleet_api


def run_self_check() -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = serve_fleet_api.main(["--self-check", "--port", "0", "--quiet"])
    return code, out.getvalue()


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


if __name__ == "__main__":
    unittest.main()
