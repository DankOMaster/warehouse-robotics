#!/usr/bin/env python3
"""``serve_fleet_api.py`` reports bad token options as a one-line error (issue #265)."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from valtoryn_tooling import serve_fleet_api


def run_main(args: list[str]) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = serve_fleet_api.main(["--self-check", "--port", "0", "--quiet", *args])
    return code, err.getvalue()


class TokenOptionTests(unittest.TestCase):
    def test_blank_cli_token_fails_with_a_one_line_error(self):
        code, err = run_main(["--token", ""])
        self.assertEqual(code, 1)
        self.assertEqual(
            err.strip().splitlines(), ["ERROR: the command-line token is empty"]
        )

    def test_empty_token_file_fails_with_a_one_line_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty"
            path.write_text("", encoding="utf-8")
            code, err = run_main(["--token-file", str(path)])
        self.assertEqual(code, 1)
        self.assertEqual(err.strip().splitlines(), ["ERROR: token file is empty"])

    def test_blank_first_line_fails_with_a_one_line_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blank"
            path.write_text("\nsecond-line\n", encoding="utf-8")
            code, err = run_main(["--token-file", str(path)])
        self.assertEqual(code, 1)
        self.assertEqual(err.strip().splitlines(), ["ERROR: token file is empty"])

    def test_token_and_token_file_together_are_refused_before_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent"
            code, err = run_main(["--token", "secret", "--token-file", str(missing)])
        self.assertEqual(code, 1)
        self.assertEqual(
            err.strip().splitlines(),
            ["ERROR: use either a command-line token or a token file, not both"],
        )


if __name__ == "__main__":
    unittest.main()
