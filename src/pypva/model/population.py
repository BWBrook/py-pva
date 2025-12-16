from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np

from ..config import AlleeEffectConfig, DensityDependenceConfig, QuasiExtinctionConfig
from ..plugins import PluginError, get_density_multiplier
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
    density_dependence: DensityDependenceConfig = dataclasses.field(
        default_factory=DensityDependenceConfig
    )
    allee: AlleeEffectConfig = dataclasses.field(default_factory=AlleeEffectConfig)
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
        env_rng: np.random.Generator | None = None,
        catastrophe: Catastrophe | None = None,
        demo_noise: bool = True,
        env_noise: bool = True,
        enforce_carrying_capacity: bool = True,
    ) -> None:
        f_T = vital_rates.female_transition_matrix
        m_T = vital_rates.male_transition_matrix
        f_fertility = vital_rates.female_fertility
        m_fertility = vital_rates.male_fertility

        # Density dependence + Allee effects are implemented as per-step multipliers
        # on survival (transition columns) and/or fertility. These are applied
        # deterministically given the current state and carrying capacity.
        classes = int(self.female.shape[0])
        survival_mult = np.ones(classes, dtype=float)
        fertility_mult = np.ones(classes, dtype=float)

        total_now = self.total_population()
        cap = self.carrying_capacity

        dd = self.density_dependence
        if cap is not None and dd.kind not in {"posthoc_cap", "births_cap"}:
            ratio = float(total_now) / float(cap) if cap > 0 else 0.0
            ratio = max(0.0, ratio)

            if dd.kind == "beverton_holt":
                m = 1.0 / (1.0 + float(dd.alpha) * (ratio ** float(dd.theta)))
            elif dd.kind == "ricker":
                m = float(np.exp(-float(dd.alpha) * (ratio ** float(dd.theta))))
            elif dd.kind == "theta_logistic":
                # theta-logistic-like: multiplier declines to 0 at N/K >= 1.
                m = max(0.0, 1.0 - (ratio ** float(dd.theta)))
            else:
                try:
                    fn = get_density_multiplier(dd.kind)
                except PluginError as exc:
                    raise ValueError(str(exc)) from None
                if fn is None:
                    raise ValueError(
                        f"Unknown density_dependence kind: {dd.kind!r} "
                        "(not built-in and no plugin found)."
                    )
                m = fn(ratio=ratio, alpha=float(dd.alpha), theta=float(dd.theta))

            m = float(m)
            if not np.isfinite(m) or not (0.0 <= m <= 1.0):
                raise ValueError(
                    f"density_dependence multiplier must be a finite float in [0,1] (got {m})"
                )

            if dd.apply_to in {"survival", "both"}:
                idxs = (
                    dd.survival_classes if dd.survival_classes is not None else list(range(classes))
                )
                survival_mult[np.asarray(idxs, dtype=int)] *= m
            if dd.apply_to in {"fertility", "both"}:
                idxs = (
                    dd.fertility_classes
                    if dd.fertility_classes is not None
                    else list(range(classes))
                )
                fertility_mult[np.asarray(idxs, dtype=int)] *= m

        al = self.allee
        if al.enabled:
            n = float(total_now)
            a = float(al.threshold)
            k = float(al.exponent)
            m = 0.0 if n <= 0.0 else float((n**k) / ((n**k) + (a**k)))
            if al.apply_to in {"survival", "both"}:
                idxs = (
                    al.survival_classes if al.survival_classes is not None else list(range(classes))
                )
                survival_mult[np.asarray(idxs, dtype=int)] *= m
            if al.apply_to in {"fertility", "both"}:
                idxs = (
                    al.fertility_classes
                    if al.fertility_classes is not None
                    else list(range(classes))
                )
                fertility_mult[np.asarray(idxs, dtype=int)] *= m

        # Apply per-step multipliers.
        f_T = f_T * survival_mult[None, :]
        m_T = m_T * survival_mult[None, :]
        f_fertility = np.clip(f_fertility * fertility_mult, 0.0, None)
        m_fertility = np.clip(m_fertility * fertility_mult, 0.0, None)

        if env_noise:
            draw_rng = rng if env_rng is None else env_rng
            tmp = VitalRates(
                female_transition_matrix=f_T,
                male_transition_matrix=m_T,
                female_fertility=f_fertility,
                male_fertility=m_fertility,
                env_sd_survival=vital_rates.env_sd_survival,
                env_sd_fertility=vital_rates.env_sd_fertility,
            )
            f_T, m_T, f_fertility, _ = tmp.apply_environmental_noise(draw_rng)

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
        if self.carrying_capacity is not None and self.density_dependence.kind == "births_cap":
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
