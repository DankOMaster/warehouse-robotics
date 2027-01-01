"""Unit tests for tools/check_docs.py using temporary fixture trees."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_tooling import check_docs


class CheckDocsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.research = self.root / "docs" / "research"
        self.research.mkdir(parents=True)
        # Error messages render paths relative to ROOT, so point the
        # module globals at the fixture tree for every test.
        for name, value in (("ROOT", self.root), ("RESEARCH_DIR", self.research)):
            patcher = mock.patch.object(check_docs, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_slugify_strips_markup_and_punctuation(self) -> None:
        self.assertEqual(check_docs.slugify("`Code` *Star*"), "code-star")
        self.assertEqual(
            check_docs.slugify("Hello, World!"), "hello-world"
        )
        self.assertEqual(check_docs.slugify("  Spaces  Here  "), "spaces--here")

    def test_anchors_of_suffixes_duplicate_headings(self) -> None:
        path = self.write(
            "doc.md",
            "# Title\n\n## Repeat\n\n## Repeat ##\n\n### Repeat\n\nnot a # heading\n",
        )
        self.assertEqual(
            check_docs.anchors_of(path),
            {"title", "repeat", "repeat-1", "repeat-2"},
        )

    def test_check_links_accepts_valid_and_external_links(self) -> None:
        target = self.write("docs/target.md", "# Target Heading\n")
        index = self.write(
            "index.md",
            "[file](docs/target.md) [anchor](docs/target.md#target-heading) "
            "[dir](docs) [web](https://example.com/x) [mail](mailto:a@b.c) "
            "![img](missing.png) [self](#index)\n\n# Index\n",
        )
        self.assertEqual(check_docs.check_links([index, target]), [])

    def test_check_links_reports_missing_file_anchor_and_escape(self) -> None:
        index = self.write(
            "index.md",
            "[gone](nope.md) [bad anchor](other.md#nope) "
            "[escape](../outside.md)\n",
        )
        other = self.write("other.md", "# Other\n")
        errors = check_docs.check_links([index, other])
        self.assertEqual(len(errors), 3)
        joined = "\n".join(errors)
        self.assertIn("broken link -> nope.md", joined)
        self.assertIn("missing anchor -> other.md#nope", joined)
        self.assertIn("broken link -> ../outside.md", joined)

    def _research_doc(self, name: str, rows: str) -> Path:
        return self.write(
            f"docs/research/{name}",
            "**Status:** draft [FACT] [REC] [UNRESOLVED]\n\n## Sources\n\n" + rows,
        )

    @staticmethod
    def _source_row(source_id: str, title: str, url: str) -> str:
        return (
            f"| {source_id} | {title} | Example Org | {url} | 2026-12-27 | "
            "2026-12-27 | Test fixture |\n"
        )

    def test_check_citations_accepts_defined_and_cited_source(self) -> None:
        doc = self._research_doc(
            "r01.md", self._source_row("R01-S01", "Example", "https://example.com")
        )
        citing = self.write("notes.md", "See [R01-S01] for details.\n")
        rows, parse_errors = check_docs.parse_sources()
        self.assertEqual(parse_errors, [])
        errors, warnings = check_docs.check_citations([doc, citing], rows)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_check_citations_reports_undefined_duplicate_and_uncited(self) -> None:
        first = self._research_doc(
            "r01.md",
            self._source_row("R01-S01", "Example", "https://example.com")
            + self._source_row("R01-S02", "Uncited", "https://example.org"),
        )
        second = self._research_doc(
            "r02.md", self._source_row("R01-S01", "Copy", "https://example.net")
        )
        citing = self.write("notes.md", "[R01-S01] and [R01-S99].\n")
        rows, parse_errors = check_docs.parse_sources()
        self.assertTrue(
            any("duplicate source ID R01-S01" in error for error in parse_errors)
        )
        errors, warnings = check_docs.check_citations(
            [first, second, citing], rows
        )
        joined = "\n".join(errors)
        self.assertIn("citation R01-S99 has no Sources-table row", joined)
        self.assertTrue(any("R01-S02" in w and "never cited" in w for w in warnings))

    def test_check_research_structure_requires_markers(self) -> None:
        self._research_doc("ok.md", "")
        self.write("docs/research/bad.md", "**Status:** draft [FACT]\n")
        errors = check_docs.check_research_structure()
        self.assertEqual(len(errors), 3)
        joined = "\n".join(errors)
        self.assertIn("bad.md: missing required marker '[REC]'", joined)
        self.assertIn("bad.md: missing required marker '[UNRESOLVED]'", joined)
        self.assertIn("bad.md: no 'Sources' section", joined)


if __name__ == "__main__":
    unittest.main()
