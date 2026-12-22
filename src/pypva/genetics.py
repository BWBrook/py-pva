from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .config import GeneticsConfig, GeneticsSourceConfig, InbreedingDepressionConfig


def _clip01(x: float) -> float:
    return float(min(1.0, max(0.0, float(x))))


def _harmonic_mean_int(values: list[int]) -> float:
    """Harmonic mean of positive integers.

    Returns 0.0 when the list is empty or all values are <= 0.
    """
    if not values:
        return 0.0
    denom = 0.0
    n_pos = 0
    for v in values:
        if int(v) <= 0:
            continue
        denom += 1.0 / float(v)
        n_pos += 1
    if n_pos <= 0 or denom <= 0.0:
        return 0.0
    return float(n_pos) / denom


@dataclass(slots=True)
class GeneticsState:
    """Proxy genetics state tracked per replicate (and per patch in metapop runs).

    This module is intentionally a *proxy* suitable for matrix-based PVA models:

    - `inbreeding_coefficient` is updated deterministically via drift using an `Ne` proxy.
    - `gene_diversity` is a 0..1 proxy for expected heterozygosity (relative to a baseline),
      updated deterministically by drift.

    The state supports simple mixing for introductions / immigration:
    weighted averages by the number of incoming individuals. Introductions change `F` and gene
    diversity but leave `load_fraction` alone; dispersal among patches mixes all three.
    """

    ne_n_ratio: float
    ne_window: int
    inbreeding_coefficient: float
    gene_diversity: float

    n_history: list[int] = field(default_factory=list)
    last_ne: int = 0
    purging_coefficient: float = 0.0
    load_fraction: float = 1.0  # share of the initial lethal equivalents not yet purged

    @staticmethod
    def from_config(config: GeneticsConfig, *, initial_census: int) -> GeneticsState:
        f0 = _clip01(float(config.initial_inbreeding_coefficient))
        gd0 = (
            _clip01(float(config.initial_gene_diversity))
            if config.initial_gene_diversity is not None
            else _clip01(1.0 - f0)
        )
        state = GeneticsState(
            ne_n_ratio=float(config.ne_n_ratio),
            ne_window=int(config.ne_window),
            inbreeding_coefficient=f0,
            gene_diversity=gd0,
            purging_coefficient=float(config.inbreeding_depression.purging_coefficient),
        )
        state._reset_history(int(initial_census))
        if int(initial_census) <= 0:
            state.inbreeding_coefficient = 1.0
            state.gene_diversity = 0.0
            state.last_ne = 0
        return state

    def _reset_history(self, n_census: int) -> None:
        n = int(max(0, n_census))
        self.n_history = [n]
        self.last_ne = 0

    def mix_incoming(
        self,
        *,
        current_census: int,
        incoming_census: int,
        source: GeneticsSourceConfig,
    ) -> None:
        """Mix incoming individuals into the current population genetics state."""
        n_cur = int(max(0, current_census))
        n_in = int(max(0, incoming_census))
        if n_in <= 0:
            return
        total = n_cur + n_in
        if total <= 0:  # pragma: no cover
            return

        w_cur = float(n_cur) / float(total)
        w_in = float(n_in) / float(total)

        self.inbreeding_coefficient = _clip01(
            w_cur * float(self.inbreeding_coefficient) + w_in * float(source.inbreeding_coefficient)
        )
        self.gene_diversity = _clip01(
            w_cur * float(self.gene_diversity) + w_in * float(source.gene_diversity)
        )

    def drift_step(self, *, census: int) -> int:
        """Advance drift by one time step, returning the effective population size proxy `Ne`."""
        n = int(census)
        if n <= 0:
            # Extinct population: keep stable outputs (no NaNs). Recolonization / rescue will
            # overwrite these via `mix_incoming` with current_census=0.
            self._reset_history(0)
            self.inbreeding_coefficient = 1.0
            self.gene_diversity = 0.0
            self.last_ne = 0
            self.load_fraction = 1.0
            return 0

        # Recolonization / recovery after extinction: reset the Ne window to avoid a
        # history dominated by zeros.
        if self.n_history and int(self.n_history[-1]) <= 0:
            self._reset_history(n)
        else:
            self.n_history.append(n)
            if len(self.n_history) > int(self.ne_window):
                self.n_history = self.n_history[-int(self.ne_window) :]

        hm = _harmonic_mean_int([max(1, int(x)) for x in self.n_history])
        ne = int(max(1, math.floor(float(self.ne_n_ratio) * hm)))
        self.last_ne = ne

        f = float(self.inbreeding_coefficient)
        # Standard inbreeding recursion: F_{t+1} = F_t + (1 - F_t) / (2 Ne)
        delta_f = (1.0 - f) / (2.0 * float(ne))
        f_next = f + delta_f
        self.load_fraction *= max(0.0, 1.0 - float(self.purging_coefficient) * delta_f)
        self.inbreeding_coefficient = _clip01(f_next)

        # Expected heterozygosity recursion: H_{t+1} = H_t * (1 - 1/(2 Ne))
        gd = float(self.gene_diversity)
        gd_next = gd * (1.0 - (1.0 / (2.0 * float(ne))))
        self.gene_diversity = _clip01(gd_next)

        return ne

    def inbreeding_depression_multipliers(
        self,
        spec: InbreedingDepressionConfig,
        *,
        classes: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return (survival_multipliers, fertility_multipliers) arrays."""
        n = int(classes)
        surv = np.ones(n, dtype=float)
        fert = np.ones(n, dtype=float)
        if not bool(spec.enabled):
            return surv, fert

        f = float(self.inbreeding_coefficient)
        if f <= 0.0:
            return surv, fert

        raw = spec.lethal_equivalents_survival
        load = float(self.load_fraction)
        by_class = np.asarray(spec.lethal_equivalents_by_class(classes=n), dtype=float) * load
        surv *= np.exp(-by_class * f)

        if spec.fertility_classes is not None and float(spec.b_on_fertility) > 0.0:
            # A single value describes the whole population, so it applies to any fertility class.
            fert_load = by_class if isinstance(raw, list) else np.full(n, float(raw) * load)
            idx_fert = np.asarray([int(i) for i in spec.fertility_classes], dtype=int)
            fert[idx_fert] *= np.exp(-fert_load[idx_fert] * float(spec.b_on_fertility) * f)

        return surv, fert
