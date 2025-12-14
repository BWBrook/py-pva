from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class VitalRates:
    """Age-specific survival and fertility rates for two sexes."""

    female_survival: np.ndarray
    male_survival: np.ndarray
    female_fertility: np.ndarray
    male_fertility: np.ndarray
    env_sd_survival: float = 0.0
    env_sd_fertility: float = 0.0

    def apply_environmental_noise(
        self, rng: np.random.Generator
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return survival and fertility arrays with environmental noise applied."""
        if self.env_sd_survival > 0.0:
            f_survival_noise = rng.normal(
                1.0, self.env_sd_survival, size=self.female_survival.shape
            )
            m_survival_noise = rng.normal(1.0, self.env_sd_survival, size=self.male_survival.shape)
            f_survival = np.clip(self.female_survival * f_survival_noise, 0.0, 1.0)
            m_survival = np.clip(self.male_survival * m_survival_noise, 0.0, 1.0)
        else:
            f_survival = self.female_survival
            m_survival = self.male_survival

        if self.env_sd_fertility > 0.0:
            f_fertility_noise = rng.normal(
                1.0, self.env_sd_fertility, size=self.female_fertility.shape
            )
            m_fertility_noise = rng.normal(
                1.0, self.env_sd_fertility, size=self.male_fertility.shape
            )
            f_fertility = np.clip(self.female_fertility * f_fertility_noise, 0.0, None)
            m_fertility = np.clip(self.male_fertility * m_fertility_noise, 0.0, None)
        else:
            f_fertility = self.female_fertility
            m_fertility = self.male_fertility

        return f_survival, m_survival, f_fertility, m_fertility

    def apply_parameter_uncertainty(
        self,
        rng: np.random.Generator,
        *,
        sd_survival: float,
        sd_fertility: float,
    ) -> VitalRates:
        """Return a new `VitalRates` with parameter uncertainty applied once.

        This represents epistemic uncertainty about the *mean* vital rates and is
        sampled once per replicate (as configured). It is distinct from
        `apply_environmental_noise`, which perturbs rates per time step.
        """

        f_survival = self.female_survival
        m_survival = self.male_survival
        f_fertility = self.female_fertility
        m_fertility = self.male_fertility

        if sd_survival > 0.0:
            f_survival_noise = rng.normal(1.0, sd_survival, size=f_survival.shape)
            m_survival_noise = rng.normal(1.0, sd_survival, size=m_survival.shape)
            f_survival = np.clip(f_survival * f_survival_noise, 0.0, 1.0)
            m_survival = np.clip(m_survival * m_survival_noise, 0.0, 1.0)

        if sd_fertility > 0.0:
            f_fertility_noise = rng.normal(1.0, sd_fertility, size=f_fertility.shape)
            m_fertility_noise = rng.normal(1.0, sd_fertility, size=m_fertility.shape)
            f_fertility = np.clip(f_fertility * f_fertility_noise, 0.0, None)
            m_fertility = np.clip(m_fertility * m_fertility_noise, 0.0, None)

        return VitalRates(
            female_survival=f_survival,
            male_survival=m_survival,
            female_fertility=f_fertility,
            male_fertility=m_fertility,
            env_sd_survival=self.env_sd_survival,
            env_sd_fertility=self.env_sd_fertility,
        )
