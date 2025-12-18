from __future__ import annotations

import argparse
import dataclasses
import io
import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pandas as pd

from pypva import cli
from pypva._config_impl import template_config


def _capture_cli(argv: list[str]) -> tuple[str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        cli.main(argv)
    return out_buf.getvalue(), err_buf.getvalue()


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _fixtures_dir() -> Path:
    return _repo_root() / "tests" / "fixtures" / "gis"


def _write_base_config(path: Path) -> None:
    cfg = template_config()
    if cfg.model.population is None:  # pragma: no cover
        raise SystemExit("Template config unexpectedly missing model.population")

    cfg = dataclasses.replace(
        cfg,
        simulation=dataclasses.replace(
            cfg.simulation,
            time_steps=20,
            replicates=40,
            demo_noise=False,
            env_noise=False,
            seed=123,
        ),
        outputs=dataclasses.replace(cfg.outputs, make_plots=True),
        model=dataclasses.replace(
            cfg.model,
            population=dataclasses.replace(
                cfg.model.population,
                # Big enough to saturate patch Ks so the K(10) drop is visible in trajectories.
                initial_females=[100, 100, 0, 0, 0],
                initial_males=[100, 100, 0, 0, 0],
            ),
        ),
    )
    path.write_text(cfg.normalized_yaml(), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate WP-303 GIS ingestion semantics + round-trip demo artefacts."
    )
    parser.add_argument("--out", required=True, help="Output folder under artefacts/.")
    parser.add_argument(
        "--overwrite", action="store_true", help="Overwrite output folder if it exists."
    )
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    if out_dir.exists():
        if not args.overwrite:
            raise SystemExit(f"Refusing to overwrite existing folder (use --overwrite): {out_dir}")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fixtures = _fixtures_dir()
    patch_grid = fixtures / "realistic_patch_id_cellsize10.asc"
    k0 = fixtures / "realistic_k0_cellsize10.asc"
    k10 = fixtures / "realistic_k10_cellsize10.asc"

    inputs = out_dir / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    base_cfg = inputs / "base.yaml"
    _write_base_config(base_cfg)

    # --- Ingest (sum/mean/area_weighted) and compare patch K0 ---
    ingest_dirs: dict[str, Path] = {}
    for mode in ["sum", "mean", "area_weighted"]:
        ingest_out = out_dir / f"ingest_{mode}"
        ingest_dirs[mode] = ingest_out
        stdout, stderr = _capture_cli(
            [
                "gis",
                "ascii",
                "--patch-id",
                str(patch_grid),
                "--k",
                f"0:{k0}",
                "--k",
                f"10:{k10}",
                "--base-config",
                str(base_cfg),
                "--out",
                str(ingest_out),
                "--overwrite",
                "--scenario-id",
                "gis_demo",
                "--copy-inputs",
                "--k-aggregation",
                mode,
            ]
        )
        (ingest_out / "cli_stdout.txt").write_text(stdout, encoding="utf-8")
        (ingest_out / "cli_stderr.txt").write_text(stderr, encoding="utf-8")

    rows: list[dict[str, object]] = []
    df_sum = pd.read_csv(ingest_dirs["sum"] / "patches.csv")[["patch_name", "k0"]].rename(
        columns={"k0": "k0_sum"}
    )
    df_mean = pd.read_csv(ingest_dirs["mean"] / "patches.csv")[["patch_name", "k0"]].rename(
        columns={"k0": "k0_mean"}
    )
    df_area = pd.read_csv(ingest_dirs["area_weighted"] / "patches.csv")[
        ["patch_name", "k0"]
    ].rename(columns={"k0": "k0_area_weighted"})
    merged = df_sum.merge(df_mean, on="patch_name").merge(df_area, on="patch_name")
    for _, r in merged.iterrows():
        rows.append(
            {
                "patch_name": str(r["patch_name"]),
                "k0_sum": int(r["k0_sum"]),
                "k0_mean": int(r["k0_mean"]),
                "k0_area_weighted": int(r["k0_area_weighted"]),
            }
        )
    (out_dir / "k0_aggregation_comparison.json").write_text(
        json.dumps(rows, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    # --- Round-trip: ingest -> project run -> report ---
    ingest_main = ingest_dirs["sum"]
    project_path = ingest_main / "generated_project.yaml"
    project_out = out_dir / "project_run"
    stdout, stderr = _capture_cli(
        [
            "project",
            "run",
            str(project_path),
            "--out",
            str(project_out),
            "--overwrite",
            "--seed",
            "999",
            "--progress",
        ]
    )
    (out_dir / "project_run_stdout.txt").write_text(stdout, encoding="utf-8")
    (out_dir / "project_run_stderr.txt").write_text(stderr, encoding="utf-8")

    run_dir = project_out / "scenarios" / "gis_demo"
    report_out = out_dir / "scenario_report"
    stdout, stderr = _capture_cli(["report", str(run_dir), "--out", str(report_out), "--overwrite"])
    (out_dir / "report_stdout.txt").write_text(stdout, encoding="utf-8")
    (out_dir / "report_stderr.txt").write_text(stderr, encoding="utf-8")

    paths = {
        "fixtures": {
            "patch_id": str(patch_grid),
            "k0": str(k0),
            "k10": str(k10),
        },
        "ingest_sum": str(ingest_dirs["sum"]),
        "project_out": str(project_out),
        "scenario_run_dir": str(run_dir),
        "scenario_report_dir": str(report_out),
    }
    (out_dir / "paths.json").write_text(
        json.dumps(paths, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(f"Wrote: {out_dir}")


if __name__ == "__main__":
    main()
