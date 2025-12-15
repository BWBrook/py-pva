from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from pypva import cli


def _write_config_with_observation(path: Path) -> None:
    cfg = {
        "simulation": {
            "time_steps": 5,
            "replicates": 3,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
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
                "initial_females": [10, 0],
                "initial_males": [10, 0],
                "carrying_capacity": None,
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"events": []},
        },
        "uncertainty": {
            "enabled": False,
            "survival_multiplier": {"dist": "fixed", "value": 1.0},
            "fertility_multiplier": {"dist": "fixed", "value": 1.0},
            "carrying_capacity_multiplier": {"dist": "fixed", "value": 1.0},
        },
        "outputs": {"make_plots": False},
        "observation": {
            "enabled": True,
            "kind": "binomial",
            "apply_to": "total",
            "detection_probability": 1.0,
            "lognormal_cv": 0.0,
        },
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def test_cli_run_writes_observation_outputs(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_config_with_observation(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    for name in [
        "observed_trajectories.csv",
        "observed_by_generation.csv",
        "observed_vs_true_by_generation.csv",
    ]:
        assert (out_dir / name).exists()

    traj = pd.read_csv(out_dir / "trajectories.csv")
    obs = pd.read_csv(out_dir / "observed_trajectories.csv")
    merged = traj.merge(obs, on=["replicate", "generation"], how="inner")
    assert not merged.empty
    assert (merged["total"] == merged["observed_total"]).all()


def test_reporter_plot_observed_vs_true(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_config_with_observation(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    # Ensure `pva report` can regenerate the observation plot.
    report_dir = tmp_path / "report"
    cli.main(["report", str(out_dir), "--out", str(report_dir), "--overwrite"])

    meta = json.loads((report_dir / "report_metadata.json").read_text(encoding="utf-8"))
    assert "plots/observed_vs_true.png" in meta["plots"]
    assert (report_dir / "plots" / "observed_vs_true.png").exists()


def test_cli_score_against_observed_csv(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_config_with_observation(cfg_path)

    run_dir = tmp_path / "run"
    cli.main(["run", str(cfg_path), "--out", str(run_dir), "--no-plots"])

    # Perfect observations that match the deterministic simulation mean.
    obs_path = tmp_path / "observed.csv"
    pd.DataFrame(
        {
            "generation": list(range(0, 6)),
            "observed_total": [20, 20, 20, 20, 20, 20],
        }
    ).to_csv(obs_path, index=False)

    out_dir = tmp_path / "score"
    cli.main(
        [
            "score",
            str(run_dir),
            "--observed",
            str(obs_path),
            "--out",
            str(out_dir),
            "--overwrite",
            "--no-plots",
        ]
    )

    payload = json.loads((out_dir / "score.json").read_text(encoding="utf-8"))
    assert payload["metrics"]["mean_total"]["rmse"] == 0.0
