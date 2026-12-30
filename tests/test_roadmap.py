#!/usr/bin/env python3
"""The overview and the detailed roadmap describe the same phases, steps and issues."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERVIEW = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
DETAIL = (ROOT / "docs" / "engineering" / "DEVELOPMENT_ROADMAP.md").read_text(encoding="utf-8")
HEADING = re.compile(r"^## (Phase (\d+): .+)$", re.MULTILINE)
ISSUE = re.compile(r"\[#(\d+)\]\(https://github\.com/valtoryn/warehouse-robotics/issues/(\d+)\)")


def sections(text: str) -> dict[int, tuple[str, str]]:
    """Phase number -> (heading, text up to the next heading of the same level)."""
    found = {}
    for match in HEADING.finditer(text):
        end = text.find("\n## ", match.end())
        found[int(match.group(2))] = (match.group(1), text[match.end():end if end != -1 else len(text)])
    return found


def steps(number: int, body: str) -> dict[str, str]:
    """Step number -> title, from the detailed table or the overview table."""
    rows = re.findall(rf"^\| (?:\*\*)?{number}\.(\d+) (?:\| )?(.+?)(?:\*\*)? \|", body, re.MULTILINE)
    return {step: title for step, title in rows}


class RoadmapTests(unittest.TestCase):
    def test_both_documents_have_phases_0_to_9_with_the_same_titles(self):
        overview, detail = sections(OVERVIEW), sections(DETAIL)
        self.assertEqual(list(overview), list(range(10)))
        self.assertEqual({n: h for n, (h, _) in overview.items()}, {n: h for n, (h, _) in detail.items()})

    def test_the_steps_are_the_same_in_both_documents(self):
        overview, detail = sections(OVERVIEW), sections(DETAIL)
        for number in range(1, 10):
            with self.subTest(phase=number):
                expected = steps(number, detail[number][1])
                self.assertTrue(expected)
                self.assertEqual(list(expected), [str(n) for n in range(1, len(expected) + 1)])
                self.assertEqual(steps(number, overview[number][1]), expected)

    def test_an_issue_belongs_to_one_step_and_its_link_matches_its_number(self):
        numbers = []
        for _, body in sections(DETAIL).values():
            for shown, linked in ISSUE.findall(body):
                self.assertEqual(shown, linked)
                numbers.append(shown)
        self.assertTrue(numbers)
        self.assertEqual(sorted(numbers), sorted(set(numbers)))

    def test_the_current_phase_lists_the_same_issues_in_both_documents(self):
        shown = [set(ISSUE.findall(sections(text)[1][1])) for text in (OVERVIEW, DETAIL)]
        self.assertEqual(shown[0], shown[1])


if __name__ == "__main__":
    unittest.main()
