from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from .config import QuasiExtinctionConfig
from .quasi_extinction import quasi_extinction_from_summary
from .result import PVAResult


def risk_by_generation_from_result(
    result: PVAResult,
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Compute decision-ready risk-over-time summaries.

    Returns a tidy DataFrame with one row per generation:

    - fraction of replicates meeting the configured quasi-extinction criterion
    - mean/median totals
    - selected quantiles of total population size
    """
    qx = quasi_extinction_from_summary(result.summary)
    return risk_by_generation(
        result.trajectories,
        quasi_extinction=qx,
        quantiles=quantiles,
    )


def risk_by_generation(
    trajectories: list[pd.DataFrame],
    *,
    quasi_extinction: QuasiExtinctionConfig,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if not trajectories:
        return pd.DataFrame(
            columns=[
                "generation",
                "replicates",
                "quasi_extinction_criterion",
                "quasi_extinction_total_threshold",
                "quasi_extinction_female_threshold",
                "quasi_extinction_male_threshold",
                "fraction_at_or_below_threshold",
                "fraction_ever_at_or_below_threshold",
                "mean_total",
                "median_total",
            ]
        )

    generations = trajectories[0]["generation"].to_numpy(dtype=int)
    totals = []
    females = []
    males = []
    for df in trajectories:
        gen = df["generation"].to_numpy(dtype=int)
        if gen.shape != generations.shape or not np.array_equal(gen, generations):
            raise ValueError("All trajectories must share the same generation grid.")
        totals.append(df["total"].to_numpy(dtype=float))
        females.append(df["female"].to_numpy(dtype=float))
        males.append(df["male"].to_numpy(dtype=float))

    totals_arr = np.vstack(totals)
    females_arr = np.vstack(females)
    males_arr = np.vstack(males)
    n_reps = int(totals_arr.shape[0])

    conds: list[np.ndarray] = []
    if quasi_extinction.total is not None:
        conds.append(totals_arr <= float(int(quasi_extinction.total)))
    if quasi_extinction.female is not None:
        conds.append(females_arr <= float(int(quasi_extinction.female)))
    if quasi_extinction.male is not None:
        conds.append(males_arr <= float(int(quasi_extinction.male)))

    if not conds:
        below = np.zeros_like(totals_arr, dtype=bool)
    elif quasi_extinction.criterion == "all":
        below = np.logical_and.reduce(conds)
    else:
        below = np.logical_or.reduce(conds)

    frac = below.mean(axis=0)
    frac_ever = np.logical_or.accumulate(below, axis=1).mean(axis=0)
    mean_total = totals_arr.mean(axis=0)

    # Always compute median as the 0.5 quantile and include the requested quantiles.
    q_list = sorted({float(q) for q in quantiles} | {0.5})
    q_vals = np.quantile(totals_arr, q_list, axis=0, method="linear")
    median_total = q_vals[q_list.index(0.5)]

    out = pd.DataFrame(
        {
            "generation": generations,
            "replicates": n_reps,
            "quasi_extinction_criterion": str(quasi_extinction.criterion),
            "quasi_extinction_total_threshold": quasi_extinction.total,
            "quasi_extinction_female_threshold": quasi_extinction.female,
            "quasi_extinction_male_threshold": quasi_extinction.male,
            "fraction_at_or_below_threshold": frac,
            "fraction_ever_at_or_below_threshold": frac_ever,
            "mean_total": mean_total,
            "median_total": median_total,
        }
    )

    for q in quantiles:
        pct = round(float(q) * 100)
        out[f"q{pct:02d}_total"] = q_vals[q_list.index(float(q))]

    return out


def observed_by_generation_from_result(
    result: PVAResult,
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if result.observed_trajectories is None:
        return pd.DataFrame()
    return observed_by_generation(result.observed_trajectories, quantiles=quantiles)


def observed_by_generation(
    observed_trajectories: list[pd.DataFrame],
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Summarize simulated observed totals over time."""
    if not observed_trajectories:
        return pd.DataFrame(
            columns=[
                "generation",
                "replicates",
                "mean_observed_total",
                "median_observed_total",
            ]
        )

    generations = observed_trajectories[0]["generation"].to_numpy(dtype=int)
    obs_list: list[np.ndarray] = []
    for df in observed_trajectories:
        gen = df["generation"].to_numpy(dtype=int)
        if gen.shape != generations.shape or not np.array_equal(gen, generations):
            raise ValueError("All observed trajectories must share the same generation grid.")
        obs_list.append(df["observed_total"].to_numpy(dtype=float))

    obs_arr = np.vstack(obs_list)
    n_reps = int(obs_arr.shape[0])

    q_list = sorted({float(q) for q in quantiles} | {0.5})
    q_vals = np.quantile(obs_arr, q_list, axis=0, method="linear")

    out = pd.DataFrame(
        {
            "generation": generations,
            "replicates": n_reps,
            "mean_observed_total": obs_arr.mean(axis=0),
            "median_observed_total": q_vals[q_list.index(0.5)],
        }
    )
    for q in quantiles:
        pct = round(float(q) * 100)
        out[f"q{pct:02d}_observed_total"] = q_vals[q_list.index(float(q))]
    return out


def observed_vs_true_by_generation_from_result(
    result: PVAResult,
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Join true risk summaries with observed summaries for convenience."""
    if result.observed_trajectories is None:
        return pd.DataFrame()
    true_df = risk_by_generation_from_result(result, quantiles=quantiles)
    obs_df = observed_by_generation_from_result(result, quantiles=quantiles)
    if obs_df.empty:
        return pd.DataFrame()
    merged = true_df.merge(obs_df, on=["generation", "replicates"], how="left")
    merged["mean_total_minus_mean_observed"] = merged["mean_total"] - merged["mean_observed_total"]
    merged["median_total_minus_median_observed"] = (
        merged["median_total"] - merged["median_observed_total"]
    )
    return merged


def patch_observed_by_generation_from_result(
    result: PVAResult,
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if result.patch_observed_trajectories is None:
        return pd.DataFrame()
    return patch_observed_by_generation(
        result.patch_observed_trajectories,
        patch_names=patch_names,
        quantiles=quantiles,
    )


def patch_observed_by_generation(
    patch_observed_trajectories: list[pd.DataFrame],
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if not patch_observed_trajectories:
        return pd.DataFrame(
            columns=[
                "patch",
                "generation",
                "replicates",
                "mean_observed_total",
                "median_observed_total",
            ]
        )

    patches = [str(p) for p in patch_names]
    df0 = patch_observed_trajectories[0]
    generations = None
    for p in patches:
        g = df0.loc[df0["patch"] == p, "generation"].sort_values(kind="stable").to_numpy(dtype=int)
        if generations is None:
            generations = g
        else:
            if g.shape != generations.shape or not np.array_equal(g, generations):
                raise ValueError("All patches must share the same generation grid.")
    assert generations is not None

    n_reps = len(patch_observed_trajectories)
    n_gens = int(generations.shape[0])
    n_patches = len(patches)

    obs_arr = np.zeros((n_reps, n_gens, n_patches), dtype=float)
    for r, df in enumerate(patch_observed_trajectories):
        for j, p in enumerate(patches):
            sub = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
            gen = sub["generation"].to_numpy(dtype=int)
            if gen.shape != generations.shape or not np.array_equal(gen, generations):
                raise ValueError("All replicates must share the same generation grid per patch.")
            obs_arr[r, :, j] = sub["observed_total"].to_numpy(dtype=float)

    q_list = sorted({float(q) for q in quantiles} | {0.5})
    rows: list[dict[str, object]] = []
    for j, p in enumerate(patches):
        arr = obs_arr[:, :, j]
        q_vals = np.quantile(arr, q_list, axis=0, method="linear")
        for i, gen in enumerate(generations):
            row: dict[str, object] = {
                "patch": p,
                "generation": int(gen),
                "replicates": n_reps,
                "mean_observed_total": float(arr[:, i].mean()),
                "median_observed_total": float(q_vals[q_list.index(0.5), i]),
            }
            for q in quantiles:
                pct = round(float(q) * 100)
                row[f"q{pct:02d}_observed_total"] = float(q_vals[q_list.index(float(q)), i])
            rows.append(row)

    return pd.DataFrame.from_records(rows)


def genetics_by_generation_from_result(
    result: PVAResult,
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if result.genetics_trajectories is None:
        return pd.DataFrame()
    return genetics_by_generation(result.genetics_trajectories, quantiles=quantiles)


def genetics_by_generation(
    genetics_trajectories: list[pd.DataFrame],
    *,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Compute per-generation summaries for genetics proxies (F, gene diversity, Ne proxy)."""
    if not genetics_trajectories:
        return pd.DataFrame(
            columns=[
                "generation",
                "replicates",
                "mean_inbreeding_coefficient",
                "median_inbreeding_coefficient",
                "mean_gene_diversity",
                "median_gene_diversity",
                "mean_ne_proxy",
            ]
        )

    generations = genetics_trajectories[0]["generation"].to_numpy(dtype=int)
    f_vals: list[np.ndarray] = []
    gd_vals: list[np.ndarray] = []
    ne_vals: list[np.ndarray] = []

    for df in genetics_trajectories:
        gen = df["generation"].to_numpy(dtype=int)
        if gen.shape != generations.shape or not np.array_equal(gen, generations):
            raise ValueError("All genetics trajectories must share the same generation grid.")
        f_vals.append(df["inbreeding_coefficient"].to_numpy(dtype=float))
        gd_vals.append(df["gene_diversity"].to_numpy(dtype=float))
        if "ne_proxy" in df.columns:
            ne_vals.append(df["ne_proxy"].to_numpy(dtype=float))

    f_arr = np.vstack(f_vals)
    gd_arr = np.vstack(gd_vals)
    ne_arr = np.vstack(ne_vals) if ne_vals else None
    n_reps = int(f_arr.shape[0])

    q_list = sorted({float(q) for q in quantiles} | {0.5})
    f_q = np.quantile(f_arr, q_list, axis=0, method="linear")
    gd_q = np.quantile(gd_arr, q_list, axis=0, method="linear")

    out = pd.DataFrame(
        {
            "generation": generations,
            "replicates": n_reps,
            "mean_inbreeding_coefficient": f_arr.mean(axis=0),
            "median_inbreeding_coefficient": f_q[q_list.index(0.5)],
            "mean_gene_diversity": gd_arr.mean(axis=0),
            "median_gene_diversity": gd_q[q_list.index(0.5)],
            "mean_ne_proxy": ne_arr.mean(axis=0) if ne_arr is not None else np.nan,
        }
    )

    for q in quantiles:
        pct = round(float(q) * 100)
        out[f"q{pct:02d}_inbreeding_coefficient"] = f_q[q_list.index(float(q))]
        out[f"q{pct:02d}_gene_diversity"] = gd_q[q_list.index(float(q))]

    return out


def patch_genetics_by_generation_from_result(
    result: PVAResult,
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if result.patch_genetics_trajectories is None:
        return pd.DataFrame()
    return patch_genetics_by_generation(
        result.patch_genetics_trajectories,
        patch_names=patch_names,
        quantiles=quantiles,
    )


def patch_genetics_by_generation(
    patch_genetics_trajectories: list[pd.DataFrame],
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    if not patch_genetics_trajectories:
        return pd.DataFrame(
            columns=[
                "patch",
                "generation",
                "replicates",
                "mean_inbreeding_coefficient",
                "median_inbreeding_coefficient",
                "mean_gene_diversity",
                "median_gene_diversity",
                "mean_ne_proxy",
            ]
        )

    patches = [str(p) for p in patch_names]
    df0 = patch_genetics_trajectories[0]
    generations = None
    for p in patches:
        g = df0.loc[df0["patch"] == p, "generation"].sort_values(kind="stable").to_numpy(dtype=int)
        if generations is None:
            generations = g
        else:
            if g.shape != generations.shape or not np.array_equal(g, generations):
                raise ValueError("All patches must share the same generation grid.")
    assert generations is not None

    n_reps = len(patch_genetics_trajectories)
    n_gens = int(generations.shape[0])
    n_patches = len(patches)

    f_arr = np.zeros((n_reps, n_gens, n_patches), dtype=float)
    gd_arr = np.zeros((n_reps, n_gens, n_patches), dtype=float)
    ne_arr = np.full((n_reps, n_gens, n_patches), np.nan, dtype=float)

    for r, df in enumerate(patch_genetics_trajectories):
        for j, p in enumerate(patches):
            sub = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
            gen = sub["generation"].to_numpy(dtype=int)
            if gen.shape != generations.shape or not np.array_equal(gen, generations):
                raise ValueError("All replicates must share the same generation grid per patch.")
            f_arr[r, :, j] = sub["inbreeding_coefficient"].to_numpy(dtype=float)
            gd_arr[r, :, j] = sub["gene_diversity"].to_numpy(dtype=float)
            if "ne_proxy" in sub.columns:
                ne_arr[r, :, j] = sub["ne_proxy"].to_numpy(dtype=float)

    q_list = sorted({float(q) for q in quantiles} | {0.5})

    rows: list[dict[str, object]] = []
    for j, p in enumerate(patches):
        f = f_arr[:, :, j]
        gd = gd_arr[:, :, j]
        ne = ne_arr[:, :, j]
        f_q = np.quantile(f, q_list, axis=0, method="linear")
        gd_q = np.quantile(gd, q_list, axis=0, method="linear")

        for t, gen in enumerate(generations):
            row: dict[str, object] = {
                "patch": p,
                "generation": int(gen),
                "replicates": int(n_reps),
                "mean_inbreeding_coefficient": float(f[:, t].mean()),
                "median_inbreeding_coefficient": float(f_q[q_list.index(0.5)][t]),
                "mean_gene_diversity": float(gd[:, t].mean()),
                "median_gene_diversity": float(gd_q[q_list.index(0.5)][t]),
                "mean_ne_proxy": float(np.nanmean(ne[:, t])),
            }
            for q in quantiles:
                pct = round(float(q) * 100)
                row[f"q{pct:02d}_inbreeding_coefficient"] = float(f_q[q_list.index(float(q))][t])
                row[f"q{pct:02d}_gene_diversity"] = float(gd_q[q_list.index(float(q))][t])
            rows.append(row)

    return pd.DataFrame(rows)


def patch_risk_by_generation_from_result(
    result: PVAResult,
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
    extinction_threshold: int = 0,
) -> pd.DataFrame:
    if result.patch_trajectories is None:
        return pd.DataFrame()
    return patch_risk_by_generation(
        result.patch_trajectories,
        patch_names=patch_names,
        quantiles=quantiles,
        extinction_threshold=extinction_threshold,
    )


def patch_risk_by_generation(
    patch_trajectories: list[pd.DataFrame],
    *,
    patch_names: Sequence[str],
    extinction_threshold: int = 0,
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Compute per-patch extinction risk and abundance summaries over time."""
    if not patch_trajectories:
        return pd.DataFrame(
            columns=[
                "patch",
                "generation",
                "replicates",
                "extinction_threshold",
                "fraction_extinct",
                "mean_total",
                "median_total",
            ]
        )

    patches = [str(p) for p in patch_names]
    # Determine generation grid from the first replicate.
    df0 = patch_trajectories[0]
    generations = None
    for p in patches:
        g = df0.loc[df0["patch"] == p, "generation"].sort_values(kind="stable").to_numpy(dtype=int)
        if generations is None:
            generations = g
        else:
            if g.shape != generations.shape or not np.array_equal(g, generations):
                raise ValueError("All patches must share the same generation grid.")
    assert generations is not None

    n_reps = len(patch_trajectories)
    n_gens = int(generations.shape[0])
    n_patches = len(patches)
    totals = np.zeros((n_reps, n_gens, n_patches), dtype=float)

    for r, df in enumerate(patch_trajectories):
        for j, p in enumerate(patches):
            sub = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
            gen = sub["generation"].to_numpy(dtype=int)
            if gen.shape != generations.shape or not np.array_equal(gen, generations):
                raise ValueError("All replicates must share the same generation grid per patch.")
            totals[r, :, j] = sub["total"].to_numpy(dtype=float)

    thr = int(extinction_threshold)
    q_list = sorted({float(q) for q in quantiles} | {0.5})

    rows: list[dict[str, object]] = []
    for j, p in enumerate(patches):
        arr = totals[:, :, j]
        frac_extinct = (arr <= float(thr)).mean(axis=0)
        mean_total = arr.mean(axis=0)
        q_vals = np.quantile(arr, q_list, axis=0, method="linear")
        median_total = q_vals[q_list.index(0.5)]

        for t, gen in enumerate(generations):
            row: dict[str, object] = {
                "patch": p,
                "generation": int(gen),
                "replicates": int(n_reps),
                "extinction_threshold": thr,
                "fraction_extinct": float(frac_extinct[t]),
                "mean_total": float(mean_total[t]),
                "median_total": float(median_total[t]),
            }
            for q in quantiles:
                pct = round(float(q) * 100)
                row[f"q{pct:02d}_total"] = float(q_vals[q_list.index(float(q))][t])
            rows.append(row)

    return pd.DataFrame(rows)


def occupancy_by_generation(
    patch_trajectories: list[pd.DataFrame],
    *,
    patch_names: Sequence[str],
    quantiles: Sequence[float] = (0.05, 0.25, 0.75, 0.95),
) -> pd.DataFrame:
    """Compute metapopulation occupancy summaries over time.

    Occupancy is defined as `total > 0` in a patch.
    """
    if not patch_trajectories:
        return pd.DataFrame(
            columns=[
                "generation",
                "replicates",
                "patches",
                "mean_occupied_patches",
                "median_occupied_patches",
                "fraction_all_extinct",
            ]
        )

    patches = [str(p) for p in patch_names]
    df0 = patch_trajectories[0]
    generations = None
    for p in patches:
        g = df0.loc[df0["patch"] == p, "generation"].sort_values(kind="stable").to_numpy(dtype=int)
        if generations is None:
            generations = g
        else:
            if g.shape != generations.shape or not np.array_equal(g, generations):
                raise ValueError("All patches must share the same generation grid.")
    assert generations is not None

    n_reps = len(patch_trajectories)
    n_gens = int(generations.shape[0])
    n_patches = len(patches)

    occupied = np.zeros((n_reps, n_gens), dtype=float)
    enabled_counts = np.full((n_reps, n_gens), float(n_patches), dtype=float)
    for r, df in enumerate(patch_trajectories):
        occ_counts = np.zeros(n_gens, dtype=float)
        en_counts = np.zeros(n_gens, dtype=float)
        for p in patches:
            sub = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
            gen = sub["generation"].to_numpy(dtype=int)
            if gen.shape != generations.shape or not np.array_equal(gen, generations):
                raise ValueError("All replicates must share the same generation grid per patch.")
            occ_counts += (sub["total"].to_numpy(dtype=float) > 0).astype(float)
            if "enabled" in sub.columns:
                en_counts += sub["enabled"].to_numpy(dtype=bool).astype(float)
            else:
                en_counts += 1.0
        occupied[r, :] = occ_counts
        enabled_counts[r, :] = en_counts

    mean_occ = occupied.mean(axis=0)
    mean_enabled = enabled_counts.mean(axis=0)
    q_list = sorted({float(q) for q in quantiles} | {0.5})
    q_vals = np.quantile(occupied, q_list, axis=0, method="linear")
    median_occ = q_vals[q_list.index(0.5)]
    frac_all_extinct = (occupied <= 0.0).mean(axis=0)

    mean_fraction = mean_occ / float(n_patches)
    median_fraction = median_occ / float(n_patches)

    with np.errstate(divide="ignore", invalid="ignore"):
        frac_of_enabled = np.where(mean_enabled > 0.0, mean_occ / mean_enabled, np.nan)

    out = pd.DataFrame(
        {
            "generation": generations,
            "replicates": int(n_reps),
            "patches": int(n_patches),
            "mean_occupied_patches": mean_occ,
            "median_occupied_patches": median_occ,
            "mean_fraction_patches_occupied": mean_fraction,
            "median_fraction_patches_occupied": median_fraction,
            "mean_enabled_patches": mean_enabled,
            "mean_fraction_enabled_patches_occupied": frac_of_enabled,
            "fraction_all_extinct": frac_all_extinct,
        }
    )

    for q in quantiles:
        pct = round(float(q) * 100)
        out[f"q{pct:02d}_occupied_patches"] = q_vals[q_list.index(float(q))]

    return out


def patch_colonization_events(
    patch_trajectories: list[pd.DataFrame],
    *,
    patch_names: Sequence[str],
    occupancy_threshold: int = 0,
) -> pd.DataFrame:
    """Identify colonization events as transitions from <= threshold to > threshold.

    This works even when patches can go extinct and later be recolonized via dispersal.
    """
    if not patch_trajectories:
        return pd.DataFrame(columns=["replicate", "patch", "generation"])

    patches = [str(p) for p in patch_names]
    thr = int(occupancy_threshold)
    rows: list[dict[str, object]] = []
    for r, df in enumerate(patch_trajectories):
        for p in patches:
            sub = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
            if sub.empty:
                raise ValueError(f"Missing patch in trajectories: {p}")
            totals = sub["total"].to_numpy(dtype=int)
            gens = sub["generation"].to_numpy(dtype=int)
            prev_occ = bool(totals[0] > thr)
            for i in range(1, int(gens.shape[0])):
                occ = bool(totals[i] > thr)
                if (not prev_occ) and occ:
                    rows.append({"replicate": int(r), "patch": p, "generation": int(gens[i])})
                prev_occ = occ
    return pd.DataFrame(rows, columns=["replicate", "patch", "generation"])


def patch_colonization_events_from_result(
    result: PVAResult,
    *,
    patch_names: Sequence[str],
    occupancy_threshold: int = 0,
) -> pd.DataFrame:
    if result.patch_trajectories is None:
        return pd.DataFrame(columns=["replicate", "patch", "generation"])
    return patch_colonization_events(
        result.patch_trajectories,
        patch_names=patch_names,
        occupancy_threshold=occupancy_threshold,
    )
