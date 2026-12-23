from __future__ import annotations

import json
import math
from typing import Any


def _finite(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value


def json_text(payload: object, *, ensure_ascii: bool = False) -> str:
    """Format `payload` as standard JSON, writing missing numbers (NaN, infinity) as null."""
    text = json.dumps(
        _finite(payload), indent=2, sort_keys=True, ensure_ascii=ensure_ascii, allow_nan=False
    )
    return text + "\n"


def summary_number(summary: dict[str, Any], key: str) -> float:
    """Read a number from `summary.json`, where null means it could not be calculated."""
    value = summary.get(key)
    return float("nan") if value is None else float(value)
