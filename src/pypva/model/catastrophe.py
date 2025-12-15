from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from ..config import CatastropheConfig, CatastropheEventConfig, DurationDistributionConfig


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


def sample_duration(spec: DurationDistributionConfig, rng: np.random.Generator) -> int:
    """Sample a positive integer duration."""
    if spec.dist == "fixed":
        return int(spec.value)
    if spec.dist == "geometric":
        draw = int(rng.geometric(float(spec.p)))
        if spec.max_duration is not None:
            draw = min(draw, int(spec.max_duration))
        return max(1, draw)
    # uniform_int
    draw2 = int(rng.integers(int(spec.low), int(spec.high) + 1))
    return max(1, draw2)


@dataclass(slots=True)
class CatastropheEngine:
    """Stateful catastrophe engine applying v2 catastrophe events over time."""

    events: list[CatastropheEventConfig]
    patch_names: list[str]
    patch_index: dict[str, int]

    _remaining_global: dict[str, int]
    _remaining_regional: dict[str, int]
    _remaining_local: dict[str, list[int]]
    _regional_patch_indices: dict[str, list[int]]

    @staticmethod
    def from_config(cat: CatastropheConfig, *, patch_names: list[str]) -> CatastropheEngine:
        patch_index = {name: i for i, name in enumerate(patch_names)}
        remaining_global: dict[str, int] = {}
        remaining_regional: dict[str, int] = {}
        remaining_local: dict[str, list[int]] = {}
        regional_patch_indices: dict[str, list[int]] = {}
        for e in cat.events:
            if e.scope == "global":
                remaining_global[e.id] = 0
            elif e.scope == "regional":
                remaining_regional[e.id] = 0
                assert e.patches is not None
                regional_patch_indices[e.id] = [patch_index[p] for p in e.patches]
            else:
                remaining_local[e.id] = [0 for _ in patch_names]
        return CatastropheEngine(
            events=list(cat.events),
            patch_names=list(patch_names),
            patch_index=patch_index,
            _remaining_global=remaining_global,
            _remaining_regional=remaining_regional,
            _remaining_local=remaining_local,
            _regional_patch_indices=regional_patch_indices,
        )

    def step(
        self,
        *,
        replicate: int,
        time_step: int,
        rng: np.random.Generator,
        enabled: list[bool] | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[dict[str, Any]]]:
        """Advance catastrophe state one time step and return per-patch effects.

        Returns:
        - survival_multiplier_by_patch
        - fertility_multiplier_by_patch
        - carrying_capacity_multiplier_by_patch
        - mortality_survival_fraction_by_patch (multiply counts by this after demography)
        - event_log_rows (start events only; includes duration + parameters)
        """
        n_patches = len(self.patch_names)
        surv = np.ones(n_patches, dtype=float)
        fert = np.ones(n_patches, dtype=float)
        cap = np.ones(n_patches, dtype=float)
        mort_surv = np.ones(n_patches, dtype=float)
        rows: list[dict[str, Any]] = []

        if enabled is None:
            enabled = [True for _ in range(n_patches)]

        for e in self.events:
            if e.scope == "global":
                rem = int(self._remaining_global[e.id])
                if rem <= 0 and rng.random() < float(e.probability):
                    rem = sample_duration(e.duration, rng)
                    self._remaining_global[e.id] = rem
                    rows.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "event_id": e.id,
                            "scope": "global",
                            "patch": "",
                            "duration": int(rem),
                            "probability": float(e.probability),
                            "survival_multiplier": float(e.survival_multiplier),
                            "fertility_multiplier": float(e.fertility_multiplier),
                            "carrying_capacity_multiplier": float(e.carrying_capacity_multiplier),
                            "mortality_rate": float(e.mortality_rate),
                        }
                    )
                rem = int(self._remaining_global[e.id])
                if rem > 0:
                    idxs = [i for i in range(n_patches) if enabled[i]]
                    surv[idxs] *= float(e.survival_multiplier)
                    fert[idxs] *= float(e.fertility_multiplier)
                    cap[idxs] *= float(e.carrying_capacity_multiplier)
                    mort_surv[idxs] *= 1.0 - float(e.mortality_rate)
                    self._remaining_global[e.id] = rem - 1
                continue

            if e.scope == "regional":
                rem = int(self._remaining_regional[e.id])
                if rem <= 0 and rng.random() < float(e.probability):
                    rem = sample_duration(e.duration, rng)
                    self._remaining_regional[e.id] = rem
                    rows.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "event_id": e.id,
                            "scope": "regional",
                            "patch": "",
                            "duration": int(rem),
                            "probability": float(e.probability),
                            "survival_multiplier": float(e.survival_multiplier),
                            "fertility_multiplier": float(e.fertility_multiplier),
                            "carrying_capacity_multiplier": float(e.carrying_capacity_multiplier),
                            "mortality_rate": float(e.mortality_rate),
                        }
                    )
                rem = int(self._remaining_regional[e.id])
                if rem > 0:
                    idxs = [i for i in self._regional_patch_indices[e.id] if enabled[i]]
                    surv[idxs] *= float(e.survival_multiplier)
                    fert[idxs] *= float(e.fertility_multiplier)
                    cap[idxs] *= float(e.carrying_capacity_multiplier)
                    mort_surv[idxs] *= 1.0 - float(e.mortality_rate)
                    self._remaining_regional[e.id] = rem - 1
                continue

            # local (per patch)
            rems = self._remaining_local[e.id]
            for idx in range(n_patches):
                if not enabled[idx]:
                    rems[idx] = 0
                    continue
                if rems[idx] <= 0 and rng.random() < float(e.probability):
                    rems[idx] = sample_duration(e.duration, rng)
                    rows.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "event_id": e.id,
                            "scope": "local",
                            "patch": str(self.patch_names[idx]),
                            "duration": int(rems[idx]),
                            "probability": float(e.probability),
                            "survival_multiplier": float(e.survival_multiplier),
                            "fertility_multiplier": float(e.fertility_multiplier),
                            "carrying_capacity_multiplier": float(e.carrying_capacity_multiplier),
                            "mortality_rate": float(e.mortality_rate),
                        }
                    )
                if rems[idx] > 0:
                    surv[idx] *= float(e.survival_multiplier)
                    fert[idx] *= float(e.fertility_multiplier)
                    cap[idx] *= float(e.carrying_capacity_multiplier)
                    mort_surv[idx] *= 1.0 - float(e.mortality_rate)
                    rems[idx] -= 1
            self._remaining_local[e.id] = rems

        return surv, fert, cap, mort_surv, rows
