from __future__ import annotations

import math

import numpy as np

from .config import ObservationErrorConfig


def _mix_uint32(value: int) -> int:
    """Deterministically mix an integer into a uint32.

    This is used to derive independent RNG streams from a replicate seed without
    affecting the core simulation seed schedule.
    """
    x = int(value) & 0xFFFFFFFF
    x ^= (x >> 16) & 0xFFFFFFFF
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= (x >> 15) & 0xFFFFFFFF
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= (x >> 16) & 0xFFFFFFFF
    return int(x)


def observation_rng(replicate_seed: int, *, stream: int = 0) -> np.random.Generator:
    """Return a dedicated RNG stream for observation error.

    `stream` can be used to derive independent substreams (e.g., total vs per-patch)
    without changing the simulation RNG schedule.
    """
    seed = _mix_uint32(int(replicate_seed) ^ 0xA0B1C2D3 ^ _mix_uint32(int(stream)))
    return np.random.default_rng(seed)


def simulate_observed_totals(
    true_totals: np.ndarray,
    *,
    model: ObservationErrorConfig,
    rng: np.random.Generator,
) -> np.ndarray:
    """Simulate observed counts from true integer totals.

    Returns an integer array of the same shape as `true_totals`.
    """
    totals = np.asarray(true_totals, dtype=int)
    if totals.ndim != 1:
        raise ValueError("true_totals must be a 1D array")
    if not totals.size:
        return totals.copy()

    if not model.enabled:
        return totals.copy()

    kind = str(model.kind)
    if kind == "binomial":
        p = float(model.detection_probability)
        p = min(1.0, max(0.0, p))
        return rng.binomial(totals, p).astype(int, copy=False)

    if kind == "poisson":
        lam = np.clip(totals.astype(float), 0.0, None)
        return rng.poisson(lam).astype(int, copy=False)

    if kind == "lognormal":
        cv = float(model.lognormal_cv)
        if cv <= 0.0:
            return totals.copy()
        sigma = math.sqrt(math.log((cv * cv) + 1.0))
        mu = -0.5 * sigma * sigma
        mult = rng.lognormal(mean=mu, sigma=sigma, size=int(totals.size))
        obs = np.rint(totals.astype(float) * mult).astype(int)
        return np.clip(obs, 0, None)

    raise ValueError(f"Unsupported observation error kind: {kind}")


def compare_to_observed(
    *,
    observed: np.ndarray,
    predicted: np.ndarray,
) -> dict[str, float]:
    """Basic comparison utilities between an observed and predicted series."""
    obs = np.asarray(observed, dtype=float)
    pred = np.asarray(predicted, dtype=float)
    if obs.shape != pred.shape:
        raise ValueError("observed and predicted must have the same shape")
    if obs.ndim != 1:
        raise ValueError("observed and predicted must be 1D arrays")
    if obs.size == 0:
        return {"rmse": float("nan"), "mae": float("nan")}

    diff = obs - pred
    rmse = float(np.sqrt(np.mean(diff * diff)))
    mae = float(np.mean(np.abs(diff)))
    return {"rmse": rmse, "mae": mae}
