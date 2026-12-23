#!/usr/bin/env python3
"""The helpers shared by the offline tools (roadmap step 3.2), and a guard against copies."""
from __future__ import annotations

import ast
import hashlib
import io
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_tooling import _common

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
# Helpers that live in _common and must not be defined again in a tool.
SHARED_NAMES = {"_sha256", "sha256_hex", "_rmse", "rmse", "load_yaml"}


class Sha256Tests(unittest.TestCase):
    def test_matches_hashlib_across_chunk_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            for size in (0, 1, 65535, 65536, 65537, 200_000):
                path = Path(tmp) / f"f{size}"
                data = bytes(i % 251 for i in range(size))
                path.write_bytes(data)
                with self.subTest(size=size):
                    self.assertEqual(_common.sha256_hex(path), hashlib.sha256(data).hexdigest())


class RmseTests(unittest.TestCase):
    def test_values(self):
        self.assertAlmostEqual(_common.rmse([3.0, 4.0]), math.sqrt(12.5))
        self.assertEqual(_common.rmse([0.0, 0.0]), 0.0)
        self.assertAlmostEqual(_common.rmse(x for x in (1.0, -1.0)), 1.0)  # an iterator works

    def test_no_values_is_nan(self):
        self.assertTrue(math.isnan(_common.rmse([])))


class LoadYamlTests(unittest.TestCase):
    def test_reads_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.yaml"
            path.write_text("name: caf\u00e9\nitems: [1, 2]\n", encoding="utf-8")
            self.assertEqual(_common.load_yaml(path), {"name": "caf\u00e9", "items": [1, 2]})


class JsonlTests(unittest.TestCase):
    def write(self, text: str) -> str:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "log.jsonl"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_blank_lines_are_skipped_and_numbers_are_the_file_lines(self):
        path = self.write('{"a": 1}\n\n   \n{"b": 2}\n')
        self.assertEqual(_common.iter_jsonl_objects(path), [(1, {"a": 1}), (4, {"b": 2})])

    def test_invalid_json_names_the_line(self):
        with self.assertRaisesRegex(SystemExit, r"line 2: invalid JSON"):
            _common.iter_jsonl_objects(self.write('{"a": 1}\n{oops\n'))

    def test_a_non_object_names_the_line_and_type(self):
        with self.assertRaisesRegex(SystemExit, r"line 1: expected a JSON object, got list"):
            _common.iter_jsonl_objects(self.write("[1, 2]\n"))

    def test_dash_reads_standard_input(self):
        with mock.patch("sys.stdin", io.StringIO('{"x": 1}\n')):
            self.assertEqual(_common.iter_jsonl_objects("-"), [(1, {"x": 1})])


class NoCopiesTests(unittest.TestCase):
    def test_shared_helpers_are_defined_only_in_common(self):
        found = []
        for path in sorted(TOOLS.glob("*.py")):
            if path.name == "_common.py":
                continue
            for node in ast.parse(path.read_text(encoding="utf-8")).body:
                if isinstance(node, ast.FunctionDef) and node.name in SHARED_NAMES:
                    found.append(f"{path.name}:{node.lineno} defines {node.name}")
        self.assertEqual(found, [], "use valtoryn_tooling._common instead:\n" + "\n".join(found))


if __name__ == "__main__":
    unittest.main()
