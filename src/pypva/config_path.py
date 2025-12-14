from __future__ import annotations

import re


def parse_path(path: str) -> list[tuple[str, int | None]]:
    """Parse a dot-path like `model.vital_rates.female_survival[0]`.

    Returns a list of `(key, index)` tuples, where `index` is either an integer
    list index (when `[...]` is present) or `None` for plain mapping keys.
    """

    parts: list[tuple[str, int | None]] = []
    for seg in path.split("."):
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)(?:\[(\d+)\])?", seg)
        if not m:
            raise ValueError(f"Invalid param path segment: {seg!r}")
        key = str(m.group(1))
        idx = int(m.group(2)) if m.group(2) is not None else None
        parts.append((key, idx))
    return parts


def set_by_path(data: dict[str, object], path: str, value: object) -> None:
    """Set a value in a nested config dict using a dot-path.

    Supports mapping navigation and optional list indexing via `[...]`.
    """

    parts = parse_path(path)
    cur: object = data
    for key, idx in parts[:-1]:
        if not isinstance(cur, dict) or key not in cur:
            raise ValueError(f"Param path does not exist: {path!r}")
        cur = cur[key]
        if idx is not None:
            if not isinstance(cur, list) or idx < 0 or idx >= len(cur):
                raise ValueError(f"Param path index out of range: {path!r}")
            cur = cur[idx]

    last_key, last_idx = parts[-1]
    if not isinstance(cur, dict) or last_key not in cur:
        raise ValueError(f"Param path does not exist: {path!r}")
    if last_idx is None:
        cur[last_key] = value
        return

    container = cur[last_key]
    if not isinstance(container, list) or last_idx < 0 or last_idx >= len(container):
        raise ValueError(f"Param path index out of range: {path!r}")
    container[last_idx] = value
