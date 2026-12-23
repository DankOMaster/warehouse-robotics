#!/usr/bin/env python3
"""The modules that mypy is told to ignore only get fewer (roadmap Phase 4).

``pyproject.toml`` lists modules under ``[[tool.mypy.overrides]]`` with
``ignore_errors = true``. Each is a module whose type errors nobody has fixed yet. This is
a ratchet: the list may only shrink, and the modules that were split out of ``api.py``
and typed in step 4.1 may never come back to it.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# What is left after steps 4.1 to 4.3 (25 modules; it was 27, including all of api.py and coordinator.py).
MAX_EXEMPT = 25
TYPED_API_MODULES = (
    "api", "api_common", "api_auth", "api_handler_base", "api_http", "api_server",
    "api_routes_v1", "api_routes_v2", "order_service", "order_views", "order_queries", "order_commands",
    "coordinator", "coordinator_models", "coordinator_core", "coordinator_orders", "coordinator_execution",
    "coordinator_charging", "coordinator_traffic", "coordinator_deadlocks", "fleet_analytics",
    "twin_engine", "twin_core", "twin_tick", "twin_routing", "twin_fleet", "twin_tasks", "twin_orders",
    "twin_scenarios", "twin_state", "twin_operations",
)


def exempt_modules() -> list[str]:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    block = re.search(r"\[\[tool\.mypy\.overrides\]\](?:\s*#[^\n]*)*\s*module\s*=\s*\[(.*?)\]\s*ignore_errors\s*=\s*true", text, re.S)
    assert block, "the ignore_errors override block moved; update this test"
    return re.findall(r'"([^"]+)"', block.group(1))


class TypingRatchetTests(unittest.TestCase):
    def test_the_list_was_found_and_is_not_empty(self):
        modules = exempt_modules()
        self.assertGreater(len(modules), 10)
        self.assertIn("valtoryn_facility.vda_mqtt", modules)

    def test_the_list_does_not_grow(self):
        self.assertLessEqual(len(exempt_modules()), MAX_EXEMPT, "fix the types instead of adding an exemption")

    def test_the_typed_api_modules_are_not_exempt(self):
        exempt = set(exempt_modules())
        back = [m for m in TYPED_API_MODULES if f"valtoryn_facility.{m}" in exempt]
        self.assertEqual(back, [])
        for m in TYPED_API_MODULES:
            self.assertTrue((ROOT / "src" / "valtoryn_facility" / "valtoryn_facility" / f"{m}.py").is_file(), m)


if __name__ == "__main__":
    unittest.main()
