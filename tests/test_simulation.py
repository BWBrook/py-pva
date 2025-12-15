"""Pytest tests for the PVA simulator.

These tests verify deterministic behaviour of survival and reproduction
when demographic and environmental noise are disabled.
"""

import numpy as np

from pypva.config import DensityDependenceConfig, load_config
from pypva.model.catastrophe import Catastrophe
from pypva.model.population import Population
from pypva.model.vital_rates import VitalRates


def test_survival_deterministic() -> None:
    """Population should age correctly without births or noise."""
    rng = np.random.default_rng(123)
    initial_females = np.array([10, 0])
    initial_males = np.array([10, 0])
    survival = np.array([1.0, 1.0])
    fertility = np.array([0.0, 0.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )
    pop = Population(initial_females.copy(), initial_males.copy())
    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    assert pop.female[1] == 10
    assert pop.male[1] == 10
    assert pop.female[0] == 0
    assert pop.male[0] == 0
    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    assert pop.female[1] == 10
    assert pop.male[1] == 10


def test_reproduction_deterministic() -> None:
    """Reproduction should produce deterministic births without noise."""
    rng = np.random.default_rng(123)
    initial_females = np.array([0, 10])
    initial_males = np.array([0, 10])
    survival = np.array([1.0, 1.0])
    fertility = np.array([0.0, 2.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )
    pop = Population(initial_females.copy(), initial_males.copy(), reproduction_age=1)
    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    assert pop.female[0] == 10
    assert pop.male[0] == 10
    assert pop.female[1] == 10
    assert pop.male[1] == 10


def test_catastrophe_deterministic() -> None:
    """Catastrophe should remove a fixed fraction deterministically."""
    rng = np.random.default_rng(123)
    initial_females = np.array([10, 10])
    initial_males = np.array([10, 10])
    survival = np.array([1.0, 1.0])
    fertility = np.array([0.0, 0.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )
    cat = Catastrophe(probability=1.0, mortality_rate=0.5)
    pop = Population(initial_females.copy(), initial_males.copy())
    pop.advance_generation(vr, rng=rng, catastrophe=cat, demo_noise=False, env_noise=False)
    # The last age class is a plus-group so survivors from the previous
    # age join those already in that class. With 20 individuals entering
    # the catastrophe and a 50% mortality rate we expect 20 survivors in
    # total (10 of each sex).
    assert pop.female[1] + pop.male[1] == 20


def test_carrying_capacity_deterministic() -> None:
    """Carrying capacity should limit total population deterministically."""
    rng = np.random.default_rng(123)
    initial_females = np.array([50])
    initial_males = np.array([50])
    survival = np.array([1.0])
    fertility = np.array([0.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )
    pop = Population(initial_females.copy(), initial_males.copy(), carrying_capacity=50)
    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    assert pop.female.sum() + pop.male.sum() == 50


def test_carrying_capacity_bounds_total_with_noise() -> None:
    """Carrying capacity should strictly bound totals even with stochastic thinning."""
    rng = np.random.default_rng(123)
    initial_females = np.array([500])
    initial_males = np.array([500])
    survival = np.array([1.0])
    fertility = np.array([0.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )
    pop = Population(initial_females.copy(), initial_males.copy(), carrying_capacity=50)
    for _ in range(10):
        pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=True, env_noise=False)
        assert pop.female.sum() + pop.male.sum() <= 50


def test_births_cap_still_enforces_k_when_initial_above_k() -> None:
    """If already above K, births_cap falls back to post-hoc thinning to enforce the bound."""
    rng = np.random.default_rng(123)
    initial_females = np.array([100])
    initial_males = np.array([100])
    survival = np.array([1.0])
    fertility = np.array([0.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )

    pop = Population(
        initial_females.copy(),
        initial_males.copy(),
        carrying_capacity=50,
        density_dependence=DensityDependenceConfig(kind="births_cap"),
    )
    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    assert pop.female.sum() + pop.male.sum() == 50


def test_density_dependence_births_cap_differs_from_posthoc_cap() -> None:
    """Birth-limited K should preserve survivors rather than thinning across all ages."""
    rng = np.random.default_rng(123)
    initial_females = np.array([0, 10])
    initial_males = np.array([0, 10])
    survival = np.array([1.0, 1.0])
    fertility = np.array([0.0, 1.0])  # 10 births from the adult females
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )

    posthoc = Population(
        initial_females.copy(),
        initial_males.copy(),
        carrying_capacity=20,
        density_dependence=DensityDependenceConfig(kind="posthoc_cap"),
        reproduction_age=1,
        male_birth_prop=0.5,
    )
    births_cap = Population(
        initial_females.copy(),
        initial_males.copy(),
        carrying_capacity=20,
        density_dependence=DensityDependenceConfig(kind="births_cap"),
        reproduction_age=1,
        male_birth_prop=0.5,
    )

    posthoc.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    births_cap.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)

    # Posthoc cap thins adults and newborns proportionally to reach K.
    assert int(posthoc.female[1]) < 10
    assert int(posthoc.male[1]) < 10

    # Birth-limited cap keeps the adults and reduces births to fit the remaining capacity.
    assert births_cap.female[1] == 10
    assert births_cap.male[1] == 10
    assert births_cap.female[0] == 0
    assert births_cap.male[0] == 0


def test_deterministic_matrix_equivalence_two_sex_two_age() -> None:
    """Deterministic update matches an explicit (toy) projection matrix."""
    rng = np.random.default_rng(123)

    # Two age classes: 0 juvenile, 1 adult (plus-group). This configuration yields
    # integer arithmetic so rounding does not obscure equivalence.
    initial_females = np.array([10, 5])
    initial_males = np.array([3, 7])
    survival = np.array([1.0, 1.0])
    fertility = np.array([0.0, 2.0])
    vr = VitalRates.from_age_survival(
        female_survival=survival,
        male_survival=survival,
        female_fertility=fertility,
        male_fertility=fertility,
    )

    pop = Population(
        initial_females.copy(),
        initial_males.copy(),
        carrying_capacity=None,
        reproduction_age=1,
        male_birth_prop=0.5,
    )

    # State vector: [f0, f1, m0, m1]
    x = np.array([10, 5, 3, 7], dtype=float)
    A = np.array(
        [
            # In this model, survival happens first and reproduction uses the post-survival
            # adults in age class 1. With survival=1 and fertility=2, we get:
            # births = 2 * (f0 + f1), split evenly at male_birth_prop=0.5.
            [1.0, 1.0, 0.0, 0.0],  # f0' = f0 + f1
            [1.0, 1.0, 0.0, 0.0],  # f1' = f0 + f1 (plus-group)
            [1.0, 1.0, 0.0, 0.0],  # m0' = f0 + f1
            [0.0, 0.0, 1.0, 1.0],  # m1' = m0 + m1 (plus-group)
        ]
    )

    pop.advance_generation(vr, rng=rng, catastrophe=None, demo_noise=False, env_noise=False)
    x_next = A @ x

    got = np.array(
        [pop.female[0], pop.female[1], pop.male[0], pop.male[1]],
        dtype=float,
    )
    assert np.allclose(got, x_next)


def test_parse_args_yaml(tmp_path) -> None:
    """Config loader should accept the legacy flat YAML schema."""
    import yaml

    cfg = {
        "years": 5,
        "n_sim": 2,
        "female_survival": [0.5, 0.5],
        "male_survival": [0.5, 0.5],
        "female_fertility": [0.0, 0.0],
        "male_fertility": [0.0, 0.0],
        "initial_females": [10, 0],
        "initial_males": [10, 0],
    }
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg))
    loaded = load_config(path)
    assert loaded.simulation.time_steps == 5
    assert loaded.simulation.replicates == 2
    assert loaded.model.vital_rates.female_survival == [0.5, 0.5]
