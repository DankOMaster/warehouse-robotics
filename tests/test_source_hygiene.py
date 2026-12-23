#!/usr/bin/env python3
"""Source files keep the wording the quality roadmap removed (Phase 3).

Numbered "Phase N" labels from an old feature plan, and a made-up default customer,
described work that no longer exists and sent readers to documents that do not say
the same thing. This guard keeps them out of the code. It checks the project's own
source trees; built output under ``build/`` is ignored.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TREES = ("src", "tools")
SKIP_PARTS = {"build", "__pycache__", "digital_twin", "node_modules", ".venv"}
# Phases 6 to 13 were the old numbering of the digital-twin features. The engineering
# roadmap's own phases (up to 5) and the scenario steps in a script are different things.
BANNED = (
    (re.compile(r"\bPhase (?:[6-9]|1[0-3])\b"), "old numbered feature phase"),
    (re.compile(r"Enterprise Client"), "invented default customer"),
    (re.compile(r"""or\s+["']SKU-\d+["']"""), "silent default SKU"),
)


def sources():
    for tree in TREES:
        for path in sorted((ROOT / tree).rglob("*.py")):
            if not SKIP_PARTS.intersection(path.relative_to(ROOT).parts):
                yield path


class SourceHygieneTests(unittest.TestCase):
    def test_the_scan_covers_the_source_trees(self):
        names = {p.name for p in sources()}
        self.assertIn("twin_engine.py", names)
        self.assertIn("gen_urdf.py", names)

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
