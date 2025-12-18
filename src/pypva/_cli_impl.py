"""Internal CLI implementation.

The console entrypoint is `pva` which resolves to `pypva.cli:main` (public module).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
from pathlib import Path
from typing import cast

import pandas as pd

from ._version import __version__
from .api import ConfigError, load_config, run, write_outputs
from .config import (
    CURRENT_SCHEMA_VERSION,
    MIN_SUPPORTED_SCHEMA_VERSION,
    template_config,
    write_yaml,
)
from .config_path import set_by_path
from .fit import LifeTableSpec, fit_life_table
from .gis import (
    GISInputError,
    GISRunError,
    KAggregationMode,
    ingest_ascii_grids_to_project,
)
from .gsa import GSASpecError, load_gsa_spec, run_gsa, write_gsa_outputs
from .io.read import read_run_outputs
from .mark_recapture import fit_cjs_constant, read_capture_history_csv
from .metrics import risk_by_generation_from_result
from .observation import compare_to_observed
from .output_contract import CURRENT_OUTPUT_SCHEMA_VERSION, MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION
from .progress import ProgressCallback, ProgressEvent
from .project import (
    ProjectConfigError,
    ProjectRunError,
    load_project,
    run_project,
    template_project_yaml,
    write_project,
)
from .project_output_contract import (
    CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION,
    MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION,
)
from .quasi_extinction import quasi_extinction_from_summary
from .report_pack import ReportPackError, build_html_report, build_pdf_report
from .reporting import Reporter


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pva", description="py-pva: Population Viability Analysis (PVA) CLI"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Write a template YAML config.")
    init_p.add_argument("--out", required=True, help="Path to write the template config YAML.")
    init_p.add_argument(
        "--force", action="store_true", help="Overwrite the output file if it exists."
    )

    val_p = sub.add_parser("validate", help="Validate a config file.")
    val_p.add_argument("config", help="Path to YAML config.")

    mig_p = sub.add_parser("migrate", help="Rewrite a config into the current schema.")
    mig_p.add_argument("config", help="Path to YAML config (legacy or current).")
    mig_p.add_argument("--out", required=True, help="Path to write the migrated config YAML.")
    mig_p.add_argument(
        "--force", action="store_true", help="Overwrite the output file if it exists."
    )

    run_p = sub.add_parser("run", help="Run a PVA simulation from a YAML config.")
    run_p.add_argument("config", help="Path to YAML config.")
    run_p.add_argument("--out", required=True, help="Output directory for standardized artefacts.")
    run_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    run_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    run_p.add_argument(
        "--seed", type=int, default=None, help="Override the base seed from the config."
    )
    run_p.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes for parallel replicates (default: 1).",
    )
    run_p.add_argument(
        "--progress",
        action="store_true",
        help="Print progress updates to stderr (opt-in; does not affect determinism).",
    )

    cmp_p = sub.add_parser(
        "compare",
        help="Run multiple scenarios and write a comparative report folder.",
    )
    cmp_p.add_argument("configs", nargs="+", help="One or more YAML configs (one per scenario).")
    cmp_p.add_argument("--out", required=True, help="Output directory for the comparison report.")
    cmp_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    cmp_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    cmp_p.add_argument(
        "--seed", type=int, default=None, help="Override the base seed for all scenarios."
    )
    cmp_p.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes for parallel replicates per scenario (default: 1).",
    )
    cmp_p.add_argument(
        "--progress",
        action="store_true",
        help="Print progress updates to stderr (opt-in; does not affect determinism).",
    )
    cmp_p.add_argument(
        "--independent-seeds",
        action="store_true",
        help=(
            "Use each scenario's configured seed (or generate one per scenario) instead of "
            "common random numbers."
        ),
    )
    cmp_p.add_argument(
        "--names",
        "--scenario-names",
        nargs="+",
        default=None,
        help="Optional scenario names (must match number of configs). Defaults to filenames.",
    )

    sweep_p = sub.add_parser(
        "sweep",
        help="Sweep one parameter over a grid and write a single report folder.",
    )
    sweep_p.add_argument("config", help="Path to the base YAML config.")
    sweep_p.add_argument("--out", required=True, help="Output directory for the sweep report.")
    sweep_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    sweep_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    sweep_p.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Override the base seed for all sweep points (recommended for fair comparisons).",
    )
    sweep_p.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes for parallel replicates per sweep point (default: 1).",
    )
    sweep_p.add_argument(
        "--independent-seeds",
        action="store_true",
        help="Use independent seeds per sweep point instead of common random numbers.",
    )
    sweep_p.add_argument(
        "--param",
        required=True,
        help="Dot-path to a config field (e.g., model.catastrophe.probability).",
    )
    sweep_p.add_argument(
        "--values",
        nargs="+",
        required=True,
        help="One or more YAML scalars (e.g., 0 0.1 0.2).",
    )

    rep_p = sub.add_parser(
        "report",
        help="Regenerate plots from an existing output folder (no re-simulation).",
    )
    rep_p.add_argument(
        "run_dir",
        help=(
            "Path to an existing output folder (run/compare/sweep/gsa). "
            "For run folders: must contain run_metadata.json and trajectories.csv."
        ),
    )
    rep_p.add_argument(
        "--out",
        default=None,
        help=(
            "Optional report output directory. If provided, a report folder is written there. "
            "If omitted, plots are written into <run_dir>/plots."
        ),
    )
    rep_p.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow writing into a non-empty output directory when using --out.",
    )

    pdf_p = sub.add_parser(
        "pdf",
        help="Build a single-file PDF manager report from a run or compare output folder.",
    )
    pdf_p.add_argument(
        "input_dir",
        help="Path to a run output folder (run_metadata.json, summary.json) or a compare folder.",
    )
    pdf_p.add_argument("--out", required=True, help="Path to write the PDF report.")
    pdf_p.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing output file."
    )
    pdf_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")

    html_p = sub.add_parser(
        "html",
        help="Build a shareable static HTML report folder from a run or compare output folder.",
    )
    html_p.add_argument(
        "input_dir",
        help="Path to a run output folder (run_metadata.json, summary.json) or a compare folder.",
    )
    html_p.add_argument("--out", required=True, help="Output directory for the HTML report pack.")
    html_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    html_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")

    proj_p = sub.add_parser(
        "project",
        help="(experimental) Run a multi-scenario study defined by a GUI-friendly project file.",
    )
    proj_sub = proj_p.add_subparsers(dest="project_command", required=True)

    proj_init = proj_sub.add_parser("init", help="Write a template project YAML.")
    proj_init.add_argument("--out", required=True, help="Path to write the template project YAML.")
    proj_init.add_argument(
        "--force", action="store_true", help="Overwrite the output file if it exists."
    )

    proj_val = proj_sub.add_parser("validate", help="Validate a project YAML file.")
    proj_val.add_argument("project", help="Path to project YAML.")

    proj_mig = proj_sub.add_parser(
        "migrate", help="Rewrite a project YAML into the current schema."
    )
    proj_mig.add_argument("project", help="Path to project YAML (legacy or current).")
    proj_mig.add_argument("--out", required=True, help="Path to write the migrated project YAML.")
    proj_mig.add_argument(
        "--force", action="store_true", help="Overwrite the output file if it exists."
    )

    proj_run = proj_sub.add_parser("run", help="Run a project file end-to-end.")
    proj_run.add_argument("project", help="Path to project YAML.")
    proj_run.add_argument("--out", required=True, help="Output directory for the project report.")
    proj_run.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    proj_run.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Override the base seed for all scenarios/analyses in the project.",
    )
    proj_run.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Override worker processes for simulation runs (default: project.execution.workers).",
    )
    proj_run.add_argument(
        "--progress",
        action="store_true",
        help="Print progress updates to stderr (opt-in; does not affect determinism).",
    )

    gis_p = sub.add_parser(
        "gis",
        help="(experimental) Offline GIS ingestion helpers (spike).",
    )
    gis_sub = gis_p.add_subparsers(dest="gis_command", required=True)

    gis_ascii = gis_sub.add_parser(
        "ascii",
        help="Ingest ESRI ASCII grids into patch inputs + generated metapop config/project.",
    )
    gis_ascii.add_argument(
        "--patch-id",
        required=True,
        help=(
            "Path to an ESRI ASCII grid of patch ids (positive integers; 0/negative = background)."
        ),
    )
    gis_ascii.add_argument(
        "--k",
        action="append",
        required=True,
        help="K grid spec token: <generation>:<path.asc> (repeatable; must include generation 0).",
    )
    gis_ascii.add_argument(
        "--k-aggregation",
        choices=["sum", "mean", "area_weighted"],
        default="sum",
        help=(
            "How to aggregate per-cell K values into a patch K value. "
            "sum = sum over cells (default); mean = mean over cells; "
            "area_weighted = sum(K_cell * cell_area) (treat K grid as density)."
        ),
    )
    gis_ascii.add_argument(
        "--base-config",
        required=True,
        help="Base single-pop config to copy demography/vital rates from.",
    )
    gis_ascii.add_argument("--out", required=True, help="Output directory for generated files.")
    gis_ascii.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    gis_ascii.add_argument(
        "--patch-prefix",
        default="patch_",
        help="Prefix for generated patch names (default: patch_).",
    )
    gis_ascii.add_argument(
        "--scenario-id",
        default="gis_metapop",
        help="Scenario id used in the generated project file (default: gis_metapop).",
    )
    gis_ascii.add_argument(
        "--copy-inputs",
        action="store_true",
        help="Copy input grid files into <out>/inputs for shareable bundles.",
    )

    score_p = sub.add_parser(
        "score",
        help="(experimental) Compare run outputs to an observed time series (offline utilities).",
    )
    score_p.add_argument(
        "run_dir", help="Path to a run output folder (with trajectories.csv, etc)."
    )
    score_p.add_argument(
        "--observed",
        required=True,
        help="Path to observed counts CSV (columns: generation, observed_total by default).",
    )
    score_p.add_argument("--out", required=True, help="Output directory for the score report.")
    score_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    score_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    score_p.add_argument(
        "--generation-col",
        default="generation",
        help="Column name in the observed CSV for generation/time step.",
    )
    score_p.add_argument(
        "--value-col",
        default="observed_total",
        help="Column name in the observed CSV for observed total counts.",
    )

    fit_p = sub.add_parser(
        "fit",
        help=(
            "(experimental) Fit/derive model inputs from simple practitioner data "
            "(offline utilities)."
        ),
    )
    fit_sub = fit_p.add_subparsers(dest="fit_command", required=True)

    lt_p = fit_sub.add_parser(
        "life-table",
        help="Derive age-structured vital rates from a minimal lx/mx life table.",
    )
    lt_p.add_argument("life_table", help="Path to life table YAML (lx/mx).")
    lt_p.add_argument("--out", required=True, help="Output directory for fit artefacts.")
    lt_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    lt_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")

    mr_p = fit_sub.add_parser(
        "mark-recapture",
        help=(
            "Estimate apparent survival (phi) and detection (p) from a wide-format capture "
            "history CSV using a simple grid search (constant-parameter CJS)."
        ),
    )
    mr_p.add_argument("capture_history", help="Path to a capture history CSV (wide format).")
    mr_p.add_argument("--out", required=True, help="Output directory for fit artefacts.")
    mr_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    mr_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    mr_p.add_argument(
        "--grid",
        type=int,
        default=51,
        help="Grid size per parameter (phi and p). Total evaluations = grid^2.",
    )
    mr_p.add_argument(
        "--epsilon",
        type=float,
        default=1e-3,
        help="Avoid evaluating exactly 0 or 1; values are in [epsilon, 1-epsilon].",
    )
    mr_p.add_argument(
        "--classes",
        type=int,
        default=None,
        help=(
            "Optional: if provided, also write a `derived_vital_rates.yaml` snippet with a "
            "constant survival schedule of this length."
        ),
    )

    gsa_p = sub.add_parser(
        "gsa",
        help="Global sensitivity analysis (PRCC) with Latin hypercube sampling.",
    )
    gsa_p.add_argument("config", help="Path to the base YAML config.")
    gsa_p.add_argument(
        "--spec",
        required=True,
        help="Path to a GSA spec YAML (parameters, samples).",
    )
    gsa_p.add_argument("--out", required=True, help="Output directory for the GSA report.")
    gsa_p.add_argument(
        "--overwrite", action="store_true", help="Allow writing into a non-empty output directory."
    )
    gsa_p.add_argument("--no-plots", action="store_true", help="Skip generating plots.")
    gsa_p.add_argument(
        "--seed",
        type=int,
        default=None,
        help=(
            "Override the base seed used for sampling and (by default) for simulation runs. "
            "Recommended for reproducible analyses."
        ),
    )
    gsa_p.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes for parallel replicates per run (default: 1).",
    )
    gsa_p.add_argument(
        "--independent-seeds",
        action="store_true",
        help=(
            "Use an independent per-sample simulation seed schedule instead of "
            "common random numbers."
        ),
    )

    doc_p = sub.add_parser(
        "doctor",
        help="Check environment and compatibility (offline; no simulation).",
    )
    doc_p.add_argument(
        "--config",
        default=None,
        help="Optional: validate and inspect a config YAML.",
    )
    doc_p.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Optional: inspect an existing outputs folder (run/compare/sweep/gsa/project) "
            "for output-schema compatibility."
        ),
    )

    exp_p = sub.add_parser(
        "explain",
        help="Explain a config file in plain language (offline; no simulation).",
    )
    exp_p.add_argument("config", help="Path to YAML config.")

    return parser


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def _ensure_output_dir(out_dir: Path, *, overwrite: bool) -> None:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ValueError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise ValueError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)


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


def _time_step_xlabel_from_units(units: list[str]) -> str:
    cleaned = {str(u).strip() or "time steps" for u in units}
    if len(cleaned) != 1:
        return "Time step"
    unit = next(iter(cleaned))
    if unit.lower() in {"year", "years"}:
        return "Year"
    return f"Time step ({unit})"


def _derive_uint32_seed(payload: object) -> int:
    import hashlib

    data = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    digest = hashlib.sha256(data).digest()
    return int.from_bytes(digest[:4], "big", signed=False)


def _maybe_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _make_progress_printer(*, min_steps: int = 20) -> ProgressCallback:
    """Return a progress callback suitable for CLI stderr.

    The printer is intentionally throttled to avoid excessive output for large replicate counts.
    """

    last_printed = 0

    def _prefix(ev: ProgressEvent) -> str:
        if ev.scenario is not None and str(ev.scenario).strip():
            return f"[{ev.scenario}] "
        return ""

    def cb(ev: ProgressEvent) -> None:
        nonlocal last_printed
        if ev.kind == "project_scenario_start":
            if ev.scenario is None:
                return
            total_suffix = f"/{ev.total}" if ev.total is not None else ""
            cur_label = f"{ev.current}" if ev.current is not None else "?"
            print(f"{_prefix(ev)}scenario {cur_label}{total_suffix}: start", file=sys.stderr)
            return

        if ev.kind == "project_scenario_done":
            if ev.scenario is None:
                return
            total_suffix = f"/{ev.total}" if ev.total is not None else ""
            cur_label = f"{ev.current}" if ev.current is not None else "?"
            print(f"{_prefix(ev)}scenario {cur_label}{total_suffix}: done", file=sys.stderr)
            return

        if ev.kind == "simulation_start":
            if ev.total is None:
                return
            last_printed = 0
            print(f"{_prefix(ev)}simulation: 0/{int(ev.total)} replicates", file=sys.stderr)
            return

        if ev.kind == "simulation_replicate_done":
            if ev.total is None or ev.current is None:
                return
            total_reps = int(ev.total)
            cur_reps = int(ev.current)
            step = max(1, total_reps // max(1, int(min_steps)))
            if cur_reps == total_reps or (cur_reps - last_printed) >= step:
                last_printed = cur_reps
                print(
                    f"{_prefix(ev)}simulation: {cur_reps}/{total_reps} replicates",
                    file=sys.stderr,
                )

    return cb


def _version_at_least(installed: str, minimum: str) -> bool:
    """Return True when `installed >= minimum` using best-effort parsing.

    Prefer `packaging.version` when available, but keep a tiny fallback to avoid
    hard dependency on packaging at runtime.
    """

    def _fallback_key(v: str) -> tuple[int, int, int]:
        parts = re.split(r"[.+-]", str(v).strip())
        nums: list[int] = []
        for part in parts:
            m = re.match(r"^(\d+)", part)
            if not m:
                break
            nums.append(int(m.group(1)))
            if len(nums) >= 3:
                break
        while len(nums) < 3:
            nums.append(0)
        return (nums[0], nums[1], nums[2])

    try:  # pragma: no cover
        from packaging.version import Version

        return Version(installed) >= Version(minimum)
    except Exception:
        return _fallback_key(installed) >= _fallback_key(minimum)


def _check_dependency_versions() -> tuple[bool, list[str]]:
    """Return (ok, lines) for a simple dependency+version check."""
    import platform
    from importlib import metadata

    reqs: list[tuple[str, str]] = [
        ("numpy", "2.0.0"),
        ("pandas", "2.2.2"),
        ("matplotlib", "3.9.0"),
        ("PyYAML", "6.0.1"),
    ]

    lines: list[str] = []
    ok = True

    lines.append(f"py-pva version: {__version__}")
    lines.append(f"python: {platform.python_version()}")
    lines.append(f"platform: {platform.platform()}")

    lines.append("dependencies:")
    for dist, minimum in reqs:
        try:
            installed = metadata.version(dist)
        except metadata.PackageNotFoundError:
            ok = False
            lines.append(f"  - {dist}: MISSING (required >= {minimum})")
            continue

        meets = _version_at_least(installed, minimum)
        if not meets:
            ok = False
        status = "OK" if meets else "FAIL"
        lines.append(f"  - {dist}: {installed} (required >= {minimum}) [{status}]")

    return ok, lines


def _read_output_schema_version(output_dir: Path) -> tuple[str, str, int, dict[str, object]]:
    """Return (kind, version_key, version, payload) for a supported output folder."""
    path = Path(output_dir)
    candidates: list[tuple[str, str]] = [
        ("run", "run_metadata.json"),
        ("compare", "compare_metadata.json"),
        ("sweep", "sweep_metadata.json"),
        ("gsa", "gsa_metadata.json"),
        ("project", "project_metadata.json"),
        ("gis", "gis_metadata.json"),
    ]

    for kind, filename in candidates:
        meta_path = path / filename
        if not meta_path.exists():
            continue
        try:
            payload = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{meta_path}: invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"{meta_path}: expected a JSON object")

        key = "output_schema_version"
        if kind == "project":
            key = "project_output_schema_version"
        if kind == "gis":
            key = "gis_output_schema_version"
        raw = payload.get(key, 0)
        try:
            v = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{meta_path}: {key} must be an integer") from exc
        return kind, key, v, payload

    raise ValueError(
        f"{path}: not a recognized output folder (expected one of: run_metadata.json, "
        "compare_metadata.json, sweep_metadata.json, gsa_metadata.json, project_metadata.json, "
        "gis_metadata.json)"
    )


def _parse_yaml_scalar(text: str) -> object:
    import yaml

    return yaml.safe_load(text)


def _expand_int_range_token(token: str) -> list[int] | None:
    """Expand an integer range token like '1:5' or '1:5:2' (inclusive).

    This is intentionally limited to integers to keep sweep grids deterministic and
    avoid floating-point representation surprises in configs/hashes.
    """
    m = re.fullmatch(r"(-?\d+):(-?\d+)(?::(-?\d+))?", token)
    if not m:
        return None

    start = int(m.group(1))
    stop = int(m.group(2))
    step_raw = m.group(3)
    step = (1 if stop >= start else -1) if step_raw is None else int(step_raw)

    if step == 0:
        raise ValueError("Sweep range step must be non-zero")
    if (stop - start) * step < 0:
        raise ValueError("Sweep range step has the wrong sign for start/stop")

    out: list[int] = []
    cur = start
    if step > 0:
        while cur <= stop:
            out.append(cur)
            cur += step
    else:
        while cur >= stop:
            out.append(cur)
            cur += step

    # Guardrail: avoid accidental massive expansions from a typo.
    if len(out) > 10_000:
        raise ValueError("Sweep range expands to > 10,000 values; refuse for safety")
    return out


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)

    if args.command == "init":
        out_path = Path(args.out)
        if out_path.exists() and not args.force:
            raise SystemExit(f"Refusing to overwrite existing file (use --force): {out_path}")
        cfg = template_config()
        write_yaml(cfg, out_path)
        print(str(out_path))
        return

    if args.command == "validate":
        try:
            cfg = load_config(args.config)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc
        print("OK")
        if cfg.simulation.seed is None:
            print(
                "Note: simulation.seed is null; `pva run` will generate a base seed and record it.",
                file=sys.stderr,
            )
        return

    if args.command == "doctor":
        ok, lines = _check_dependency_versions()
        for line in lines:
            print(line)

        print("")
        print(
            "config schema support: "
            f"{MIN_SUPPORTED_SCHEMA_VERSION}..{CURRENT_SCHEMA_VERSION} "
            f"(current={CURRENT_SCHEMA_VERSION})"
        )
        print(
            "output schema support: "
            f"{MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION}..{CURRENT_OUTPUT_SCHEMA_VERSION} "
            f"(current={CURRENT_OUTPUT_SCHEMA_VERSION})"
        )
        min_proj = MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION
        cur_proj = CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION
        print(f"project output schema support: {min_proj}..{cur_proj} (current={cur_proj})")

        if args.config is not None:
            cfg_path = Path(str(args.config))
            try:
                cfg = load_config(cfg_path)
            except ConfigError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc

            print("")
            print(f"config: {cfg_path}")
            print(f"  schema_version: {int(cfg.schema_version)}")
            print(f"  config_hash: {cfg.config_hash()}")
            print(f"  time_step_unit: {cfg.simulation.time_step_unit}")
            if cfg.simulation.seed is None:
                print("  seed: (none; `pva run` will generate and record one)")
            else:
                print(f"  seed: {int(cfg.simulation.seed)}")

        if args.output_dir is not None:
            out_dir = Path(str(args.output_dir))
            try:
                kind, key, v, payload = _read_output_schema_version(out_dir)
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            print("")
            print(f"output_dir: {out_dir} ({kind})")
            print(f"  {key}: {int(v)}")
            if kind == "project":
                if int(v) < MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION:
                    ok = False
                    print(
                        f"  ERROR: project_output_schema_version {v} is older than supported "
                        f"({MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION})",
                        file=sys.stderr,
                    )
                if int(v) > CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION:
                    ok = False
                    print(
                        f"  ERROR: project_output_schema_version {v} is newer than supported "
                        f"({CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION}); upgrade py-pva",
                        file=sys.stderr,
                    )
                if "output_schema_version" in payload:
                    run_schema_v = _maybe_int(payload.get("output_schema_version", 0)) or 0
                    print(f"  run_output_schema_version: {run_schema_v}")
            elif kind != "gis":
                if int(v) < MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION:
                    ok = False
                    print(
                        f"  ERROR: output_schema_version {v} is older than supported "
                        f"({MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION})",
                        file=sys.stderr,
                    )
                if int(v) > CURRENT_OUTPUT_SCHEMA_VERSION:
                    ok = False
                    print(
                        f"  ERROR: output_schema_version {v} is newer than supported "
                        f"({CURRENT_OUTPUT_SCHEMA_VERSION}); upgrade py-pva",
                        file=sys.stderr,
                    )
            if "package_version" in payload:
                print(f"  produced_by: {payload.get('package_version')}")

        if not ok:
            raise SystemExit(3)
        print("")
        print("OK")
        return

    if args.command == "explain":
        cfg_path = Path(args.config)
        try:
            cfg = load_config(cfg_path)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        print(f"config: {cfg_path}")
        print(f"schema_version: {int(cfg.schema_version)} (current={CURRENT_SCHEMA_VERSION})")
        print("")
        print("simulation:")
        print(f"  time_steps: {int(cfg.simulation.time_steps)}")
        print(f"  replicates: {int(cfg.simulation.replicates)}")
        unit = str(cfg.simulation.time_step_unit).strip() or "time steps"
        print(f"  time_step_unit: {unit}")
        if cfg.simulation.time_step_length is not None:
            print(f"  time_step_length: {float(cfg.simulation.time_step_length)}")
        if cfg.simulation.seed is None:
            print("  seed: (none; `pva run` will generate and record one)")
        else:
            print(f"  seed: {int(cfg.simulation.seed)}")
        qx = cfg.simulation.quasi_extinction
        print("  quasi_extinction:")
        print(f"    criterion: {qx.criterion}")
        print(f"    total: {qx.total}")
        print(f"    female: {qx.female}")
        print(f"    male: {qx.male}")
        print("")
        print("stochasticity:")
        print(f"  demo_noise: {bool(cfg.simulation.demo_noise)}")
        print(f"  env_noise: {bool(cfg.simulation.env_noise)}")
        print(f"  parameter_uncertainty: {bool(cfg.uncertainty.enabled)}")
        print(f"  observation_error: {bool(cfg.observation.enabled)}")
        print("")
        print("model:")
        print(f"  structure: {cfg.model.structure.kind}")
        is_metapop = cfg.model.metapopulation is not None
        print(f"  mode: {'metapopulation' if is_metapop else 'single-population'}")

        carrying_capacity: int | None = None
        density_kind = "posthoc_cap"
        allee_enabled = False
        if cfg.model.population is not None:
            carrying_capacity = cfg.model.population.carrying_capacity
            density_kind = cfg.model.population.density_dependence.kind
            allee_enabled = bool(cfg.model.population.allee.enabled)
        elif cfg.model.metapopulation is not None:
            patches = cfg.model.metapopulation.patches
            print(f"  patches: {len(patches)}")
            if len(patches) <= 10:
                print("  patch_names: " + ", ".join(p.name for p in patches))
            # For metapop runs, density mode can be patch-specific; report the set.
            kinds = sorted({p.population.density_dependence.kind for p in patches})
            density_kind = "mixed" if len(kinds) > 1 else kinds[0]
            allee_enabled = any(bool(p.population.allee.enabled) for p in patches)

        print(f"  carrying_capacity: {carrying_capacity}")
        print(f"  density_dependence.kind: {density_kind}")
        print(f"  allee.enabled: {allee_enabled}")
        print("")
        if cfg.model.actions:
            print(f"actions: {len(cfg.model.actions)}")
            for a in cfg.model.actions:
                at = getattr(a, "at_time_step", None)
                trigger = getattr(a, "trigger", None)
                schedule = ""
                if at is not None:
                    schedule = f"at_time_step={int(at)}"
                elif trigger is not None:
                    patch = getattr(trigger, "patch", None)
                    patch_str = f", patch={patch}" if patch is not None else ""
                    schedule = f"trigger: {trigger.metric} {trigger.op} {trigger.value}{patch_str}"
                else:  # pragma: no cover
                    schedule = "schedule=(invalid)"

                print(f"  - {a.id} ({a.kind}): {schedule}")
        else:
            print("actions: (none)")
        return

    if args.command == "migrate":
        out_path = Path(args.out)
        if out_path.exists() and not args.force:
            print(f"Refusing to overwrite existing file (use --force): {out_path}", file=sys.stderr)
            raise SystemExit(3)

        try:
            cfg = load_config(args.config)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        try:
            write_yaml(cfg, out_path)
        except OSError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        print(str(out_path))
        return

    if args.command == "run":
        try:
            cfg = load_config(args.config)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        if args.no_plots:
            cfg = dataclasses.replace(
                cfg, outputs=dataclasses.replace(cfg.outputs, make_plots=False)
            )

        try:
            progress = _make_progress_printer() if bool(getattr(args, "progress", False)) else None
            result = run(cfg, seed=args.seed, workers=int(args.workers), progress=progress)
            out_dir = write_outputs(
                cfg,
                result,
                args.out,
                overwrite=args.overwrite,
                make_plots=None,
            )
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        reporter = Reporter(result)
        print(reporter.summary_table().to_string(index=False))
        print(f"Wrote outputs to: {out_dir}")
        print(f"Config hash: {result.metadata.config_hash}")
        print(f"Base seed: {result.metadata.base_seed}")
        return

    if args.command == "compare":
        out_dir = Path(args.out)
        try:
            _ensure_output_dir(out_dir, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        cfg_paths = [Path(p) for p in args.configs]
        base_names = [p.stem for p in cfg_paths]
        if args.names is not None:
            if len(args.names) != len(cfg_paths):
                print(
                    "--names must have the same number of entries as configs.",
                    file=sys.stderr,
                )
                raise SystemExit(2)
            base_names = list(args.names)
        scenario_names = _unique_names([_slugify(n) for n in base_names])

        scenarios_dir = out_dir / "scenarios"
        scenarios_dir.mkdir(parents=True, exist_ok=True)

        common_seed: int | None = None
        seed_strategy = "independent"
        if not args.independent_seeds:
            if args.seed is not None:
                common_seed = int(args.seed)
                seed_strategy = "cli_override"
            else:
                loaded_seeds: list[int | None] = []
                seed_basis: list[dict[str, object]] = []
                for cfg_path in cfg_paths:
                    try:
                        cfg_tmp = load_config(cfg_path)
                    except ConfigError as exc:
                        print(f"{cfg_path}: {exc}", file=sys.stderr)
                        raise SystemExit(2) from exc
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
                    # Derive one deterministic common seed to reduce Monte Carlo noise and
                    # keep comparisons reproducible when configs disagree on seeds.
                    common_seed = _derive_uint32_seed({"command": "compare", "configs": seed_basis})
                    seed_strategy = "derived_common_seed"

        rows: list[dict[str, object]] = []
        risk_tables: dict[str, pd.DataFrame] = {}
        time_units: list[str] = []
        progress_printer = (
            _make_progress_printer() if bool(getattr(args, "progress", False)) else None
        )

        for name, cfg_path in zip(scenario_names, cfg_paths, strict=True):
            try:
                cfg = load_config(cfg_path)
            except ConfigError as exc:
                print(f"{cfg_path}: {exc}", file=sys.stderr)
                raise SystemExit(2) from exc

            if args.no_plots:
                cfg = dataclasses.replace(
                    cfg, outputs=dataclasses.replace(cfg.outputs, make_plots=False)
                )

            try:
                seed_override = args.seed if args.independent_seeds else common_seed

                def _scenario_progress(ev: ProgressEvent, scenario: str = name) -> None:
                    if progress_printer is None:
                        return
                    progress_printer(
                        ProgressEvent(
                            kind=ev.kind,
                            message=ev.message,
                            current=ev.current,
                            total=ev.total,
                            replicate=ev.replicate,
                            scenario=scenario,
                        )
                    )

                progress = _scenario_progress if progress_printer is not None else None
                result = run(cfg, seed=seed_override, workers=int(args.workers), progress=progress)
                scenario_dir = scenarios_dir / name
                write_outputs(
                    cfg,
                    result,
                    scenario_dir,
                    overwrite=args.overwrite,
                    make_plots=None,
                )
            except (OSError, ValueError) as exc:
                print(f"{name}: {exc}", file=sys.stderr)
                raise SystemExit(3) from None

            risk_tables[name] = risk_by_generation_from_result(result)
            time_units.append(str(cfg.simulation.time_step_unit))
            qx = quasi_extinction_from_summary(result.summary)
            rows.append(
                {
                    "scenario": name,
                    "config_file": cfg_path.name,
                    "scenario_dir": str(Path("scenarios") / name),
                    "config_hash": result.metadata.config_hash,
                    "base_seed": int(result.metadata.base_seed),
                    "replicates": int(result.summary.get("replicates", 0)),
                    "quasi_extinction_criterion": str(qx.criterion),
                    "quasi_extinction_total_threshold": qx.total,
                    "quasi_extinction_female_threshold": qx.female,
                    "quasi_extinction_male_threshold": qx.male,
                    "quasi_extinction_probability": float(
                        result.summary.get("quasi_extinction_probability", float("nan"))
                    ),
                    "median_time_to_quasi_extinction": float(
                        result.summary.get("median_time_to_quasi_extinction", float("nan"))
                    ),
                    "mean_time_to_quasi_extinction": float(
                        result.summary.get("mean_time_to_quasi_extinction", float("nan"))
                    ),
                }
            )

        df = pd.DataFrame(rows)

        df.to_csv(out_dir / "comparison_summary.csv", index=False, float_format="%.6f")
        _write_json(out_dir / "comparison_summary.json", rows)
        _write_json(
            out_dir / "compare_metadata.json",
            {
                "package_version": __version__,
                "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
                "seed_strategy": seed_strategy,
                "common_base_seed": common_seed,
                "scenarios": rows,
            },
        )

        if not args.no_plots:
            plots_dir = out_dir / "plots"
            plots_dir.mkdir(parents=True, exist_ok=True)
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(8, 5))
            for name in scenario_names:
                risk = risk_tables[name]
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
            fig.savefig(str(plots_dir / "risk_over_time.png"))
            plt.close(fig)

        print(df.to_string(index=False))
        print(f"Wrote comparison outputs to: {out_dir.resolve()}")
        return

    if args.command == "sweep":
        out_dir = Path(args.out)
        try:
            _ensure_output_dir(out_dir, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        try:
            base_cfg = load_config(args.config)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        if args.no_plots:
            base_cfg = dataclasses.replace(
                base_cfg,
                outputs=dataclasses.replace(base_cfg.outputs, make_plots=False),
            )

        sweep_seed_strategy = "independent"
        sweep_common_seed: int | None = None
        if not args.independent_seeds:
            if args.seed is not None:
                sweep_common_seed = int(args.seed)
                sweep_seed_strategy = "cli_override"
            elif base_cfg.simulation.seed is not None:
                sweep_common_seed = int(base_cfg.simulation.seed)
                sweep_seed_strategy = "config_seed_common"
            else:
                base_norm = dataclasses.replace(
                    base_cfg,
                    simulation=dataclasses.replace(base_cfg.simulation, seed=0),
                )
                sweep_common_seed = _derive_uint32_seed(
                    {
                        "command": "sweep",
                        "base_config": base_norm.to_dict(),
                        "param": str(args.param),
                    }
                )
                sweep_seed_strategy = "derived_common_seed"

        # Parse sweep values as YAML scalars.
        raw_values: list[object] = []
        for txt in args.values:
            try:
                expanded = _expand_int_range_token(txt)
                if expanded is not None:
                    raw_values.extend(expanded)
                else:
                    raw_values.append(_parse_yaml_scalar(txt))
            except Exception as exc:  # pragma: no cover
                raise SystemExit(f"Could not parse sweep value {txt!r}: {exc}") from exc

        # Name each sweep point deterministically.
        point_names = _unique_names([_slugify(str(v)) for v in raw_values])
        points_dir = out_dir / "points"
        points_dir.mkdir(parents=True, exist_ok=True)

        from .config import from_dict

        sweep_rows: list[dict[str, object]] = []
        for name, raw_value in zip(point_names, raw_values, strict=True):
            dct = base_cfg.to_dict()
            try:
                set_by_path(dct, str(args.param), raw_value)
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc

            cfg = from_dict(dct)
            sweep_seed_override = args.seed if args.independent_seeds else sweep_common_seed

            try:
                result = run(cfg, seed=sweep_seed_override, workers=int(args.workers))
                point_dir = points_dir / name
                write_outputs(
                    cfg,
                    result,
                    point_dir,
                    overwrite=args.overwrite,
                    make_plots=None,
                )
            except (OSError, ValueError) as exc:
                print(f"{name}: {exc}", file=sys.stderr)
                raise SystemExit(3) from None

            qx = quasi_extinction_from_summary(result.summary)
            sweep_rows.append(
                {
                    "param": str(args.param),
                    "value": raw_value,
                    "point": name,
                    "config_hash": result.metadata.config_hash,
                    "base_seed": int(result.metadata.base_seed),
                    "replicates": int(result.summary.get("replicates", 0)),
                    "quasi_extinction_criterion": str(qx.criterion),
                    "quasi_extinction_total_threshold": qx.total,
                    "quasi_extinction_female_threshold": qx.female,
                    "quasi_extinction_male_threshold": qx.male,
                    "quasi_extinction_probability": float(
                        result.summary.get("quasi_extinction_probability", float("nan"))
                    ),
                    "median_time_to_quasi_extinction": float(
                        result.summary.get("median_time_to_quasi_extinction", float("nan"))
                    ),
                    "mean_time_to_quasi_extinction": float(
                        result.summary.get("mean_time_to_quasi_extinction", float("nan"))
                    ),
                    "point_dir": str(Path("points") / name),
                }
            )

        df = pd.DataFrame(sweep_rows)
        df.to_csv(out_dir / "sweep_summary.csv", index=False, float_format="%.6f")
        _write_json(out_dir / "sweep_summary.json", sweep_rows)
        _write_json(
            out_dir / "sweep_metadata.json",
            {
                "package_version": __version__,
                "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
                "param": str(args.param),
                "values": raw_values,
                "seed_strategy": sweep_seed_strategy,
                "common_base_seed": sweep_common_seed,
                "points": sweep_rows,
            },
        )

        if not args.no_plots:
            # Plot quasi-extinction probability vs swept value when values are numeric.
            xs: list[float] = []
            ys: list[float] = []
            for raw_value, y in zip(raw_values, df["quasi_extinction_probability"], strict=True):
                if isinstance(raw_value, (int, float)):
                    xs.append(float(raw_value))
                    ys.append(float(y))

            if len(xs) == len(raw_values) and len(xs) >= 2:
                plots_dir = out_dir / "plots"
                plots_dir.mkdir(parents=True, exist_ok=True)
                import matplotlib.pyplot as plt

                fig, ax = plt.subplots(figsize=(7, 4))
                ax.plot(xs, ys, marker="o", linewidth=2)
                ax.set_xlabel(str(args.param))
                ax.set_ylabel("Quasi-extinction probability")
                ax.set_title("Sweep: quasi-extinction probability vs parameter")
                fig.tight_layout()
                fig.savefig(str(plots_dir / "quasi_extinction_probability_vs_param.png"))
                plt.close(fig)

        print(df.drop(columns=["point_dir"]).to_string(index=False))
        print(f"Wrote sweep outputs to: {out_dir.resolve()}")
        return

    if args.command == "report":
        run_dir = Path(args.run_dir)

        # Compare folders have a different output contract; support regenerating their plots too.
        if (run_dir / "compare_metadata.json").exists():
            if args.out is not None:
                raise ValueError(
                    "pva report --out is currently supported for run folders only. "
                    "For compare folders, run in-place (omit --out) or use `pva pdf`/`pva html`."
                )

            compare_dir = run_dir
            scenarios_dir = compare_dir / "scenarios"
            if not scenarios_dir.exists():
                raise ValueError(f"Invalid compare folder (missing scenarios/): {compare_dir}")

            scenario_dirs = sorted([p for p in scenarios_dir.iterdir() if p.is_dir()])
            if not scenario_dirs:
                raise ValueError(f"Invalid compare folder (no scenarios found): {compare_dir}")

            compare_risk_tables: dict[str, pd.DataFrame] = {}
            compare_time_units: list[str] = []

            for scenario_dir in scenario_dirs:
                name = scenario_dir.name
                risk_path = scenario_dir / "risk_by_generation.csv"
                if risk_path.exists():
                    risk = pd.read_csv(risk_path)
                else:
                    # Reconstruct missing derived artefacts from the per-scenario run outputs.
                    result = read_run_outputs(scenario_dir)
                    risk = risk_by_generation_from_result(result)
                    risk.to_csv(risk_path, index=False)

                compare_risk_tables[name] = risk

                summary_path = scenario_dir / "summary.json"
                if summary_path.exists():
                    try:
                        summary_payload = json.loads(summary_path.read_text(encoding="utf-8"))
                        unit = (
                            str(summary_payload.get("time_step_unit", "years")).strip() or "years"
                        )
                        compare_time_units.append(unit)
                    except json.JSONDecodeError:
                        compare_time_units.append("years")

            plots_dir = compare_dir / "plots"
            plots_dir.mkdir(parents=True, exist_ok=True)

            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(8, 5))
            for name, risk in compare_risk_tables.items():
                ax.plot(
                    risk["generation"],
                    risk["fraction_at_or_below_threshold"],
                    linewidth=2,
                    label=name,
                )

            ax.set_xlabel(_time_step_xlabel_from_units(compare_time_units))
            ax.set_ylabel("Fraction at/below threshold")
            ax.set_title("Quasi-extinction risk over time")
            ax.legend()
            fig.tight_layout()
            fig.savefig(str(plots_dir / "risk_over_time.png"))
            plt.close(fig)

            _write_json(
                compare_dir / "report_metadata.json",
                {
                    "package_version": __version__,
                    "source": {"kind": "compare"},
                    "plots": ["plots/risk_over_time.png"],
                },
            )

            print(f"Wrote report outputs to: {compare_dir.resolve()}")
            return

        if (run_dir / "sweep_metadata.json").exists():
            if args.out is not None:
                raise ValueError(
                    "pva report --out is currently supported for run folders only. "
                    "For sweep folders, run in-place (omit --out)."
                )

            sweep_dir = run_dir
            meta_path = sweep_dir / "sweep_metadata.json"
            summary_path = sweep_dir / "sweep_summary.csv"
            if not summary_path.exists():
                raise ValueError(f"Invalid sweep folder (missing sweep_summary.csv): {sweep_dir}")

            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            param = str(meta.get("param", "parameter"))
            raw_values = meta.get("values", [])
            df = pd.read_csv(summary_path)

            sweep_xs: list[float] = []
            sweep_ys: list[float] = []
            probs = df.get("quasi_extinction_probability")
            if probs is None:
                raise ValueError(
                    f"sweep_summary.csv missing quasi_extinction_probability: {summary_path}"
                )

            if isinstance(raw_values, list) and len(raw_values) == len(df):
                for raw_value, y in zip(raw_values, probs.tolist(), strict=True):
                    if isinstance(raw_value, (int, float)):
                        sweep_xs.append(float(raw_value))
                        sweep_ys.append(float(y))
            else:
                # Fallback: try using the "value" column directly.
                if "value" in df.columns:
                    try:
                        sweep_xs = [float(x) for x in df["value"].tolist()]
                        sweep_ys = [float(y) for y in probs.tolist()]
                    except (TypeError, ValueError):
                        sweep_xs = []
                        sweep_ys = []

            # Mirror sweep CLI behavior: only plot for numeric sweeps with >=2 points.
            if len(sweep_xs) >= 2 and len(sweep_xs) == len(df):
                plots_dir = sweep_dir / "plots"
                plots_dir.mkdir(parents=True, exist_ok=True)
                import matplotlib.pyplot as plt

                fig, ax = plt.subplots(figsize=(7, 4))
                ax.plot(sweep_xs, sweep_ys, marker="o", linewidth=2)
                ax.set_xlabel(param)
                ax.set_ylabel("Quasi-extinction probability")
                ax.set_title("Sweep: quasi-extinction probability vs parameter")
                fig.tight_layout()
                fig.savefig(str(plots_dir / "quasi_extinction_probability_vs_param.png"))
                plt.close(fig)

            _write_json(
                sweep_dir / "report_metadata.json",
                {
                    "package_version": __version__,
                    "source": {"kind": "sweep"},
                    "plots": ["plots/quasi_extinction_probability_vs_param.png"],
                },
            )

            print(f"Wrote report outputs to: {sweep_dir.resolve()}")
            return

        if (run_dir / "gsa_metadata.json").exists():
            if args.out is not None:
                raise ValueError(
                    "pva report --out is currently supported for run folders only. "
                    "For gsa folders, run in-place (omit --out)."
                )

            gsa_dir = run_dir
            meta_path = gsa_dir / "gsa_metadata.json"
            indices_path = gsa_dir / "gsa_indices.csv"
            if not indices_path.exists():
                raise ValueError(f"Invalid gsa folder (missing gsa_indices.csv): {gsa_dir}")

            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            metric = str(meta.get("metric", "")).strip()

            df = pd.read_csv(indices_path)
            plots_dir = gsa_dir / "plots"
            plots_dir.mkdir(parents=True, exist_ok=True)
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(8, 4))
            ax.bar(df["parameter"].astype(str), df["prcc"].astype(float))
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

            print(f"Wrote report outputs to: {gsa_dir.resolve()}")
            return

        try:
            result = read_run_outputs(run_dir)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        patch_names: list[str] = []
        if result.patch_trajectories is not None and result.patch_trajectories:
            df0 = result.patch_trajectories[0]
            gen0 = int(df0["generation"].min())
            patch_names = [str(x) for x in df0.loc[df0["generation"] == gen0, "patch"].tolist()]

        dest_dir = run_dir
        if args.out is not None:
            dest_dir = Path(args.out)
            try:
                _ensure_output_dir(dest_dir, overwrite=args.overwrite)
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            # Copy core artefacts so the report folder is self-contained.
            #
            # Note: for older output folders, some derived artefacts may be missing.
            # We regenerate them from the reconstructed `PVAResult` when needed.

            config_path = run_dir / "config.normalized.yaml"
            if config_path.exists():
                try:
                    (dest_dir / "config.normalized.yaml").write_bytes(config_path.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            meta_payload = dict(result.metadata.to_dict())
            meta_payload["output_schema_version"] = int(CURRENT_OUTPUT_SCHEMA_VERSION)
            _write_json(dest_dir / "run_metadata.json", meta_payload)

            for name in ["summary.json", "trajectories.csv"]:
                src = run_dir / name
                dst = dest_dir / name
                try:
                    dst.write_bytes(src.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            risk_src = run_dir / "risk_by_generation.csv"
            risk_dst = dest_dir / "risk_by_generation.csv"
            if risk_src.exists():
                try:
                    risk_dst.write_bytes(risk_src.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None
            else:
                try:
                    risk_by_generation_from_result(result).to_csv(risk_dst, index=False)
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            for name in [
                "observed_trajectories.csv",
                "observed_by_generation.csv",
                "observed_vs_true_by_generation.csv",
            ]:
                src = run_dir / name
                if not src.exists():
                    continue
                dst = dest_dir / name
                try:
                    dst.write_bytes(src.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            for name in [
                "genetics_trajectories.csv",
                "genetics_by_generation.csv",
            ]:
                src = run_dir / name
                if not src.exists():
                    continue
                dst = dest_dir / name
                try:
                    dst.write_bytes(src.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            for name in [
                "patch_trajectories.csv",
                "patch_risk_by_generation.csv",
                "occupancy_by_generation.csv",
                "patch_colonization_events.csv",
                "interventions_applied.csv",
                "patch_observed_trajectories.csv",
                "patch_observed_by_generation.csv",
                "patch_genetics_trajectories.csv",
                "patch_genetics_by_generation.csv",
            ]:
                src = run_dir / name
                if not src.exists():
                    continue
                dst = dest_dir / name
                try:
                    dst.write_bytes(src.read_bytes())
                except OSError as exc:
                    print(str(exc), file=sys.stderr)
                    raise SystemExit(3) from None

            plots = [
                "plots/trajectories.png",
                "plots/extinction_hist.png",
                "plots/risk_over_time.png",
            ]
            if result.observed_trajectories is not None:
                plots.append("plots/observed_vs_true.png")
            if result.genetics_trajectories is not None:
                plots.append("plots/genetics_over_time.png")
            if result.patch_trajectories is not None:
                plots.extend(
                    [
                        "plots/patch_extinction_risk_over_time.png",
                        "plots/occupancy_over_time.png",
                        "plots/patch_carrying_capacity_over_time.png",
                    ]
                )
            if result.patch_genetics_trajectories is not None:
                plots.append("plots/patch_genetics_over_time.png")
            _write_json(
                dest_dir / "report_metadata.json",
                {
                    "package_version": __version__,
                    "source": {
                        "schema_version": int(result.metadata.schema_version),
                        "config_hash": result.metadata.config_hash,
                        "base_seed": int(result.metadata.base_seed),
                    },
                    "plots": plots,
                },
            )

        plots_dir = dest_dir / "plots"
        plots_dir.mkdir(parents=True, exist_ok=True)
        reporter = Reporter(result)
        reporter.plot_trajectories(plots_dir / "trajectories.png")
        reporter.plot_extinction_hist(plots_dir / "extinction_hist.png")
        reporter.plot_risk_over_time(plots_dir / "risk_over_time.png")
        if result.observed_trajectories is not None:
            reporter.plot_observed_vs_true_over_time(plots_dir / "observed_vs_true.png")
        if result.genetics_trajectories is not None:
            reporter.plot_genetics_over_time(plots_dir / "genetics_over_time.png")
        if result.patch_trajectories is not None:
            reporter.plot_patch_extinction_risk_over_time(
                plots_dir / "patch_extinction_risk_over_time.png",
                patch_names=patch_names,
            )
            reporter.plot_occupancy_over_time(
                plots_dir / "occupancy_over_time.png",
                patch_names=patch_names,
            )
            reporter.plot_patch_carrying_capacity_over_time(
                plots_dir / "patch_carrying_capacity_over_time.png",
                patch_names=patch_names,
            )
        if result.patch_genetics_trajectories is not None:
            reporter.plot_patch_genetics_over_time(
                plots_dir / "patch_genetics_over_time.png",
                patch_names=patch_names,
            )

        print(reporter.summary_table().to_string(index=False))
        print(f"Wrote report outputs to: {dest_dir.resolve()}")
        return

    if args.command == "pdf":
        try:
            out_path = build_pdf_report(
                args.input_dir,
                args.out,
                overwrite=args.overwrite,
                no_plots=args.no_plots,
            )
        except (OSError, ValueError, ReportPackError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        print(f"Wrote PDF report to: {out_path}")
        return

    if args.command == "html":
        try:
            out_dir = build_html_report(
                args.input_dir,
                args.out,
                overwrite=args.overwrite,
                no_plots=args.no_plots,
            )
        except (OSError, ValueError, ReportPackError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        print(f"Wrote HTML report to: {out_dir}")
        return

    if args.command == "project":
        if args.project_command == "init":
            out_path = Path(args.out)
            if out_path.exists() and not args.force:
                raise SystemExit(f"Refusing to overwrite existing file (use --force): {out_path}")
            try:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(template_project_yaml(), encoding="utf-8")
            except OSError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None
            print(str(out_path))
            return

        if args.project_command == "validate":
            try:
                load_project(args.project)
            except ProjectConfigError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc
            print("OK")
            return

        if args.project_command == "migrate":
            out_path = Path(args.out)
            if out_path.exists() and not args.force:
                print(
                    f"Refusing to overwrite existing file (use --force): {out_path}",
                    file=sys.stderr,
                )
                raise SystemExit(3)

            try:
                proj = load_project(args.project)
            except ProjectConfigError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc

            try:
                write_project(proj, out_path, overwrite=True)
            except ProjectRunError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            print(str(out_path))
            return

        if args.project_command == "run":
            try:
                proj = load_project(args.project)
            except ProjectConfigError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc

            try:
                progress = (
                    _make_progress_printer() if bool(getattr(args, "progress", False)) else None
                )
                out_dir = run_project(
                    proj,
                    args.out,
                    overwrite=args.overwrite,
                    seed=args.seed,
                    workers=args.workers,
                    progress=progress,
                )
            except ProjectConfigError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc
            except ProjectRunError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            print(f"Wrote project outputs to: {out_dir.resolve()}")
            return

        raise SystemExit("Unknown project subcommand")  # pragma: no cover

    if args.command == "gis":
        if args.gis_command == "ascii":
            k_map: dict[int, str | Path] = {}
            for token in args.k:
                tok = str(token)
                if ":" not in tok:
                    print(
                        f"Invalid --k token (expected <generation>:<path.asc>): {tok!r}",
                        file=sys.stderr,
                    )
                    raise SystemExit(2)
                gen_raw, path_raw = tok.split(":", 1)
                try:
                    gen = int(gen_raw)
                except ValueError:
                    print(f"Invalid --k generation (must be int): {gen_raw!r}", file=sys.stderr)
                    raise SystemExit(2) from None
                if gen in k_map:
                    print(f"Duplicate --k generation: {gen}", file=sys.stderr)
                    raise SystemExit(2)
                k_map[int(gen)] = path_raw

            try:
                out_dir = ingest_ascii_grids_to_project(
                    patch_id_grid=args.patch_id,
                    k_grids=k_map,
                    base_config=args.base_config,
                    out_dir=args.out,
                    overwrite=args.overwrite,
                    patch_prefix=str(args.patch_prefix),
                    scenario_id=str(args.scenario_id),
                    copy_inputs=bool(args.copy_inputs),
                    k_aggregation=cast(
                        KAggregationMode,
                        {
                            "sum": "sum_over_cells",
                            "mean": "mean_over_cells",
                            "area_weighted": "area_weighted_sum",
                        }[str(getattr(args, "k_aggregation", "sum"))],
                    ),
                )
            except (GISInputError, ProjectConfigError, ConfigError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc
            except (GISRunError, ProjectRunError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            print(f"Wrote GIS outputs to: {out_dir.resolve()}")
            return

        raise SystemExit("Unknown gis subcommand")  # pragma: no cover

    if args.command == "score":
        out_dir = Path(args.out)
        try:
            _ensure_output_dir(out_dir, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        try:
            result = read_run_outputs(args.run_dir)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        try:
            obs_df = pd.read_csv(args.observed)
        except OSError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        gen_col = str(args.generation_col)
        val_col = str(args.value_col)
        missing = {gen_col, val_col} - set(obs_df.columns)
        if missing:
            missing_str = ", ".join(sorted(missing))
            print(f"Observed CSV is missing required columns: {missing_str}", file=sys.stderr)
            raise SystemExit(2)

        obs_df = obs_df[[gen_col, val_col]].rename(
            columns={gen_col: "generation", val_col: "observed_total"}
        )
        obs_df["generation"] = obs_df["generation"].astype(int)
        obs_df["observed_total"] = obs_df["observed_total"].astype(float)
        obs_df = obs_df.sort_values("generation", kind="stable").reset_index(drop=True)

        pred = risk_by_generation_from_result(result)
        merged = obs_df.merge(pred, on="generation", how="left")

        if merged["mean_total"].isna().any():
            bad = merged.loc[merged["mean_total"].isna(), "generation"].tolist()
            print(
                "Observed data includes generations outside the run horizon: "
                + ", ".join(str(int(x)) for x in bad),
                file=sys.stderr,
            )
            raise SystemExit(2)

        metrics = {
            "mean_total": compare_to_observed(
                observed=merged["observed_total"].to_numpy(dtype=float),
                predicted=merged["mean_total"].to_numpy(dtype=float),
            ),
            "median_total": compare_to_observed(
                observed=merged["observed_total"].to_numpy(dtype=float),
                predicted=merged["median_total"].to_numpy(dtype=float),
            ),
        }

        _write_json(
            out_dir / "score.json",
            {
                "package_version": __version__,
                "run": {
                    "schema_version": int(result.metadata.schema_version),
                    "config_hash": result.metadata.config_hash,
                    "base_seed": int(result.metadata.base_seed),
                },
                "observed": {
                    "rows": int(obs_df.shape[0]),
                    "generation_col": gen_col,
                    "value_col": val_col,
                },
                "metrics": metrics,
            },
        )

        obs_df.to_csv(out_dir / "observed.csv", index=False)
        merged.to_csv(out_dir / "observed_vs_simulated.csv", index=False)

        if not args.no_plots:
            plots_dir = out_dir / "plots"
            plots_dir.mkdir(parents=True, exist_ok=True)
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(8, 4))
            x = merged["generation"]
            if "q25_total" in merged.columns and "q75_total" in merged.columns:
                ax.fill_between(
                    x,
                    merged["q25_total"],
                    merged["q75_total"],
                    alpha=0.15,
                    label="Simulated q25-q75",
                )
            ax.plot(x, merged["median_total"], linewidth=2, label="Simulated median total")
            ax.scatter(x, merged["observed_total"], color="black", s=20, label="Observed")
            unit = str(result.summary.get("time_step_unit", "years")).strip() or "time steps"
            xlabel = "Year" if unit.lower() in {"year", "years"} else f"Time step ({unit})"
            ax.set_xlabel(xlabel)
            ax.set_ylabel("Total population size")
            ax.set_title("Observed vs simulated totals")
            ax.legend()
            fig.tight_layout()
            fig.savefig(plots_dir / "observed_vs_simulated.png")
            plt.close(fig)

        print(f"Wrote score outputs to: {out_dir.resolve()}")
        return

    if args.command == "fit":
        out_dir = Path(args.out)
        try:
            _ensure_output_dir(out_dir, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        if args.fit_command == "life-table":
            import yaml

            in_path = Path(args.life_table)
            try:
                raw = yaml.safe_load(in_path.read_text(encoding="utf-8")) or {}
            except OSError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None
            except yaml.YAMLError as exc:
                print(f"Invalid YAML: {in_path}", file=sys.stderr)
                raise SystemExit(2) from exc

            if not isinstance(raw, dict):
                print("Life table root must be a mapping.", file=sys.stderr)
                raise SystemExit(2)

            allowed = {"lx", "mx", "plus_group_survival", "male_birth_prop"}
            unknown = set(raw) - allowed
            if unknown:
                print(
                    f"Life table YAML has unknown keys: {', '.join(sorted(unknown))}. "
                    f"Allowed keys: {', '.join(sorted(allowed))}",
                    file=sys.stderr,
                )
                raise SystemExit(2)

            try:
                lt_spec = LifeTableSpec(
                    lx=[float(x) for x in (raw.get("lx") or [])],
                    mx=[float(x) for x in (raw.get("mx") or [])],
                    plus_group_survival=float(raw.get("plus_group_survival", 0.0)),
                    male_birth_prop=float(raw.get("male_birth_prop", 0.5)),
                )
                lt_fit = fit_life_table(lt_spec)
            except (TypeError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from None

            (out_dir / "life_table.normalized.yaml").write_text(
                yaml.safe_dump(dataclasses.asdict(lt_spec), sort_keys=True),
                encoding="utf-8",
            )
            _write_json(out_dir / "fit_summary.json", lt_fit.to_dict())
            _write_json(
                out_dir / "fit_metadata.json",
                {
                    "package_version": __version__,
                    "method": "life_table_to_age_model",
                    "input_hash": lt_fit.input_hash,
                },
            )

            derived = {
                "model": {
                    "vital_rates": {
                        "female_survival": lt_fit.female_survival,
                        "male_survival": lt_fit.male_survival,
                        "female_fertility": lt_fit.female_fertility,
                        "male_fertility": lt_fit.male_fertility,
                        "env_sd_survival": 0.0,
                        "env_sd_fertility": 0.0,
                    }
                }
            }
            (out_dir / "derived_vital_rates.yaml").write_text(
                yaml.safe_dump(derived, sort_keys=True),
                encoding="utf-8",
            )

            proj = pd.DataFrame(lt_fit.projection_matrix_female)
            proj.to_csv(out_dir / "projection_matrix_female.csv", index=False)

            if not args.no_plots:
                plots_dir = out_dir / "plots"
                plots_dir.mkdir(parents=True, exist_ok=True)
                import matplotlib.pyplot as plt

                fig, ax = plt.subplots(figsize=(8, 4))
                x = list(range(len(lt_fit.stable_age_distribution_female)))
                ax.bar(x, lt_fit.stable_age_distribution_female, color="steelblue")
                ax.set_xlabel("Age class")
                ax.set_ylabel("Stable fraction (female)")
                ax.set_title(f"Stable age distribution (lambda={lt_fit.lambda_female:.3f})")
                fig.tight_layout()
                fig.savefig(plots_dir / "stable_age_distribution_female.png")
                plt.close(fig)

            print(f"Wrote fit outputs to: {out_dir.resolve()}")
            return

        if args.fit_command == "mark-recapture":
            in_path = Path(args.capture_history)
            try:
                histories, occasions = read_capture_history_csv(in_path)
                mr_fit = fit_cjs_constant(
                    histories,
                    grid_size=int(args.grid),
                    epsilon=float(args.epsilon),
                )
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from None

            try:
                (out_dir / "capture_history.csv").write_bytes(in_path.read_bytes())
            except OSError as exc:
                print(str(exc), file=sys.stderr)
                raise SystemExit(3) from None

            _write_json(
                out_dir / "mark_recapture_fit.json",
                {
                    "package_version": __version__,
                    "method": "cjs_constant_grid",
                    "occasions": list(occasions),
                    "fit": mr_fit.to_dict(),
                },
            )

            if args.classes is not None:
                classes = int(args.classes)
                if classes <= 0:
                    print("--classes must be >= 1", file=sys.stderr)
                    raise SystemExit(2)

                import yaml

                derived = {
                    "model": {
                        "vital_rates": {
                            "female_survival": [float(mr_fit.phi)] * classes,
                            "male_survival": [float(mr_fit.phi)] * classes,
                            "female_fertility": [0.0] * classes,
                            "male_fertility": [0.0] * classes,
                            "env_sd_survival": 0.0,
                            "env_sd_fertility": 0.0,
                        }
                    }
                }
                (out_dir / "derived_vital_rates.yaml").write_text(
                    yaml.safe_dump(derived, sort_keys=True),
                    encoding="utf-8",
                )

            if not args.no_plots:
                plots_dir = out_dir / "plots"
                plots_dir.mkdir(parents=True, exist_ok=True)
                import matplotlib.pyplot as plt

                capture_rate = histories.mean(axis=0)
                fig, ax = plt.subplots(figsize=(8, 4))
                ax.plot(range(len(occasions)), capture_rate, marker="o")
                ax.set_xticks(range(len(occasions)))
                ax.set_xticklabels(occasions, rotation=45, ha="right")
                ax.set_xlabel("Occasion")
                ax.set_ylabel("Capture rate")
                ax.set_title("Capture rate by occasion")
                fig.tight_layout()
                fig.savefig(plots_dir / "capture_rate_by_occasion.png")
                plt.close(fig)

            print(f"Wrote fit outputs to: {out_dir.resolve()}")
            return

        print("Unknown fit subcommand.", file=sys.stderr)
        raise SystemExit(2)

    if args.command == "gsa":
        out_dir = Path(args.out)
        try:
            _ensure_output_dir(out_dir, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        try:
            base_cfg = load_config(args.config)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        try:
            spec = load_gsa_spec(args.spec)
        except GSASpecError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc

        spec_payload: dict[str, object] = {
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

        # Choose a deterministic base seed for the analysis.
        seed_strategy = "independent"
        base_seed: int | None = None
        if args.seed is not None:
            base_seed = int(args.seed)
            seed_strategy = "cli_override"
        elif base_cfg.simulation.seed is not None:
            base_seed = int(base_cfg.simulation.seed)
            seed_strategy = "config_seed_common"
        else:
            base_norm = dataclasses.replace(
                base_cfg, simulation=dataclasses.replace(base_cfg.simulation, seed=0)
            )
            base_seed = _derive_uint32_seed(
                {
                    "command": "gsa",
                    "base_config": base_norm.to_dict(),
                    "spec": spec_payload,
                }
            )
            seed_strategy = "derived_common_seed"

        try:
            gsa = run_gsa(
                base_cfg,
                spec,
                base_seed=int(base_seed),
                independent_seeds=bool(args.independent_seeds),
                workers=int(args.workers),
            )
        except (ConfigError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from None

        # Extend metadata with CLI-level provenance.
        gsa.metadata["seed_strategy"] = seed_strategy
        gsa.metadata["base_config_hash"] = base_cfg.config_hash()
        gsa.metadata["base_config_file"] = str(Path(args.config).name)
        gsa.metadata["spec"] = spec_payload

        try:
            gsa_out = write_gsa_outputs(
                gsa,
                out_dir,
                overwrite=args.overwrite,
                make_plots=not bool(args.no_plots),
            )
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(3) from None

        print(gsa.indices.to_string(index=False))
        print(f"Wrote GSA outputs to: {gsa_out.resolve()}")
        return

    raise SystemExit(2)
