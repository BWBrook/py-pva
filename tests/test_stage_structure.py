from __future__ import annotations

import numpy as np

from pypva.config import DensityDependenceConfig, from_dict
from pypva.model.population import Population
from pypva.model.vital_rates import VitalRates


def test_stage_structured_population_advance_deterministic() -> None:
    """A simple 2-stage model advances as expected in deterministic mode."""
    rng = np.random.default_rng(123)

    # Stages: 0 = juvenile, 1 = adult (plus-group / stasis).
    #
    # Transition matrices are unconditional survival+transition probabilities.
    # Here: everyone survives and progresses from 0->1, and adults remain adults.
    T = np.array(
        [
            [0.0, 0.0],
            [1.0, 1.0],
        ],
        dtype=float,
    )

    vr = VitalRates(
        female_transition_matrix=T,
        male_transition_matrix=T,
        female_fertility=np.array([0.0, 2.0], dtype=float),
        male_fertility=np.array([0.0, 0.0], dtype=float),
        env_sd_survival=0.0,
        env_sd_fertility=0.0,
    )

    pop = Population(
        female=np.array([10, 5], dtype=int),
        male=np.array([3, 7], dtype=int),
        carrying_capacity=None,
        density_dependence=DensityDependenceConfig(kind="posthoc_cap"),
        reproduction_stages=[1],
        male_birth_prop=0.5,
    )

    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)

    # After survival: stage1 females=15, stage1 males=10; then births=30 split evenly.
    assert pop.female.tolist() == [15, 15]
    assert pop.male.tolist() == [15, 10]


def test_stage_config_parses_and_builds_vital_rates() -> None:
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
                "structure": {"kind": "stage", "stages": ["juvenile", "adult"]},
                "vital_rates": {
                    "female_transition_matrix": [[0.0, 0.0], [1.0, 1.0]],
                    "male_transition_matrix": [[0.0, 0.0], [1.0, 1.0]],
                    "female_fertility": [0.0, 2.0],
                    "male_fertility": [0.0, 0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10, 5],
                    "initial_males": [3, 7],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_stages": [1],
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    assert cfg.model.structure.kind == "stage"
    vr = cfg.model.vital_rates.to_vital_rates()
    assert vr.female_transition_matrix.shape == (2, 2)
    assert vr.male_transition_matrix.shape == (2, 2)
