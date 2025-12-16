from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from ._version import __version__
from .api import run
from .config import PVAConfig, from_dict
from .config_path import set_by_path
from .output_contract import CURRENT_OUTPUT_SCHEMA_VERSION


class GSASpecError(ValueError):
    """Raised when a GSA spec file is invalid."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise GSASpecError(message)


def _require_keys(dct: dict[str, Any], allowed: set[str], context: str) -> None:
    unknown = set(dct) - allowed
    if unknown:
        unknown_str = ", ".join(sorted(unknown))
        allowed_str = ", ".join(sorted(allowed))
        raise GSASpecError(f"{context}: unknown keys: {unknown_str}. Allowed keys: {allowed_str}")


@dataclass(frozen=True, slots=True)
class GSAParameterSpec:
    path: str
    dist: str = "uniform"
    low: float = 0.0
    high: float = 1.0
    dtype: str = "float"  # "float" | "int"

    def validate(self) -> None:
        _require(self.path.strip() != "", "parameters[].path must be non-empty")
        _require(
            self.dist in {"uniform", "loguniform"},
            "parameters[].dist must be uniform|loguniform",
        )
        _require(self.dtype in {"float", "int"}, "parameters[].dtype must be float|int")
        _require(self.high > self.low, "parameters[]: high must be > low")
        if self.dist == "loguniform":
            _require(self.low > 0.0, "parameters[]: loguniform requires low > 0")


@dataclass(frozen=True, slots=True)
class GSASpec:
    method: str = "prcc"
    samples: int = 50
    metric: str = "quasi_extinction_probability"
    parameters: list[GSAParameterSpec] = field(default_factory=list)

    def validate(self) -> None:
        _require(self.method in {"prcc"}, "method must be prcc")
        _require(self.samples > 2, "samples must be > 2")
        _require(
            self.metric in {"quasi_extinction_probability"},
            "metric must be quasi_extinction_probability",
        )
        _require(len(self.parameters) >= 2, "parameters must have >= 2 entries")
        for p in self.parameters:
            p.validate()


def load_gsa_spec(path: str | Path) -> GSASpec:
    p = Path(path)
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except OSError as exc:
        raise GSASpecError(f"Could not read GSA spec file: {p}") from exc
    if not isinstance(raw, dict):
        raise GSASpecError("GSA spec root must be a mapping")

    _require_keys(raw, {"method", "samples", "metric", "parameters"}, context="gsa")
    params_raw = raw.get("parameters", [])
    if not isinstance(params_raw, list):
        raise GSASpecError("parameters: expected a list")

    params: list[GSAParameterSpec] = []
    for idx, item in enumerate(params_raw):
        if not isinstance(item, dict):
            raise GSASpecError(f"parameters[{idx}]: expected a mapping")
        _require_keys(item, {"path", "dist", "low", "high", "dtype"}, context=f"parameters[{idx}]")
        params.append(
            GSAParameterSpec(
                path=str(item.get("path", "")),
                dist=str(item.get("dist", "uniform")),
                low=float(item.get("low", 0.0)),
                high=float(item.get("high", 1.0)),
                dtype=str(item.get("dtype", "float")),
            )
        )

    spec = GSASpec(
        method=str(raw.get("method", "prcc")),
        samples=int(raw.get("samples", 50)),
        metric=str(raw.get("metric", "quasi_extinction_probability")),
        parameters=params,
    )
    spec.validate()
    return spec


def _latin_hypercube_unit(rng: np.random.Generator, *, samples: int, dims: int) -> np.ndarray:
    """Latin hypercube samples in [0, 1), shape (samples, dims)."""
    n = int(samples)
    d = int(dims)
    u = (np.arange(n, dtype=float)[:, None] + rng.random((n, d))) / float(n)
    for j in range(d):
        u[:, j] = u[rng.permutation(n), j]
    return u


def _transform_unit_to_value(u: float, spec: GSAParameterSpec) -> float | int:
    if spec.dist == "uniform":
        if spec.dtype == "int":
            lo = round(float(spec.low))
            hi = round(float(spec.high))
            _require(hi > lo, f"{spec.path}: int range must have high > low")
            return lo + math.floor(float(u) * float(hi - lo + 1))
        return float(spec.low + float(u) * (spec.high - spec.low))
    if spec.dist == "loguniform":
        lo_f = float(spec.low)
        hi_f = float(spec.high)
        x = math.exp(math.log(lo_f) + float(u) * (math.log(hi_f) - math.log(lo_f)))
        if spec.dtype == "int":
            return round(x)
        return float(x)
    raise GSASpecError(f"Unsupported dist: {spec.dist}")  # pragma: no cover


def _rankdata(x: np.ndarray) -> np.ndarray:
    """Average ranks for ties (1..n)."""
    x = np.asarray(x)
    n = int(x.shape[0])
    order = np.argsort(x, kind="mergesort")
    sorted_x = x[order]
    ranks = np.empty(n, dtype=float)

    start = 0
    while start < n:
        end = start
        while end + 1 < n and sorted_x[end + 1] == sorted_x[start]:
            end += 1
        avg = 0.5 * (start + end) + 1.0
        ranks[order[start : end + 1]] = avg
        start = end + 1

    return ranks


def _prcc(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Compute PRCC (partial rank correlation coefficients).

    x: shape (n, k), y: shape (n,)
    Returns PRCC per parameter (k,).
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = x.shape
    if n <= k + 2:
        raise ValueError("Need n > k + 2 samples for PRCC")

    rx = np.column_stack([_rankdata(x[:, j]) for j in range(k)])
    ry = _rankdata(y)

    out = np.empty(k, dtype=float)
    for j in range(k):
        others = np.delete(rx, j, axis=1)
        z = np.column_stack([np.ones(n), others])

        beta_x, *_ = np.linalg.lstsq(z, rx[:, j], rcond=None)
        beta_y, *_ = np.linalg.lstsq(z, ry, rcond=None)
        res_x = rx[:, j] - z @ beta_x
        res_y = ry - z @ beta_y

        sx = float(res_x.std(ddof=0))
        sy = float(res_y.std(ddof=0))
        if sx == 0.0 or sy == 0.0:
            out[j] = float("nan")
        else:
            out[j] = float(np.corrcoef(res_x, res_y)[0, 1])
    return out


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


@dataclass(frozen=True, slots=True)
class GSAResult:
    samples: pd.DataFrame
    indices: pd.DataFrame
    metadata: dict[str, Any]


def run_gsa(
    base_config: PVAConfig,
    spec: GSASpec,
    *,
    base_seed: int,
    independent_seeds: bool = False,
    workers: int | None = None,
) -> GSAResult:
    """Run a PRCC-based global sensitivity analysis.

    The simulation itself is run via `pypva.run` on configs generated by modifying
    `base_config` according to the parameter specs.
    """

    spec.validate()
    base_seed_int = int(base_seed)
    n = int(spec.samples)
    params = list(spec.parameters)
    k = len(params)

    # Seed strategy: either common random numbers (same base seed for each run),
    # or a deterministic per-sample seed schedule derived from `base_seed`.
    seed_strategy = "common_random_numbers"
    sample_seeds: list[int] | None = None
    if independent_seeds:
        seed_strategy = "independent_spawn"
        ss = np.random.SeedSequence(base_seed_int)
        children = ss.spawn(n)
        sample_seeds = [int(s.generate_state(1, dtype=np.uint32)[0]) for s in children]

    rng = np.random.default_rng(base_seed_int)
    u = _latin_hypercube_unit(rng, samples=n, dims=k)

    x_vals = np.empty((n, k), dtype=float)
    sample_rows: list[dict[str, object]] = []

    for i in range(n):
        dct = base_config.to_dict()
        row: dict[str, object] = {"sample": i}
        for j, p in enumerate(params):
            value = _transform_unit_to_value(float(u[i, j]), p)
            set_by_path(dct, p.path, value)
            row[p.path] = value
            x_vals[i, j] = float(value)

        cfg = from_dict(dct)
        run_seed = base_seed_int if sample_seeds is None else int(sample_seeds[i])
        result = run(cfg, seed=run_seed, workers=workers)
        metric_value = float(result.summary.get(spec.metric, float("nan")))
        row["metric"] = spec.metric
        row[spec.metric] = metric_value
        row["base_seed"] = int(run_seed)
        row["config_hash"] = str(result.metadata.config_hash)
        sample_rows.append(row)

    samples_df = pd.DataFrame(sample_rows)
    y = samples_df[spec.metric].to_numpy(dtype=float)

    if spec.method != "prcc":  # pragma: no cover
        raise GSASpecError(f"Unsupported method: {spec.method}")

    prcc = _prcc(x_vals, y)
    indices_rows: list[dict[str, object]] = []
    for p, coeff in zip(params, prcc, strict=True):
        indices_rows.append(
            {
                "metric": spec.metric,
                "parameter": p.path,
                "dist": p.dist,
                "low": p.low,
                "high": p.high,
                "dtype": p.dtype,
                "prcc": float(coeff),
                "abs_prcc": float(abs(coeff)) if not np.isnan(coeff) else float("nan"),
            }
        )

    indices_df = (
        pd.DataFrame(indices_rows).sort_values("abs_prcc", ascending=False).reset_index(drop=True)
    )

    meta: dict[str, Any] = {
        "package_version": __version__,
        "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
        "method": spec.method,
        "metric": spec.metric,
        "samples": n,
        "parameters": [
            {
                "path": p.path,
                "dist": p.dist,
                "low": p.low,
                "high": p.high,
                "dtype": p.dtype,
            }
            for p in params
        ],
        "seed_strategy": seed_strategy,
        "base_seed": base_seed_int,
        "independent_seeds": bool(independent_seeds),
    }
    return GSAResult(samples=samples_df, indices=indices_df, metadata=meta)


def write_gsa_outputs(
    gsa: GSAResult,
    out_dir: str | Path,
    *,
    overwrite: bool = False,
    make_plots: bool = True,
) -> Path:
    out_dir = Path(out_dir).resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ValueError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise ValueError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)

    gsa.samples.to_csv(out_dir / "gsa_samples.csv", index=False, float_format="%.6f")
    gsa.indices.to_csv(out_dir / "gsa_indices.csv", index=False, float_format="%.6f")
    _write_json(out_dir / "gsa_metadata.json", gsa.metadata)

    if make_plots:
        plots_dir = out_dir / "plots"
        plots_dir.mkdir(parents=True, exist_ok=True)
        import matplotlib.pyplot as plt

        df = gsa.indices.copy()
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(df["parameter"].astype(str), df["prcc"].astype(float))
        ax.set_ylabel("PRCC")
        ax.set_title(f"GSA (PRCC): {gsa.metadata.get('metric')}")
        ax.tick_params(axis="x", labelrotation=30)
        fig.tight_layout()
        fig.savefig(str(plots_dir / "prcc_bar.png"))
        plt.close(fig)

    return out_dir
