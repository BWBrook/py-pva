from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def stable_hash(payload: object) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_capture_history_csv(path: str | Path) -> tuple[np.ndarray, list[str]]:
    """Read a wide-format capture history CSV.

    Expected format:
    - one row per individual
    - columns are capture occasions with 0/1 entries
    - an optional 'id' column is ignored for estimation
    """
    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("capture history CSV is empty")

    cols = list(df.columns)
    capture_cols = [c for c in cols if c != "id"]
    if len(capture_cols) < 2:
        raise ValueError("capture history CSV must include at least 2 capture occasions")

    mat = df[capture_cols].to_numpy(dtype=int)
    if mat.ndim != 2:
        raise ValueError("capture history must be a 2D matrix")

    valid = (mat == 0) | (mat == 1)
    if not bool(valid.all()):
        raise ValueError("capture history entries must be 0/1")

    # Drop never-captured individuals (not informative for CJS; also breaks conditioning).
    keep = mat.sum(axis=1) > 0
    mat = mat[keep]
    if mat.shape[0] <= 0:
        raise ValueError("no individuals have any captures (all-zero histories)")

    return mat, capture_cols


def cjs_loglik_constant(histories: np.ndarray, *, phi: float, p: float) -> float:
    """Cormack-Jolly-Seber log-likelihood with constant survival and detection.

    This is a minimal helper intended for offline, transparent estimation, not a full
    statistical package.
    """
    h = np.asarray(histories, dtype=int)
    if h.ndim != 2:
        raise ValueError("histories must be a 2D array")
    n, T = h.shape
    if n <= 0 or T <= 1:
        raise ValueError("histories must have shape (n_individuals, n_occasions>=2)")

    phi = float(phi)
    p = float(p)
    eps = 1e-12
    phi = min(1.0 - eps, max(eps, phi))
    p = min(1.0 - eps, max(eps, p))

    ll = 0.0
    for i in range(n):
        row = h[i]
        ones = np.flatnonzero(row == 1)
        if ones.size == 0:
            continue
        first = int(ones[0])

        # Probability of being alive at time t given observations up to t.
        alive_prob = 1.0
        for t in range(first, T - 1):
            y_next = int(row[t + 1])
            if y_next == 1:
                prob = alive_prob * phi * p
                ll += math.log(max(eps, prob))
                alive_prob = 1.0
            else:
                # Not captured: either dead, or alive but missed.
                prob = 1.0 - (alive_prob * phi * p)
                prob = max(eps, prob)
                ll += math.log(prob)
                alive_prob = (alive_prob * phi * (1.0 - p)) / prob

    return float(ll)


@dataclass(frozen=True, slots=True)
class CJSConstantFit:
    phi: float
    p: float
    loglik: float
    grid_size: int
    epsilon: float
    individuals: int
    occasions: int
    input_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "phi": float(self.phi),
            "p": float(self.p),
            "loglik": float(self.loglik),
            "grid_size": int(self.grid_size),
            "epsilon": float(self.epsilon),
            "individuals": int(self.individuals),
            "occasions": int(self.occasions),
            "input_hash": str(self.input_hash),
        }


def fit_cjs_constant(
    histories: np.ndarray,
    *,
    grid_size: int = 51,
    epsilon: float = 1e-3,
) -> CJSConstantFit:
    h = np.asarray(histories, dtype=int)
    if h.ndim != 2:
        raise ValueError("histories must be a 2D array")
    n, T = h.shape
    if n <= 0 or T <= 1:
        raise ValueError("histories must have shape (n_individuals, n_occasions>=2)")
    if int(grid_size) < 5:
        raise ValueError("grid_size must be >= 5")
    if not (0.0 < float(epsilon) < 0.1):
        raise ValueError("epsilon must be in (0, 0.1)")

    grid = np.linspace(float(epsilon), 1.0 - float(epsilon), int(grid_size))
    best_ll = float("-inf")
    best_phi = 0.5
    best_p = 0.5
    for phi in grid:
        for p in grid:
            ll = cjs_loglik_constant(h, phi=float(phi), p=float(p))
            if ll > best_ll:
                best_ll = ll
                best_phi = float(phi)
                best_p = float(p)

    input_hash = stable_hash(
        {
            "histories": h.tolist(),
            "grid_size": int(grid_size),
            "epsilon": float(epsilon),
        }
    )
    return CJSConstantFit(
        phi=float(best_phi),
        p=float(best_p),
        loglik=float(best_ll),
        grid_size=int(grid_size),
        epsilon=float(epsilon),
        individuals=int(n),
        occasions=int(T),
        input_hash=input_hash,
    )
