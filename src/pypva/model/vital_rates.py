from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _normalize_columns(matrix: np.ndarray) -> np.ndarray:
    """Return a copy of `matrix` with each column normalized to sum to 1 when possible."""
    mat = np.asarray(matrix, dtype=float)
    out = mat.copy()
    col_sums = out.sum(axis=0)
    for j, s in enumerate(col_sums):
        if s > 0.0:
            out[:, j] = out[:, j] / float(s)
    return out


def _clip_transition_columns_to_one(matrix: np.ndarray) -> np.ndarray:
    """Ensure each column sums to <= 1 by scaling down columns with sum > 1."""
    mat = np.asarray(matrix, dtype=float)
    out = mat.copy()
    col_sums = out.sum(axis=0)
    for j, s in enumerate(col_sums):
        if s > 1.0:
            out[:, j] = out[:, j] / float(s)
    return out


@dataclass(frozen=True, slots=True)
class VitalRates:
    """Structured vital rates for two sexes.

    The engine represents survival + stage transitions using an *unconditional*
    transition matrix `T`:

    - `T[i, j]` is the probability that an individual in stage/age class `j`
      survives and ends in class `i` after one time step.
    - Each column sum is in `[0, 1]` (death probability is `1 - sum(T[:, j])`).

    Births are generated from females using per-class fertility rates and added to class 0.
    """

    female_transition_matrix: np.ndarray
    male_transition_matrix: np.ndarray
    female_fertility: np.ndarray
    male_fertility: np.ndarray
    env_sd_survival: float = 0.0
    env_sd_fertility: float = 0.0
    env_corr_survival: np.ndarray | None = None
    env_corr_fertility: np.ndarray | None = None
    env_rho_surv_fertility: float = 0.0

    @property
    def classes(self) -> int:
        return int(self.female_transition_matrix.shape[0])

    @staticmethod
    def from_age_survival(
        *,
        female_survival: np.ndarray,
        male_survival: np.ndarray,
        female_fertility: np.ndarray,
        male_fertility: np.ndarray,
        env_sd_survival: float = 0.0,
        env_sd_fertility: float = 0.0,
        env_corr_survival: np.ndarray | None = None,
        env_corr_fertility: np.ndarray | None = None,
        env_rho_surv_fertility: float = 0.0,
    ) -> VitalRates:
        """Create an age-structured VitalRates where survivors shift forward with a plus-group."""
        f_surv = np.asarray(female_survival, dtype=float)
        m_surv = np.asarray(male_survival, dtype=float)
        f_fert = np.asarray(female_fertility, dtype=float)
        m_fert = np.asarray(male_fertility, dtype=float)

        n = int(f_surv.shape[0])
        if n <= 0:
            raise ValueError("Must have at least 1 class")
        if m_surv.shape[0] != n or f_fert.shape[0] != n or m_fert.shape[0] != n:
            raise ValueError("Array length mismatch in VitalRates.from_age_survival")

        f_T = np.zeros((n, n), dtype=float)
        m_T = np.zeros((n, n), dtype=float)
        if n == 1:
            f_T[0, 0] = float(np.clip(f_surv[0], 0.0, 1.0))
            m_T[0, 0] = float(np.clip(m_surv[0], 0.0, 1.0))
        else:
            for j in range(n - 1):
                f_T[j + 1, j] = float(np.clip(f_surv[j], 0.0, 1.0))
                m_T[j + 1, j] = float(np.clip(m_surv[j], 0.0, 1.0))
            f_T[n - 1, n - 1] = float(np.clip(f_surv[n - 1], 0.0, 1.0))
            m_T[n - 1, n - 1] = float(np.clip(m_surv[n - 1], 0.0, 1.0))

        return VitalRates(
            female_transition_matrix=f_T,
            male_transition_matrix=m_T,
            female_fertility=f_fert,
            male_fertility=m_fert,
            env_sd_survival=float(env_sd_survival),
            env_sd_fertility=float(env_sd_fertility),
            env_corr_survival=env_corr_survival,
            env_corr_fertility=env_corr_fertility,
            env_rho_surv_fertility=float(env_rho_surv_fertility),
        )

    def apply_environmental_noise(
        self, rng: np.random.Generator
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return transition matrices and fertility arrays with environmental noise applied.

        Environmental noise is implemented as a multivariate normal deviate applied as a
        *multiplicative* factor to:

        - survival-by-origin-class (transition-matrix columns), and
        - fertility-by-class.

        Correlation is controlled by optional correlation matrices stored on this object.
        If both `env_sd_survival` and `env_sd_fertility` are 0, the method still draws the
        underlying random deviates to keep RNG streams aligned across scenario comparisons
        (the multipliers collapse to 1.0 when SDs are 0).
        """
        f_T = self.female_transition_matrix
        m_T = self.male_transition_matrix
        f_fert = self.female_fertility
        m_fert = self.male_fertility

        n = int(f_T.shape[1])
        corr_surv = self.env_corr_survival
        corr_fert = self.env_corr_fertility
        if corr_surv is None:
            corr_surv = np.eye(n, dtype=float)
        if corr_fert is None:
            corr_fert = np.eye(n, dtype=float)

        rho = float(self.env_rho_surv_fertility)
        joint = np.block(
            [
                [corr_surv, rho * np.eye(n, dtype=float)],
                [rho * np.eye(n, dtype=float), corr_fert],
            ]
        )

        # Draw correlated standard normals.
        z = rng.normal(0.0, 1.0, size=2 * n)
        try:
            chol = np.linalg.cholesky(joint + (1e-12 * np.eye(2 * n)))
        except np.linalg.LinAlgError:
            # Be robust to tiny numerical issues; configs should validate PSD, so this
            # should only happen due to floating point noise.
            chol = np.linalg.cholesky(joint + (1e-8 * np.eye(2 * n)))
        corr_z = chol @ z
        z_surv = corr_z[:n]
        z_fert = corr_z[n:]

        surv_mult = np.clip(1.0 + float(self.env_sd_survival) * z_surv, 0.0, None)
        fert_mult = np.clip(1.0 + float(self.env_sd_fertility) * z_fert, 0.0, None)

        f_T2 = _clip_transition_columns_to_one(f_T * surv_mult[None, :])
        m_T2 = _clip_transition_columns_to_one(m_T * surv_mult[None, :])
        f_fert2 = np.clip(f_fert * fert_mult, 0.0, None)
        m_fert2 = np.clip(m_fert * fert_mult, 0.0, None)

        return f_T2, m_T2, f_fert2, m_fert2

    def apply_parameter_uncertainty(
        self,
        *,
        survival_multiplier: float = 1.0,
        fertility_multiplier: float = 1.0,
    ) -> VitalRates:
        """Return new vital rates with per-replicate parameter uncertainty applied."""
        surv = float(survival_multiplier)
        fert = float(fertility_multiplier)

        f_T = _clip_transition_columns_to_one(self.female_transition_matrix * surv)
        m_T = _clip_transition_columns_to_one(self.male_transition_matrix * surv)
        f_fert = np.clip(self.female_fertility * fert, 0.0, None)
        m_fert = np.clip(self.male_fertility * fert, 0.0, None)

        return VitalRates(
            female_transition_matrix=f_T,
            male_transition_matrix=m_T,
            female_fertility=f_fert,
            male_fertility=m_fert,
            env_sd_survival=self.env_sd_survival,
            env_sd_fertility=self.env_sd_fertility,
            env_corr_survival=self.env_corr_survival,
            env_corr_fertility=self.env_corr_fertility,
            env_rho_surv_fertility=self.env_rho_surv_fertility,
        )

    def apply_multipliers(
        self,
        *,
        survival_multipliers: np.ndarray,
        fertility_multipliers: np.ndarray,
        keep_env_sd: bool = False,
    ) -> VitalRates:
        """Return new vital rates with per-step multipliers applied.

        This is used to implement spatially correlated environmental variation across
        patches in metapopulation simulations.

        `survival_multipliers` applies per origin class/column.
        `fertility_multipliers` applies per class to fertility rates.
        """
        surv = np.asarray(survival_multipliers, dtype=float)
        fert = np.asarray(fertility_multipliers, dtype=float)

        if surv.ndim != 1 or fert.ndim != 1:
            raise ValueError("multipliers must be 1D arrays")
        if surv.shape[0] != self.female_transition_matrix.shape[1]:
            raise ValueError("survival_multipliers length mismatch")
        if fert.shape[0] != self.female_fertility.shape[0]:
            raise ValueError("fertility_multipliers length mismatch")

        f_T = _clip_transition_columns_to_one(self.female_transition_matrix * surv[None, :])
        m_T = _clip_transition_columns_to_one(self.male_transition_matrix * surv[None, :])
        f_fert = np.clip(self.female_fertility * fert, 0.0, None)
        m_fert = np.clip(self.male_fertility * fert, 0.0, None)

        return VitalRates(
            female_transition_matrix=f_T,
            male_transition_matrix=m_T,
            female_fertility=f_fert,
            male_fertility=m_fert,
            env_sd_survival=self.env_sd_survival if keep_env_sd else 0.0,
            env_sd_fertility=self.env_sd_fertility if keep_env_sd else 0.0,
            env_corr_survival=self.env_corr_survival if keep_env_sd else None,
            env_corr_fertility=self.env_corr_fertility if keep_env_sd else None,
            env_rho_surv_fertility=self.env_rho_surv_fertility if keep_env_sd else 0.0,
        )

    def normalized_transitions(self) -> tuple[np.ndarray, np.ndarray]:
        """Return conditional transition probability matrices (columns sum to 1 when survival>0)."""
        f = _normalize_columns(self.female_transition_matrix)
        m = _normalize_columns(self.male_transition_matrix)
        return f, m
