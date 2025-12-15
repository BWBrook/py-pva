from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import QuasiExtinctionConfig
from .catastrophe import Catastrophe
from .sampling import deterministic_multinomial
from .vital_rates import VitalRates


@dataclass(slots=True)
class Population:
    """Class-structured population state for two sexes.

    This is used for both age-structured (Leslie-like) and stage-structured
    (Lefkovitch-like) models; the model structure is determined by the configured
    transition matrix in `VitalRates`.
    """

    female: np.ndarray
    male: np.ndarray
    carrying_capacity: int | None = None
    density_dependence: str = "posthoc_cap"
    reproduction_age: int = 1
    reproduction_stages: list[int] | None = None
    male_birth_prop: float = 0.5

    def total_population(self) -> int:
        return int(self.female.sum() + self.male.sum())

    def is_quasi_extinct(self, spec: QuasiExtinctionConfig) -> bool:
        return spec.is_met(female=int(self.female.sum()), male=int(self.male.sum()))

    def advance_generation(
        self,
        vital_rates: VitalRates,
        *,
        rng: np.random.Generator,
        catastrophe: Catastrophe | None = None,
        demo_noise: bool = True,
        env_noise: bool = True,
        enforce_carrying_capacity: bool = True,
    ) -> None:
        if env_noise:
            f_T, m_T, f_fertility, _ = vital_rates.apply_environmental_noise(rng)
        else:
            f_T = vital_rates.female_transition_matrix
            m_T = vital_rates.male_transition_matrix
            f_fertility = vital_rates.female_fertility

        classes = int(self.female.shape[0])
        new_f = np.zeros_like(self.female, dtype=int)
        new_m = np.zeros_like(self.male, dtype=int)

        # Survival + transition: multinomial allocation across destination classes + death.
        for j in range(classes):
            n_f = int(self.female[j])
            n_m = int(self.male[j])

            pf_dest = np.asarray(f_T[:, j], dtype=float)
            pm_dest = np.asarray(m_T[:, j], dtype=float)
            pf_death = max(0.0, 1.0 - float(pf_dest.sum()))
            pm_death = max(0.0, 1.0 - float(pm_dest.sum()))

            pf = np.concatenate([[pf_death], pf_dest])
            pm = np.concatenate([[pm_death], pm_dest])

            if demo_noise:
                alloc_f = rng.multinomial(n_f, pf / float(pf.sum()) if pf.sum() > 0 else pf)
                alloc_m = rng.multinomial(n_m, pm / float(pm.sum()) if pm.sum() > 0 else pm)
            else:
                alloc_f = deterministic_multinomial(n_f, pf)
                alloc_m = deterministic_multinomial(n_m, pm)

            new_f += alloc_f[1:].astype(int, copy=False)
            new_m += alloc_m[1:].astype(int, copy=False)

        # Reproduction: births from configured female classes.
        if self.reproduction_stages is not None:
            repro_classes = [int(i) for i in self.reproduction_stages]
        else:
            repro_classes = list(range(int(self.reproduction_age), classes))

        births = 0
        for i in repro_classes:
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
        if enforce_carrying_capacity and self.carrying_capacity is not None:
            total = int(new_f.sum() + new_m.sum())
            if total > self.carrying_capacity and total > 0:
                if demo_noise:
                    counts = np.concatenate(
                        [new_f.astype(int, copy=False), new_m.astype(int, copy=False)]
                    )
                    probs = counts / float(total)
                    sampled = rng.multinomial(self.carrying_capacity, probs)
                    new_f = sampled[:classes].astype(int)
                    new_m = sampled[classes:].astype(int)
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
                    new_f = floored[:classes].astype(int)
                    new_m = floored[classes:].astype(int)

        self.female = new_f
        self.male = new_m

    def enforce_carrying_capacity(
        self,
        *,
        rng: np.random.Generator,
        demo_noise: bool = True,
    ) -> None:
        """Apply the strict `<=K` carrying-capacity bound to the current state in-place."""
        if self.carrying_capacity is None:
            return

        classes = int(self.female.shape[0])
        total = int(self.female.sum() + self.male.sum())
        if total <= self.carrying_capacity or total <= 0:
            return

        if demo_noise:
            counts = np.concatenate(
                [self.female.astype(int, copy=False), self.male.astype(int, copy=False)]
            )
            probs = counts / float(total)
            sampled = rng.multinomial(self.carrying_capacity, probs)
            self.female = sampled[:classes].astype(int)
            self.male = sampled[classes:].astype(int)
            return

        ratio = float(self.carrying_capacity) / float(total)
        scaled = np.concatenate(
            [self.female.astype(float) * ratio, self.male.astype(float) * ratio]
        )
        floored = np.floor(scaled).astype(int)
        remainder = int(self.carrying_capacity - floored.sum())
        if remainder > 0:
            frac = scaled - floored
            for idx in np.argsort(-frac)[:remainder]:
                floored[int(idx)] += 1
        self.female = floored[:classes].astype(int)
        self.male = floored[classes:].astype(int)
