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
from .metrics import risk_by_generation_from_result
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
        "--names",
        "--scenario-names",
        nargs="+",
        default=None,
        help="Optional scenario names (must match number of configs). Defaults to filenames.",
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

        rows: list[dict[str, object]] = []
        risk_tables: dict[str, pd.DataFrame] = {}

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
                result = run(cfg, seed=args.seed)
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
            rows.append(
                {
                    "scenario": name,
                    "config_file": cfg_path.name,
                    "scenario_dir": str(Path("scenarios") / name),
                    "config_hash": result.metadata.config_hash,
                    "base_seed": int(result.metadata.base_seed),
                    "replicates": int(result.summary.get("replicates", 0)),
                    "q_threshold": int(result.summary.get("q_threshold", 0)),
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
            {"package_version": __version__, "scenarios": rows},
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

            ax.set_xlabel("Generation")
            ax.set_ylabel("Fraction at/below threshold")
            ax.set_title("Quasi-extinction risk over time")
            ax.legend()
            fig.tight_layout()
            fig.savefig(str(plots_dir / "risk_over_time.png"))
            plt.close(fig)

        print(df.to_string(index=False))
        print(f"Wrote comparison outputs to: {out_dir.resolve()}")
        return

    raise SystemExit(2)
