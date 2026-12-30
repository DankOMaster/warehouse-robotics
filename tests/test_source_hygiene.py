#!/usr/bin/env python3
"""Source files keep the wording that was removed from them.

Numbered "Phase N" labels point to a plan, and a plan changes more often than code: the
numbers in this repository had three different meanings. They belong in the roadmap and in
issues, not in code, configuration or tests. A made-up default customer and a silent
default SKU are kept out as well. Built output under ``build/`` is ignored.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TREES = ("src", "tools", "tests", "frontend/src", "config", "schemas", "facilities", "modules")
SUFFIXES = {".py", ".msg", ".srv", ".action", ".xml", ".hpp", ".cpp", ".ts", ".tsx", ".js", ".html", ".css", ".yaml",
            ".yml", ".json"}
SKIP_PARTS = {"build", "__pycache__", "digital_twin", "node_modules", ".venv"}
# This file names the wording it looks for, and the deadlock scenario numbers its own steps.
SKIP_FILES = {"tests/test_source_hygiene.py", "tools/deadlock_stress_scenario.py"}
BANNED = (
    (re.compile(r"\bPhases? \d"), "phase number of a plan"),
    (re.compile(r"Enterprise Client"), "invented default customer"),
    (re.compile(r"""or\s+["']SKU-\d+["']"""), "silent default SKU"),
)


def sources():
    for tree in TREES:
        for path in sorted((ROOT / tree).rglob("*")):
            relative = path.relative_to(ROOT)
            if (path.suffix in SUFFIXES and path.is_file() and relative.as_posix() not in SKIP_FILES
                    and not SKIP_PARTS.intersection(relative.parts)):
                yield path


class SourceHygieneTests(unittest.TestCase):
    def test_the_scan_covers_the_source_trees(self):
        names = {p.name for p in sources()}
        self.assertIn("twin_engine.py", names)
        self.assertIn("gen_urdf.py", names)
        self.assertIn("api.ts", names)
        self.assertIn("ChassisInfo.msg", names)
        self.assertIn("f-dimensions.yaml", names)

    def test_the_phase_pattern_finds_one_phase_and_a_range(self):
        pattern = BANNED[0][0]
        self.assertTrue(pattern.search("(Phase 5)"))
        self.assertTrue(pattern.search("Phases 6-12 endpoints"))
        self.assertFalse(pattern.search("the phase offset of an encoder"))

    def test_no_removed_wording_in_source(self):
        found = []
        for path in sources():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for pattern, why in BANNED:
                    if pattern.search(line):
                        found.append(f"{path.relative_to(ROOT)}:{number}: {why}: {line.strip()[:80]}")
        self.assertEqual(found, [], "\n".join(found))


if __name__ == "__main__":
    unittest.main()
