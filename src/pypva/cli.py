from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
from pathlib import Path

import pandas as pd

from ._version import __version__
from .api import ConfigError, load_config, run, write_outputs
from .config import template_config, write_yaml
from .config_path import set_by_path
from .gsa import GSASpecError, load_gsa_spec, run_gsa, write_gsa_outputs
from .io.read import read_run_outputs
from .metrics import risk_by_generation_from_result
from .quasi_extinction import quasi_extinction_from_summary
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
        help="Regenerate plots from an existing run output folder (no re-simulation).",
    )
    rep_p.add_argument("run_dir", help="Path to a run output folder (with trajectories.csv, etc).")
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
        "--independent-seeds",
        action="store_true",
        help=(
            "Use an independent per-sample simulation seed schedule instead of "
            "common random numbers."
        ),
    )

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
            result = run(cfg, seed=args.seed)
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
                result = run(cfg, seed=seed_override)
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
                result = run(cfg, seed=sweep_seed_override)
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
            for name in [
                "config.normalized.yaml",
                "run_metadata.json",
                "summary.json",
                "trajectories.csv",
                "risk_by_generation.csv",
            ]:
                src = run_dir / name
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
