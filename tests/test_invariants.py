from __future__ import annotations

from pypva import run
from pypva.config import from_dict


def test_invariants_non_negative_and_consistent_totals() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 25,
                "replicates": 10,
                "q_threshold": 0,
                "demo_noise": True,
                "env_noise": True,
                "seed": 999,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.9, 0.9],
                    "male_survival": [0.9, 0.9],
                    "female_fertility": [0.0, 1.0],
                    "male_fertility": [0.0, 0.0],
                    "env_sd_survival": 0.05,
                    "env_sd_fertility": 0.1,
                },
                "population": {
                    "initial_females": [20, 0],
                    "initial_males": [20, 0],
                    "carrying_capacity": 500,
                    "reproduction_age": 1,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )
    result = run(cfg)

    for df in result.trajectories:
        assert (df[["female", "male", "total"]] >= 0).to_numpy().all()
        assert (df["female"] + df["male"] == df["total"]).to_numpy().all()
