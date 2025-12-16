from __future__ import annotations

import argparse
from pathlib import Path

from pypva import cli


def _example_configs() -> list[tuple[str, Path]]:
    return [
        ("example_params", Path("example_params.yaml")),
        ("archetype_short_lived", Path("examples/archetype_short_lived.yaml")),
        ("archetype_long_lived", Path("examples/archetype_long_lived.yaml")),
        ("stage_params", Path("examples/stage_params.yaml")),
        ("metapop_params", Path("examples/metapop_params.yaml")),
        ("actions_single", Path("examples/actions_single.yaml")),
        ("actions_metapop", Path("examples/actions_metapop.yaml")),
        ("advanced_stochasticity", Path("examples/advanced_stochasticity.yaml")),
        ("genetics_drift_single", Path("examples/genetics_drift_single.yaml")),
        ("genetics_rescue_single", Path("examples/genetics_rescue_single.yaml")),
        ("genetics_metapop_rescue", Path("examples/genetics_metapop_rescue.yaml")),
        ("observation_error_single", Path("examples/observation_error_single.yaml")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the py-pva example library end-to-end.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/example_library_run"),
        help="Output directory to write per-example run folders under.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output folders under --out.",
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Disable plots for speed/determinism checks.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Parallel workers for replicates (deterministic).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Override base seed for all examples (otherwise use per-config seed).",
    )
    args = parser.parse_args(argv)

    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    for name, cfg_path in _example_configs():
        if not cfg_path.exists():
            raise SystemExit(f"Missing example config: {cfg_path}")

        out_dir = out_root / name
        cmd = [
            "run",
            str(cfg_path),
            "--out",
            str(out_dir),
            "--workers",
            str(int(args.workers)),
        ]
        if args.overwrite:
            cmd.append("--overwrite")
        if args.no_plots:
            cmd.append("--no-plots")
        if args.seed is not None:
            cmd += ["--seed", str(int(args.seed))]

        print(f"[example_library] {name}: {cfg_path} -> {out_dir}")
        cli.main(cmd)

    print(f"[example_library] done: {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
