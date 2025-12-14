from __future__ import annotations

import json
from pathlib import Path

import yaml

from pypva import cli
from pypva.config import load_config


def _write_small_config(path: Path) -> None:
    cfg = {
        "simulation": {
            "time_steps": 10,
            "replicates": 5,
            "q_threshold": 5,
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
                "initial_females": [10, 0],
                "initial_males": [10, 0],
                "carrying_capacity": None,
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def test_cli_init_validate_run(tmp_path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    cli.main(["init", "--out", str(cfg_path)])
    assert cfg_path.exists()

    # Make it small and fast for the run.
    _write_small_config(cfg_path)

    cli.main(["validate", str(cfg_path)])
    captured = capsys.readouterr()
    assert "OK" in captured.out

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])
    assert (out_dir / "config.normalized.yaml").exists()
    assert (out_dir / "run_metadata.json").exists()
    assert (out_dir / "summary.json").exists()
    assert (out_dir / "trajectories.csv").exists()
    assert not (out_dir / "plots").exists()

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    for key in [
        "package_version",
        "config_hash",
        "base_seed",
        "replicate_seeds",
        "python_version",
        "platform",
    ]:
        assert key in meta


def test_reproducible_outputs(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"

    # Two separate runs with the same config+seed should produce identical numeric outputs.
    cli.main(["run", str(cfg_path), "--out", str(out_a), "--no-plots"])
    cli.main(["run", str(cfg_path), "--out", str(out_b), "--no-plots"])

    for filename in [
        "config.normalized.yaml",
        "run_metadata.json",
        "summary.json",
        "trajectories.csv",
    ]:
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()


def test_seed_override_is_reflected_in_exported_config(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots", "--seed", "999"])

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    assert meta["base_seed"] == 999

    normalized_cfg = load_config(out_dir / "config.normalized.yaml")
    assert normalized_cfg.simulation.seed == 999
    assert normalized_cfg.config_hash() == meta["config_hash"]


def test_cli_requires_overwrite_for_non_empty_output_dir(tmp_path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])
    capsys.readouterr()

    try:
        cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])
        raise AssertionError("Expected SystemExit")
    except SystemExit as exc:
        assert exc.code == 3

    captured = capsys.readouterr()
    assert "use --overwrite" in captured.err
