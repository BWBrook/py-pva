from __future__ import annotations

import contextlib
import json
import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import yaml

from .api import load_config
from .config import PVAConfig, from_dict, write_yaml
from .project import ProjectConfigError, PVAProject, load_project, write_project


class GISError(ValueError):
    """Base class for GIS ingestion errors."""


class GISInputError(GISError):
    """Raised for invalid inputs (files/format/schema)."""


class GISRunError(GISError):
    """Raised for output writing/execution failures."""


KAggregationMode = Literal["sum_over_cells", "mean_over_cells", "area_weighted_sum"]


@dataclass(frozen=True, slots=True)
class AsciiGrid:
    """Minimal ESRI ASCII grid representation (offline-first).

    Notes:
    - Data are stored row-major (top row first), as read from the file.
    - This module uses the grid only as a *tabular alignment* between patch ids and K values.
      It does not interpret CRS/extent beyond `cellsize` and origin metadata.
    """

    path: Path
    ncols: int
    nrows: int
    cellsize: float
    nodata_value: float
    xll: float
    yll: float
    origin: str  # "corner" | "center"
    data: np.ndarray  # shape (nrows, ncols), dtype=float

    def validate(self) -> None:
        if int(self.ncols) <= 0 or int(self.nrows) <= 0:
            raise GISInputError(f"{self.path}: ncols/nrows must be positive")
        if not (self.data.shape == (int(self.nrows), int(self.ncols))):
            raise GISInputError(
                f"{self.path}: grid shape mismatch: expected {(self.nrows, self.ncols)}, got "
                f"{self.data.shape}"
            )


def read_esri_ascii_grid(path: str | Path) -> AsciiGrid:
    """Read an ESRI ASCII grid ('.asc') as floats.

    Supported header keys (case-insensitive):
    - ncols, nrows
    - xllcorner|xllcenter, yllcorner|yllcenter
    - cellsize
    - nodata_value (or 'NODATA_value')
    """

    p = Path(path).resolve()
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise GISInputError(f"Could not read ASCII grid: {p}") from exc

    if len(lines) < 6:
        raise GISInputError(f"{p}: expected at least 6 header lines")

    header: dict[str, str] = {}
    for idx in range(6):
        parts = lines[idx].strip().split()
        if len(parts) < 2:
            raise GISInputError(f"{p}: invalid header line {idx + 1}: {lines[idx]!r}")
        key = parts[0].strip().lower()
        value = parts[1].strip()
        header[key] = value

    def _get_int(key: str) -> int:
        if key not in header:
            raise GISInputError(f"{p}: missing required header key: {key}")
        try:
            return int(float(header[key]))
        except ValueError as exc:
            raise GISInputError(f"{p}: invalid integer header {key}: {header[key]!r}") from exc

    def _get_float(key: str) -> float:
        if key not in header:
            raise GISInputError(f"{p}: missing required header key: {key}")
        try:
            return float(header[key])
        except ValueError as exc:
            raise GISInputError(f"{p}: invalid float header {key}: {header[key]!r}") from exc

    ncols = _get_int("ncols")
    nrows = _get_int("nrows")

    origin = "corner"
    if "xllcorner" in header and "yllcorner" in header:
        xll = _get_float("xllcorner")
        yll = _get_float("yllcorner")
        origin = "corner"
    elif "xllcenter" in header and "yllcenter" in header:
        xll = _get_float("xllcenter")
        yll = _get_float("yllcenter")
        origin = "center"
    else:
        raise GISInputError(f"{p}: expected xllcorner/yllcorner or xllcenter/yllcenter header keys")

    cellsize = _get_float("cellsize")
    nodata_value = _get_float("nodata_value")

    try:
        arr = np.loadtxt(str(p), skiprows=6, dtype=float)
    except Exception as exc:  # pragma: no cover
        raise GISInputError(f"{p}: failed to parse grid values: {exc}") from exc

    arr = np.atleast_2d(arr)
    if arr.shape != (nrows, ncols):
        raise GISInputError(f"{p}: expected {nrows}x{ncols} values, got {arr.shape}")

    grid = AsciiGrid(
        path=p,
        ncols=ncols,
        nrows=nrows,
        cellsize=float(cellsize),
        nodata_value=float(nodata_value),
        xll=float(xll),
        yll=float(yll),
        origin=origin,
        data=arr,
    )
    grid.validate()
    return grid


def _ensure_output_dir(out_dir: Path, *, overwrite: bool) -> None:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise GISRunError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise GISRunError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)


def _allocate_by_weights(total: int, weights: list[float]) -> list[int]:
    if total <= 0:
        return [0 for _ in weights]
    w = np.asarray(weights, dtype=float)
    if w.size == 0:
        return []
    if not np.isfinite(w).all() or (w < 0).any():
        raise GISInputError("Allocation weights must be finite and non-negative")
    s = float(w.sum())
    if s <= 0.0:
        return [0 for _ in weights]
    w = w / s
    raw = w * float(total)
    base = np.floor(raw).astype(int)
    rem = int(total - int(base.sum()))
    if rem > 0:
        frac = raw - base
        order = np.argsort(-frac, kind="mergesort")
        for idx in order[:rem]:
            base[int(idx)] += 1
    return [int(x) for x in base.tolist()]


def _int_round_nonneg(x: float) -> int:
    if not math.isfinite(float(x)):
        raise GISInputError("Non-finite carrying-capacity value encountered")
    if float(x) < 0.0:
        raise GISInputError("Negative carrying-capacity value encountered")
    return round(float(x))


def _patch_ids_from_grid(grid: AsciiGrid) -> np.ndarray:
    data = grid.data
    nodata = float(grid.nodata_value)
    mask = (data != nodata) & np.isfinite(data) & (data > 0)
    vals = data[mask]
    if vals.size == 0:
        raise GISInputError(f"{grid.path}: no positive patch ids found (expected > 0)")
    rounded = np.round(vals)
    if not np.allclose(vals, rounded):
        raise GISInputError(f"{grid.path}: patch id grid must contain integer ids")
    ids = np.unique(rounded.astype(int))
    ids = ids[ids > 0]
    if ids.size == 0:
        raise GISInputError(f"{grid.path}: no positive patch ids found (expected > 0)")
    return np.sort(ids)


def _is_close(a: float, b: float, *, rtol: float = 1e-9, atol: float = 1e-9) -> bool:
    return bool(abs(float(a) - float(b)) <= (atol + rtol * max(abs(float(a)), abs(float(b)))))


def _assert_grids_aligned(a: AsciiGrid, b: AsciiGrid, *, context: str) -> None:
    if int(a.ncols) != int(b.ncols) or int(a.nrows) != int(b.nrows):
        raise GISInputError(
            f"{context}: grids must have the same dimensions "
            f"({a.nrows}x{a.ncols} vs {b.nrows}x{b.ncols})"
        )
    if not _is_close(float(a.cellsize), float(b.cellsize)):
        raise GISInputError(
            f"{context}: grids must have the same cellsize ({a.cellsize} vs {b.cellsize})"
        )
    if str(a.origin) != str(b.origin):
        raise GISInputError(
            f"{context}: grids must have the same origin ({a.origin} vs {b.origin})"
        )
    if not _is_close(float(a.xll), float(b.xll)) or not _is_close(float(a.yll), float(b.yll)):
        raise GISInputError(
            f"{context}: grids must have the same origin coordinates "
            f"(xll/yll {a.xll},{a.yll} vs {b.xll},{b.yll})"
        )


def _aggregate_k_by_patch(
    patch_grid: AsciiGrid,
    k_grid: AsciiGrid,
    *,
    patch_ids: np.ndarray,
    k_aggregation: KAggregationMode,
) -> dict[int, int]:
    _assert_grids_aligned(patch_grid, k_grid, context="Patch-id grid and K grid")

    patch_data = patch_grid.data
    k_data = k_grid.data
    patch_nodata = float(patch_grid.nodata_value)
    k_nodata = float(k_grid.nodata_value)

    patch_mask = (patch_data != patch_nodata) & np.isfinite(patch_data) & (patch_data > 0)
    if np.any(patch_mask & (k_data == k_nodata)):
        raise GISInputError(
            f"{k_grid.path}: contains NODATA cells where patch-id grid indicates habitat"
        )

    if np.any(patch_mask & (~np.isfinite(k_data))):
        raise GISInputError(
            f"{k_grid.path}: contains non-finite K values (NaN/Inf) in habitat cells"
        )

    if np.any(patch_mask & (k_data < 0)):
        raise GISInputError(f"{k_grid.path}: contains negative K values in habitat cells")

    out: dict[int, int] = {}
    patch_ids_int = [int(x) for x in patch_ids.tolist()]
    rounded_patch = np.round(patch_data).astype(int, copy=False)
    cell_area = float(patch_grid.cellsize) ** 2
    for pid in patch_ids_int:
        mask = patch_mask & (rounded_patch == int(pid))
        vals = k_data[mask]
        if vals.size == 0:
            out[int(pid)] = 0
            continue
        if k_aggregation == "sum_over_cells":
            out[int(pid)] = _int_round_nonneg(float(vals.sum()))
        elif k_aggregation == "mean_over_cells":
            out[int(pid)] = _int_round_nonneg(float(vals.mean()))
        elif k_aggregation == "area_weighted_sum":
            out[int(pid)] = _int_round_nonneg(float(vals.sum()) * cell_area)
        else:  # pragma: no cover
            raise GISInputError(f"Unknown k_aggregation: {k_aggregation}")
    return out


def _build_patch_habitat_updates(k_by_gen: dict[int, int]) -> list[dict[str, object]]:
    gens = sorted(int(g) for g in k_by_gen)
    if not gens:
        return []

    updates: list[dict[str, object]] = []
    prev_enabled: bool | None = None
    prev_k: int | None = None
    for g in gens:
        k = int(k_by_gen[g])
        enabled = k > 0

        if prev_enabled is None:
            prev_enabled = enabled
            prev_k = k if enabled else None
            continue

        if enabled != prev_enabled:
            upd: dict[str, object] = {"generation": int(g), "enabled": bool(enabled)}
            if enabled:
                upd["carrying_capacity"] = int(k)
                prev_k = int(k)
            else:
                prev_k = None
            updates.append(upd)
            prev_enabled = enabled
            continue

        if enabled and prev_k is not None and int(k) != int(prev_k):
            updates.append({"generation": int(g), "carrying_capacity": int(k)})
            prev_k = int(k)

    return updates


def _metapop_config_from_base(
    base_cfg: PVAConfig,
    *,
    patch_names_by_id: dict[int, str],
    k_by_gen_by_id: dict[int, dict[int, int]],
) -> PVAConfig:
    dct = base_cfg.to_dict()
    model = dct.get("model", {})
    if not isinstance(model, dict):
        raise GISInputError("Base config: model must be a mapping")

    if "metapopulation" in model:
        raise GISInputError(
            "Base config must be single-population (model.population), not metapopulation"
        )
    pop = model.get("population", None)
    if not isinstance(pop, dict):
        raise GISInputError("Base config must define model.population")

    patch_ids = sorted(patch_names_by_id)
    if not patch_ids:
        raise GISInputError("No patches found in patch-id grid")

    gen0 = min(int(g) for g in k_by_gen_by_id) if k_by_gen_by_id else 0
    if gen0 not in k_by_gen_by_id:
        raise GISInputError("K grids must include generation 0 (e.g., --k 0:<path.asc>)")

    k0_by_id = k_by_gen_by_id[int(gen0)]
    sum_k0 = int(sum(int(k0_by_id.get(pid, 0)) for pid in patch_ids))

    base_f = [int(x) for x in pop.get("initial_females", [])]
    base_m = [int(x) for x in pop.get("initial_males", [])]
    n_classes = len(base_f)
    if n_classes == 0 or len(base_m) != n_classes:
        raise GISInputError(
            "Base config must define initial_females/initial_males with equal non-zero length"
        )

    base_total = int(sum(base_f) + sum(base_m))
    base_f_total = int(sum(base_f))
    base_m_total = int(sum(base_m))

    patches: list[dict[str, object]] = []
    for pid in patch_ids:
        name = patch_names_by_id[int(pid)]
        k_series = {int(g): int(k_by_gen_by_id[int(g)].get(int(pid), 0)) for g in k_by_gen_by_id}
        k0 = int(k_series.get(gen0, 0))

        enabled0 = bool(k0 > 0)
        carrying0: int | None = int(k0) if k0 > 0 else None

        # Allocate initial population by patch K0, preserving base sex ratio and class proportions.
        patch_total = 0
        if base_total > 0 and sum_k0 > 0 and k0 > 0:
            patch_total = min(round(float(base_total) * float(k0) / float(sum_k0)), k0)

        sex_alloc = _allocate_by_weights(patch_total, [float(base_f_total), float(base_m_total)])
        patch_f_total, patch_m_total = int(sex_alloc[0]), int(sex_alloc[1])

        patch_f = _allocate_by_weights(patch_f_total, [float(x) for x in base_f])
        patch_m = _allocate_by_weights(patch_m_total, [float(x) for x in base_m])

        patch_pop = dict(pop)
        patch_pop["initial_females"] = patch_f
        patch_pop["initial_males"] = patch_m
        patch_pop["carrying_capacity"] = carrying0

        patch_d: dict[str, object] = {
            "name": str(name),
            "enabled": enabled0,
            "population": patch_pop,
        }

        updates = _build_patch_habitat_updates(k_series)
        if updates:
            patch_d["habitat"] = {"updates": updates}

        patches.append(patch_d)

    # Default dispersal: no emigration, identity destination matrix.
    n_patches = len(patches)
    dest = [[0.0 for _ in range(n_patches)] for _ in range(n_patches)]
    for i in range(n_patches):
        dest[i][i] = 1.0

    metapop: dict[str, object] = {
        "patches": patches,
        "dispersal": {
            "emigration_rate_by_class": [0.0 for _ in range(n_classes)],
            "destination_matrix": dest,
        },
        "env_correlation": 0.0,
    }

    model = dict(model)
    model.pop("population", None)
    model["metapopulation"] = metapop
    dct["model"] = model

    cfg = from_dict(dct)
    cfg.validate()
    return cfg


def _project_for_generated_config(
    *,
    base_dir: Path,
    config_filename: str,
    scenario_id: str,
    project_name: str,
) -> PVAProject:
    raw: dict[str, Any] = {
        "project_schema_version": 1,
        "name": project_name,
        "description": "Generated by `pva gis ascii` (spike).",
        "scenarios": [{"id": scenario_id, "config": config_filename, "seed": None}],
        "compare": {"enabled": False, "scenarios": None, "seed": None, "independent_seeds": False},
        "sweeps": [],
        "gsa": [],
        "execution": {"workers": 1},
        "reporting": {"build_html": True, "build_pdf": False, "no_plots": False},
    }
    tmp_path = base_dir / "_generated_project.tmp.yaml"
    tmp_path.write_text(yaml.safe_dump(raw, sort_keys=True), encoding="utf-8")
    try:
        return load_project(tmp_path)
    finally:
        with contextlib.suppress(OSError):
            tmp_path.unlink()


def ingest_ascii_grids_to_project(
    *,
    patch_id_grid: str | Path,
    k_grids: dict[int, str | Path],
    base_config: str | Path,
    out_dir: str | Path,
    overwrite: bool,
    patch_prefix: str = "patch_",
    scenario_id: str = "gis_metapop",
    copy_inputs: bool = False,
    k_aggregation: KAggregationMode = "sum_over_cells",
) -> Path:
    """Ingest ASCII grids into patch-level K series + generated metapop config + project scaffold.

    This is intentionally minimal (spike):
    - patch-id grid must contain positive integer patch ids (> 0).
      `0` and negative values are treated as background.
    - K for each patch is computed by aggregating per-cell K values.
      Default: sum over cells.
    """

    out_dir = Path(out_dir).resolve()
    _ensure_output_dir(out_dir, overwrite=overwrite)

    patch_grid = read_esri_ascii_grid(patch_id_grid)
    patch_ids = _patch_ids_from_grid(patch_grid)

    if not k_grids:
        raise GISInputError("At least one K grid is required (use --k <gen>:<path.asc>)")
    k_by_gen: dict[int, AsciiGrid] = {}
    for gen, p in k_grids.items():
        if int(gen) < 0:
            raise GISInputError("K grid generation must be >= 0")
        k_by_gen[int(gen)] = read_esri_ascii_grid(p)

    if 0 not in k_by_gen:
        raise GISInputError("K grids must include generation 0 (e.g., --k 0:<path.asc>)")

    # Aggregate per-patch K for each generation.
    k_by_gen_by_id: dict[int, dict[int, int]] = {}
    for gen, kg in sorted(k_by_gen.items(), key=lambda kv: kv[0]):
        k_by_gen_by_id[int(gen)] = _aggregate_k_by_patch(
            patch_grid,
            kg,
            patch_ids=patch_ids,
            k_aggregation=k_aggregation,
        )

    # Patch summary table.
    patch_data = patch_grid.data
    patch_nodata = float(patch_grid.nodata_value)
    patch_mask = (patch_data != patch_nodata) & np.isfinite(patch_data) & (patch_data > 0)
    rounded_patch = np.round(patch_data).astype(int, copy=False)

    patch_names_by_id: dict[int, str] = {
        int(pid): f"{patch_prefix}{int(pid)}" for pid in [int(x) for x in patch_ids.tolist()]
    }

    rows_patches: list[dict[str, object]] = []
    k0_by_id = k_by_gen_by_id[0]
    for pid in [int(x) for x in patch_ids.tolist()]:
        mask = patch_mask & (rounded_patch == int(pid))
        cell_count = int(mask.sum())
        rows_patches.append(
            {
                "patch_id": int(pid),
                "patch_name": patch_names_by_id[int(pid)],
                "cell_count": cell_count,
                "cellsize": float(patch_grid.cellsize),
                "area": float(cell_count) * float(patch_grid.cellsize) ** 2,
                "k0": int(k0_by_id.get(int(pid), 0)),
            }
        )

    # K series table (long format).
    rows_k: list[dict[str, object]] = []
    for gen in sorted(k_by_gen_by_id):
        k_by_id = k_by_gen_by_id[int(gen)]
        for pid in [int(x) for x in patch_ids.tolist()]:
            rows_k.append(
                {
                    "generation": int(gen),
                    "patch_id": int(pid),
                    "patch_name": patch_names_by_id[int(pid)],
                    "carrying_capacity": int(k_by_id.get(int(pid), 0)),
                }
            )

    # Generate a metapop config by transplanting demography from a base single-pop config.
    base_cfg = load_config(base_config)
    metapop_cfg = _metapop_config_from_base(
        base_cfg,
        patch_names_by_id=patch_names_by_id,
        k_by_gen_by_id=k_by_gen_by_id,
    )

    config_filename = "generated_metapop_config.yaml"
    config_path = out_dir / config_filename
    write_yaml(metapop_cfg, config_path)

    project = _project_for_generated_config(
        base_dir=out_dir,
        config_filename=config_filename,
        scenario_id=scenario_id,
        project_name="GIS-derived metapop project",
    )
    project_path = write_project(project, out_dir / "generated_project.yaml", overwrite=True)

    # Write CSV outputs.
    import pandas as pd

    pd.DataFrame(rows_patches).to_csv(out_dir / "patches.csv", index=False)
    pd.DataFrame(rows_k).to_csv(out_dir / "k_by_patch.csv", index=False)

    # Metadata for auditability.
    meta = {
        "gis_output_schema_version": 1,
        "format": "esri_ascii_grid",
        "patch_id_grid": str(Path(patch_grid.path).as_posix()),
        "grid_alignment": {
            "ncols": int(patch_grid.ncols),
            "nrows": int(patch_grid.nrows),
            "cellsize": float(patch_grid.cellsize),
            "xll": float(patch_grid.xll),
            "yll": float(patch_grid.yll),
            "origin": str(patch_grid.origin),
        },
        "k_grids": [
            {"generation": int(gen), "path": str(Path(g.path).as_posix())}
            for gen, g in sorted(k_by_gen.items(), key=lambda kv: kv[0])
        ],
        "base_config": str(Path(base_config).resolve().as_posix()),
        "outputs": {
            "patches_csv": "patches.csv",
            "k_by_patch_csv": "k_by_patch.csv",
            "generated_config": config_filename,
            "generated_project": project_path.name,
        },
        "assumptions": {
            "patch_id_positive_only": True,
            "k_aggregation": str(k_aggregation),
            "default_dispersal": "no_emigration_identity_matrix",
        },
    }
    (out_dir / "gis_metadata.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    if copy_inputs:
        inputs_dir = out_dir / "inputs"
        inputs_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(patch_grid.path, inputs_dir / patch_grid.path.name)
        for _, g in sorted(k_by_gen.items(), key=lambda kv: kv[0]):
            shutil.copy2(g.path, inputs_dir / g.path.name)

    # Validate the generated files are loadable (guardrail for the spike).
    try:
        load_config(config_path)
    except Exception as exc:  # pragma: no cover
        raise GISRunError(f"Generated config failed to load: {exc}") from None
    try:
        load_project(project_path)
    except ProjectConfigError as exc:  # pragma: no cover
        raise GISRunError(f"Generated project failed to load: {exc}") from None

    return out_dir
