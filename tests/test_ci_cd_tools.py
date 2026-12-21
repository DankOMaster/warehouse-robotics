#!/usr/bin/env python3
"""Unit tests for CI/CD audit and package-build tooling."""
from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from valtoryn_tooling import audit_deps, build_packages, gen_sbom


class AuditDepsTests(unittest.TestCase):
    def test_allowed_and_compound_licenses(self):
        for lic in ("Apache-2.0", "Apache 2.0", "MIT", "PSFL", "Apache-2.0 OR MIT", "BSD-3-Clause AND MIT"):
            with self.subTest(license=lic):
                self.assertTrue(audit_deps._is_license_allowed(lic))

        for bad in ("UNKNOWN", "GPL-3.0", "AGPL-3.0", "Apache-2.0 OR GPL-3.0"):
            with self.subTest(license=bad):
                self.assertFalse(audit_deps._is_license_allowed(bad))

    def test_the_projects_own_packages_pass_only_under_the_project_license(self):
        for name in ("valtoryn-facility", "valtoryn_drive", "Valtoryn-Warehouse-Robotics"):
            with self.subTest(name=name):
                self.assertTrue(audit_deps._is_dependency_allowed(name, "AGPL-3.0-only"))
                # Metadata drift in a workspace package is still reported.
                for drifted in ("UNKNOWN", "Apache-2.0", "AGPL-3.0-or-later", "GPL-3.0"):
                    self.assertFalse(audit_deps._is_dependency_allowed(name, drifted), drifted)

    def test_a_third_party_agpl_dependency_is_still_flagged(self):
        self.assertFalse(audit_deps._is_dependency_allowed("some-library", "AGPL-3.0-only"))
        self.assertFalse(audit_deps._is_dependency_allowed("valtoryn-lookalike", "AGPL-3.0-only"))
        self.assertTrue(audit_deps._is_dependency_allowed("some-library", "MIT"))

    def test_the_project_license_matches_pyproject(self):
        try:
            import tomllib
        except ModuleNotFoundError:  # Python 3.10
            self.skipTest("tomllib needs Python 3.11+")

        root = Path(__file__).resolve().parent.parent
        declared = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(declared["license"]["text"], audit_deps.PROJECT_LICENSE)

    def test_main_writes_reports_and_fails_on_disallowed_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_json = tmp_dir / "licenses.json"
            out_md = tmp_dir / "licenses.md"
            sample = [
                {"name": "pkg-ok", "version": "1.0.0", "license": "MIT", "allowed": "true"},
            ]
            with mock.patch.object(audit_deps, "collect_licenses", return_value=sample):
                rc = audit_deps.main(["--out-json", str(out_json), "--out-md", str(out_md)])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out_json.read_text(encoding="utf-8")), sample)
            self.assertIn("`pkg-ok`", out_md.read_text(encoding="utf-8"))

            bad = [
                {"name": "pkg-bad", "version": "0.1.0", "license": "UNKNOWN", "allowed": "false"},
            ]
            with mock.patch.object(audit_deps, "collect_licenses", return_value=bad):
                rc_bad = audit_deps.main([])
            self.assertEqual(rc_bad, 1)


class BuildPackagesTests(unittest.TestCase):
    def test_verify_wheel_requires_metadata_wheel_and_python_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            whl = Path(tmp) / "sample-0.1.0-py3-none-any.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr("sample-0.1.0.dist-info/METADATA", "Name: sample\n")
                zf.writestr("sample-0.1.0.dist-info/WHEEL", "Wheel-Version: 1.0\n")
                zf.writestr("sample/__init__.py", "")
            build_packages.verify_wheel(whl)

            bad_whl = Path(tmp) / "bad-0.1.0-py3-none-any.whl"
            with zipfile.ZipFile(bad_whl, "w") as zf:
                zf.writestr("bad-0.1.0.dist-info/METADATA", "Name: bad\n")
            with self.assertRaises(ValueError):
                build_packages.verify_wheel(bad_whl)


class GenSbomTests(unittest.TestCase):
    def test_build_sbom_produces_cyclonedx_1_5_with_artifact_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            whl = dist / "demo-0.1.0-py3-none-any.whl"
            whl.write_bytes(b"wheel-bytes")
            out = dist / "sbom.cdx.json"

            rc = gen_sbom.main(["--dist-dir", str(dist), "--out", str(out)])
            self.assertEqual(rc, 0)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc["bomFormat"], "CycloneDX")
            self.assertEqual(doc["specVersion"], "1.5")
            artifacts = [c for c in doc["components"] if c["name"] == whl.name]
            self.assertEqual(len(artifacts), 1)
            self.assertEqual(artifacts[0]["hashes"][0]["alg"], "SHA-256")


if __name__ == "__main__":
    unittest.main()
