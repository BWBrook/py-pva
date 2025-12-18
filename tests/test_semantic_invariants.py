from __future__ import annotations

import dataclasses

import numpy as np

from pypva import run
from pypva.config import DensityDependenceConfig, from_dict
from pypva.model.population import Population
from pypva.model.vital_rates import VitalRates


def test_action_applied_before_demography_at_time_step() -> None:
    """Scheduled actions apply at the start of the time step (before survival/reproduction)."""
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
                "replicates": 1,
                "quasi_extinction": {"criterion": "any", "total": 0},
                "demo_noise": False,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.5],
                    "male_survival": [0.5],
                    "female_fertility": [0.0],
                    "male_fertility": [0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10],
                    "initial_males": [0],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.0,
                },
                "actions": [
                    {
                        "kind": "harvest",
                        "id": "harvest_before_survival",
                        "at_time_step": 1,
                        "max_applications": 1,
                        "sex": "female",
                        "classes": [0],
                        "mode": "quota",
                        "quota": 4,
                    }
                ],
                "catastrophe": {"events": []},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = run(cfg)
    df0 = result.trajectories[0].set_index("generation")

    # Time step 1 harvest happens before survival. Starting from 10 females, harvest 4 -> 6.
    # Deterministic survival at 0.5 yields 3 survivors.
    assert int(df0.loc[0, "female"]) == 10
    assert int(df0.loc[1, "female"]) == 3

    assert len(result.action_events) == 1
    ev = result.action_events[0]
    assert ev["action_id"] == "harvest_before_survival"
    assert int(ev["time_step"]) == 1


def test_density_dependence_uses_pre_step_density_for_multiplier() -> None:
    """Density multipliers are computed from the pre-step density N/K (not post-survival)."""
    rng = np.random.default_rng(123)

    vr = VitalRates.from_age_survival(
        female_survival=np.array([0.1]),
        male_survival=np.array([0.0]),
        female_fertility=np.array([1.0]),
        male_fertility=np.array([0.0]),
    )

    pop = Population(
        female=np.array([100], dtype=int),
        male=np.array([0], dtype=int),
        carrying_capacity=100,
        density_dependence=DensityDependenceConfig(
            kind="beverton_holt",
            apply_to="fertility",
            alpha=9.0,
            theta=1.0,
        ),
        reproduction_age=0,
        male_birth_prop=0.0,
    )

    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)

    # With N=100 and K=100 at the start of the step, Beverton-Holt multiplier is:
    # m = 1 / (1 + alpha*(N/K)^theta) = 1 / (1 + 9*1) = 0.1.
    #
    # Deterministic survival at 0.1 yields 10 survivors; fertility is 1.0*0.1 so
    # births = round(10*0.1) = 1.
    assert int(pop.female[0]) == 11


def test_observation_error_does_not_change_true_trajectories_under_noise() -> None:
    """Observation error must not consume the simulation RNG stream."""
    base = from_dict(
        {
            "simulation": {
                "time_steps": 5,
                "replicates": 10,
                "quasi_extinction": {"criterion": "any", "total": 0},
                "demo_noise": True,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.8, 0.9],
                    "male_survival": [0.8, 0.9],
                    "female_fertility": [0.0, 0.2],
                    "male_fertility": [0.0, 0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [0, 50],
                    "initial_males": [0, 50],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 1,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"events": []},
            },
            "outputs": {"make_plots": False},
            "observation": {"enabled": False},
        }
    )

    with_obs = dataclasses.replace(
        base,
        observation=dataclasses.replace(
            base.observation,
            enabled=True,
            kind="binomial",
            apply_to="total",
            detection_probability=0.5,
            lognormal_cv=0.0,
        ),
    )

    res_a = run(base)
    res_b = run(with_obs)

    assert res_b.observed_trajectories is not None
    assert len(res_a.trajectories) == len(res_b.trajectories)
    for a, b in zip(res_a.trajectories, res_b.trajectories, strict=True):
        assert a.equals(b)
