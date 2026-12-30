"""Finite-number checks for facility documents.

YAML reads ``.nan`` and ``.inf`` as floats, and JSON Schema treats them as
numbers, so they need their own scan. Every message names the element id.
"""
from __future__ import annotations

import math
from typing import Any


def _non_finite(value: Any) -> bool:
    return isinstance(value, float) and not math.isfinite(value)


def _pose_errors(label: str, pose: Any) -> list[str]:
    if not isinstance(pose, dict):
        return []
    return [
        f"{label} pose.{name} must be a finite number"
        for name in ("x", "y", "theta")
        if _non_finite(pose.get(name))
    ]


def non_finite_errors(document: Any) -> list[str]:
    """Report NaN and infinite numbers in numeric fields of a facility mapping.

    Malformed shapes are skipped here; the schema validator reports those.
    """
    if not isinstance(document, dict):
        return []
    errors: list[str] = []
    if _non_finite(document.get("default_speed")):
        errors.append("default_speed must be a finite number")
    for kind, label in (("nodes", "node"), ("edges", "edge"), ("zones", "zone"), ("assets", "asset")):
        items = document.get(kind)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            name = f"{label} {item.get('id')!r}"
            if label in ("node", "asset"):
                errors.extend(_pose_errors(name, item.get("pose")))
            elif label == "edge":
                if _non_finite(item.get("max_velocity")):
                    errors.append(f"{name} max_velocity must be a finite number")
            else:
                if _non_finite(item.get("speed_limit")):
                    errors.append(f"{name} speed_limit must be a finite number")
                polygon = item.get("polygon")
                if isinstance(polygon, list):
                    for point_index, point in enumerate(polygon):
                        if not isinstance(point, (list, tuple)):
                            continue
                        for coordinate_index, coordinate in enumerate(point):
                            if _non_finite(coordinate):
                                errors.append(
                                    f"{name} polygon[{point_index}][{coordinate_index}]"
                                    " must be a finite number"
                                )
    return errors
