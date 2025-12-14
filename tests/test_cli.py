from __future__ import annotations

import dataclasses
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
    assert (out_dir / "risk_by_generation.csv").exists()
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
        "risk_by_generation.csv",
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


def test_risk_by_generation_output_deterministic(tmp_path) -> None:
    import csv

    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    # Make it deterministic and constant so the risk-over-time table is easy to verify.
    loaded = load_config(cfg_path)
    loaded = dataclasses.replace(
        loaded,
        simulation=dataclasses.replace(
            loaded.simulation, time_steps=2, replicates=3, demo_noise=False, env_noise=False
        ),
        model=dataclasses.replace(
            loaded.model,
            vital_rates=dataclasses.replace(
                loaded.model.vital_rates,
                female_survival=[1.0, 1.0],
                male_survival=[1.0, 1.0],
                female_fertility=[0.0, 0.0],
                male_fertility=[0.0, 0.0],
                env_sd_survival=0.0,
                env_sd_fertility=0.0,
            ),
        ),
    )
    cfg_path.write_text(loaded.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    risk_path = out_dir / "risk_by_generation.csv"
    assert risk_path.exists()

    with risk_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert [int(r["generation"]) for r in rows] == [0, 1, 2]
    for r in rows:
        assert int(r["replicates"]) == 3
        assert float(r["fraction_at_or_below_threshold"]) == 0.0
        assert float(r["mean_total"]) == 20.0
        assert float(r["median_total"]) == 20.0
        for k in ["q05_total", "q25_total", "q75_total", "q95_total"]:
            assert float(r[k]) == 20.0


def test_cli_compare_creates_comparison_report(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_small_config(cfg_a)
    _write_small_config(cfg_b)

    # Make scenario B have a different threshold so the risk curves differ.
    loaded_b = load_config(cfg_b)
    loaded_b = dataclasses.replace(
        loaded_b, simulation=dataclasses.replace(loaded_b.simulation, q_threshold=25)
    )
    cfg_b.write_text(loaded_b.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "compare_out"
    cli.main(["compare", str(cfg_a), str(cfg_b), "--out", str(out_dir)])

    assert (out_dir / "comparison_summary.csv").exists()
    assert (out_dir / "comparison_summary.json").exists()
    assert (out_dir / "compare_metadata.json").exists()
    assert (out_dir / "plots" / "risk_over_time.png").exists()

    scenarios_dir = out_dir / "scenarios"
    assert (scenarios_dir / "a" / "summary.json").exists()
    assert (scenarios_dir / "a" / "risk_by_generation.csv").exists()
    assert (scenarios_dir / "b" / "summary.json").exists()
    assert (scenarios_dir / "b" / "risk_by_generation.csv").exists()


def test_cli_compare_requires_overwrite_for_non_empty_output_dir(tmp_path, capsys) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_small_config(cfg_a)
    _write_small_config(cfg_b)

    out_dir = tmp_path / "compare_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "sentinel.txt").write_text("hello", encoding="utf-8")

    try:
        cli.main(["compare", str(cfg_a), str(cfg_b), "--out", str(out_dir)])
        raise AssertionError("Expected SystemExit")
    except SystemExit as exc:
        assert exc.code == 3

    captured = capsys.readouterr()
    assert "use --overwrite" in captured.err
