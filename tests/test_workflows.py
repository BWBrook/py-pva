from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from pypva.workflows import (
    build_compare_from_run_dirs,
    regenerate_compare_report,
    run_compare_workflow,
    run_gsa_workflow,
    run_sweep_workflow,
)


def _write_tiny_config(path: Path, *, seed: int) -> None:
    payload = {
        "simulation": {
            "time_steps": 4,
            "replicates": 4,
            "q_threshold": 1,
            "demo_noise": False,
            "env_noise": False,
            "seed": seed,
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
    path.write_text(yaml.safe_dump(payload, sort_keys=True), encoding="utf-8")


def test_compare_and_sweep_services_write_standard_outputs(tmp_path: Path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_tiny_config(cfg_a, seed=111)
    _write_tiny_config(cfg_b, seed=222)

    compare_out = tmp_path / "compare"
    compared = run_compare_workflow(
        cfg_paths=[cfg_a, cfg_b],
        names=["A", "A"],
        out_dir=compare_out,
        overwrite=False,
        no_plots=True,
        seed=999,
        workers=1,
        independent_seeds=False,
    )
    assert [row["scenario"] for row in compared.rows] == ["A", "A_2"]
    assert (
        json.loads((compare_out / "compare_metadata.json").read_text(encoding="utf-8"))[
            "common_base_seed"
        ]
        == 999
    )

    sweep_out = tmp_path / "sweep"
    swept = run_sweep_workflow(
        base_cfg_path=cfg_a,
        out_dir=sweep_out,
        overwrite=False,
        no_plots=True,
        seed=999,
        workers=1,
        independent_seeds=False,
        param="model.population.carrying_capacity",
        raw_values=[10, 20],
    )
    assert [row["point"] for row in swept.rows] == ["10", "20"]
    assert (sweep_out / "sweep_summary.csv").exists()


def test_gsa_service_preserves_cli_metadata_contract(tmp_path: Path) -> None:
    cfg_path = tmp_path / "base.yaml"
    _write_tiny_config(cfg_path, seed=333)
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        yaml.safe_dump(
            {
                "method": "prcc",
                "samples": 8,
                "metric": "quasi_extinction_probability",
                "parameters": [
                    {
                        "path": "model.population.carrying_capacity",
                        "dist": "uniform",
                        "low": 10,
                        "high": 20,
                        "dtype": "int",
                    },
                    {
                        "path": "simulation.time_steps",
                        "dist": "uniform",
                        "low": 2,
                        "high": 5,
                        "dtype": "int",
                    },
                ],
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "gsa"
    result = run_gsa_workflow(
        base_cfg_path=cfg_path,
        spec_path=spec_path,
        out_dir=out_dir,
        overwrite=False,
        no_plots=True,
        seed=444,
        workers=1,
        independent_seeds=False,
    )
    metadata = json.loads((out_dir / "gsa_metadata.json").read_text(encoding="utf-8"))
    assert result.out_dir == out_dir.resolve()
    assert metadata["seed_strategy"] == "cli_override"
    assert metadata["base_seed"] == 444
    assert metadata["base_config_file"] == "base.yaml"
    assert isinstance(metadata["base_config_hash"], str)
    assert not (out_dir / "plots").exists()


def test_compare_assembly_service_reuses_run_dirs_and_regenerates_report(tmp_path: Path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_tiny_config(cfg_a, seed=111)
    _write_tiny_config(cfg_b, seed=222)
    first = run_compare_workflow(
        cfg_paths=[cfg_a, cfg_b],
        names=["a", "b"],
        out_dir=tmp_path / "source_compare",
        overwrite=False,
        no_plots=True,
        seed=999,
        workers=1,
        independent_seeds=False,
    )
    source = tmp_path / "source_compare" / "scenarios"
    assembled = tmp_path / "assembled_compare"
    build_compare_from_run_dirs(
        run_dirs={name: source / name for name in ["a", "b"]},
        config_files={"a": "a.yaml", "b": "b.yaml"},
        compare_dir=assembled,
        overwrite=False,
        no_plots=True,
        independent_seeds=False,
    )
    regenerate_compare_report(assembled)
    assert (assembled / "report_metadata.json").exists()
    assert (assembled / "plots" / "risk_over_time.png").exists()
    assert len(first.rows) == 2


def test_sweep_service_rejects_empty_values_before_writing_outputs(tmp_path: Path) -> None:
    cfg_path = tmp_path / "base.yaml"
    _write_tiny_config(cfg_path, seed=111)

    with pytest.raises(ValueError, match="Sweep values must not be empty"):
        run_sweep_workflow(
            base_cfg_path=cfg_path,
            out_dir=tmp_path / "sweep",
            overwrite=False,
            no_plots=True,
            seed=999,
            workers=1,
            independent_seeds=False,
            param="model.population.carrying_capacity",
            raw_values=[],
        )


def test_compare_assembly_service_preserves_duplicate_scenario_ids(tmp_path: Path) -> None:
    cfg_path = tmp_path / "base.yaml"
    _write_tiny_config(cfg_path, seed=111)
    source = tmp_path / "source_compare"
    run_compare_workflow(
        cfg_paths=[cfg_path],
        names=["base"],
        out_dir=source,
        overwrite=False,
        no_plots=True,
        seed=999,
        workers=1,
        independent_seeds=False,
    )

    assembled = tmp_path / "assembled_compare"
    result = build_compare_from_run_dirs(
        run_dirs=[
            ("base", source / "scenarios" / "base"),
            ("base", source / "scenarios" / "base"),
        ],
        config_files={"base": "base.yaml"},
        compare_dir=assembled,
        overwrite=False,
        no_plots=True,
        independent_seeds=False,
    )

    assert [row["scenario"] for row in result.rows] == ["base", "base"]
    summary = json.loads((assembled / "comparison_summary.json").read_text(encoding="utf-8"))
    assert [row["scenario"] for row in summary] == ["base", "base"]
