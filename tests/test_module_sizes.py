#!/usr/bin/env python3
"""No Python file in ``src/`` or ``tools/`` may grow past 600 lines (roadmap Phase 4).

Phase 4 splits the oversized modules. This is a ratchet: the files that are still too
large are listed with their current size and may only get smaller; any other file must
stay at or under the limit. When a listed file drops under the limit, remove it from the
list (the test says so), so the list only ever shrinks.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 600
SKIP_PARTS = {"build", "__pycache__", "digital_twin", "node_modules", ".venv"}
# Files that are over the limit today, with the size they must not exceed.
KNOWN_OVERSIZED = {
    "src/valtoryn_facility/valtoryn_facility/coordinator.py": 2131,
    "src/valtoryn_facility/valtoryn_facility/twin_engine.py": 1602,
    "tools/fleet_ros_bridge.py": 861,
    "src/valtoryn_facility/valtoryn_facility/facility_model.py": 726,
    "src/valtoryn_facility/valtoryn_facility/vda_mqtt.py": 723,
    "tools/run_3robot_gazebo_check.py": 646,
    "tools/run_drive_bench_check.py": 627,
}


def python_files():
    for tree in ("src", "tools"):
        for path in sorted((ROOT / tree).rglob("*.py")):
            if not SKIP_PARTS.intersection(path.relative_to(ROOT).parts):
                yield path


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


class ModuleSizeTests(unittest.TestCase):
    def test_the_scan_sees_the_source_trees(self):
        names = {p.name for p in python_files()}
        self.assertIn("coordinator.py", names)
        self.assertIn("order_service.py", names)

    def test_no_new_file_is_over_the_limit(self):
        too_big = [
            f"{rel}: {n} lines"
            for p in python_files()
            if (n := line_count(p)) > LIMIT and (rel := p.relative_to(ROOT).as_posix()) not in KNOWN_OVERSIZED
        ]
        self.assertEqual(too_big, [], f"keep files at or under {LIMIT} lines; split them instead")

    def test_known_oversized_files_do_not_grow(self):
        grown = []
        for rel, cap in KNOWN_OVERSIZED.items():
            n = line_count(ROOT / rel)
            if n > cap:
                grown.append(f"{rel}: {n} lines, cap {cap}")
        self.assertEqual(grown, [], "an oversized file may only get smaller")

    def test_a_file_that_is_back_under_the_limit_leaves_the_list(self):
        done = [rel for rel in KNOWN_OVERSIZED if line_count(ROOT / rel) <= LIMIT]
        self.assertEqual(done, [], f"under {LIMIT} lines now: remove from KNOWN_OVERSIZED")

    def test_the_list_names_real_files(self):
        self.assertEqual([r for r in KNOWN_OVERSIZED if not (ROOT / r).is_file()], [])


if __name__ == "__main__":
    unittest.main()
