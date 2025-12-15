from __future__ import annotations

from typing import Any

from .config import QuasiExtinctionConfig


def quasi_extinction_from_summary(summary: dict[str, Any]) -> QuasiExtinctionConfig:
    """Parse the quasi-extinction definition from a `summary.json` payload.

    This supports both:
    - schema v7+ summaries with `summary["quasi_extinction"]`, and
    - legacy summaries with `summary["q_threshold"]`.
    """

    raw = summary.get("quasi_extinction")
    if isinstance(raw, dict):
        return QuasiExtinctionConfig(
            criterion=str(raw.get("criterion", "any")),
            total=raw.get("total"),
            female=raw.get("female"),
            male=raw.get("male"),
        )

    if "q_threshold" in summary:
        return QuasiExtinctionConfig(
            criterion="any",
            total=int(summary.get("q_threshold", 0)),
            female=None,
            male=None,
        )

    # Fallback: use defaults (most recent behavior).
    return QuasiExtinctionConfig()


def quasi_extinction_event_name(spec: QuasiExtinctionConfig) -> str:
    return "extinction" if spec.is_literal_extinction() else "quasi-extinction"
