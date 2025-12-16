from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..config import QuasiExtinctionConfig
from ..output_contract import (
    CURRENT_OUTPUT_SCHEMA_VERSION,
    MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION,
    required_run_files,
)
from ..quasi_extinction import quasi_extinction_from_summary
from ..result import PVAResult, RunMetadata


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {path}") from exc


def _read_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "female", "male", "total"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"trajectories.csv missing columns: {missing_str}")

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[["generation", "female", "male", "total"]].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _read_patch_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "patch", "female", "male", "total"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"patch_trajectories.csv missing columns: {missing_str}")

    optional: list[str] = []
    for name in ["enabled", "carrying_capacity"]:
        if name in df.columns:
            optional.append(name)

    cols = ["generation", "patch", *optional, "female", "male", "total"]

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[cols].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _read_genetics_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "inbreeding_coefficient", "gene_diversity"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"genetics_trajectories.csv missing columns: {missing_str}")

    optional: list[str] = []
    if "ne_proxy" in df.columns:
        optional.append("ne_proxy")

    cols = ["generation", "inbreeding_coefficient", "gene_diversity", *optional]

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[cols].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _read_observed_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "observed_total"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"observed_trajectories.csv missing columns: {missing_str}")

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[["generation", "observed_total"]].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _read_patch_observed_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "patch", "observed_total"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"patch_observed_trajectories.csv missing columns: {missing_str}")

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[["generation", "patch", "observed_total"]].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _read_patch_genetics_trajectories_csv(path: Path) -> list[pd.DataFrame]:
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ValueError(f"Could not read file: {path}") from exc

    required = {"replicate", "generation", "patch", "inbreeding_coefficient", "gene_diversity"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"patch_genetics_trajectories.csv missing columns: {missing_str}")

    optional: list[str] = []
    if "ne_proxy" in df.columns:
        optional.append("ne_proxy")

    cols = ["generation", "patch", "inbreeding_coefficient", "gene_diversity", *optional]

    out: list[pd.DataFrame] = []
    for _, g in df.groupby("replicate", sort=True):
        g2 = g[cols].copy()
        g2 = g2.sort_values("generation", kind="stable").reset_index(drop=True)
        out.append(g2)
    return out


def _quasi_extinction_times(
    trajectories: list[pd.DataFrame],
    *,
    quasi_extinction: QuasiExtinctionConfig,
) -> list[float]:
    times: list[float] = []
    for df in trajectories:
        totals = df["total"].to_numpy(dtype=float)
        females = df["female"].to_numpy(dtype=float)
        males = df["male"].to_numpy(dtype=float)

        conds: list[np.ndarray] = []
        if quasi_extinction.total is not None:
            conds.append(totals <= float(int(quasi_extinction.total)))
        if quasi_extinction.female is not None:
            conds.append(females <= float(int(quasi_extinction.female)))
        if quasi_extinction.male is not None:
            conds.append(males <= float(int(quasi_extinction.male)))

        if not conds:
            mask = np.zeros_like(totals, dtype=bool)
        elif quasi_extinction.criterion == "all":
            mask = np.logical_and.reduce(conds)
        else:
            mask = np.logical_or.reduce(conds)

        if bool(mask.any()):
            times.append(float(df.loc[mask, "generation"].iloc[0]))
        else:
            times.append(float("inf"))
    return times


def read_run_outputs(run_dir: str | Path) -> PVAResult:
    """Read a standardized run output directory and reconstruct a `PVAResult`.

    This is used by `pva report` to regenerate plots without rerunning simulations.
    """

    run_dir = Path(run_dir)
    if not run_dir.exists() or not run_dir.is_dir():
        raise ValueError(f"Run directory does not exist or is not a directory: {run_dir}")

    meta_path = run_dir / "run_metadata.json"
    summary_path = run_dir / "summary.json"
    trajectories_path = run_dir / "trajectories.csv"
    if not meta_path.exists():
        raise ValueError(f"Missing required run artefact: {meta_path.name} (in {run_dir})")

    meta_raw = _read_json(meta_path)
    if not isinstance(meta_raw, dict):
        raise ValueError("run_metadata.json: expected a JSON object")
    metadata = RunMetadata.from_dict(meta_raw)

    output_schema_version = int(metadata.output_schema_version)
    if output_schema_version < MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION:
        raise ValueError(
            "Unsupported output schema version (too old): "
            f"{output_schema_version} (supported >= {MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION})"
        )
    if output_schema_version > CURRENT_OUTPUT_SCHEMA_VERSION:
        raise ValueError(
            "Unsupported output schema version (too new): "
            f"{output_schema_version} (supported <= {CURRENT_OUTPUT_SCHEMA_VERSION})"
        )

    for name in required_run_files(output_schema_version):
        p = run_dir / name
        if not p.exists():
            raise ValueError(
                f"Missing required run artefact: {name} (in {run_dir}). "
                "If this is an older output folder, re-run `pva report` / `pva pdf` / `pva html` "
                "to regenerate derived artefacts, or re-run the simulation with a newer py-pva."
            )

    summary_raw = _read_json(summary_path)
    if not isinstance(summary_raw, dict):
        raise ValueError("summary.json: expected a JSON object")
    summary: dict[str, Any] = dict(summary_raw)

    trajectories = _read_trajectories_csv(trajectories_path)
    qx = quasi_extinction_from_summary(summary)
    times = _quasi_extinction_times(trajectories, quasi_extinction=qx)

    patch_trajectories = None
    patch_path = run_dir / "patch_trajectories.csv"
    if patch_path.exists():
        patch_trajectories = _read_patch_trajectories_csv(patch_path)

    observed_trajectories = None
    obs_path = run_dir / "observed_trajectories.csv"
    if obs_path.exists():
        observed_trajectories = _read_observed_trajectories_csv(obs_path)

    genetics_trajectories = None
    genetics_path = run_dir / "genetics_trajectories.csv"
    if genetics_path.exists():
        genetics_trajectories = _read_genetics_trajectories_csv(genetics_path)

    patch_observed_trajectories = None
    patch_obs_path = run_dir / "patch_observed_trajectories.csv"
    if patch_obs_path.exists():
        patch_observed_trajectories = _read_patch_observed_trajectories_csv(patch_obs_path)

    patch_genetics_trajectories = None
    patch_genetics_path = run_dir / "patch_genetics_trajectories.csv"
    if patch_genetics_path.exists():
        patch_genetics_trajectories = _read_patch_genetics_trajectories_csv(patch_genetics_path)

    return PVAResult(
        trajectories=trajectories,
        patch_trajectories=patch_trajectories,
        observed_trajectories=observed_trajectories,
        genetics_trajectories=genetics_trajectories,
        patch_genetics_trajectories=patch_genetics_trajectories,
        patch_observed_trajectories=patch_observed_trajectories,
        quasi_extinction_times=times,
        summary=summary,
        metadata=metadata,
    )
