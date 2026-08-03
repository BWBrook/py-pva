from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import yaml

from pypva import cli
from pypva.config import CURRENT_SCHEMA_VERSION, load_config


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

    normalized_raw = yaml.safe_load(
        (out_dir / "config.normalized.yaml").read_text(encoding="utf-8")
    )
    assert int(normalized_raw["schema_version"]) == CURRENT_SCHEMA_VERSION

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    for key in [
        "package_version",
        "output_schema_version",
        "config_hash",
        "base_seed",
        "replicate_seeds",
        "python_version",
        "platform",
    ]:
        assert key in meta


def test_cli_doctor_runs(tmp_path: Path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])
    capsys.readouterr()

    cli.main(
        [
            "doctor",
            "--config",
            str(cfg_path),
            "--output-dir",
            str(out_dir),
        ]
    )
    captured = capsys.readouterr()
    assert "py-pva version" in captured.out
    assert "config schema support" in captured.out
    assert "output schema support" in captured.out
    assert "config:" in captured.out
    assert "output_dir:" in captured.out
    assert captured.out.strip().endswith("OK")


def test_cli_run_progress_prints_to_stderr(tmp_path: Path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots", "--progress"])
    captured = capsys.readouterr()
    assert "simulation:" in captured.err


def test_cli_explain_prints_key_fields(tmp_path: Path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    cli.main(["explain", str(cfg_path)])
    captured = capsys.readouterr()
    assert "simulation:" in captured.out
    assert "quasi_extinction:" in captured.out
    assert "density_dependence.kind" in captured.out
    assert "actions:" in captured.out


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


def test_parallel_replicates_match_serial_bitwise(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    out_serial = tmp_path / "out_serial"
    out_parallel = tmp_path / "out_parallel"

    cli.main(["run", str(cfg_path), "--out", str(out_serial), "--no-plots", "--workers", "1"])
    cli.main(["run", str(cfg_path), "--out", str(out_parallel), "--no-plots", "--workers", "2"])

    for filename in [
        "config.normalized.yaml",
        "run_metadata.json",
        "summary.json",
        "trajectories.csv",
        "risk_by_generation.csv",
    ]:
        assert (out_serial / filename).read_bytes() == (out_parallel / filename).read_bytes()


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


def test_cli_migrate_writes_current_schema_and_preserves_hash(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    migrated = tmp_path / "migrated.yaml"
    cli.main(["migrate", str(cfg_path), "--out", str(migrated)])
    assert migrated.exists()

    migrated_raw = yaml.safe_load(migrated.read_text(encoding="utf-8"))
    assert int(migrated_raw["schema_version"]) == CURRENT_SCHEMA_VERSION

    cfg_a = load_config(cfg_path)
    cfg_b = load_config(migrated)
    assert cfg_a.config_hash() == cfg_b.config_hash()


def test_cli_migrate_accepts_legacy_config(tmp_path) -> None:
    legacy_path = tmp_path / "legacy.yaml"
    legacy = {
        "years": 3,
        "n_sim": 2,
        "q_threshold": 1,
        "female_survival": [1.0, 1.0],
        "male_survival": [1.0, 1.0],
        "female_fertility": [0.0, 0.0],
        "male_fertility": [0.0, 0.0],
        "env_sd_survival": 0.0,
        "env_sd_fertility": 0.0,
        "initial_females": [10, 0],
        "initial_males": [10, 0],
        "carrying_capacity": None,
        "seed": 123,
    }
    legacy_path.write_text(yaml.safe_dump(legacy, sort_keys=True), encoding="utf-8")

    migrated = tmp_path / "migrated.yaml"
    cli.main(["migrate", str(legacy_path), "--out", str(migrated)])

    migrated_raw = yaml.safe_load(migrated.read_text(encoding="utf-8"))
    assert int(migrated_raw["schema_version"]) == CURRENT_SCHEMA_VERSION
    assert "simulation" in migrated_raw
    assert "model" in migrated_raw


def test_cli_migrate_infers_and_migrates_v1_uncertainty(tmp_path) -> None:
    cfg_path = tmp_path / "config_v1_uncertainty.yaml"
    cfg = {
        "simulation": {
            "time_steps": 1,
            "replicates": 2,
            "q_threshold": 0,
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
        "uncertainty": {
            "enabled": True,
            "sd_survival": 0.10,
            "sd_fertility": 0.20,
        },
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    loaded = load_config(cfg_path)
    assert loaded.schema_version == CURRENT_SCHEMA_VERSION
    assert loaded.uncertainty.enabled is True
    assert loaded.uncertainty.survival_multiplier.dist == "normal"
    assert loaded.uncertainty.fertility_multiplier.dist == "normal"
    assert loaded.uncertainty.survival_multiplier.sd == 0.10
    assert loaded.uncertainty.fertility_multiplier.sd == 0.20

    migrated = tmp_path / "migrated.yaml"
    cli.main(["migrate", str(cfg_path), "--out", str(migrated)])

    migrated_raw = yaml.safe_load(migrated.read_text(encoding="utf-8"))
    assert int(migrated_raw["schema_version"]) == CURRENT_SCHEMA_VERSION
    unc = migrated_raw["uncertainty"]
    assert "sd_survival" not in unc
    assert "sd_fertility" not in unc
    assert unc["survival_multiplier"]["dist"] == "normal"
    assert unc["fertility_multiplier"]["dist"] == "normal"
    assert float(unc["survival_multiplier"]["sd"]) == 0.10
    assert float(unc["fertility_multiplier"]["sd"]) == 0.20


def test_cli_pdf_and_html_report_packs_for_run(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    run_dir = tmp_path / "run"
    cli.main(["run", str(cfg_path), "--out", str(run_dir), "--no-plots"])

    pdf_path = tmp_path / "report.pdf"
    cli.main(["pdf", str(run_dir), "--out", str(pdf_path)])
    data = pdf_path.read_bytes()
    assert data.startswith(b"%PDF")
    assert len(data) > 1_000

    html_dir = tmp_path / "html_report"
    cli.main(["html", str(run_dir), "--out", str(html_dir)])
    assert (html_dir / "index.html").exists()
    assert (html_dir / "assets" / "style.css").exists()
    assert (html_dir / "assets" / "plots" / "trajectories.png").exists()


def test_cli_pdf_and_html_report_packs_for_compare(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    _write_small_config(cfg_a)
    raw = yaml.safe_load(cfg_a.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)

    cfg_b = tmp_path / "b.yaml"
    raw["model"]["population"]["initial_females"][0] = (
        int(raw["model"]["population"]["initial_females"][0]) + 1
    )
    cfg_b.write_text(yaml.safe_dump(raw, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "compare"
    cli.main(["compare", str(cfg_a), str(cfg_b), "--out", str(out_dir), "--no-plots"])

    pdf_path = tmp_path / "compare_report.pdf"
    cli.main(["pdf", str(out_dir), "--out", str(pdf_path)])
    data = pdf_path.read_bytes()
    assert data.startswith(b"%PDF")
    assert len(data) > 1_000

    html_dir = tmp_path / "compare_html_report"
    cli.main(["html", str(out_dir), "--out", str(html_dir)])
    assert (html_dir / "index.html").exists()


def test_rejects_newer_schema_version(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    raw["schema_version"] = CURRENT_SCHEMA_VERSION + 1
    cfg_path.write_text(yaml.safe_dump(raw, sort_keys=True), encoding="utf-8")

    try:
        cli.main(["validate", str(cfg_path)])
        raise AssertionError("Expected SystemExit")
    except SystemExit as exc:
        assert exc.code == 2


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
        loaded_b,
        simulation=dataclasses.replace(
            loaded_b.simulation,
            quasi_extinction=dataclasses.replace(loaded_b.simulation.quasi_extinction, total=25),
        ),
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


def test_cli_compare_defaults_to_common_seed(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_small_config(cfg_a)
    _write_small_config(cfg_b)

    # Ensure configs have different seeds; compare should still pick one common seed by default.
    loaded_a = load_config(cfg_a)
    loaded_a = dataclasses.replace(
        loaded_a, simulation=dataclasses.replace(loaded_a.simulation, seed=123)
    )
    cfg_a.write_text(loaded_a.normalized_yaml(), encoding="utf-8")

    loaded_b = load_config(cfg_b)
    loaded_b = dataclasses.replace(
        loaded_b, simulation=dataclasses.replace(loaded_b.simulation, seed=999)
    )
    cfg_b.write_text(loaded_b.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "compare_out"
    cli.main(["compare", str(cfg_a), str(cfg_b), "--out", str(out_dir)])

    meta = json.loads((out_dir / "compare_metadata.json").read_text(encoding="utf-8"))
    assert meta["seed_strategy"] in {"derived_common_seed", "config_seed_common", "cli_override"}
    assert isinstance(meta["common_base_seed"], int)
    common = int(meta["common_base_seed"])

    a_meta = json.loads(
        (out_dir / "scenarios" / "a" / "run_metadata.json").read_text(encoding="utf-8")
    )
    b_meta = json.loads(
        (out_dir / "scenarios" / "b" / "run_metadata.json").read_text(encoding="utf-8")
    )
    assert int(a_meta["base_seed"]) == common
    assert int(b_meta["base_seed"]) == common


def test_cli_compare_independent_seeds_uses_config_seeds(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_small_config(cfg_a)
    _write_small_config(cfg_b)

    loaded_a = load_config(cfg_a)
    loaded_a = dataclasses.replace(
        loaded_a, simulation=dataclasses.replace(loaded_a.simulation, seed=111)
    )
    cfg_a.write_text(loaded_a.normalized_yaml(), encoding="utf-8")

    loaded_b = load_config(cfg_b)
    loaded_b = dataclasses.replace(
        loaded_b, simulation=dataclasses.replace(loaded_b.simulation, seed=999)
    )
    cfg_b.write_text(loaded_b.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "compare_out"
    cli.main(
        [
            "compare",
            str(cfg_a),
            str(cfg_b),
            "--out",
            str(out_dir),
            "--independent-seeds",
            "--no-plots",
        ]
    )

    meta = json.loads((out_dir / "compare_metadata.json").read_text(encoding="utf-8"))
    assert meta["seed_strategy"] == "independent"
    assert meta["common_base_seed"] is None

    a_meta = json.loads(
        (out_dir / "scenarios" / "a" / "run_metadata.json").read_text(encoding="utf-8")
    )
    b_meta = json.loads(
        (out_dir / "scenarios" / "b" / "run_metadata.json").read_text(encoding="utf-8")
    )
    assert int(a_meta["base_seed"]) == 111
    assert int(b_meta["base_seed"]) == 999


def test_cli_report_regenerates_plots_from_run_folder(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    run_dir = tmp_path / "run_out"
    cli.main(["run", str(cfg_path), "--out", str(run_dir), "--no-plots"])
    assert not (run_dir / "plots").exists()

    cli.main(["report", str(run_dir)])
    plots_dir = run_dir / "plots"
    assert (plots_dir / "trajectories.png").exists()
    assert (plots_dir / "extinction_hist.png").exists()
    assert (plots_dir / "risk_over_time.png").exists()


def test_cli_report_regenerates_compare_plots(tmp_path) -> None:
    cfg_a = tmp_path / "a.yaml"
    cfg_b = tmp_path / "b.yaml"
    _write_small_config(cfg_a)
    raw = yaml.safe_load(cfg_a.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)

    # Make the configs differ slightly so compare produces 2 scenarios.
    raw_b = dict(raw)
    raw_b["model"]["population"]["initial_females"][0] = (
        int(raw_b["model"]["population"]["initial_females"][0]) + 1
    )
    cfg_b.write_text(yaml.safe_dump(raw_b, sort_keys=True), encoding="utf-8")

    compare_dir = tmp_path / "compare_out"
    cli.main(["compare", str(cfg_a), str(cfg_b), "--out", str(compare_dir), "--no-plots"])
    assert not (compare_dir / "plots").exists()

    cli.main(["report", str(compare_dir)])
    assert (compare_dir / "plots" / "risk_over_time.png").exists()
    assert (compare_dir / "report_metadata.json").exists()


def test_cli_report_regenerates_sweep_plots(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    # Keep it tiny; sweep runs multiple simulations.
    loaded = load_config(cfg_path)
    loaded = dataclasses.replace(
        loaded,
        simulation=dataclasses.replace(
            loaded.simulation, time_steps=1, replicates=2, demo_noise=False, env_noise=False
        ),
    )
    cfg_path.write_text(loaded.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "sweep_out"
    cli.main(
        [
            "sweep",
            str(cfg_path),
            "--out",
            str(out_dir),
            "--param",
            "simulation.quasi_extinction.total",
            "--values",
            "0:4",
            "--no-plots",
        ]
    )
    assert not (out_dir / "plots").exists()

    cli.main(["report", str(out_dir)])
    assert (out_dir / "plots" / "quasi_extinction_probability_vs_param.png").exists()
    assert (out_dir / "report_metadata.json").exists()


def test_cli_report_regenerates_gsa_plots(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg = {
        "simulation": {
            "time_steps": 1,
            "replicates": 1,
            "q_threshold": 15,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [10],
                "initial_males": [10],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    spec_path = tmp_path / "gsa_spec.yaml"
    spec = {
        "method": "prcc",
        "samples": 6,
        "metric": "quasi_extinction_probability",
        "parameters": [
            {
                "path": "model.vital_rates.female_survival[0]",
                "dist": "uniform",
                "low": 0.4,
                "high": 1.0,
                "dtype": "float",
            },
            {
                "path": "model.vital_rates.male_survival[0]",
                "dist": "uniform",
                "low": 0.4,
                "high": 1.0,
                "dtype": "float",
            },
        ],
    }
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "gsa_out"
    cli.main(["gsa", str(cfg_path), "--spec", str(spec_path), "--out", str(out_dir), "--no-plots"])
    assert not (out_dir / "plots").exists()

    cli.main(["report", str(out_dir)])
    assert (out_dir / "plots" / "prcc_bar.png").exists()
    assert (out_dir / "report_metadata.json").exists()


def test_cli_report_regenerates_metapopulation_plots(tmp_path) -> None:
    import yaml

    cfg_path = tmp_path / "config.yaml"
    cfg = {
        "simulation": {
            "time_steps": 2,
            "replicates": 1,
            "q_threshold": 0,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "metapopulation": {
                "patches": [
                    {
                        "name": "patch_a",
                        "population": {
                            "initial_females": [10],
                            "initial_males": [0],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                    },
                    {
                        "name": "patch_b",
                        "population": {
                            "initial_females": [0],
                            "initial_males": [0],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                    },
                ],
                "dispersal": {
                    "emigration_rate_by_class": [1.0],
                    "destination_matrix": [[0.0, 1.0], [1.0, 0.0]],
                },
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    run_dir = tmp_path / "run_out"
    cli.main(["run", str(cfg_path), "--out", str(run_dir), "--no-plots"])
    assert (run_dir / "patch_trajectories.csv").exists()

    cli.main(["report", str(run_dir)])
    plots_dir = run_dir / "plots"
    assert (plots_dir / "patch_extinction_risk_over_time.png").exists()
    assert (plots_dir / "occupancy_over_time.png").exists()
    assert (plots_dir / "patch_carrying_capacity_over_time.png").exists()


def test_cli_report_out_is_reproducible(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    run_dir = tmp_path / "run_out"
    cli.main(["run", str(cfg_path), "--out", str(run_dir), "--no-plots"])

    out_a = tmp_path / "report_a"
    out_b = tmp_path / "report_b"
    cli.main(["report", str(run_dir), "--out", str(out_a)])
    cli.main(["report", str(run_dir), "--out", str(out_b)])

    for filename in [
        "config.normalized.yaml",
        "run_metadata.json",
        "summary.json",
        "trajectories.csv",
        "risk_by_generation.csv",
        "report_metadata.json",
        "plots/trajectories.png",
        "plots/extinction_hist.png",
        "plots/risk_over_time.png",
    ]:
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()


def test_cli_gsa_creates_report_and_is_reproducible(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg = {
        "simulation": {
            "time_steps": 1,
            "replicates": 1,
            "q_threshold": 15,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [10],
                "initial_males": [10],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    spec_path = tmp_path / "gsa_spec.yaml"
    spec = {
        "method": "prcc",
        "samples": 8,
        "metric": "quasi_extinction_probability",
        "parameters": [
            {
                "path": "model.vital_rates.female_survival[0]",
                "dist": "uniform",
                "low": 0.4,
                "high": 1.0,
                "dtype": "float",
            },
            {
                "path": "model.vital_rates.male_survival[0]",
                "dist": "uniform",
                "low": 0.4,
                "high": 1.0,
                "dtype": "float",
            },
        ],
    }
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=True), encoding="utf-8")

    out_a = tmp_path / "gsa_a"
    out_b = tmp_path / "gsa_b"
    cli.main(["gsa", str(cfg_path), "--spec", str(spec_path), "--out", str(out_a), "--no-plots"])
    cli.main(["gsa", str(cfg_path), "--spec", str(spec_path), "--out", str(out_b), "--no-plots"])

    for filename in ["gsa_samples.csv", "gsa_indices.csv", "gsa_metadata.json"]:
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()


def test_cli_sweep_creates_report(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    # Keep it tiny; sweep runs multiple simulations.
    loaded = load_config(cfg_path)
    loaded = dataclasses.replace(
        loaded,
        simulation=dataclasses.replace(
            loaded.simulation, time_steps=2, replicates=2, demo_noise=False, env_noise=False
        ),
    )
    cfg_path.write_text(loaded.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "sweep_out"
    cli.main(
        [
            "sweep",
            str(cfg_path),
            "--out",
            str(out_dir),
            "--param",
            "simulation.quasi_extinction.total",
            "--values",
            "0:4",
            "--no-plots",
        ]
    )

    assert (out_dir / "sweep_summary.csv").exists()
    assert (out_dir / "sweep_summary.json").exists()
    assert (out_dir / "sweep_metadata.json").exists()
    assert (out_dir / "points").exists()
    assert (out_dir / "points" / "0" / "summary.json").exists()
    assert (out_dir / "points" / "4" / "summary.json").exists()


def test_cli_sweep_plot_created_for_numeric_values(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    loaded = load_config(cfg_path)
    loaded = dataclasses.replace(
        loaded,
        simulation=dataclasses.replace(
            loaded.simulation, time_steps=1, replicates=2, demo_noise=False, env_noise=False
        ),
    )
    cfg_path.write_text(loaded.normalized_yaml(), encoding="utf-8")

    out_dir = tmp_path / "sweep_out"
    cli.main(
        [
            "sweep",
            str(cfg_path),
            "--out",
            str(out_dir),
            "--param",
            "simulation.quasi_extinction.total",
            "--values",
            "0",
            "1",
        ]
    )

    assert (out_dir / "plots" / "quasi_extinction_probability_vs_param.png").exists()


def test_cli_sweep_reproducible_outputs(tmp_path) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    loaded = load_config(cfg_path)
    loaded = dataclasses.replace(
        loaded,
        simulation=dataclasses.replace(
            loaded.simulation, time_steps=2, replicates=2, demo_noise=False, env_noise=False
        ),
    )
    cfg_path.write_text(loaded.normalized_yaml(), encoding="utf-8")

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"

    cli.main(
        [
            "sweep",
            str(cfg_path),
            "--out",
            str(out_a),
            "--param",
            "simulation.quasi_extinction.total",
            "--values",
            "0:4",
            "--no-plots",
        ]
    )
    cli.main(
        [
            "sweep",
            str(cfg_path),
            "--out",
            str(out_b),
            "--param",
            "simulation.quasi_extinction.total",
            "--values",
            "0:4",
            "--no-plots",
        ]
    )

    for filename in ["sweep_summary.csv", "sweep_summary.json", "sweep_metadata.json"]:
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()

    # Spot-check one per-point artefact for byte-identical reproducibility.
    assert (out_a / "points" / "2" / "summary.json").read_bytes() == (
        out_b / "points" / "2" / "summary.json"
    ).read_bytes()


def test_cli_sweep_invalid_param_path_is_usage_error(tmp_path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    try:
        cli.main(
            [
                "sweep",
                str(cfg_path),
                "--out",
                str(tmp_path / "sweep_out"),
                "--param",
                "simulation..time_steps",
                "--values",
                "1",
                "--no-plots",
            ]
        )
        raise AssertionError("Expected SystemExit")
    except SystemExit as exc:
        assert exc.code == 2

    captured = capsys.readouterr()
    assert "Invalid param path segment" in captured.err


def test_cli_gsa_analysis_value_error_is_usage_error(tmp_path, capsys) -> None:
    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)
    spec_path = tmp_path / "gsa_spec.yaml"
    spec = {
        "method": "prcc",
        "samples": 5,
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
            {
                "path": "simulation.time_steps",
                "dist": "uniform",
                "low": 2,
                "high": 4,
                "dtype": "int",
            },
        ],
    }
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=True), encoding="utf-8")

    try:
        cli.main(
            [
                "gsa",
                str(cfg_path),
                "--spec",
                str(spec_path),
                "--out",
                str(tmp_path / "gsa_out"),
                "--no-plots",
            ]
        )
        raise AssertionError("Expected SystemExit")
    except SystemExit as exc:
        assert exc.code == 2

    captured = capsys.readouterr()
    assert "Need n > k + 2 samples for PRCC" in captured.err


def test_parameter_uncertainty_varies_between_replicates_but_is_reproducible(tmp_path) -> None:
    import csv

    cfg_path = tmp_path / "config.yaml"
    cfg = {
        "simulation": {
            "time_steps": 1,
            "replicates": 3,
            "q_threshold": 0,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0, 1.0],
                "male_survival": [1.0, 1.0],
                "female_fertility": [0.0, 1.0],
                "male_fertility": [0.0, 0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [0, 100],
                "initial_males": [0, 100],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
        "uncertainty": {
            "enabled": True,
            "survival_multiplier": {"dist": "fixed", "value": 1.0},
            "fertility_multiplier": {"dist": "normal", "sd": 0.5},
            "carrying_capacity_multiplier": {"dist": "fixed", "value": 1.0},
        },
    }
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"

    cli.main(["run", str(cfg_path), "--out", str(out_a), "--no-plots"])
    cli.main(["run", str(cfg_path), "--out", str(out_b), "--no-plots"])

    # Reproducibility: identical outputs for same config+seed.
    assert (out_a / "trajectories.csv").read_bytes() == (out_b / "trajectories.csv").read_bytes()

    summary = json.loads((out_a / "summary.json").read_text(encoding="utf-8"))
    assert summary["parameter_uncertainty_enabled"] is True
    assert summary["demo_noise_enabled"] is False
    assert summary["env_noise_enabled"] is False
    assert summary["parameter_uncertainty"]["enabled"] is True
    assert summary["parameter_uncertainty"]["fertility_multiplier"]["dist"] == "normal"
    assert float(summary["parameter_uncertainty"]["fertility_multiplier"]["stats"]["sd"]) > 0.0

    # Parameter uncertainty: trajectories should differ between replicates
    # even with demo/env noise off.
    totals_by_rep: dict[int, int] = {}
    with (out_a / "trajectories.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if int(row["generation"]) != 1:
                continue
            totals_by_rep[int(row["replicate"])] = int(row["total"])

    assert len(totals_by_rep) == 3
    assert len(set(totals_by_rep.values())) > 1
