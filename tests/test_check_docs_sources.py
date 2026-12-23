#!/usr/bin/env python3
"""The source register can be regenerated without losing sources (roadmap step 3.3, F-07).

``docs/references/SOURCES.md`` says "generated, do not edit by hand". It used to be
generated from the research documents only, so following that instruction deleted the
35 ``[LRS-Sxx]`` sources of the language and runtime strategy, which are defined only in
SOURCES.md, and nothing noticed. These tests keep the file a fixed point of its own
generator and keep ``[LRS-Sxx]`` citations checked like ``[Rxx-Syy]`` ones.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_tooling import check_docs

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "docs" / "references" / "SOURCES.md"


def row(sid: str, title: str = "Title") -> str:
    return f"| {sid} | {title} | Org | https://example.com/{sid} | n/a | 2026-12-23 | claim |"


class RealRegisterTests(unittest.TestCase):
    def test_regenerating_the_committed_register_changes_nothing(self):
        rows, errors = check_docs.parse_sources()
        kept_rows, kept_blocks, kept_errors = check_docs.parse_kept_sources()
        self.assertEqual(errors + kept_errors, [])
        self.assertEqual(
            check_docs.render_sources(rows, kept_rows, kept_blocks),
            SOURCES.read_text(encoding="utf-8"),
            "run `python tools/check_docs.py --build-sources` and commit SOURCES.md",
        )

    def test_the_lrs_sources_are_kept_and_counted(self):
        kept_rows, kept_blocks, _ = check_docs.parse_kept_sources()
        self.assertEqual(len(kept_rows), 35)
        self.assertEqual(sorted(kept_rows)[0], "LRS-S01")
        self.assertEqual(len(kept_blocks), 1)
        self.assertIn("(35 sources)", kept_blocks[0])

    def test_the_register_uses_forward_slashes_on_every_platform(self):
        self.assertNotIn("\\", "".join(l for l in SOURCES.read_text(encoding="utf-8").splitlines() if l.startswith("Defined in")))


class FixtureRegisterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs" / "research").mkdir(parents=True)
        (self.root / "docs" / "references").mkdir(parents=True)
        (self.root / "docs" / "architecture").mkdir(parents=True)
        self.sources = self.root / "docs" / "references" / "SOURCES.md"
        for name, value in (
            ("ROOT", self.root),
            ("RESEARCH_DIR", self.root / "docs" / "research"),
            ("SOURCES_MD", self.sources),
        ):
            patcher = mock.patch.object(check_docs, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def research_doc(self):
        return self.write(
            "docs/research/01-a.md",
            "**Status:** x [FACT] [REC] [UNRESOLVED]\n\n## Sources\n\n" + row("R01-S01") + "\n",
        )

    def register_with_lrs(self, *ids: str) -> None:
        body = "\n".join(row(i) for i in ids)
        self.write(
            "docs/references/SOURCES.md",
            "# Consolidated source register\n\n## 01-a.md (1 sources)\n\n" + row("R01-S01") + "\n\n"
            f"## STRATEGY.md ({len(ids)} sources)\n\nDefined in nowhere.\n\n"
            "| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |\n"
            "|---|---|---|---|---|---|---|\n" + body + "\n",
        )

    def test_a_regeneration_keeps_a_section_that_no_research_document_defines(self):
        self.research_doc()
        self.register_with_lrs("LRS-S01", "LRS-S02")
        rows, _ = check_docs.parse_sources()
        kept_rows, blocks, errors = check_docs.parse_kept_sources()
        self.assertEqual(errors, [])
        with mock.patch("builtins.print"):
            check_docs.build_sources(rows, kept_rows, blocks)
        text = self.sources.read_text(encoding="utf-8")
        self.assertIn("## STRATEGY.md (2 sources)", text)
        self.assertIn("| LRS-S02 |", text)
        self.assertIn("plus **2** primary architecture/runtime sources", text)
        self.assertIn("`[LRS-S01]`\u2013`[LRS-S02]`", text)
        # and a second regeneration changes nothing
        rows2, _ = check_docs.parse_sources()
        kept2, blocks2, _ = check_docs.parse_kept_sources()
        with mock.patch("builtins.print"):
            check_docs.build_sources(rows2, kept2, blocks2)
        self.assertEqual(self.sources.read_text(encoding="utf-8"), text)

    def test_without_kept_sections_the_header_has_no_extra_clause(self):
        rows = {"R01-S01": {"id": "R01-S01", "file": "docs/research/01-a.md", "title": "T", "org": "O",
                            "url": "https://e", "date": "n/a", "accessed": "d", "supports": "s"}}
        with mock.patch("builtins.print"):
            check_docs.build_sources(rows)
        text = self.sources.read_text(encoding="utf-8")
        self.assertIn("Total sources: **1** across **1** research documents.", text)
        self.assertNotIn("Hand-kept", text)

    def test_an_lrs_citation_without_a_row_is_an_error_and_an_uncited_row_is_a_warning(self):
        self.research_doc()
        self.register_with_lrs("LRS-S01", "LRS-S02")
        cites = self.write("docs/architecture/STRATEGY.md", "Uses [LRS-S01] and [LRS-S09].\n")
        rows, _ = check_docs.parse_sources()
        kept_rows, _, _ = check_docs.parse_kept_sources()
        all_rows, merge_errors = check_docs.merge_sources(rows, kept_rows)
        self.assertEqual(merge_errors, [])
        errors, warnings = check_docs.check_citations([cites], all_rows)
        self.assertTrue(any("citation LRS-S09 has no Sources-table row" in e for e in errors))
        self.assertTrue(any("LRS-S02" in w and "never cited" in w for w in warnings))
        self.assertFalse(any("LRS-S01" in w for w in warnings))

    def test_an_id_defined_in_both_places_is_an_error(self):
        _, errors = check_docs.merge_sources({"R01-S01": {}}, {"R01-S01": {}})
        self.assertEqual(len(errors), 1)
        self.assertIn("R01-S01", errors[0])

    def test_a_malformed_kept_row_is_reported(self):
        self.write(
            "docs/references/SOURCES.md",
            "# R\n\n## STRATEGY.md (1 sources)\n\n| LRS-S01 | only | three |\n",
        )
        _, _, errors = check_docs.parse_kept_sources()
        self.assertTrue(any("LRS-S01 has" in e and "cells" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
