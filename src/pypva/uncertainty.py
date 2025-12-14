from __future__ import annotations

import math

import numpy as np

from .config import MultiplierDistributionConfig


def sample_multiplier(spec: MultiplierDistributionConfig, rng: np.random.Generator) -> float:
    """Sample a non-negative multiplier based on a config spec."""
    dist = spec.dist
    if dist == "fixed":
        return float(spec.value)
    if dist == "normal":
        # Truncate at >= 0 to avoid sign flips.
        return float(max(0.0, rng.normal(1.0, float(spec.sd))))
    if dist == "lognormal":
        sigma = float(spec.sigma)
        # Mean-1 lognormal: E[exp(N(mu, sigma^2))] = exp(mu + 0.5*sigma^2) = 1
        mu = -0.5 * sigma * sigma
        return float(math.exp(rng.normal(mu, sigma)))
    if dist == "uniform":
        return float(rng.uniform(float(spec.low), float(spec.high)))
    raise ValueError(f"Unknown multiplier distribution: {dist!r}")  # pragma: no cover


def apply_capacity_multiplier(capacity: int | None, multiplier: float) -> int | None:
    if capacity is None:
        return None
    scaled = round(float(capacity) * float(multiplier))
    return max(1, scaled)
