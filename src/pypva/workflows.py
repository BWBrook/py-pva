"""Reusable study workflows shared by the CLI and project orchestration.

The command line implementation is intentionally an adapter around this module.  The
functions here operate on validated config paths/objects and raise normal Python
exceptions; callers decide how to present those errors.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from ._version import __version__
from .api import ConfigError, load_config, run, write_outputs
from .config import from_dict
from .config_path import set_by_path
from .gsa import GSAResult, load_gsa_spec, run_gsa, write_gsa_outputs
from .io.read import read_run_outputs
from .metrics import risk_by_generation_from_result
from .output_contract import CURRENT_OUTPUT_SCHEMA_VERSION
from .progress import ProgressCallback
from .quasi_extinction import quasi_extinction_from_summary


@dataclass(frozen=True, slots=True)
class CompareWorkflowResult:
    rows: list[dict[str, object]]
    risk_tables: dict[str, pd.DataFrame]
    time_units: list[str]
    seed_strategy: str
    common_base_seed: int | None


@dataclass(frozen=True, slots=True)
class SweepWorkflowResult:
    rows: list[dict[str, object]]
    raw_values: list[object]
    seed_strategy: str
    common_base_seed: int | None


@dataclass(frozen=True, slots=True)
class GSAWorkflowResult:
    result: GSAResult
    out_dir: Path


class _GSAWorkflowAnalysisError(ValueError):
    """A validation/analysis failure that the CLI reports as a usage error."""


def _write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _ensure_output_dir(
    out_dir: Path, *, overwrite: bool, error_type: type[Exception] = ValueError
) -> Path:
    out_dir = Path(out_dir).resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise error_type(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise error_type(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip())
    cleaned = cleaned.strip("-")
    return cleaned or "scenario"


def _unique_names(names: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for base in names:
        candidate = base
        idx = 2
        while candidate in seen:
            candidate = f"{base}_{idx}"
            idx += 1
        seen.add(candidate)
        out.append(candidate)
    return out


def _derive_uint32_seed(payload: object) -> int:
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    return int.from_bytes(hashlib.sha256(data).digest()[:4], "big", signed=False)


def _time_step_xlabel_from_units(units: list[str]) -> str:
    cleaned = {str(u).strip() or "time steps" for u in units}
    if len(cleaned) != 1:
        return "Time step"
    unit = next(iter(cleaned))
    return "Year" if unit.lower() in {"year", "years"} else f"Time step ({unit})"


def _summary_row(
    *,
    scenario: str,
    config_file: str,
    scenario_dir: str,
    config_hash: str,
    base_seed: int,
    summary: dict[str, Any],
    include_point_dir: bool = False,
    point_dir: str | None = None,
) -> dict[str, object]:
    qx = quasi_extinction_from_summary(summary)
    row: dict[str, object] = {
        "scenario": scenario,
        "config_file": config_file,
        "scenario_dir": scenario_dir,
        "config_hash": config_hash,
        "base_seed": int(base_seed),
        "replicates": int(summary.get("replicates", 0)),
        "quasi_extinction_criterion": str(qx.criterion),
        "quasi_extinction_total_threshold": qx.total,
        "quasi_extinction_female_threshold": qx.female,
        "quasi_extinction_male_threshold": qx.male,
        "quasi_extinction_probability": float(
            summary.get("quasi_extinction_probability", float("nan"))
        ),
        "median_time_to_quasi_extinction": float(
            summary.get("median_time_to_quasi_extinction", float("nan"))
        ),
        "mean_time_to_quasi_extinction": float(
            summary.get("mean_time_to_quasi_extinction", float("nan"))
        ),
    }
    if include_point_dir:
        row["point_dir"] = str(point_dir or "")
    return row


def _plot_compare_risk_tables(
    *,
    risk_tables: dict[str, pd.DataFrame],
    scenario_names: list[str],
    time_units: list[str],
    out_path: Path,
) -> None:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 5))
    for name in scenario_names:
        risk = risk_tables.get(name)
        if risk is None or risk.empty:
            continue
        ax.plot(
            risk["generation"],
            risk["fraction_at_or_below_threshold"],
            linewidth=2,
            label=name,
        )
    ax.set_xlabel(_time_step_xlabel_from_units(time_units))
    ax.set_ylabel("Fraction at/below threshold")
    ax.set_title("Quasi-extinction risk over time")
    ax.legend()
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path))
    plt.close(fig)


def _write_compare_outputs(
    out_dir: Path,
    *,
    rows: list[dict[str, object]],
    seed_strategy: str,
    common_base_seed: int | None,
    risk_tables: dict[str, pd.DataFrame],
    time_units: list[str],
    make_plots: bool,
) -> None:
    pd.DataFrame(rows).to_csv(out_dir / "comparison_summary.csv", index=False, float_format="%.6f")
    _write_json(out_dir / "comparison_summary.json", rows)
    _write_json(
        out_dir / "compare_metadata.json",
        {
            "package_version": __version__,
            "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
            "seed_strategy": seed_strategy,
            "common_base_seed": common_base_seed,
            "scenarios": rows,
        },
    )
    if make_plots:
        _plot_compare_risk_tables(
            risk_tables=risk_tables,
            scenario_names=[str(row["scenario"]) for row in rows],
            time_units=time_units,
            out_path=out_dir / "plots" / "risk_over_time.png",
        )


def run_compare_workflow(
    *,
    cfg_paths: list[Path],
    names: list[str] | None,
    out_dir: Path,
    overwrite: bool,
    no_plots: bool,
    seed: int | None,
    workers: int,
    independent_seeds: bool,
    progress_factory: Callable[[str], ProgressCallback | None] | None = None,
) -> CompareWorkflowResult:
    """Run scenarios with the compare seed policy and assemble comparison outputs."""
    out_dir = _ensure_output_dir(out_dir, overwrite=overwrite)

    base_names = [p.stem for p in cfg_paths]
    if names is not None:
        if len(names) != len(cfg_paths):
            raise ValueError("--names must have the same number of entries as configs.")
        base_names = list(names)
    scenario_names = _unique_names([_slugify(n) for n in base_names])
    scenarios_dir = out_dir / "scenarios"
    scenarios_dir.mkdir(parents=True, exist_ok=True)

    common_seed: int | None = None
    seed_strategy = "independent"
    if not independent_seeds:
        if seed is not None:
            common_seed = int(seed)
            seed_strategy = "cli_override"
        else:
            loaded_seeds: list[int | None] = []
            seed_basis: list[dict[str, object]] = []
            for cfg_path in cfg_paths:
                try:
                    cfg_tmp = load_config(cfg_path)
                except ConfigError as exc:
                    raise ConfigError(f"{cfg_path}: {exc}") from exc
                loaded_seeds.append(cfg_tmp.simulation.seed)
                cfg_tmp_norm = dataclasses.replace(
                    cfg_tmp,
                    simulation=dataclasses.replace(cfg_tmp.simulation, seed=0),
                )
                seed_basis.append(cfg_tmp_norm.to_dict())
            if (
                loaded_seeds
                and all(s is not None for s in loaded_seeds)
                and len({int(s) for s in loaded_seeds if s is not None}) == 1
            ):
                common_seed = int(loaded_seeds[0])  # type: ignore[arg-type]
                seed_strategy = "config_seed_common"
            else:
                common_seed = _derive_uint32_seed({"command": "compare", "configs": seed_basis})
                seed_strategy = "derived_common_seed"

    rows: list[dict[str, object]] = []
    risk_tables: dict[str, pd.DataFrame] = {}
    time_units: list[str] = []
    for name, cfg_path in zip(scenario_names, cfg_paths, strict=True):
        try:
            cfg = load_config(cfg_path)
        except ConfigError as exc:
            raise ConfigError(f"{cfg_path}: {exc}") from exc
        if no_plots:
            cfg = dataclasses.replace(
                cfg, outputs=dataclasses.replace(cfg.outputs, make_plots=False)
            )
        seed_override = seed if independent_seeds else common_seed
        progress = progress_factory(name) if progress_factory is not None else None
        try:
            result = run(cfg, seed=seed_override, workers=int(workers), progress=progress)
            write_outputs(
                cfg,
                result,
                scenarios_dir / name,
                overwrite=overwrite,
                make_plots=None,
            )
        except (OSError, ValueError) as exc:
            raise ValueError(f"{name}: {exc}") from None
        risk_tables[name] = risk_by_generation_from_result(result)
        time_units.append(str(cfg.simulation.time_step_unit))
        rows.append(
            _summary_row(
                scenario=name,
                config_file=cfg_path.name,
                scenario_dir=str(Path("scenarios") / name),
                config_hash=result.metadata.config_hash,
                base_seed=int(result.metadata.base_seed),
                summary=result.summary,
            )
        )

    _write_compare_outputs(
        out_dir,
        rows=rows,
        seed_strategy=seed_strategy,
        common_base_seed=common_seed,
        risk_tables=risk_tables,
        time_units=time_units,
        make_plots=not no_plots,
    )
    return CompareWorkflowResult(rows, risk_tables, time_units, seed_strategy, common_seed)


def build_compare_from_run_dirs(
    *,
    run_dirs: Mapping[str, Path] | Sequence[tuple[str, Path]],
    config_files: Mapping[str, str],
    compare_dir: Path,
    overwrite: bool,
    no_plots: bool,
    independent_seeds: bool,
    seed_override: int | None = None,
) -> CompareWorkflowResult:
    """Assemble a comparison from existing run folders without re-simulation."""
    compare_dir = _ensure_output_dir(compare_dir, overwrite=overwrite)
    scenarios_dir = compare_dir / "scenarios"
    scenarios_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    risk_tables: dict[str, pd.DataFrame] = {}
    time_units: list[str] = []
    base_seeds: list[int] = []
    run_items = list(run_dirs.items()) if isinstance(run_dirs, Mapping) else list(run_dirs)
    for sid, src in run_items:
        src = Path(src)
        dst = scenarios_dir / sid
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        summary = json.loads((src / "summary.json").read_text(encoding="utf-8"))
        meta = json.loads((src / "run_metadata.json").read_text(encoding="utf-8"))
        base_seed = int(meta.get("base_seed", 0))
        base_seeds.append(base_seed)
        time_units.append(str(summary.get("time_step_unit", "years")))
        rows.append(
            _summary_row(
                scenario=sid,
                config_file=config_files[sid],
                scenario_dir=str(Path("scenarios") / sid),
                config_hash=str(meta.get("config_hash", "")),
                base_seed=base_seed,
                summary=summary,
            )
        )
        risk_path = src / "risk_by_generation.csv"
        risk_tables[sid] = pd.read_csv(risk_path) if risk_path.exists() else pd.DataFrame()

    seed_strategy = "independent" if independent_seeds else "existing_runs"
    common_base_seed: int | None = None
    if not independent_seeds and base_seeds and len(set(base_seeds)) == 1:
        common_base_seed = base_seeds[0]
        seed_strategy = "config_seed_common"
    if seed_override is not None:
        seed_strategy = "project_override"
        common_base_seed = int(seed_override)

    _write_compare_outputs(
        compare_dir,
        rows=rows,
        seed_strategy=seed_strategy,
        common_base_seed=common_base_seed,
        risk_tables=risk_tables,
        time_units=time_units,
        make_plots=not no_plots,
    )
    return CompareWorkflowResult(rows, risk_tables, time_units, seed_strategy, common_base_seed)


def _plot_numeric_sweep(*, xs: list[float], ys: list[float], param: str, out_path: Path) -> None:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(xs, ys, marker="o", linewidth=2)
    ax.set_xlabel(param)
    ax.set_ylabel("Quasi-extinction probability")
    ax.set_title("Sweep: quasi-extinction probability vs parameter")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path))
    plt.close(fig)


def _write_sweep_outputs(
    out_dir: Path,
    *,
    param: str,
    raw_values: list[object],
    rows: list[dict[str, object]],
    seed_strategy: str,
    common_base_seed: int | None,
    make_plots: bool,
) -> None:
    summary = pd.DataFrame(rows)
    summary.to_csv(out_dir / "sweep_summary.csv", index=False, float_format="%.6f")
    _write_json(out_dir / "sweep_summary.json", rows)
    _write_json(
        out_dir / "sweep_metadata.json",
        {
            "package_version": __version__,
            "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
            "param": param,
            "values": raw_values,
            "seed_strategy": seed_strategy,
            "common_base_seed": common_base_seed,
            "points": rows,
        },
    )
    xs: list[float] = []
    ys: list[float] = []
    for raw_value, y in zip(raw_values, summary["quasi_extinction_probability"], strict=True):
        if isinstance(raw_value, (int, float)):
            xs.append(float(raw_value))
            ys.append(float(y))
    if make_plots and len(xs) == len(raw_values) and len(xs) >= 2:
        _plot_numeric_sweep(
            xs=xs,
            ys=ys,
            param=param,
            out_path=out_dir / "plots" / "quasi_extinction_probability_vs_param.png",
        )


def run_sweep_workflow(
    *,
    base_cfg_path: Path,
    out_dir: Path,
    overwrite: bool,
    no_plots: bool,
    seed: int | None,
    workers: int,
    independent_seeds: bool,
    param: str,
    raw_values: list[object],
) -> SweepWorkflowResult:
    """Run one parameter sweep and assemble its standard report folder."""
    if not raw_values:
        raise ValueError("Sweep values must not be empty")
    out_dir = _ensure_output_dir(out_dir, overwrite=overwrite)
    base_cfg = load_config(base_cfg_path)
    if no_plots:
        base_cfg = dataclasses.replace(
            base_cfg, outputs=dataclasses.replace(base_cfg.outputs, make_plots=False)
        )

    sweep_seed_strategy = "independent"
    sweep_common_seed: int | None = None
    if not independent_seeds:
        if seed is not None:
            sweep_common_seed = int(seed)
            sweep_seed_strategy = "cli_override"
        elif base_cfg.simulation.seed is not None:
            sweep_common_seed = int(base_cfg.simulation.seed)
            sweep_seed_strategy = "config_seed_common"
        else:
            base_norm = dataclasses.replace(
                base_cfg, simulation=dataclasses.replace(base_cfg.simulation, seed=0)
            )
            sweep_common_seed = _derive_uint32_seed(
                {"command": "sweep", "base_config": base_norm.to_dict(), "param": str(param)}
            )
            sweep_seed_strategy = "derived_common_seed"

    point_names = _unique_names([_slugify(str(v)) for v in raw_values])
    points_dir = out_dir / "points"
    points_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    for name, raw_value in zip(point_names, raw_values, strict=True):
        dct = base_cfg.to_dict()
        set_by_path(dct, str(param), raw_value)
        try:
            cfg = from_dict(dct)
        except ConfigError as exc:
            raise ConfigError(f"{name}: {exc}") from exc
        seed_override = seed if independent_seeds else sweep_common_seed
        try:
            result = run(cfg, seed=seed_override, workers=int(workers))
            write_outputs(cfg, result, points_dir / name, overwrite=overwrite, make_plots=None)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{name}: {exc}") from None
        summary_row = _summary_row(
            scenario=name,
            config_file="",
            scenario_dir="",
            config_hash=result.metadata.config_hash,
            base_seed=int(result.metadata.base_seed),
            summary=result.summary,
        )
        rows.append(
            {
                "param": str(param),
                "value": raw_value,
                "point": name,
                "config_hash": summary_row["config_hash"],
                "base_seed": summary_row["base_seed"],
                "replicates": summary_row["replicates"],
                "quasi_extinction_criterion": summary_row["quasi_extinction_criterion"],
                "quasi_extinction_total_threshold": summary_row["quasi_extinction_total_threshold"],
                "quasi_extinction_female_threshold": summary_row[
                    "quasi_extinction_female_threshold"
                ],
                "quasi_extinction_male_threshold": summary_row["quasi_extinction_male_threshold"],
                "quasi_extinction_probability": summary_row["quasi_extinction_probability"],
                "median_time_to_quasi_extinction": summary_row["median_time_to_quasi_extinction"],
                "mean_time_to_quasi_extinction": summary_row["mean_time_to_quasi_extinction"],
                "point_dir": str(Path("points") / name),
            }
        )

    _write_sweep_outputs(
        out_dir,
        param=str(param),
        raw_values=raw_values,
        rows=rows,
        seed_strategy=sweep_seed_strategy,
        common_base_seed=sweep_common_seed,
        make_plots=not no_plots,
    )
    return SweepWorkflowResult(rows, raw_values, sweep_seed_strategy, sweep_common_seed)


def _gsa_spec_payload(spec: Any) -> dict[str, object]:
    return {
        "method": spec.method,
        "samples": int(spec.samples),
        "metric": spec.metric,
        "parameters": [
            {
                "path": p.path,
                "dist": p.dist,
                "low": p.low,
                "high": p.high,
                "dtype": p.dtype,
            }
            for p in spec.parameters
        ],
    }


def run_gsa_workflow(
    *,
    base_cfg_path: Path,
    spec_path: Path,
    out_dir: Path,
    overwrite: bool,
    no_plots: bool,
    seed: int | None,
    workers: int,
    independent_seeds: bool,
) -> GSAWorkflowResult:
    """Run GSA and write the standard sampling, indices, and metadata artefacts."""
    out_dir = _ensure_output_dir(out_dir, overwrite=overwrite)
    base_cfg = load_config(base_cfg_path)
    spec = load_gsa_spec(spec_path)
    spec_payload = _gsa_spec_payload(spec)

    if seed is not None:
        base_seed = int(seed)
        seed_strategy = "cli_override"
    elif base_cfg.simulation.seed is not None:
        base_seed = int(base_cfg.simulation.seed)
        seed_strategy = "config_seed_common"
    else:
        base_norm = dataclasses.replace(
            base_cfg, simulation=dataclasses.replace(base_cfg.simulation, seed=0)
        )
        base_seed = _derive_uint32_seed(
            {"command": "gsa", "base_config": base_norm.to_dict(), "spec": spec_payload}
        )
        seed_strategy = "derived_common_seed"

    try:
        gsa = run_gsa(
            base_cfg,
            spec,
            base_seed=base_seed,
            independent_seeds=bool(independent_seeds),
            workers=int(workers),
        )
    except (ConfigError, ValueError) as exc:
        raise _GSAWorkflowAnalysisError(str(exc)) from exc
    gsa.metadata["seed_strategy"] = seed_strategy
    gsa.metadata["base_config_hash"] = base_cfg.config_hash()
    gsa.metadata["base_config_file"] = str(Path(base_cfg_path).name)
    gsa.metadata["spec"] = spec_payload
    gsa_out = write_gsa_outputs(
        gsa,
        out_dir,
        overwrite=overwrite,
        make_plots=not bool(no_plots),
    )
    return GSAWorkflowResult(gsa, gsa_out)


def parse_sweep_tokens(tokens: list[str]) -> list[object]:
    """Parse CLI sweep scalars and inclusive integer ranges."""
    raw_values: list[object] = []
    for text in tokens:
        try:
            expanded = _expand_int_range_token(text)
            raw_values.extend(expanded if expanded is not None else [_parse_yaml_scalar(text)])
        except Exception as exc:  # pragma: no cover
            raise ValueError(f"Could not parse sweep value {text!r}: {exc}") from exc
    return raw_values


def _parse_yaml_scalar(text: str) -> object:
    return yaml.safe_load(text)


def _expand_int_range_token(token: str) -> list[int] | None:
    match = re.fullmatch(r"(-?\d+):(-?\d+)(?::(-?\d+))?", token)
    if not match:
        return None
    start = int(match.group(1))
    stop = int(match.group(2))
    step = (1 if stop >= start else -1) if match.group(3) is None else int(match.group(3))
    if step == 0:
        raise ValueError("Sweep range step must be non-zero")
    if (stop - start) * step < 0:
        raise ValueError("Sweep range step has the wrong sign for start/stop")
    values: list[int] = []
    current = start
    if step > 0:
        while current <= stop:
            values.append(current)
            current += step
    else:
        while current >= stop:
            values.append(current)
            current += step
    if len(values) > 10_000:
        raise ValueError("Sweep range expands to > 10,000 values; refuse for safety")
    return values


def regenerate_compare_report(compare_dir: Path) -> None:
    """Regenerate a compare plot/report metadata in place."""
    scenarios_dir = compare_dir / "scenarios"
    if not scenarios_dir.exists():
        raise ValueError(f"Invalid compare folder (missing scenarios/): {compare_dir}")
    scenario_dirs = sorted([p for p in scenarios_dir.iterdir() if p.is_dir()])
    if not scenario_dirs:
        raise ValueError(f"Invalid compare folder (no scenarios found): {compare_dir}")

    risk_tables: dict[str, pd.DataFrame] = {}
    time_units: list[str] = []
    for scenario_dir in scenario_dirs:
        risk_path = scenario_dir / "risk_by_generation.csv"
        if risk_path.exists():
            risk = pd.read_csv(risk_path)
        else:
            result = read_run_outputs(scenario_dir)
            risk = risk_by_generation_from_result(result)
            risk.to_csv(risk_path, index=False)
        risk_tables[scenario_dir.name] = risk
        summary_path = scenario_dir / "summary.json"
        if summary_path.exists():
            try:
                payload = json.loads(summary_path.read_text(encoding="utf-8"))
                time_units.append(str(payload.get("time_step_unit", "years")).strip() or "years")
            except json.JSONDecodeError:
                time_units.append("years")

    _plot_compare_risk_tables(
        risk_tables=risk_tables,
        scenario_names=[p.name for p in scenario_dirs],
        time_units=time_units,
        out_path=compare_dir / "plots" / "risk_over_time.png",
    )
    _write_json(
        compare_dir / "report_metadata.json",
        {
            "package_version": __version__,
            "source": {"kind": "compare"},
            "plots": ["plots/risk_over_time.png"],
        },
    )


def regenerate_sweep_report(sweep_dir: Path) -> None:
    """Regenerate a numeric sweep plot/report metadata in place."""
    meta_path = sweep_dir / "sweep_metadata.json"
    summary_path = sweep_dir / "sweep_summary.csv"
    if not summary_path.exists():
        raise ValueError(f"Invalid sweep folder (missing sweep_summary.csv): {sweep_dir}")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    param = str(meta.get("param", "parameter"))
    raw_values = meta.get("values", [])
    summary = pd.read_csv(summary_path)
    probs = summary.get("quasi_extinction_probability")
    if probs is None:
        raise ValueError(f"sweep_summary.csv missing quasi_extinction_probability: {summary_path}")
    xs: list[float] = []
    ys: list[float] = []
    if isinstance(raw_values, list) and len(raw_values) == len(summary):
        for raw_value, y in zip(raw_values, probs.tolist(), strict=True):
            if isinstance(raw_value, (int, float)):
                xs.append(float(raw_value))
                ys.append(float(y))
    elif "value" in summary.columns:
        try:
            xs = [float(x) for x in summary["value"].tolist()]
            ys = [float(y) for y in probs.tolist()]
        except TypeError, ValueError:
            xs, ys = [], []
    if len(xs) >= 2 and len(xs) == len(summary):
        _plot_numeric_sweep(
            xs=xs,
            ys=ys,
            param=param,
            out_path=sweep_dir / "plots" / "quasi_extinction_probability_vs_param.png",
        )
    _write_json(
        sweep_dir / "report_metadata.json",
        {
            "package_version": __version__,
            "source": {"kind": "sweep"},
            "plots": ["plots/quasi_extinction_probability_vs_param.png"],
        },
    )


def regenerate_gsa_report(gsa_dir: Path) -> None:
    """Regenerate a GSA PRCC plot/report metadata in place."""
    meta_path = gsa_dir / "gsa_metadata.json"
    indices_path = gsa_dir / "gsa_indices.csv"
    if not indices_path.exists():
        raise ValueError(f"Invalid gsa folder (missing gsa_indices.csv): {gsa_dir}")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    metric = str(meta.get("metric", "")).strip()
    indices = pd.read_csv(indices_path)
    plots_dir = gsa_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(indices["parameter"].astype(str), indices["prcc"].astype(float))
    ax.set_ylabel("PRCC")
    ax.set_title(f"GSA (PRCC): {metric}" if metric else "GSA (PRCC)")
    ax.tick_params(axis="x", labelrotation=30)
    fig.tight_layout()
    fig.savefig(str(plots_dir / "prcc_bar.png"))
    plt.close(fig)
    _write_json(
        gsa_dir / "report_metadata.json",
        {
            "package_version": __version__,
            "source": {"kind": "gsa"},
            "plots": ["plots/prcc_bar.png"],
        },
    )


def build_reports(
    input_dir: str | Path,
    *,
    html_dir: str | Path | None = None,
    pdf_path: str | Path | None = None,
    overwrite: bool = True,
    no_plots: bool = False,
) -> tuple[Path | None, Path | None]:
    """Build optional HTML/PDF manager reports through the existing report pack service."""
    from .report_pack import build_html_report, build_pdf_report

    html_out: Path | None = None
    pdf_out: Path | None = None
    if html_dir is not None:
        html_out = build_html_report(
            input_dir,
            html_dir,
            overwrite=overwrite,
            no_plots=no_plots,
        )
    if pdf_path is not None:
        pdf_out = build_pdf_report(
            input_dir,
            pdf_path,
            overwrite=overwrite,
            no_plots=no_plots,
        )
    return html_out, pdf_out
