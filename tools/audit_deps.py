#!/usr/bin/env python3
"""Dependency license and vulnerability audit for Valtoryn tooling and packages.

Checks installed Python distributions against an allowlist of permissive OSI
licenses and optionally runs ``pip-audit`` against ``requirements.txt``.
"""
from __future__ import annotations

import argparse
import importlib.metadata as importlib_metadata
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_LICENSES = frozenset(
    {
        "Apache-2.0",
        "Apache 2.0",
        "Apache Software License",
        "MIT",
        "MIT License",
        "BSD-2-Clause",
        "BSD 2-Clause",
        "BSD-3-Clause",
        "BSD 3-Clause",
        "BSD License",
        "BSD",
        "ISC",
        "ISC License (ISCL)",
        "MPL-2.0",
        "Mozilla Public License 2.0 (MPL 2.0)",
        "PSF-2.0",
        "PSFL",
        "Python Software Foundation License",
        "Python-2.0",
        "0BSD",
        "Unlicense",
    }
)

# Packages with dual/compound expressions whose components are all permissive.
ALLOWED_COMPOUND_TOKENS = frozenset(
    {
        "Apache-2.0",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "ISC",
        "MIT",
        "MPL-2.0",
        "PSF-2.0",
        "Python-2.0",
    }
)


# The workspace's own distributions are published under the project license (AGPL-3.0-only,
# see pyproject.toml). The allowlists above are the policy for third-party dependencies and
# deliberately do not include AGPL, so a copyleft dependency still needs a human decision.
# A workspace package with any license other than the project's is still reported.
PROJECT_LICENSE = "AGPL-3.0-only"
PROJECT_DISTRIBUTIONS = frozenset(
    {
        "valtoryn-warehouse-robotics",
        "valtoryn-drive",
        "valtoryn-facility",
        "valtoryn-lifecycle",
        "valtoryn-safety",
    }
)


def _is_dependency_allowed(name: str, license_name: str) -> bool:
    """Policy for one installed distribution: the project's own, or an allowed third party."""
    if name.lower().replace("_", "-") in PROJECT_DISTRIBUTIONS:
        return license_name == PROJECT_LICENSE
    return _is_license_allowed(license_name)


def _meta_str(meta: importlib_metadata.PackageMetadata, key: str) -> str:
    return (meta[key] or "").strip() if key in meta else ""


def _normalize_license(dist: importlib_metadata.Distribution) -> str:
    meta = dist.metadata
    expr = _meta_str(meta, "License-Expression")
    if expr and expr.upper() != "UNKNOWN":
        return expr
    classifiers = [
        c for c in (meta.get_all("Classifier") or []) if c.startswith("License ::")
    ]
    lic = _meta_str(meta, "License")
    if lic and lic.upper() != "UNKNOWN" and "\n" not in lic and len(lic) <= 80:
        return lic
    if classifiers:
        return classifiers[-1].split("::")[-1].strip()
    return "UNKNOWN"


def _is_license_allowed(license_name: str) -> bool:
    if license_name in ALLOWED_LICENSES:
        return True
    # Handle simple SPDX OR expressions such as "Apache-2.0 OR MIT".
    parts = [p.strip("() ") for p in license_name.split(" OR ")]
    if len(parts) > 1 and all(p in ALLOWED_COMPOUND_TOKENS for p in parts):
        return True
    parts_and = [p.strip("() ") for p in license_name.split(" AND ")]
    if len(parts_and) > 1 and all(p in ALLOWED_COMPOUND_TOKENS for p in parts_and):
        return True
    return False


def collect_licenses() -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    seen: set[str] = set()
    for dist in sorted(
        importlib_metadata.distributions(),
        key=lambda d: _meta_str(d.metadata, "Name").lower(),
    ):
        name = _meta_str(dist.metadata, "Name")
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        lic = _normalize_license(dist)
        records.append(
            {
                "name": name,
                "version": dist.version,
                "license": lic,
                "allowed": "true" if _is_dependency_allowed(name, lic) else "false",
            }
        )
    return records


def run_pip_audit(requirements_path: Path) -> int:
    cmd = [sys.executable, "-m", "pip_audit", "-r", str(requirements_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.stderr:
        print(proc.stderr.strip(), file=sys.stderr)
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--requirements",
        type=Path,
        default=ROOT / "requirements.txt",
        help="requirements file to audit for vulnerabilities when --vulns is set",
    )
    parser.add_argument(
        "--vulns",
        action="store_true",
        help="run pip-audit against --requirements (requires network access to PyPI/OSV)",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="optional path to write JSON license inventory",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=None,
        help="optional path to write Markdown license table",
    )
    args = parser.parse_args(argv)

    records = collect_licenses()
    disallowed = [r for r in records if r["allowed"] != "true"]

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")

    if args.out_md is not None:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Dependency License Report",
            "",
            "| Package | Version | License | Allowed |",
            "|---|---|---|---|",
        ]
        for r in records:
            lines.append(
                f"| `{r['name']}` | `{r['version']}` | {r['license']} | {r['allowed']} |"
            )
        args.out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Audited {len(records)} installed Python package(s).")
    if disallowed:
        print("Disallowed or unknown licenses detected:", file=sys.stderr)
        for r in disallowed:
            print(
                f"  - {r['name']}=={r['version']} ({r['license']})",
                file=sys.stderr,
            )
        return 1

    if args.vulns:
        rc = run_pip_audit(args.requirements)
        if rc != 0:
            return rc

    print("Dependency license audit passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
