"""Average growth implied by a configuration, without running a simulation."""

from __future__ import annotations

import numpy as np

from .config import PVAConfig
from .genetics import GeneticsState


def expected_growth_rate(config: PVAConfig) -> float:
    """Return the yearly growth multiplier (lambda) for a small population in an average year.

    1.0 is stable, 1.05 grows 5% per time step and 0.9 shrinks 10%. It uses survival, breeding and
    the starting level of inbreeding. It leaves out crowding, catastrophes, trends, management,
    chance and any shortage of mates, so real populations usually do worse than this suggests.
    """
    model = config.model
    if model.population is None:
        raise ValueError("expected_growth_rate needs a single population, not a metapopulation")
    population = model.population
    rates = model.vital_rates.to_vital_rates()
    if model.genetics.enabled:
        census = sum(population.initial_females) + sum(population.initial_males)
        state = GeneticsState.from_config(model.genetics, initial_census=max(1, census))
        survival, fertility = state.inbreeding_depression_multipliers(
            model.genetics.inbreeding_depression, classes=rates.classes
        )
        rates = rates.apply_multipliers(
            survival_multipliers=survival, fertility_multipliers=fertility
        )

    survive = np.asarray(rates.female_transition_matrix, dtype=float)
    daughters = np.asarray(rates.female_fertility, dtype=float) * (1.0 - population.male_birth_prop)
    if population.reproduction_stages is not None:
        breeds = np.isin(np.arange(rates.classes), population.reproduction_stages)
    else:
        breeds = np.arange(rates.classes) >= population.reproduction_age
    daughters = np.where(breeds, daughters, 0.0)

    projection = survive.copy()
    if population.birth_timing == "before_survival":
        projection[0] += daughters
    else:
        projection[0] += daughters @ survive
    return float(np.max(np.abs(np.linalg.eigvals(projection))))
