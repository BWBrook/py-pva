from __future__ import annotations

import numpy as np


def deterministic_multinomial(n: int, probs: np.ndarray) -> np.ndarray:
    """Deterministic analogue of multinomial sampling.

    Allocates counts proportional to `probs` using floor + largest remainders so
    the returned integer vector sums exactly to `n`.
    """
    n_int = int(n)
    if n_int <= 0:
        return np.zeros_like(probs, dtype=int)
    p = np.asarray(probs, dtype=float)
    if p.ndim != 1:
        raise ValueError("probs must be 1D")
    if (p < 0).any():
        raise ValueError("probs must be >= 0")
    s = float(p.sum())
    if s <= 0.0:
        # Put all mass in the first bucket.
        out0 = np.zeros_like(p, dtype=int)
        out0[0] = n_int
        return out0
    p = p / s
    expected = p * float(n_int)
    floored = np.floor(expected).astype(int)
    remainder = int(n_int - floored.sum())
    if remainder > 0:
        frac = expected - floored
        for idx in np.argsort(-frac)[:remainder]:
            floored[int(idx)] += 1
    return floored
