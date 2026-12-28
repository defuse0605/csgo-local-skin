"""Compatibility filtering helpers for knife catalog rows.

The public functions in this module are pure: they never mutate their input,
never read files, and never write to the console.  Both ``options`` and
``shared`` validate every supplied row and raise ``ValueError`` for malformed
catalog data instead of silently ignoring it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

__all__ = ["options", "shared"]

_REQUIRED_FIELDS = (
    "model_id",
    "paint_id",
    "name",
    "finish",
    "finish_en",
    "minimum",
    "maximum",
)
_TEXT_FIELDS = ("name", "finish", "finish_en")


def _require_int(value: Any, label: str) -> int:
    """Return *value* when it is a real integer (bool is rejected)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    return value


def _validate_rows(rows: Any) -> list[Mapping[str, Any]]:
    """Validate all rows and return them unchanged, in input order.

    Validation is intentionally global: a malformed row is an error even when
    it belongs to a model that is not part of the current query.
    """
    if not isinstance(rows, (list, tuple)):
        raise ValueError("rows must be a list of catalog entries")

    seen_pairs: set[tuple[int, int]] = set()
    validated: list[Mapping[str, Any]] = []

    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f"rows[{index}] must be a mapping")

        missing = [field for field in _REQUIRED_FIELDS if field not in row]
        if missing:
            raise ValueError(
                f"rows[{index}] is missing required field(s): {', '.join(missing)}"
            )

        _require_int(row["model_id"], f"rows[{index}].model_id")
        _require_int(row["paint_id"], f"rows[{index}].paint_id")

        for field in _TEXT_FIELDS:
            if not isinstance(row[field], str):
                raise ValueError(f"rows[{index}].{field} must be a string")

        minimum = row["minimum"]
        maximum = row["maximum"]
        for field, value in (("minimum", minimum), ("maximum", maximum)):
            # bool is an int subclass, but it is not a valid wear value.
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"rows[{index}].{field} must be a number")
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f"rows[{index}].{field} must be finite")

        if not (0 <= minimum <= maximum <= 1):
            raise ValueError(f"rows[{index}] must satisfy 0 <= minimum <= maximum <= 1")

        pair = (row["model_id"], row["paint_id"])
        if pair in seen_pairs:
            raise ValueError(
                f"duplicate (model_id, paint_id) pair at rows[{index}]: {pair}"
            )
        seen_pairs.add(pair)
        validated.append(row)

    return validated


def options(
    rows: Any, model_id: Any, paint_id: Any = None
) -> dict[str, Any]:
    """Filter catalog rows by model and optionally select one paint.

    Returns ``{"count": int, "selected": int | None, "rows": list[dict]}``.
    ``rows`` are ordered by ascending ``paint_id`` and are independent copies.
    A supplied *paint_id* is only reported as ``selected`` when that exact
    (model_id, paint_id) pair exists; it is never replaced with another entry.
    """
    _require_int(model_id, "model_id")
    if paint_id is not None:
        _require_int(paint_id, "paint_id")

    validated = _validate_rows(rows)
    matched = [row for row in validated if row["model_id"] == model_id]
    matched.sort(key=lambda row: row["paint_id"])

    selected: int | None = None
    if paint_id is not None:
        for row in matched:
            if row["paint_id"] == paint_id:
                selected = paint_id
                break

    return {
        "count": len(matched),
        "selected": selected,
        "rows": [dict(row) for row in matched],
    }


def shared(rows: Any, source_id: Any, target_id: Any) -> list[int]:
    """Return sorted, de-duplicated paint ids supported by both models."""
    _require_int(source_id, "source_id")
    _require_int(target_id, "target_id")

    validated = _validate_rows(rows)
    source_paints = {
        row["paint_id"] for row in validated if row["model_id"] == source_id
    }
    target_paints = {
        row["paint_id"] for row in validated if row["model_id"] == target_id
    }
    return sorted(source_paints & target_paints)
