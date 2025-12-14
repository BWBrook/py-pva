from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from .result import PVAResult


def risk_by_generation_from_result(
    result: PVAResult,
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Compute decision-ready risk-over-time summaries.

    Returns a tidy DataFrame with one row per generation:

    - fraction of replicates at/under `q_threshold`
    - mean/median totals
    - selected quantiles of total population size
    """

    q_threshold = int(result.summary.get("q_threshold", 0))
    return risk_by_generation(
        result.trajectories,
        q_threshold=q_threshold,
        quantiles=quantiles,
    )


def risk_by_generation(
    trajectories: list[pd.DataFrame],
    *,
    q_threshold: int,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if not trajectories:
        return pd.DataFrame(
            columns=[
                "generation",
                "replicates",
                "q_threshold",
                "fraction_at_or_below_threshold",
                "mean_total",
                "median_total",
            ]
        )

    generations = trajectories[0]["generation"].to_numpy(dtype=int)
    totals = []
    for df in trajectories:
        gen = df["generation"].to_numpy(dtype=int)
        if gen.shape != generations.shape or not np.array_equal(gen, generations):
            raise ValueError("All trajectories must share the same generation grid.")
        totals.append(df["total"].to_numpy(dtype=float))

    totals_arr = np.vstack(totals)
    n_reps = int(totals_arr.shape[0])

    frac = (totals_arr <= float(q_threshold)).mean(axis=0)
    mean_total = totals_arr.mean(axis=0)

    # Always compute median as the 0.5 quantile and include the requested quantiles.
    q_list = sorted({float(q) for q in quantiles} | {0.5})
    q_vals = np.quantile(totals_arr, q_list, axis=0, method="linear")
    median_total = q_vals[q_list.index(0.5)]

    out = pd.DataFrame(
        {
            "generation": generations,
            "replicates": n_reps,
            "q_threshold": int(q_threshold),
            "fraction_at_or_below_threshold": frac,
            "mean_total": mean_total,
            "median_total": median_total,
        }
    )

    for q in quantiles:
        pct = round(float(q) * 100)
        out[f"q{pct:02d}_total"] = q_vals[q_list.index(float(q))]

    return out
