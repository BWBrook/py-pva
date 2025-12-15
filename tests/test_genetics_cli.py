from __future__ import annotations

import json

import yaml

from pypva import cli


def test_cli_run_writes_genetics_artefacts_and_report_plots(tmp_path) -> None:
    cfg = {
        "schema_version": 9,
        "simulation": {
            "time_steps": 2,
            "replicates": 2,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": True,
                "initial_inbreeding_coefficient": 0.2,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {"enabled": False},
            },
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
            "catastrophe": {"events": []},
            "actions": [],
        },
        "outputs": {"make_plots": True},
        "uncertainty": {"enabled": False},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    assert (out_dir / "genetics_trajectories.csv").exists()
    assert (out_dir / "genetics_by_generation.csv").exists()

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["genetics_enabled"] is True

    # Report regenerates plots (including genetics) from the output folder.
    cli.main(["report", str(out_dir)])
    assert (out_dir / "plots" / "genetics_over_time.png").exists()


def test_cli_run_metapop_writes_patch_genetics_artefacts(tmp_path) -> None:
    cfg = {
        "schema_version": 9,
        "simulation": {
            "time_steps": 2,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": True,
                "initial_inbreeding_coefficient": 0.0,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {"enabled": False},
            },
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
                        "enabled": True,
                        "population": {
                            "initial_females": [10],
                            "initial_males": [10],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                    {
                        "name": "patch_b",
                        "enabled": True,
                        "population": {
                            "initial_females": [5],
                            "initial_males": [5],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                ],
                "dispersal": {
                    "emigration_rate_by_class": [0.0],
                    "destination_matrix": [[1.0, 0.0], [0.0, 1.0]],
                },
                "env_correlation": 0.0,
            },
            "catastrophe": {"events": []},
            "actions": [],
        },
        "outputs": {"make_plots": True},
        "uncertainty": {"enabled": False},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    assert (out_dir / "patch_genetics_trajectories.csv").exists()
    assert (out_dir / "patch_genetics_by_generation.csv").exists()

    cli.main(["report", str(out_dir)])
    assert (out_dir / "plots" / "patch_genetics_over_time.png").exists()
