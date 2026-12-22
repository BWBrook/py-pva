from __future__ import annotations

import copy
import math

import numpy as np
import pytest

import pypva
from pypva.config import ConfigError, InbreedingDepressionConfig, from_dict
from pypva.genetics import GeneticsState
from pypva.model.population import Population
from pypva.model.vital_rates import VitalRates


def _rates(survival: list[float], fertility: list[float]) -> VitalRates:
    n = len(survival)
    t = np.zeros((n, n))
    for i in range(n):
        t[min(i + 1, n - 1), i] = survival[i]
    return VitalRates(
        female_transition_matrix=t,
        male_transition_matrix=t.copy(),
        female_fertility=np.asarray(fertility, dtype=float),
        male_fertility=np.zeros(n),
        env_sd_survival=0.0,
        env_sd_fertility=0.0,
    )


def _step(pop: Population, rates: VitalRates) -> Population:
    pop.advance_generation(rates, rng=np.random.default_rng(1), demo_noise=False, env_noise=False)
    return pop


@pytest.mark.parametrize(("timing", "births"), [("after_survival", 20), ("before_survival", 40)])
def test_birth_timing_selects_the_breeding_census(timing: str, births: int) -> None:
    # Ten breeding females, half of which survive the year; four births each.
    pop = Population(np.array([0, 10]), np.array([0, 10]), birth_timing=timing)
    _step(pop, _rates([0.5, 0.5], [0.0, 4.0]))
    assert int(pop.female[0] + pop.male[0]) == births
    assert int(pop.female[1]) == 5


@pytest.mark.parametrize(
    ("system", "males", "births"),
    [("unrestricted", 5, 20), ("monogamous", 5, 10), ("monogamous", 30, 20), ("monogamous", 0, 0)],
)
def test_monogamy_limits_births_to_available_pairs(system: str, males: int, births: int) -> None:
    pop = Population(np.array([0, 10]), np.array([0, males]), mating_system=system)
    _step(pop, _rates([1.0, 1.0], [0.0, 2.0]))
    assert int(pop.female[0] + pop.male[0]) == births


@pytest.mark.parametrize("demo_noise", [True, False])
def test_carrying_capacity_classes_exempt_other_classes(demo_noise: bool) -> None:
    pop = Population(
        np.array([50, 30, 10]),
        np.array([50, 30, 10]),
        carrying_capacity=40,
        carrying_capacity_classes=[1, 2],
    )
    pop.enforce_carrying_capacity(rng=np.random.default_rng(1), demo_noise=demo_noise)
    assert int(pop.female[0]) == int(pop.male[0]) == 50
    assert int(pop.female[1:].sum() + pop.male[1:].sum()) == 40


def test_lethal_equivalents_can_differ_by_class() -> None:
    spec = InbreedingDepressionConfig(
        enabled=True,
        lethal_equivalents_survival=[1.0, 0.3],
        b_on_fertility=0.1,
        survival_classes=[0, 1],
        fertility_classes=[1, 2],
    )
    state = GeneticsState(ne_n_ratio=1.0, ne_window=1, inbreeding_coefficient=0.5, gene_diversity=1)
    surv, fert = state.inbreeding_depression_multipliers(spec, classes=3)
    assert surv == pytest.approx([math.exp(-0.5), math.exp(-0.15), 1.0])
    assert fert == pytest.approx([1.0, math.exp(-0.015), 1.0])

    state.load_fraction = 0.5
    surv, _ = state.inbreeding_depression_multipliers(spec, classes=3)
    assert surv == pytest.approx([math.exp(-0.25), math.exp(-0.075), 1.0])


def test_purging_removes_load_in_step_with_drift() -> None:
    state = GeneticsState(
        ne_n_ratio=1.0,
        ne_window=1,
        inbreeding_coefficient=0.2,
        gene_diversity=0.8,
        purging_coefficient=4.0,
    )
    state.drift_step(census=10)
    assert state.inbreeding_coefficient == pytest.approx(0.24)
    assert state.load_fraction == pytest.approx(1.0 - 4.0 * 0.04)
    state.drift_step(census=0)
    assert state.load_fraction == 1.0


def _config() -> dict[str, object]:
    return pypva.config.template_config().to_dict()


@pytest.mark.parametrize(
    "options",
    [
        {"birth_timing": "sometimes"},
        {"mating_system": "polyandrous"},
        {"carrying_capacity_classes": []},
        {"carrying_capacity_classes": [9]},
        {"carrying_capacity_classes": [1, 1]},
        {"carrying_capacity_classes": [1], "density_dependence": "births_cap"},
    ],
)
def test_invalid_population_options_are_rejected(options: dict[str, object]) -> None:
    raw = copy.deepcopy(_config())
    raw["model"]["population"].update(options)  # type: ignore[index]
    with pytest.raises(ConfigError, match=next(iter(options))):
        from_dict(raw)


@pytest.mark.parametrize(
    "options",
    [
        {"lethal_equivalents_survival": [1.0, 0.3], "survival_classes": [0]},
        {"lethal_equivalents_survival": [-1.0], "survival_classes": [0]},
        {"purging_coefficient": -1.0},
    ],
)
def test_invalid_inbreeding_options_are_rejected(options: dict[str, object]) -> None:
    raw = copy.deepcopy(_config())
    raw["model"]["genetics"]["inbreeding_depression"].update(options)  # type: ignore[index]
    with pytest.raises(ConfigError, match=next(iter(options))):
        from_dict(raw)
