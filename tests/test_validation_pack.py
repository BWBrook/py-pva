from __future__ import annotations

import math

import numpy as np

from pypva import run
from pypva.config import from_dict


def test_time_steps_zero_produces_generation_zero_only() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 0,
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
    )
    result = run(cfg)

    assert len(result.trajectories) == 1
    df = result.trajectories[0]
    assert df["generation"].tolist() == [0]
    assert df["total"].tolist() == [20]

    assert len(result.quasi_extinction_times) == 1
    assert np.isinf(result.quasi_extinction_times[0])

    assert result.summary["replicates"] == 1
    assert result.summary["quasi_extinct"] == 0
    assert result.summary["quasi_extinction_probability"] == 0.0
    assert math.isnan(float(result.summary["mean_time_to_quasi_extinction"]))
    assert math.isnan(float(result.summary["median_time_to_quasi_extinction"]))


def test_initial_quasi_extinct_counts_as_time_zero() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 5,
                "replicates": 1,
                "q_threshold": 50,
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
    )
    result = run(cfg)

    assert result.quasi_extinction_times == [0.0]
    df = result.trajectories[0]
    assert df["generation"].tolist() == [0, 1, 2, 3, 4, 5]
    assert df["total"].tolist() == [20, 20, 20, 20, 20, 20]

    assert result.summary["replicates"] == 1
    assert result.summary["quasi_extinct"] == 1
    assert result.summary["quasi_extinction_probability"] == 1.0
    assert result.summary["mean_time_to_quasi_extinction"] == 0.0
    assert result.summary["median_time_to_quasi_extinction"] == 0.0


def test_catastrophe_probability_one_with_full_mortality_quasi_extinct_at_gen_one() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 3,
                "replicates": 1,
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
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 1,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"probability": 1.0, "mortality_rate": 1.0},
            },
            "outputs": {"make_plots": False},
        }
    )
    result = run(cfg)

    assert result.quasi_extinction_times == [1.0]
    df = result.trajectories[0]
    assert df["generation"].tolist() == [0, 1, 2, 3]
    assert df["total"].tolist() == [20, 0, 0, 0]


def test_initial_population_above_k_is_bounded_after_first_step() -> None:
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
                "population": {
                    "initial_females": [100],
                    "initial_males": [100],
                    "carrying_capacity": 50,
                    "density_dependence": "births_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )
    result = run(cfg)

    df = result.trajectories[0]
    assert df.loc[df["generation"] == 1, "total"].item() == 50
