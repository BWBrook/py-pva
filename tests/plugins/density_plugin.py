from __future__ import annotations


def linear(ratio: float, alpha: float, theta: float) -> float:
    # Simple, bounded, deterministic multiplier in (0, 1].
    # theta is ignored; it is included to match the plugin interface.
    return float(1.0 / (1.0 + (alpha * ratio)))
