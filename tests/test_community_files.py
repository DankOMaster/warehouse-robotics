#!/usr/bin/env python3
"""The files that welcome outside contributors, and the guidance for AI agents, stay valid.

Stale instructions are what send a newcomer or an agent in the wrong direction, so the
templates must parse, and every path that AGENTS.md and ROADMAP.md name must exist.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = (
    "README.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", "SUPPORT.md", "ROADMAP.md", "CHANGELOG.md",
    "AGENTS.md", "CLAUDE.md", "LICENSE", "COPYRIGHT.md", "NOTICE", "RELICENSING.md",
    ".github/PULL_REQUEST_TEMPLATE.md", ".github/CODEOWNERS", ".github/copilot-instructions.md",
    ".github/ISSUE_TEMPLATE/config.yml", ".editorconfig",
)
FORM_TYPES = {"markdown", "textarea", "input", "dropdown", "checkboxes"}
PATH = re.compile(
    r"(?<![\w/.])((?:src|tools|tests|docs|config|modules|schemas|facilities|worlds|maps|frontend|\.github)/[\w./-]*[\w/])"
)


def text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


class FilesExistTests(unittest.TestCase):
    def test_every_community_file_exists(self):
        for name in REQUIRED:
            with self.subTest(file=name):
                self.assertTrue((ROOT / name).is_file(), name)


class IssueFormTests(unittest.TestCase):
    def forms(self):
        return sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.yml"))

    def test_the_forms_are_valid_and_have_unique_ids(self):
        forms = [f for f in self.forms() if f.name != "config.yml"]
        self.assertGreaterEqual(len(forms), 3)
        for form in forms:
            with self.subTest(form=form.name):
                doc = yaml.safe_load(form.read_text(encoding="utf-8"))
                for key in ("name", "description", "body"):
                    self.assertIn(key, doc)
                ids = []
                for item in doc["body"]:
                    self.assertIn(item["type"], FORM_TYPES)
                    if item["type"] != "markdown":
                        ids.append(item["id"])
                        self.assertIn("label", item["attributes"])
                self.assertEqual(len(ids), len(set(ids)), "form ids must be unique")
                self.assertTrue(any(i.get("validations", {}).get("required") for i in doc["body"]))

    def test_the_task_template_has_a_header_that_github_reads(self):
        _, header, body = text(".github/ISSUE_TEMPLATE/task.md").split("---\n", 2)
        meta = yaml.safe_load(header)
        self.assertTrue(meta["name"] and meta["about"])
        for heading in ("## Problem", "## What to do", "## Done when", "## How to check"):
            with self.subTest(heading=heading):
                self.assertIn(heading, body)

    def test_blank_issues_are_off_and_questions_go_to_discussions(self):
        config = yaml.safe_load(text(".github/ISSUE_TEMPLATE/config.yml"))
        self.assertIs(config["blank_issues_enabled"], False)
        urls = " ".join(link["url"] for link in config["contact_links"])
        self.assertIn("/discussions", urls)
        self.assertIn("/security/advisories/new", urls)


class PullRequestAndOwnersTests(unittest.TestCase):
    def test_the_pr_template_carries_the_evidence_taxonomy_and_the_checks(self):
        body = text(".github/PULL_REQUEST_TEMPLATE.md")
        for needle in ("python-checks.sh", "check_docs.py", "Implemented", "Build-tested", "Simulated", "Physically validated"):
            with self.subTest(needle=needle):
                self.assertIn(needle, body)

    def test_codeowners_has_a_default_rule_with_owners(self):
        rules = [l.split() for l in text(".github/CODEOWNERS").splitlines() if l.strip() and not l.startswith("#")]
        self.assertTrue(rules)
        self.assertEqual(rules[0][0], "*")
        self.assertTrue(all(owner.startswith("@") for owner in rules[0][1:]) and len(rules[0]) > 1)


class AgentGuidanceTests(unittest.TestCase):
    def test_agents_md_points_at_the_owner_rules_and_states_the_core_rules(self):
        body = text("AGENTS.md")
        for needle in ("CLAUDE.md", "ROADMAP.md", "CONTRIBUTING.md", "DEVELOPMENT_ROADMAP.md", "python-checks.sh",
                       "Co-authored-by", "force-push", "physically validated", "fail closed"):
            with self.subTest(needle=needle):
                self.assertIn(needle, body)

    def test_every_repository_path_named_in_agents_and_roadmap_exists(self):
        for name in ("AGENTS.md", "ROADMAP.md", "SUPPORT.md"):
            for match in sorted(set(PATH.findall(text(name)))):
                with self.subTest(document=name, path=match):
                    self.assertTrue((ROOT / match.rstrip("/")).exists(), f"{name} names {match}, which does not exist")

    def test_external_contributors_must_disclose_ai_assistance(self):
        template = text(".github/PULL_REQUEST_TEMPLATE.md")
        self.assertIn("## AI assistance", template)
        self.assertIn("Tool and model", template)
        self.assertIn("not project maintainers", text("CONTRIBUTING.md"))
        self.assertIn("disclose AI assistance", text("CONTRIBUTING.md"))
        self.assertIn("disclose AI assistance", text("AGENTS.md"))
        # Disclosure goes in the description; commits stay free of AI trailers.
        self.assertIn("do not add AI tools as commit co-authors", text("CONTRIBUTING.md"))

    def test_the_confirmation_of_the_author_is_its_own_checkbox(self):
        self.assertRegex(text(".github/PULL_REQUEST_TEMPLATE.md"), r"(?m)^- \[ \] I reviewed every line, ran the checks")

    def test_the_documents_agree_on_the_review_times(self):
        self.assertIn("## Review times", text("CONTRIBUTING.md"))
        for name in ("CONTRIBUTING.md", "README.md"):
            for needle in ("within 12 hours", "within 24 hours", "7 days"):
                with self.subTest(document=name, needle=needle):
                    self.assertIn(needle, text(name))
        for name in ("SUPPORT.md", "MAINTAINERS.md"):
            with self.subTest(document=name):
                self.assertIn("CONTRIBUTING.md#review-times", text(name))

    def test_project_documents_are_left_to_the_maintainers(self):
        self.assertIn("leave the project documents out of your pull request", text("CONTRIBUTING.md"))
        self.assertIn("**Project documents.**", text("AGENTS.md"))
        self.assertIn("I left the project documents", text(".github/PULL_REQUEST_TEMPLATE.md"))

    def test_the_contributor_documents_link_each_other(self):
        contributing = text("CONTRIBUTING.md")
        for needle in ("AGENTS.md", "ROADMAP.md", "SUPPORT.md", "Your first contribution", "Using AI tools"):
            with self.subTest(needle=needle):
                self.assertIn(needle, contributing)
        self.assertIn("ROADMAP.md", text("README.md"))
        self.assertIn("AGENTS.md", text("README.md"))

    def test_the_agent_commands_run_a_script_that_exists(self):
        body = text("AGENTS.md")
        for command in re.findall(r"^(?:bash|python) (\S+\.(?:sh|py))", body, flags=re.M):
            with self.subTest(command=command):
                self.assertTrue((ROOT / command).is_file(), command)


if __name__ == "__main__":
    unittest.main()
