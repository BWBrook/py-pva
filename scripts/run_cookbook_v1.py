from __future__ import annotations

import argparse
from pathlib import Path

from pypva import cli


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate the canonical artefacts used by the practitioner cookbook v1 "
            "(docs/cookbook/)."
        )
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/cookbook_v1"),
        help="Output folder for cookbook artefacts.",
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

    # --- 01: quickstart run ---
    run_dir = out_root / "01_quickstart_run"
    cli.main(
        [
            "run",
            "examples/cookbook/baseline_single.yaml",
            "--out",
            str(run_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # Reports (manager workflow demo)
    pdf_path = out_root / "01_quickstart_report.pdf"
    cli.main(["pdf", str(run_dir), "--out", str(pdf_path), *overwrite_flag, *plots_flag])
    html_dir = out_root / "01_quickstart_report_html"
    cli.main(["html", str(run_dir), "--out", str(html_dir), *overwrite_flag, *plots_flag])

    # --- 03: scenario comparison ---
    compare_dir = out_root / "03_compare"
    cli.main(
        [
            "compare",
            "examples/cookbook/baseline_single.yaml",
            "examples/cookbook/intervention_high_k.yaml",
            "--names",
            "baseline",
            "higher_K",
            "--out",
            str(compare_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    compare_pdf = out_root / "03_compare_report.pdf"
    cli.main(["pdf", str(compare_dir), "--out", str(compare_pdf), *overwrite_flag, *plots_flag])
    compare_html = out_root / "03_compare_report_html"
    cli.main(["html", str(compare_dir), "--out", str(compare_html), *overwrite_flag, *plots_flag])

    # --- 04: sweep ---
    sweep_dir = out_root / "04_sweep_k"
    cli.main(
        [
            "sweep",
            "examples/cookbook/baseline_single.yaml",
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
            str(sweep_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 05: uncertainty vs variability ---
    uv_dir = out_root / "05_uncertainty_vs_variability"
    cli.main(
        [
            "compare",
            "examples/cookbook/process_noise.yaml",
            "examples/cookbook/parameter_uncertainty.yaml",
            "--names",
            "process_noise",
            "parameter_uncertainty",
            "--out",
            str(uv_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 06: metapop with dispersal ---
    metapop_dir = out_root / "06_metapop_with_dispersal"
    cli.main(
        [
            "run",
            "examples/cookbook/metapop_with_dispersal.yaml",
            "--out",
            str(metapop_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 07: synchrony ---
    sync_dir = out_root / "07_synchrony"
    cli.main(
        [
            "run",
            "examples/cookbook/metapop_synchrony.yaml",
            "--out",
            str(sync_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 08: harvest ---
    harvest_dir = out_root / "08_harvest"
    cli.main(
        [
            "run",
            "examples/cookbook/harvest_quota.yaml",
            "--out",
            str(harvest_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 09: supplementation ---
    supp_dir = out_root / "09_supplementation"
    cli.main(
        [
            "run",
            "examples/cookbook/supplementation_scheduled.yaml",
            "--out",
            str(supp_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 10: Allee effects ---
    allee_dir = out_root / "10_allee"
    cli.main(
        [
            "compare",
            "examples/cookbook/allee_off.yaml",
            "examples/cookbook/allee_on.yaml",
            "--names",
            "allee_off",
            "allee_on",
            "--out",
            str(allee_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    # --- 11: genetics toggle ---
    gen_dir = out_root / "11_genetics"
    cli.main(
        [
            "compare",
            "examples/cookbook/genetics_off.yaml",
            "examples/cookbook/genetics_on.yaml",
            "--names",
            "genetics_off",
            "genetics_on",
            "--out",
            str(gen_dir),
            "--workers",
            str(int(args.workers)),
            *overwrite_flag,
            *plots_flag,
        ]
    )

    print(f"[cookbook_v1] done: {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
