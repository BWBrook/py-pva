from __future__ import annotations

import argparse
import dataclasses
import io
import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

from pypva import cli
from pypva.config import template_config
from pypva.desktop_runner import DesktopRunOptions, run_desktop_job
from pypva.progress import ProgressEvent


def _write_tiny_config(path: Path, *, seed: int, carrying_capacity: int | None) -> None:
    cfg = template_config()
    if cfg.model.population is not None:
        cfg = dataclasses.replace(
            cfg,
            model=dataclasses.replace(
                cfg.model,
                population=dataclasses.replace(
                    cfg.model.population, carrying_capacity=carrying_capacity
                ),
            ),
        )
    cfg = dataclasses.replace(
        cfg,
        simulation=dataclasses.replace(
            cfg.simulation,
            time_steps=10,
            replicates=25,
            seed=seed,
            demo_noise=False,
            env_noise=False,
        ),
        outputs=dataclasses.replace(cfg.outputs, make_plots=False),
    )
    path.write_text(cfg.normalized_yaml(), encoding="utf-8")


def _capture_cli(argv: list[str]) -> tuple[str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        cli.main(argv)
    return out_buf.getvalue(), err_buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate progress/event streaming demo artefacts."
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

    inputs = out_dir / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    cfg_a = inputs / "a.yaml"
    cfg_b = inputs / "b.yaml"
    _write_tiny_config(cfg_a, seed=111, carrying_capacity=120)
    _write_tiny_config(cfg_b, seed=222, carrying_capacity=80)

    # --- CLI: run with --progress ---
    run_out = out_dir / "cli_run"
    stdout, stderr = _capture_cli(
        ["run", str(cfg_a), "--out", str(run_out), "--overwrite", "--no-plots", "--progress"]
    )
    (out_dir / "cli_run_stdout.txt").write_text(stdout, encoding="utf-8")
    (out_dir / "cli_run_stderr.txt").write_text(stderr, encoding="utf-8")

    # --- CLI: project run with --progress ---
    project = {
        "project_schema_version": 1,
        "name": "WP-301 progress demo",
        "scenarios": [
            {"id": "a", "config": "a.yaml"},
            {"id": "b", "config": "b.yaml"},
        ],
        "compare": {"enabled": False},
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_path = inputs / "project.yaml"
    proj_path.write_text(yaml.safe_dump(project, sort_keys=True), encoding="utf-8")

    proj_out = out_dir / "cli_project"
    stdout, stderr = _capture_cli(
        [
            "project",
            "run",
            str(proj_path),
            "--out",
            str(proj_out),
            "--overwrite",
            "--seed",
            "999",
            "--progress",
        ]
    )
    (out_dir / "cli_project_stdout.txt").write_text(stdout, encoding="utf-8")
    (out_dir / "cli_project_stderr.txt").write_text(stderr, encoding="utf-8")

    # --- Desktop runner: capture structured progress events (no GUI) ---
    desktop_out = out_dir / "desktop_run"
    events: list[ProgressEvent] = []
    run_desktop_job(
        DesktopRunOptions(
            config_path=cfg_a,
            out_dir=desktop_out,
            overwrite=True,
            workers=1,
            seed=999,
            make_plots=False,
            build_html=False,
        ),
        progress=events.append,
    )
    (out_dir / "desktop_progress_events.json").write_text(
        json.dumps([dataclasses.asdict(e) for e in events], indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote: {out_dir}")


if __name__ == "__main__":
    main()
