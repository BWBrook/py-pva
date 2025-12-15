from __future__ import annotations

import numpy as np
import pytest

from pypva.config import DensityDependenceConfig, PVAConfig, from_dict
from pypva.model.vital_rates import VitalRates
from pypva.simulation import run_simulation


def test_density_dependence_beverton_holt_reduces_births() -> None:
    """Beverton-Holt-like density dependence reduces births (without relying on K thinning)."""
    rng = np.random.default_rng(123)
    vr = VitalRates.from_age_survival(
        female_survival=np.array([1.0, 1.0]),
        male_survival=np.array([1.0, 1.0]),
        female_fertility=np.array([0.0, 2.0]),
        male_fertility=np.array([0.0, 0.0]),
    )

    pop_posthoc = np.array([0, 10], dtype=int)
    pop_posthoc_m = np.array([0, 10], dtype=int)
    pop_bh = np.array([0, 10], dtype=int)
    pop_bh_m = np.array([0, 10], dtype=int)

    from pypva.model.population import Population

    p1 = Population(
        female=pop_posthoc.copy(),
        male=pop_posthoc_m.copy(),
        carrying_capacity=200,
        density_dependence=DensityDependenceConfig(kind="posthoc_cap"),
        reproduction_age=1,
        male_birth_prop=0.5,
    )
    p2 = Population(
        female=pop_bh.copy(),
        male=pop_bh_m.copy(),
        carrying_capacity=200,
        density_dependence=DensityDependenceConfig(
            kind="beverton_holt", apply_to="fertility", alpha=9.0, theta=1.0
        ),
        reproduction_age=1,
        male_birth_prop=0.5,
    )

    p1.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    p2.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)

    births_posthoc = int(p1.female[0] + p1.male[0])
    births_bh = int(p2.female[0] + p2.male[0])
    assert births_bh < births_posthoc


def test_allee_effect_reduces_births_at_low_n() -> None:
    """Saturating Allee effect reduces fertility at low population sizes."""
    rng = np.random.default_rng(123)
    vr = VitalRates.from_age_survival(
        female_survival=np.array([1.0, 1.0]),
        male_survival=np.array([1.0, 1.0]),
        female_fertility=np.array([0.0, 1.0]),
        male_fertility=np.array([0.0, 0.0]),
    )

    from pypva.config import AlleeEffectConfig
    from pypva.model.population import Population

    baseline = Population(
        female=np.array([0, 10], dtype=int),
        male=np.array([0, 10], dtype=int),
        carrying_capacity=None,
        reproduction_age=1,
        male_birth_prop=0.5,
    )
    with_allee = Population(
        female=np.array([0, 10], dtype=int),
        male=np.array([0, 10], dtype=int),
        carrying_capacity=None,
        allee=AlleeEffectConfig(enabled=True, threshold=100.0, exponent=1.0, apply_to="fertility"),
        reproduction_age=1,
        male_birth_prop=0.5,
    )

    baseline.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    with_allee.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)

    births_baseline = int(baseline.female[0] + baseline.male[0])
    births_allee = int(with_allee.female[0] + with_allee.male[0])
    assert births_allee < births_baseline


def test_time_trend_carrying_capacity_step() -> None:
    cfg = from_dict(
        {
            "schema_version": 8,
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
                "trends": {
                    "carrying_capacity_multiplier": {
                        "kind": "step",
                        "steps": [{"time_step": 1, "multiplier": 0.5}],
                    }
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
                    "initial_females": [100],
                    "initial_males": [0],
                    "carrying_capacity": 100,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"events": []},
                "actions": [],
            },
            "outputs": {"make_plots": False},
            "uncertainty": {"enabled": False},
        }
    )
    sim = run_simulation(cfg)
    df = sim.trajectories[0]
    totals = df.set_index("generation")["total"].to_dict()
    assert int(totals[0]) == 100
    assert int(totals[1]) == 50
    assert int(totals[2]) == 50


def test_catastrophe_v2_duration_and_logging() -> None:
    cfg: PVAConfig = from_dict(
        {
            "schema_version": 8,
            "simulation": {
                "time_steps": 3,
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
                    "initial_males": [0],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {
                    "events": [
                        {
                            "id": "dieoff",
                            "probability": 1.0,
                            "duration": {"dist": "fixed", "value": 2},
                            "scope": "global",
                            "mortality_rate": 0.5,
                        }
                    ]
                },
                "actions": [],
            },
            "outputs": {"make_plots": False},
            "uncertainty": {"enabled": False},
        }
    )
    sim = run_simulation(cfg)
    df = sim.trajectories[0]
    totals = df.set_index("generation")["total"].to_dict()
    assert int(totals[0]) == 100
    assert int(totals[1]) == 50
    assert int(totals[2]) == 25
    # With probability=1.0 the event re-triggers as soon as it is no longer active.
    # For duration=2 and time_steps=3, it applies at time steps 0, 1, and 2.
    assert int(totals[3]) == 12

    # Start events are logged (not each active step), so we expect two starts:
    # at time_step 0 and again at time_step 2.
    assert [int(ev["time_step"]) for ev in sim.catastrophe_events] == [1, 3]
    assert [str(ev["event_id"]) for ev in sim.catastrophe_events] == ["dieoff", "dieoff"]
    assert all(int(ev["duration"]) == 2 for ev in sim.catastrophe_events)


def test_catastrophe_v2_regional_affects_subset() -> None:
    cfg = from_dict(
        {
            "schema_version": 8,
            "simulation": {
                "time_steps": 1,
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
                                "initial_females": [10],
                                "initial_males": [10],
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
                "catastrophe": {
                    "events": [
                        {
                            "id": "regional_dieoff",
                            "probability": 1.0,
                            "duration": {"dist": "fixed", "value": 1},
                            "scope": "regional",
                            "patches": ["patch_a"],
                            "mortality_rate": 1.0,
                        }
                    ]
                },
                "actions": [],
            },
            "outputs": {"make_plots": False},
            "uncertainty": {"enabled": False},
        }
    )
    sim = run_simulation(cfg)
    assert sim.patch_trajectories is not None
    df = sim.patch_trajectories[0]
    sub = df.loc[df["generation"] == 1].set_index("patch")["total"].to_dict()
    assert int(sub["patch_a"]) == 0
    assert int(sub["patch_b"]) == 20


def test_env_correlation_perfectly_correlated_noise() -> None:
    """Perfect correlation matrices yield equal per-class multipliers."""
    rng = np.random.default_rng(123)

    corr = np.ones((2, 2), dtype=float)
    vr = VitalRates.from_age_survival(
        female_survival=np.array([0.5, 0.5], dtype=float),
        male_survival=np.array([0.5, 0.5], dtype=float),
        female_fertility=np.array([1.0, 1.0], dtype=float),
        male_fertility=np.array([0.0, 0.0], dtype=float),
        env_sd_survival=0.1,
        env_sd_fertility=0.1,
        env_corr_survival=corr,
        env_corr_fertility=corr,
        env_rho_surv_fertility=0.0,
    )
    f_T2, m_T2, f_fert2, _ = vr.apply_environmental_noise(rng)

    # With perfect correlation and identical base rates, the survival multipliers match.
    assert float(f_T2[1, 0]) == pytest.approx(float(f_T2[1, 1]), abs=1e-7)
    assert float(m_T2[1, 0]) == pytest.approx(float(m_T2[1, 1]), abs=1e-7)
    assert float(f_fert2[0]) == pytest.approx(float(f_fert2[1]), abs=1e-7)
