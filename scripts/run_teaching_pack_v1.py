from __future__ import annotations

import argparse
from pathlib import Path

from pypva import cli


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate the canonical artefacts used by the offline teaching pack v1 "
            "(docs/teaching/)."
        )
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/teaching"),
        help="Output folder for teaching artefacts.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs.")
    parser.add_argument("--no-plots", action="store_true", help="Disable plots (faster).")
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Parallel workers for replicates (deterministic).",
    )
    args = parser.parse_args(argv)

    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    overwrite_flag = ["--overwrite"] if args.overwrite else []
    plots_flag = ["--no-plots"] if args.no_plots else []

    # --- Lab 1: deterministic vs stochastic (compare) ---
    lab01_dir = out_root / "lab01_deterministic_vs_stochastic"
    cli.main(
        [
            "compare",
            "examples/teaching/lab01_deterministic.yaml",
            "examples/teaching/lab01_stochastic.yaml",
            "--names",
            "deterministic",
            "stochastic",
            "--out",
            str(lab01_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- Lab 2: sweep ---
    lab02_dir = out_root / "lab02_sweep_k"
    cli.main(
        [
            "sweep",
            "examples/teaching/lab02_sweep_base.yaml",
            "--param",
            "model.population.carrying_capacity",
            "--values",
            "200",
            "300",
            "400",
            "500",
            "--seed",
            "12345",
            "--out",
            str(lab02_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- Lab 3: metapop dispersal compare ---
    lab03_dir = out_root / "lab03_metapop_dispersal_compare"
    cli.main(
        [
            "compare",
            "examples/teaching/lab03_metapop_dispersal_off.yaml",
            "examples/teaching/lab03_metapop_dispersal_on.yaml",
            "--names",
            "no_dispersal",
            "dispersal",
            "--out",
            str(lab03_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- Lab 4: actions compare ---
    lab04_dir = out_root / "lab04_actions_compare"
    cli.main(
        [
            "compare",
            "examples/teaching/lab04_no_actions.yaml",
            "examples/teaching/lab04_harvest.yaml",
            "--names",
            "baseline",
            "harvest",
            "--out",
            str(lab04_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    print(f"[teaching_pack_v1] done: {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
