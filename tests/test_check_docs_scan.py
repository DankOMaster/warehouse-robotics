#!/usr/bin/env python3
"""Regression tests for the file list ``tools/check_docs.py`` checks (issue #237).

``md_files()`` used to walk every ``*.md`` under the repository root, so a virtual
environment inside the checkout was scanned and third-party ``site-packages``
README files produced broken-link errors. The file list now comes from git, which
never reports an ignored path.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from valtoryn_tooling import check_docs

HAS_GIT = shutil.which("git") is not None
BROKEN_LINK_DOC = "# Package\n\n[broken](nope.md)\n"
VENV_README = ".venv/lib/python3.11/site-packages/pkg/README.md"
# One broken document per directory the walk has to skip when git cannot list the files.
IGNORED_DIR_DOCS = tuple(
    f"{name}/pkg/README.md" for name in (".venv", "venv", "build", "install", "log", "node_modules")
)


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class SlugifyTests(unittest.TestCase):
    """GitHub keeps underscores in heading anchors (issue #238)."""

    def test_underscores_are_kept(self):
        self.assertEqual(check_docs.slugify("Foo_bar"), "foo_bar")
        self.assertEqual(check_docs.slugify("snake_case_name"), "snake_case_name")

    def test_backticked_identifier_keeps_underscore(self):
        self.assertEqual(
            check_docs.slugify("`valtoryn_facility` package"),
            "valtoryn_facility-package",
        )

    def test_checker_accepts_underscore_anchor_and_reports_stripped_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = write(
                root,
                "docs/setup.md",
                "## ros2_control setup\n\n[ok](#ros2_control-setup)\n",
            )
            with mock.patch.object(check_docs, "ROOT", root):
                self.assertEqual(check_docs.check_links([doc]), [])

                write(
                    root,
                    "docs/setup.md",
                    "## ros2_control setup\n\n[bad](#ros2control-setup)\n",
                )
                self.assertEqual(
                    check_docs.check_links([doc]),
                    ["docs/setup.md: missing anchor -> #ros2control-setup"],
                )


@unittest.skipUnless(HAS_GIT, "git is not available")
class GitFileListTests(unittest.TestCase):
    """The file list comes from git, so ignored paths are never scanned."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def init_repo(self) -> None:
        self.git("init", "-q")
        write(self.root, ".gitignore", ".venv/\ndocs/draft.md\n")
        write(self.root, "docs/index.md", "# Index\n\n[other](other.md)\n")
        write(self.root, "docs/other.md", "# Other\n")
        self.git("add", "-A")

    def scanned(self) -> list[str]:
        with mock.patch.object(check_docs, "ROOT", self.root):
            return [p.relative_to(self.root).as_posix() for p in check_docs.md_files()]

    def test_a_broken_link_inside_a_virtualenv_is_not_reported(self):
        self.init_repo()
        write(self.root, VENV_README, BROKEN_LINK_DOC)
        write(self.root, "docs/draft.md", BROKEN_LINK_DOC)  # ignored too, but not a virtualenv

        self.assertEqual(self.scanned(), ["docs/index.md", "docs/other.md"])
        with mock.patch.object(check_docs, "ROOT", self.root):
            self.assertEqual(check_docs.check_links(check_docs.md_files()), [])

    def test_a_new_document_is_scanned_before_it_is_staged(self):
        self.init_repo()
        write(self.root, "docs/new.md", "# New\n\n[other](other.md)\n")

        self.assertIn("docs/new.md", self.scanned())

    def test_a_broken_link_outside_a_virtualenv_is_still_reported(self):
        self.init_repo()
        write(self.root, "docs/broken.md", BROKEN_LINK_DOC)
        self.git("add", "-A")

        with mock.patch.object(check_docs, "ROOT", self.root):
            errors = check_docs.check_links(check_docs.md_files())
        self.assertEqual(errors, ["docs/broken.md: broken link -> nope.md"])


class NoGitFallbackTests(unittest.TestCase):
    """Without a usable git the tool walks the tree, skipping the ignored directories."""

    def test_ignored_directories_are_skipped_when_git_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, "README.md", "# Top\n\n[ok](docs/index.md)\n")
            write(root, "docs/index.md", "# Index\n")
            for ignored in IGNORED_DIR_DOCS:
                write(root, ignored, BROKEN_LINK_DOC)

            with mock.patch.object(check_docs, "ROOT", root), mock.patch.dict(os.environ, {"PATH": ""}):
                files = check_docs.md_files()
                errors = check_docs.check_links(files)

            self.assertEqual([p.relative_to(root).as_posix() for p in files], ["README.md", "docs/index.md"])
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
