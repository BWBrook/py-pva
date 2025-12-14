from __future__ import annotations

import pypva
from pypva.config import from_dict


def test_metapopulation_two_patch_dispersal_deterministic(tmp_path) -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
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
                            "enabled": True,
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
                            "enabled": True,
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
                        "emigration_rate_by_class": [0.5],
                        "destination_matrix": [
                            [0.0, 1.0],  # patch_a -> patch_b
                            [1.0, 0.0],  # patch_b -> patch_a
                        ],
                    },
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    assert result.patch_trajectories is not None

    patches = result.patch_trajectories[0]
    got_a = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_a"), "total"]
    got_b = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_b"), "total"]
    assert got_a.item() == 5
    assert got_b.item() == 5

    # Metapop total remains 10.
    agg = result.trajectories[0]
    assert int(agg.loc[agg["generation"] == 1, "total"].item()) == 10

    out_dir = tmp_path / "out"
    pypva.write_outputs(cfg, result, out_dir, overwrite=True, make_plots=False)
    assert (out_dir / "patch_trajectories.csv").exists()

    # Metapop outputs v1.
    assert (out_dir / "patch_risk_by_generation.csv").exists()
    assert (out_dir / "occupancy_by_generation.csv").exists()
    assert (out_dir / "patch_colonization_events.csv").exists()


def test_metapopulation_environment_correlation_one_is_synchronous() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
                "replicates": 1,
                "q_threshold": 0,
                "demo_noise": False,
                "env_noise": True,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.6],
                    "male_survival": [0.6],
                    "female_fertility": [0.0],
                    "male_fertility": [0.0],
                    "env_sd_survival": 0.2,
                    "env_sd_fertility": 0.0,
                },
                "metapopulation": {
                    "env_correlation": 1.0,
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
                                "initial_females": [10],
                                "initial_males": [0],
                                "carrying_capacity": None,
                                "density_dependence": "posthoc_cap",
                                "reproduction_age": 0,
                                "male_birth_prop": 0.5,
                            },
                        },
                    ],
                    "dispersal": {
                        "emigration_rate_by_class": [0.0],
                        "destination_matrix": [
                            [1.0, 0.0],
                            [0.0, 1.0],
                        ],
                    },
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    assert result.patch_trajectories is not None
    patches = result.patch_trajectories[0]
    a = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_a"), "female"].item()
    b = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_b"), "female"].item()
    assert int(a) == int(b)


def test_regional_catastrophe_affects_all_patches_together() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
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
                                "initial_females": [10],
                                "initial_males": [0],
                                "carrying_capacity": None,
                                "density_dependence": "posthoc_cap",
                                "reproduction_age": 0,
                                "male_birth_prop": 0.5,
                            },
                        },
                    ],
                    "dispersal": {
                        "emigration_rate_by_class": [0.0],
                        "destination_matrix": [
                            [1.0, 0.0],
                            [0.0, 1.0],
                        ],
                    },
                    "regional_catastrophes": [
                        {
                            "name": "region1",
                            "patches": ["patch_a", "patch_b"],
                            "probability": 1.0,
                            "mortality_rate": 1.0,
                        }
                    ],
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    assert result.patch_trajectories is not None
    patches = result.patch_trajectories[0]
    assert (patches.loc[(patches["generation"] == 1), "total"].to_numpy() == 0).all()


def test_habitat_update_changes_patch_carrying_capacity() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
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
                                "initial_females": [100],
                                "initial_males": [0],
                                "carrying_capacity": 100,
                                "density_dependence": "posthoc_cap",
                                "reproduction_age": 0,
                                "male_birth_prop": 0.5,
                            },
                            "habitat": {
                                "updates": [
                                    {"generation": 1, "carrying_capacity": 50},
                                ]
                            },
                        }
                    ],
                    "dispersal": {
                        "emigration_rate_by_class": [0.0],
                        "destination_matrix": [[1.0]],
                    },
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    assert result.patch_trajectories is not None
    patches = result.patch_trajectories[0]
    total = patches.loc[(patches["generation"] == 1), "total"].item()
    assert int(total) == 50


def test_disabled_patch_does_not_receive_migrants() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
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
                            "habitat": {"updates": [{"generation": 1, "enabled": False}]},
                        },
                    ],
                    "dispersal": {
                        "emigration_rate_by_class": [1.0],
                        "destination_matrix": [
                            [0.0, 1.0],  # patch_a -> patch_b (but patch_b disabled at gen=1)
                            [1.0, 0.0],
                        ],
                    },
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    assert result.patch_trajectories is not None
    patches = result.patch_trajectories[0]
    a = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_a"), "total"].item()
    b = patches.loc[(patches["generation"] == 1) & (patches["patch"] == "patch_b"), "total"].item()
    assert int(a) == 10
    assert int(b) == 0


def test_patch_colonization_events_exported(tmp_path) -> None:
    cfg = from_dict(
        {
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
                        "destination_matrix": [
                            [0.0, 1.0],  # patch_a -> patch_b
                            [1.0, 0.0],  # patch_b -> patch_a
                        ],
                    },
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = pypva.run(cfg)
    out_dir = tmp_path / "out"
    pypva.write_outputs(cfg, result, out_dir, overwrite=True, make_plots=False)

    events = (
        (out_dir / "patch_colonization_events.csv").read_text(encoding="utf-8").strip().splitlines()
    )
    assert events[0].split(",") == ["replicate", "patch", "generation"]
    rows = {tuple(line.split(",")) for line in events[1:]}
    assert rows == {("0", "patch_b", "1"), ("0", "patch_a", "2")}
