from __future__ import annotations

import dataclasses
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True, slots=True)
class LifeTableSpec:
    """Minimal life-table style input for deriving an age-structured model."""

    lx: list[float]
    mx: list[float]
    plus_group_survival: float = 0.0
    male_birth_prop: float = 0.5

    def validate(self) -> None:
        if len(self.lx) <= 0:
            raise ValueError("lx must have at least 1 entry")
        if len(self.mx) != len(self.lx):
            raise ValueError("mx length must match lx length")
        if any(float(x) < 0.0 for x in self.lx):
            raise ValueError("lx must be >= 0")
        if any(float(x) < 0.0 for x in self.mx):
            raise ValueError("mx must be >= 0")
        if not (0.0 <= float(self.plus_group_survival) <= 1.0):
            raise ValueError("plus_group_survival must be in [0, 1]")
        if not (0.0 <= float(self.male_birth_prop) <= 1.0):
            raise ValueError("male_birth_prop must be in [0, 1]")

        # Avoid division by zero surprises when deriving survival from lx.
        if float(self.lx[0]) <= 0.0:
            raise ValueError("lx[0] must be > 0 to derive survival probabilities")


def survival_from_lx(lx: Sequence[float], *, plus_group_survival: float) -> np.ndarray:
    """Derive age-specific survival probabilities from a survivorship curve `lx`."""
    lx_arr = np.asarray(list(lx), dtype=float)
    n = int(lx_arr.shape[0])
    if n <= 0:
        raise ValueError("lx must have at least 1 entry")

    surv = np.zeros(n, dtype=float)
    for i in range(n - 1):
        if lx_arr[i] <= 0.0:
            surv[i] = 0.0
        else:
            surv[i] = float(np.clip(lx_arr[i + 1] / lx_arr[i], 0.0, 1.0))
    surv[n - 1] = float(np.clip(plus_group_survival, 0.0, 1.0))
    return surv


def female_projection_matrix_postbreeding(
    *,
    female_survival: np.ndarray,
    female_fertility: np.ndarray,
    male_birth_prop: float,
) -> np.ndarray:
    """Expected projection matrix consistent with py-pva's post-survival reproduction.

    The engine advances survival first and then generates births from survivors.
    In deterministic mode, the expected update of the *female* state vector is linear.

    This helper returns an `n x n` matrix that maps `N_f(t) -> E[N_f(t+1)]` under:
    - no demographic noise,
    - no environmental noise,
    - no catastrophes,
    - no actions,
    - births added to class 0.
    """
    surv = np.asarray(female_survival, dtype=float)
    fert = np.asarray(female_fertility, dtype=float)
    if surv.ndim != 1 or fert.ndim != 1:
        raise ValueError("female_survival and female_fertility must be 1D arrays")
    if surv.shape != fert.shape:
        raise ValueError("female_survival and female_fertility length mismatch")

    n = int(surv.shape[0])
    if n <= 0:
        raise ValueError("Must have at least 1 class")

    f_T = np.zeros((n, n), dtype=float)
    if n == 1:
        f_T[0, 0] = float(np.clip(surv[0], 0.0, 1.0))
    else:
        for j in range(n - 1):
            f_T[j + 1, j] = float(np.clip(surv[j], 0.0, 1.0))
        f_T[n - 1, n - 1] = float(np.clip(surv[n - 1], 0.0, 1.0))

    female_birth_prop = float(1.0 - float(male_birth_prop))
    birth_row = female_birth_prop * (fert @ f_T)
    A = f_T.copy()
    A[0, :] = birth_row
    return A


def dominant_eigenpair(matrix: np.ndarray) -> tuple[float, np.ndarray]:
    """Return (lambda, stable_distribution) for a nonnegative projection matrix."""
    A = np.asarray(matrix, dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        raise ValueError("matrix must be square")
    if A.shape[0] == 0:
        raise ValueError("matrix must be non-empty")

    eigvals, eigvecs = np.linalg.eig(A)
    idx = int(np.argmax(eigvals.real))
    lam = float(eigvals[idx].real)
    v = eigvecs[:, idx].real

    # The eigenvector is only defined up to sign; for nonnegative matrices we
    # expect the Perron vector to have a consistent sign. Flip if needed to make
    # it nonnegative and normalize to a distribution.
    if float(v.sum()) < 0.0:
        v = -v
    v = np.clip(v, 0.0, None)

    s = float(v.sum())
    if s > 0.0:
        v = v / s
    return lam, v


def stable_hash(payload: object) -> str:
    """Return a stable sha256 hash of a JSON-serializable payload."""
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class LifeTableFitResult:
    spec: LifeTableSpec
    female_survival: list[float]
    male_survival: list[float]
    female_fertility: list[float]
    male_fertility: list[float]
    projection_matrix_female: list[list[float]]
    lambda_female: float
    stable_age_distribution_female: list[float]
    input_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": dataclasses.asdict(self.spec),
            "female_survival": list(self.female_survival),
            "male_survival": list(self.male_survival),
            "female_fertility": list(self.female_fertility),
            "male_fertility": list(self.male_fertility),
            "projection_matrix_female": [list(row) for row in self.projection_matrix_female],
            "lambda_female": float(self.lambda_female),
            "stable_age_distribution_female": list(self.stable_age_distribution_female),
            "input_hash": str(self.input_hash),
        }


def fit_life_table(spec: LifeTableSpec) -> LifeTableFitResult:
    spec.validate()

    female_surv = survival_from_lx(spec.lx, plus_group_survival=float(spec.plus_group_survival))
    female_fert = np.asarray(spec.mx, dtype=float)
    male_surv = female_surv.copy()
    male_fert = np.zeros_like(female_fert, dtype=float)

    A = female_projection_matrix_postbreeding(
        female_survival=female_surv,
        female_fertility=female_fert,
        male_birth_prop=float(spec.male_birth_prop),
    )
    lam, stable = dominant_eigenpair(A)

    input_hash = stable_hash(dataclasses.asdict(spec))

    return LifeTableFitResult(
        spec=spec,
        female_survival=[float(x) for x in female_surv.tolist()],
        male_survival=[float(x) for x in male_surv.tolist()],
        female_fertility=[float(x) for x in female_fert.tolist()],
        male_fertility=[float(x) for x in male_fert.tolist()],
        projection_matrix_female=[[float(x) for x in row] for row in A.tolist()],
        lambda_female=float(lam),
        stable_age_distribution_female=[float(x) for x in stable.tolist()],
        input_hash=input_hash,
    )
