from __future__ import annotations

import argparse
import dataclasses
import json
import shutil
from pathlib import Path

import yaml

from pypva import cli
from pypva.config import template_config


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
        simulation=dataclasses.replace(cfg.simulation, time_steps=6, replicates=8, seed=seed),
        outputs=dataclasses.replace(cfg.outputs, make_plots=False),
    )
    path.write_text(cfg.normalized_yaml(), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a small project resume/caching demo.")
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

    inputs_dir = out_dir / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    cfg_a = inputs_dir / "a.yaml"
    cfg_b = inputs_dir / "b.yaml"
    _write_tiny_config(cfg_a, seed=111, carrying_capacity=120)
    _write_tiny_config(cfg_b, seed=222, carrying_capacity=80)

    project = {
        "project_schema_version": 1,
        "name": "WP-300 resume demo",
        "scenarios": [
            {"id": "a", "config": "a.yaml"},
            {"id": "b", "config": "b.yaml"},
        ],
        "compare": {"enabled": False},
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_path = inputs_dir / "project.yaml"
    proj_path.write_text(yaml.safe_dump(project, sort_keys=True), encoding="utf-8")

    outputs_dir = out_dir / "outputs"

    # Run twice into the same output folder. Second run should reuse scenarios.
    cli.main(
        [
            "project",
            "run",
            str(proj_path),
            "--out",
            str(outputs_dir),
            "--overwrite",
            "--seed",
            "999",
        ]
    )
    meta_first = json.loads((outputs_dir / "project_metadata.json").read_text(encoding="utf-8"))

    cli.main(
        [
            "project",
            "run",
            str(proj_path),
            "--out",
            str(outputs_dir),
            "--overwrite",
            "--seed",
            "999",
        ]
    )
    meta_second = json.loads((outputs_dir / "project_metadata.json").read_text(encoding="utf-8"))

    check = {
        "project_output_schema_version": meta_second.get("project_output_schema_version"),
        "first": meta_first.get("scenario_runs", []),
        "second": meta_second.get("scenario_runs", []),
    }
    (out_dir / "resume_check.json").write_text(
        json.dumps(check, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(f"Wrote: {out_dir}")


if __name__ == "__main__":
    main()
