from __future__ import annotations

import json
from pathlib import Path

import yaml

from pypva.desktop_runner import DesktopRunOptions, run_desktop_job
from pypva.progress import ProgressEvent


def _write_tiny_config(path: Path) -> None:
    cfg = {
        "simulation": {
            "time_steps": 3,
            "replicates": 3,
            "q_threshold": 1,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0, 1.0],
                "male_survival": [1.0, 1.0],
                "female_fertility": [0.0, 0.0],
                "male_fertility": [0.0, 0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [2, 0],
                "initial_males": [2, 0],
                "carrying_capacity": None,
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def test_desktop_runner_writes_outputs_and_html(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_tiny_config(cfg_path)

    out_dir = tmp_path / "out"
    events: list[ProgressEvent] = []
    res = run_desktop_job(
        DesktopRunOptions(
            config_path=cfg_path,
            out_dir=out_dir,
            overwrite=False,
            workers=1,
            seed=None,
            make_plots=False,
            build_html=True,
        ),
        progress=events.append,
    )
    assert res.run_dir.exists()
    assert (res.run_dir / "run_metadata.json").exists()
    assert (res.run_dir / "summary.json").exists()
    assert (res.run_dir / "trajectories.csv").exists()
    assert (res.run_dir / "risk_by_generation.csv").exists()

    meta = json.loads((res.run_dir / "run_metadata.json").read_text(encoding="utf-8"))
    assert "output_schema_version" in meta

    assert res.html_dir is not None
    assert (res.html_dir / "index.html").exists()

    kinds = [e.kind for e in events]
    assert "simulation_start" in kinds
    assert "simulation_done" in kinds
