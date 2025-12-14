from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .catastrophe import Catastrophe
from .vital_rates import VitalRates


@dataclass(slots=True)
class Population:
    """Age-structured population state for two sexes."""

    female: np.ndarray
    male: np.ndarray
    carrying_capacity: int | None = None
    density_dependence: str = "posthoc_cap"
    reproduction_age: int = 1
    male_birth_prop: float = 0.5

    def total_population(self) -> int:
        return int(self.female.sum() + self.male.sum())

    def is_quasi_extinct(self, q_threshold: int) -> bool:
        return self.total_population() <= q_threshold

    def advance_generation(
        self,
        vital_rates: VitalRates,
        *,
        rng: np.random.Generator,
        catastrophe: Catastrophe | None = None,
        demo_noise: bool = True,
        env_noise: bool = True,
    ) -> None:
        if env_noise:
            f_survival, m_survival, f_fertility, _ = vital_rates.apply_environmental_noise(rng)
        else:
            f_survival = vital_rates.female_survival
            m_survival = vital_rates.male_survival
            f_fertility = vital_rates.female_fertility

        age_classes = len(self.female)
        new_f = np.zeros_like(self.female, dtype=int)
        new_m = np.zeros_like(self.male, dtype=int)

        # Survival: shift individuals from age i to i+1, keeping the last class as a plus-group.
        for i in range(age_classes - 1):
            if demo_noise:
                surv_f = rng.binomial(int(self.female[i]), float(f_survival[i]))
                surv_m = rng.binomial(int(self.male[i]), float(m_survival[i]))
            else:
                surv_f = round(float(self.female[i]) * float(f_survival[i]))
                surv_m = round(float(self.male[i]) * float(m_survival[i]))
            new_f[i + 1] += int(surv_f)
            new_m[i + 1] += int(surv_m)

        # Last age class survival (plus-group).
        if demo_noise:
            surv_f = rng.binomial(int(self.female[-1]), float(f_survival[-1]))
            surv_m = rng.binomial(int(self.male[-1]), float(m_survival[-1]))
        else:
            surv_f = round(float(self.female[-1]) * float(f_survival[-1]))
            surv_m = round(float(self.male[-1]) * float(m_survival[-1]))
        new_f[-1] += int(surv_f)
        new_m[-1] += int(surv_m)

        # Reproduction: births from females at or above reproduction_age.
        births = 0
        for i in range(self.reproduction_age, age_classes):
            n_females = int(new_f[i])
            rate = float(f_fertility[i])
            if demo_noise:
                births += int(rng.poisson(n_females * rate))
            else:
                births += round(n_females * rate)

        # Density dependence option: limit births to remaining capacity (if configured).
        if self.carrying_capacity is not None and self.density_dependence == "births_cap":
            survivors_total = int(new_f.sum() + new_m.sum())
            remaining = int(self.carrying_capacity - survivors_total)
            if remaining <= 0:
                births = 0
            elif births > remaining:
                births = remaining

        if births > 0:
            if demo_noise:
                n_male_births = int(rng.binomial(births, self.male_birth_prop))
            else:
                n_male_births = round(births * self.male_birth_prop)
            n_female_births = births - n_male_births
        else:
            n_female_births = 0
            n_male_births = 0

        new_f[0] += int(n_female_births)
        new_m[0] += int(n_male_births)

        if catastrophe is not None:
            catastrophe.apply(new_f, new_m, rng=rng, demo_noise=demo_noise)

        # Carrying capacity (strict bound).
        if self.carrying_capacity is not None:
            total = int(new_f.sum() + new_m.sum())
            if total > self.carrying_capacity and total > 0:
                if demo_noise:
                    counts = np.concatenate(
                        [new_f.astype(int, copy=False), new_m.astype(int, copy=False)]
                    )
                    probs = counts / float(total)
                    sampled = rng.multinomial(self.carrying_capacity, probs)
                    new_f = sampled[:age_classes].astype(int)
                    new_m = sampled[age_classes:].astype(int)
                else:
                    ratio = float(self.carrying_capacity) / float(total)
                    scaled = np.concatenate(
                        [new_f.astype(float) * ratio, new_m.astype(float) * ratio]
                    )
                    floored = np.floor(scaled).astype(int)
                    remainder = int(self.carrying_capacity - floored.sum())
                    if remainder > 0:
                        frac = scaled - floored
                        for idx in np.argsort(-frac)[:remainder]:
                            floored[int(idx)] += 1
                    new_f = floored[:age_classes].astype(int)
                    new_m = floored[age_classes:].astype(int)

        self.female = new_f
        self.male = new_m
