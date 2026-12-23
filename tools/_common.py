"""Small helpers shared by the offline tools.

Each of these used to be copied into two or three tools. They live here so that a
fix is made once. Import them as ``from valtoryn_tooling._common import ...``.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml


def sha256_hex(path: Path) -> str:
    """SHA-256 of a file as lowercase hex, read in chunks so large files stay cheap."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def rmse(values: Iterable[float]) -> float:
    """Root-mean-square of ``values`` (typically errors); NaN when there are none."""
    items = list(values)
    return math.sqrt(sum(v * v for v in items) / len(items)) if items else float("nan")


def load_yaml(path: Path) -> Any:
    """Parse a UTF-8 YAML file with ``yaml.safe_load``."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def iter_jsonl_objects(path: str) -> list[tuple[int, dict]]:
    """Parse a JSON-lines file into ``(line number, object)`` pairs.

    ``"-"`` reads standard input. Blank lines are skipped. A line that is not valid
    JSON, or is not a JSON object, ends the program with a message naming the line.
    Callers add their own checks on the fields.
    """
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    records: list[tuple[int, dict]] = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"line {i}: invalid JSON: {exc}")
        if not isinstance(record, dict):
            raise SystemExit(f"line {i}: expected a JSON object, got {type(record).__name__}")
        records.append((i, record))
    return records
