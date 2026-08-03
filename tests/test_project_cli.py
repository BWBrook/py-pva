from __future__ import annotations

import json
import time
from pathlib import Path

import yaml

from pypva import cli


def _write_tiny_config(path: Path, *, seed: int) -> None:
    cfg = {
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
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def test_project_cli_migrate_adds_schema_version(tmp_path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_tiny_config(cfg_path, seed=123)

    proj_v0 = {
        "name": "toy project",
        "scenarios": [{"id": "baseline", "config": "config.yaml"}],
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_in = tmp_path / "project_v0.yaml"
    proj_in.write_text(yaml.safe_dump(proj_v0, sort_keys=True), encoding="utf-8")

    proj_out = tmp_path / "project_v1.yaml"
    cli.main(["project", "migrate", str(proj_in), "--out", str(proj_out)])
    captured = capsys.readouterr()
    assert str(proj_out) in captured.out

    raw = yaml.safe_load(proj_out.read_text(encoding="utf-8"))
    assert int(raw["project_schema_version"]) == 1
    assert raw["name"] == "toy project"


def test_project_cli_validate_and_run(tmp_path, capsys) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_tiny_config(cfg_a, seed=111)
    _write_tiny_config(cfg_b, seed=222)

    gsa_spec = {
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
                "path": "model.vital_rates.env_sd_survival",
                "dist": "uniform",
                "low": 0.0,
                "high": 0.1,
                "dtype": "float",
            },
            {
                "path": "model.vital_rates.env_sd_fertility",
                "dist": "uniform",
                "low": 0.0,
                "high": 0.1,
                "dtype": "float",
            },
        ],
    }
    spec_path = tmp_path / "gsa_spec.yaml"
    spec_path.write_text(yaml.safe_dump(gsa_spec, sort_keys=True), encoding="utf-8")

    project = {
        "project_schema_version": 1,
        "name": "toy project",
        "scenarios": [
            {"id": "a", "config": "a.yaml"},
            {"id": "b", "config": "b.yaml"},
        ],
        "sweeps": [
            {
                "id": "cap_sweep",
                "base_scenario": "a",
                "param": "model.population.carrying_capacity",
                "values": [None, 25],
                "seed": None,
                "independent_seeds": False,
            }
        ],
        "gsa": [
            {
                "id": "toy_gsa",
                "base_scenario": "a",
                "spec": "gsa_spec.yaml",
                "seed": None,
                "independent_seeds": False,
            }
        ],
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_path = tmp_path / "project.yaml"
    proj_path.write_text(yaml.safe_dump(project, sort_keys=True), encoding="utf-8")

    cli.main(["project", "validate", str(proj_path)])
    captured = capsys.readouterr()
    assert "OK" in captured.out

    out_dir = tmp_path / "out"
    cli.main(
        [
            "project",
            "run",
            str(proj_path),
            "--out",
            str(out_dir),
            "--overwrite",
            "--seed",
            "999",
        ]
    )
    assert (out_dir / "project_metadata.json").exists()
    assert (out_dir / "project.normalized.yaml").exists()
    assert (out_dir / "project_scenarios.json").exists()

    for sid in ["a", "b"]:
        run_dir = out_dir / "scenarios" / sid
        assert (run_dir / "run_metadata.json").exists()
        meta = json.loads((run_dir / "run_metadata.json").read_text(encoding="utf-8"))
        assert int(meta["base_seed"]) == 999
        assert not (run_dir / "plots").exists()
        assert not (run_dir / "report_html").exists()

    compare_dir = out_dir / "compare"
    assert (compare_dir / "compare_metadata.json").exists()
    assert (compare_dir / "comparison_summary.csv").exists()

    sweep_dir = out_dir / "sweeps" / "cap_sweep"
    assert (sweep_dir / "sweep_summary.csv").exists()
    assert (sweep_dir / "sweep_metadata.json").exists()

    gsa_dir = out_dir / "gsa" / "toy_gsa"
    assert (gsa_dir / "gsa_samples.csv").exists()
    assert (gsa_dir / "gsa_indices.csv").exists()
    assert (gsa_dir / "gsa_metadata.json").exists()


def test_project_cli_run_reuses_scenarios_when_unchanged(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_tiny_config(cfg_a, seed=111)
    _write_tiny_config(cfg_b, seed=222)

    project = {
        "project_schema_version": 1,
        "name": "toy project",
        "scenarios": [
            {"id": "a", "config": "a.yaml"},
            {"id": "b", "config": "b.yaml"},
        ],
        "compare": {"enabled": False},
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_path = tmp_path / "project.yaml"
    proj_path.write_text(yaml.safe_dump(project, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "out"
    cli.main(
        ["project", "run", str(proj_path), "--out", str(out_dir), "--overwrite", "--seed", "999"]
    )

    meta1 = json.loads((out_dir / "project_metadata.json").read_text(encoding="utf-8"))
    assert int(meta1["project_output_schema_version"]) >= 1
    runs1 = {row["scenario"]: row for row in meta1.get("scenario_runs", [])}
    assert runs1["a"]["reused"] is False
    assert runs1["b"]["reused"] is False

    run_meta_path = out_dir / "scenarios" / "a" / "run_metadata.json"
    mtime_ns_before = run_meta_path.stat().st_mtime_ns

    # Re-run into the same output folder; scenario runs should be reused and not re-written.
    time.sleep(0.01)
    cli.main(
        ["project", "run", str(proj_path), "--out", str(out_dir), "--overwrite", "--seed", "999"]
    )

    meta2 = json.loads((out_dir / "project_metadata.json").read_text(encoding="utf-8"))
    runs2 = {row["scenario"]: row for row in meta2.get("scenario_runs", [])}
    assert runs2["a"]["reused"] is True
    assert runs2["b"]["reused"] is True

    mtime_ns_after = run_meta_path.stat().st_mtime_ns
    assert mtime_ns_after == mtime_ns_before


def test_project_cli_progress_prints_to_stderr(tmp_path, capsys) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_tiny_config(cfg_a, seed=111)
    _write_tiny_config(cfg_b, seed=222)

    project = {
        "project_schema_version": 1,
        "name": "toy project",
        "scenarios": [
            {"id": "a", "config": "a.yaml"},
            {"id": "b", "config": "b.yaml"},
        ],
        "compare": {"enabled": False},
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    proj_path = tmp_path / "project.yaml"
    proj_path.write_text(yaml.safe_dump(project, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "out"
    cli.main(
        [
            "project",
            "run",
            str(proj_path),
            "--out",
            str(out_dir),
            "--overwrite",
            "--seed",
            "999",
            "--progress",
        ]
    )
    captured = capsys.readouterr()
    assert "scenario 1/2: start" in captured.err


def test_project_workflows_do_not_reenter_cli_main(tmp_path, monkeypatch) -> None:
    """Project orchestration must execute study services directly."""
    cfg_path = tmp_path / "base.yaml"
    _write_tiny_config(cfg_path, seed=222)
    spec_path = tmp_path / "gsa_spec.yaml"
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
                        "path": "model.vital_rates.env_sd_survival",
                        "dist": "uniform",
                        "low": 0.0,
                        "high": 0.1,
                        "dtype": "float",
                    },
                ],
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    project_payload = {
        "project_schema_version": 1,
        "name": "service boundary project",
        "scenarios": [{"id": "base", "config": "base.yaml"}],
        "compare": {"enabled": False},
        "sweeps": [
            {
                "id": "cap_sweep",
                "base_scenario": "base",
                "param": "model.population.carrying_capacity",
                "values": [10, 20],
            }
        ],
        "gsa": [
            {
                "id": "toy_gsa",
                "base_scenario": "base",
                "spec": "gsa_spec.yaml",
            }
        ],
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    project_path = tmp_path / "project.yaml"
    project_path.write_text(yaml.safe_dump(project_payload, sort_keys=True), encoding="utf-8")

    def fail_cli_reentry(*_args, **_kwargs):
        raise AssertionError("project workflow re-entered pypva.cli.main")

    monkeypatch.setattr(cli, "main", fail_cli_reentry)

    from pypva.project import load_project, run_project

    out_dir = tmp_path / "project_out"
    run_project(
        load_project(project_path),
        out_dir,
        overwrite=False,
        seed=None,
        workers=1,
    )

    assert (out_dir / "sweeps" / "cap_sweep" / "sweep_summary.csv").exists()
    assert (out_dir / "gsa" / "toy_gsa" / "gsa_indices.csv").exists()


def test_project_compare_preserves_duplicate_scenario_ids(tmp_path) -> None:
    cfg_path = tmp_path / "base.yaml"
    _write_tiny_config(cfg_path, seed=222)
    project_payload = {
        "project_schema_version": 1,
        "name": "duplicate compare project",
        "scenarios": [{"id": "base", "config": "base.yaml"}],
        "compare": {"enabled": True, "scenarios": ["base", "base"]},
        "reporting": {"build_html": False, "build_pdf": False, "no_plots": True},
    }
    project_path = tmp_path / "project.yaml"
    project_path.write_text(yaml.safe_dump(project_payload, sort_keys=True), encoding="utf-8")

    from pypva.project import load_project, run_project

    out_dir = tmp_path / "project_out"
    run_project(
        load_project(project_path),
        out_dir,
        overwrite=False,
        seed=None,
        workers=1,
    )

    rows = json.loads((out_dir / "compare" / "comparison_summary.json").read_text(encoding="utf-8"))
    assert [row["scenario"] for row in rows] == ["base", "base"]
