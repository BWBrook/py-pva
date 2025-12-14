from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

from ._version import __version__
from .api import ConfigError, load_config, run, write_outputs
from .config import template_config, write_yaml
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

    return parser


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

    raise SystemExit(2)
