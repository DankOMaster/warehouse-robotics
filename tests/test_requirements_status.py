#!/usr/bin/env python3
"""Every functional and non-functional requirement carries a current-status label.

The requirements are targets. Without a label next to each one, a reader cannot tell
which are built, which are only simulated and which are not started, so a row added
later must say so too.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "architecture" / "PRODUCT_REQUIREMENTS.md"
LABELS = ("Implemented", "Simulated", "Partial", "Proposed")


def rows() -> list[list[str]]:
    found = []
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\| (FR|NFR)-[A-Z]?\d+ \|", line):
            found.append([cell.strip() for cell in line.strip().strip("|").split(" | ")])
    return found


class RequirementStatusTests(unittest.TestCase):
    def test_the_document_has_the_expected_number_of_rows(self):
        self.assertGreaterEqual(len(rows()), 34)

    def test_every_requirement_row_has_a_status_that_starts_with_a_known_label(self):
        for cells in rows():
            with self.subTest(requirement=cells[0]):
                self.assertEqual(len(cells), 4, "expected ID | Requirement | Basis | Current status")
                self.assertTrue(cells[3].startswith(LABELS), cells[3][:60])

    def test_a_status_never_claims_physical_validation(self):
        for cells in rows():
            with self.subTest(requirement=cells[0]):
                self.assertNotRegex(cells[3].lower(), r"physically validated|hardware[- ]validated")

    def test_every_table_header_has_the_status_column(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertNotIn("| ID | Requirement | Basis |\n", text)
        self.assertGreaterEqual(text.count("| ID | Requirement | Basis | Current status |"), 6)


if __name__ == "__main__":
    unittest.main()
