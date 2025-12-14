from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class Catastrophe:
    """A stochastic catastrophe causing mass mortality."""

    probability: float
    mortality_rate: float

    def occurs(self, rng: np.random.Generator) -> bool:
        return bool(rng.random() < self.probability)

    def apply(
        self,
        female: np.ndarray,
        male: np.ndarray,
        *,
        rng: np.random.Generator,
        demo_noise: bool = True,
    ) -> None:
        """Apply the catastrophe in-place to the given population arrays."""
        if not self.occurs(rng):
            return
        self.apply_mortality(female, male, rng=rng, demo_noise=demo_noise)

    def apply_mortality(
        self,
        female: np.ndarray,
        male: np.ndarray,
        *,
        rng: np.random.Generator,
        demo_noise: bool = True,
    ) -> None:
        """Apply mortality deterministically/stochastically (no event draw).

        This is used for regional catastrophes where the event draw is shared across
        multiple patches, but survival is still applied independently within each patch.
        """
        survival_fraction = 1.0 - self.mortality_rate
        for i in range(len(female)):
            if demo_noise:
                female[i] = rng.binomial(int(female[i]), survival_fraction)
                male[i] = rng.binomial(int(male[i]), survival_fraction)
            else:
                female[i] = round(float(female[i]) * survival_fraction)
                male[i] = round(float(male[i]) * survival_fraction)
