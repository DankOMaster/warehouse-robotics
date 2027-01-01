"""Shared pieces of the fleet HTTP API: constants, the error type, request-value coercion.

Split out of ``api.py`` (roadmap step 4.1); the code is unchanged.
"""
from __future__ import annotations

import functools
import math
import re
import sys
from collections.abc import Mapping
from typing import Any, TypeGuard, overload

from .state_io import coordinator_from_dict, coordinator_to_dict


API_PREFIX = "/api/v1"

API_VERSION = "v1"

MAX_BODY_BYTES = 1 << 20

# Client-chosen order ids appear in URL paths, logs and state files, so they are
# restricted to a conservative, URL-safe alphabet.
ORDER_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")

ROBOT_NOT_FOUND = "ROBOT_NOT_FOUND"

ORDER_NOT_FOUND = "ORDER_NOT_FOUND"

class ApiError(Exception):
    """A request the API refuses, with the HTTP status and stable code."""

    def __init__(self, status: int, code: str, detail: str) -> None:
        self.status = status
        self.code = code
        self.detail = detail
        super().__init__(f"{status} {code}: {detail}")

    def payload(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "detail": self.detail}}

def _bad_request(detail: str) -> ApiError:
    return ApiError(400, "INVALID_REQUEST", detail)

def _int_value(value: Any, name: str, *, low: int | None = None, high: int | None = None) -> int:
    """Coerce an untrusted JSON/query value to an int or raise a 400."""
    if isinstance(value, bool) or isinstance(value, (str, list, dict)) or value is None:
        raise _bad_request(f"'{name}' must be a whole number")
    if isinstance(value, float) and not (math.isfinite(value) and value.is_integer()):
        raise _bad_request(f"'{name}' must be a whole number")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        raise _bad_request(f"'{name}' must be a whole number") from None
    if (low is not None and number < low) or (high is not None and number > high):
        raise _bad_request(f"'{name}' must be between {low} and {high}")
    return number

def _float_value(value: Any, name: str) -> float:
    """Coerce an untrusted JSON/query value to a finite float or raise a 400."""
    if isinstance(value, bool) or isinstance(value, (list, dict)) or value is None:
        raise _bad_request(f"'{name}' must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise _bad_request(f"'{name}' must be a number") from None
    except OverflowError:
        raise _bad_request(f"'{name}' must be a finite number") from None
    if not math.isfinite(number):
        raise _bad_request(f"'{name}' must be a finite number")
    return number

def _bool_value(value: Any, name: str) -> bool:
    """Accept only a JSON ``true`` or ``false``, without conversion, or raise a 400."""
    if not isinstance(value, bool):
        raise _bad_request(f"'{name}' must be a boolean")
    return value

def _optional_text(value: Any, name: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise _bad_request(f"'{name}' must be a string")
    return value

# Query-string values arrive as text, so they are parsed from the URL rather than
# coerced from JSON. ``str.isdigit()`` is not a validity check here: it is true for
# characters such as '²' that ``int()`` refuses, and a long enough run of digits makes
# ``int()`` raise at the interpreter's conversion limit. Both used to escape the
# handler as an uncaught error and become a 500 instead of a 400.
_ASCII_DIGITS = re.compile(r"[0-9]+")


@overload
def _query_int(
    query: Mapping[str, list[str]],
    name: str,
    *,
    default: int,
    low: int | None = None,
    high: int | None = None,
) -> int: ...


@overload
def _query_int(
    query: Mapping[str, list[str]],
    name: str,
    *,
    default: None = None,
    low: int | None = None,
    high: int | None = None,
) -> int | None: ...


def _query_int(
    query: Mapping[str, list[str]],
    name: str,
    *,
    default: int | None = None,
    low: int | None = None,
    high: int | None = None,
) -> int | None:
    """Read an optional whole-number query parameter, refusing a wrong value with a 400."""
    if name not in query:
        return default
    raw = query[name][0]
    if not _ASCII_DIGITS.fullmatch(raw):
        raise _bad_request(f"'{name}' must be a whole number")
    try:
        number = int(raw)
    except ValueError:
        raise _bad_request(f"'{name}' must be a whole number") from None
    if low is not None and high is not None and not low <= number <= high:
        raise _bad_request(f"'{name}' must be between {low} and {high}")
    if low is not None and number < low:
        raise _bad_request(f"'{name}' must be at least {low}")
    if high is not None and number > high:
        raise _bad_request(f"'{name}' must be at most {high}")
    return number


def _query_bool(query: Mapping[str, list[str]], name: str, *, default: bool = False) -> bool:
    """Read a true/false query parameter, refusing any other text with a 400."""
    if name not in query:
        return default
    raw = query[name][0].strip().lower()
    if raw in ("true", "1"):
        return True
    if raw in ("false", "0"):
        return False
    raise _bad_request(f"'{name}' must be 'true' or 'false'")


def _query_choice(query: Mapping[str, list[str]], name: str, allowed: frozenset[str]) -> str:
    """Read an optional query value that must be one of ``allowed``, or raise a 400.

    Matching ignores case and returns the spelling from ``allowed``, so the handler
    compares against the canonical token. A missing or empty value means no filter.
    """
    if name not in query:
        return ""
    raw = query[name][0].strip()
    if not raw:
        return ""
    folded = raw.casefold()
    for choice in sorted(allowed):
        if choice.casefold() == folded:
            return choice
    raise _bad_request(f"'{name}' must be one of: {', '.join(sorted(allowed))}")

def _optional_id(value: Any, name: str) -> str | None:
    """Like ``_optional_text``, for an id that the caller chooses and that appears in URLs."""
    text = _optional_text(value, name)
    if text is not None and not ORDER_ID_PATTERN.fullmatch(text):
        raise _bad_request(
            f"'{name}' must be 1-64 characters from A-Z a-z 0-9 . _ : - and start with a letter or digit"
        )
    return text

def _required_text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _bad_request(f"'{name}' is required and must be a non-empty string")
    return value

def _is_number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)

def _is_finite_number(value: Any) -> TypeGuard[int | float]:
    """Check numeric JSON values without overflowing on very large integers."""
    if not _is_number(value):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False

class PersistenceFailed(Exception):
    """Writing the state file failed after the in-memory state changed."""

def _mutating(method):
    """Run a state-changing service method atomically w.r.t. persistence.

    If persisting fails the in-memory coordinator is rolled back to its state
    before the call and the client gets ``503 PERSISTENCE_FAILED``: the change
    is neither visible nor durable, so a retry (idempotent for orders) is safe.
    Without a state file nothing can fail to persist and no snapshot is taken."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            snapshot = None
            if self._state_path is not None:
                snapshot = (
                    coordinator_to_dict(self.coordinator),
                    dict(self._keys),
                    self._order_seq,
                )
            try:
                return method(self, *args, **kwargs)
            except PersistenceFailed:
                restored = coordinator_from_dict(self.facility, snapshot[0])
                self.coordinator.__dict__.update(restored.__dict__)
                self._keys = snapshot[1]
                self._order_seq = snapshot[2]
                raise ApiError(
                    503,
                    "PERSISTENCE_FAILED",
                    "the change could not be saved and was rolled back; retry later",
                ) from None

    return wrapper

def stderr_log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)
