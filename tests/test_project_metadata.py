#!/usr/bin/env python3
"""Project metadata: Python floor, dependency declarations and pins (issue #96).

These checks keep `pyproject.toml`, the pinned requirements files, the ROS
package manifest and the package extras from drifting apart.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def pinned(text: str) -> dict[str, str]:
    """Return ``{package: version}`` for exact ``==`` pins in a requirements file."""
    pins = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([^\s;]+)", line)
        if match:
            pins[match.group(1).lower()] = match.group(2)
    return pins


@unittest.skipIf(tomllib is None, "tomllib needs Python 3.11+")
class PyprojectTests(unittest.TestCase):
    def setUp(self):
        self.data = tomllib.loads(read("pyproject.toml"))["project"]

    def test_declares_the_supported_python_floor(self):
        self.assertEqual(self.data["requires-python"], ">=3.10")
        ruff = read("ruff.toml")
        self.assertIn('target-version = "py310"', ruff)

    def test_declares_name_version_and_license(self):
        self.assertEqual(self.data["name"], "valtoryn-warehouse-robotics")
        self.assertTrue(self.data["version"])
        self.assertEqual(self.data["license"]["text"], "AGPL-3.0-only")

    def test_all_ros_packages_declare_the_project_license(self):
        package_manifests = (
            "src/valtoryn_drive/package.xml",
            "src/valtoryn_safety/package.xml",
            "src/valtoryn_task_bt/package.xml",
            "src/valtoryn_bringup/package.xml",
            "src/valtoryn_facility/package.xml",
            "src/valtoryn_lifecycle/package.xml",
            "src/valtoryn_interfaces/package.xml",
            "src/valtoryn_diff_drive/package.xml",
        )
        for path in package_manifests:
            with self.subTest(manifest=path):
                self.assertIn("<license>AGPL-3.0-only</license>", read(path))

    def test_interactive_dashboards_show_agpl_legal_notices_and_source_links(self):
        dashboards = (
            "tools/wms_dashboard.html",
            "src/valtoryn_facility/valtoryn_facility/dashboard/index.html",
            # The 3D digital twin: the committed build output and the source it comes from.
            "src/valtoryn_facility/valtoryn_facility/digital_twin/index.html",
            "frontend/index.html",
        )
        for path in dashboards:
            html = read(path)
            with self.subTest(dashboard=path):
                self.assertIn("GNU AGPL v3.0-only", html)
                self.assertIn("Copyright © 2024–2026 Valtoryn", html)
                self.assertIn("/blob/main/LICENSE", html)
                self.assertIn("warehouse-robotics", html)

    def test_runtime_dependencies_match_the_package_manifest(self):
        deps = " ".join(self.data["dependencies"]).lower()
        self.assertIn("pyyaml", deps)
        self.assertIn("jsonschema", deps)
        manifest = read("src/valtoryn_facility/package.xml")
        self.assertIn("<exec_depend>python3-yaml</exec_depend>", manifest)
        self.assertIn("<exec_depend>python3-jsonschema</exec_depend>", manifest)

    def test_mqtt_extra_matches_the_rosdep_declaration(self):
        extras = self.data["optional-dependencies"]
        self.assertIn("paho-mqtt", " ".join(extras["vda-mqtt"]).lower())
        setup_py = read("src/valtoryn_facility/setup.py")
        self.assertIn('"vda-mqtt": ["paho-mqtt>=2.0,<3.0"]', setup_py)
        manifest = read("src/valtoryn_facility/package.xml")
        self.assertIn("<exec_depend>python3-paho-mqtt</exec_depend>", manifest)


def version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version.split("+", 1)[0]))


def satisfies(version: str, specifier: str) -> bool:
    """True if ``version`` meets a comma-separated ``>=``/``<`` range such as ``>=6.0,<7.0``."""
    current = version_tuple(version)
    for clause in specifier.split(","):
        match = re.fullmatch(r"\s*(>=|<=|>|<|==)\s*([\d.]+)\s*", clause)
        if not match:
            raise ValueError(f"unsupported version clause: {clause!r}")
        operator, bound = match.groups()
        target = version_tuple(bound)
        ok = {
            ">=": current >= target,
            "<=": current <= target,
            ">": current > target,
            "<": current < target,
            "==": current == target,
        }[operator]
        if not ok:
            return False
    return True


@unittest.skipIf(tomllib is None, "tomllib needs Python 3.11+")
class RequirementsTests(unittest.TestCase):
    """The pins must exist and agree with the declared ranges, but never name a
    particular version: Dependabot bumps a pin by editing exactly that line, and a
    test that hard-codes the old value turns every such bump red."""

    def test_runtime_pins_cover_the_declared_dependencies(self):
        pins = pinned(read("requirements.txt"))
        declared = tomllib.loads(read("pyproject.toml"))["project"]["dependencies"]
        self.assertTrue(declared)
        for requirement in declared:
            match = re.fullmatch(r"([A-Za-z0-9_.-]+)\s*(.*)", requirement.strip())
            name, specifier = match.group(1).lower(), match.group(2)
            with self.subTest(package=name):
                self.assertIn(name, pins, f"{name} has no exact pin in requirements.txt")
                self.assertTrue(
                    satisfies(pins[name], specifier),
                    f"{name}=={pins[name]} is outside the pyproject range {specifier!r}",
                )

    def test_ci_requirements_reuse_the_runtime_pins(self):
        ci = read("requirements-ci.txt")
        self.assertIn("-r requirements.txt", ci)
        self.assertIn("ruff", pinned(ci), "ruff must stay pinned exactly in requirements-ci.txt")

    def test_every_ci_requirement_is_pinned_exactly(self):
        for name in ("requirements.txt", "requirements-ci.txt"):
            for line in read(name).splitlines():
                line = line.split("#", 1)[0].strip()
                if not line or line.startswith("-r "):
                    continue
                with self.subTest(file=name, requirement=line):
                    self.assertRegex(line, r"^[A-Za-z0-9_.-]+==[^\s;]+$")

    def test_ci_installs_the_pinned_file(self):
        workflow = read(".github/workflows/ci.yml")
        self.assertIn("pip install -r requirements-ci.txt", workflow)


if __name__ == "__main__":
    sys.exit(unittest.main())
