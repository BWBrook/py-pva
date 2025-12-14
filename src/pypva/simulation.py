from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .config import PVAConfig
from .model.catastrophe import Catastrophe
from .model.population import Population
from .model.vital_rates import VitalRates


@dataclass(frozen=True, slots=True)
class SimulationResult:
    trajectories: list[pd.DataFrame]
    quasi_extinction_times: list[float]
    q_threshold: int
    replicate_seeds: list[int]
    parameter_uncertainty_enabled: bool

    def summary_dict(self) -> dict[str, Any]:
        n_replicates = len(self.quasi_extinction_times)
        n_extinct = sum(1 for t in self.quasi_extinction_times if t < np.inf)
        quasi_extinction_probability = n_extinct / n_replicates if n_replicates else float("nan")
        times = [t for t in self.quasi_extinction_times if t < np.inf]
        mean_time = float(np.mean(times)) if times else float("nan")
        median_time = float(np.median(times)) if times else float("nan")
        return {
            "replicates": n_replicates,
            "quasi_extinct": n_extinct,
            "quasi_extinction_probability": quasi_extinction_probability,
            "mean_time_to_quasi_extinction": mean_time,
            "median_time_to_quasi_extinction": median_time,
            "q_threshold": self.q_threshold,
            "parameter_uncertainty_enabled": bool(self.parameter_uncertainty_enabled),
        }


def run_simulation(config: PVAConfig) -> SimulationResult:
    """Run the configured simulation and return trajectories + quasi-extinction stats."""
    cfg = config.resolved_seed()
    cfg.validate()

    model = cfg.model
    vital_rates = VitalRates(
        female_survival=np.asarray(model.vital_rates.female_survival, dtype=float),
        male_survival=np.asarray(model.vital_rates.male_survival, dtype=float),
        female_fertility=np.asarray(model.vital_rates.female_fertility, dtype=float),
        male_fertility=np.asarray(model.vital_rates.male_fertility, dtype=float),
        env_sd_survival=float(model.vital_rates.env_sd_survival),
        env_sd_fertility=float(model.vital_rates.env_sd_fertility),
    )

    catastrophe: Catastrophe | None = None
    if model.catastrophe.is_enabled():
        catastrophe = Catastrophe(
            probability=float(model.catastrophe.probability),
            mortality_rate=float(model.catastrophe.mortality_rate),
        )

    base_seed = int(cfg.simulation.seed) if cfg.simulation.seed is not None else 0
    seed_seq = np.random.SeedSequence(base_seed)
    children = seed_seq.spawn(cfg.simulation.replicates)
    replicate_seeds = [int(ss.generate_state(1, dtype=np.uint32)[0]) for ss in children]

    trajectories: list[pd.DataFrame] = []
    quasi_extinction_times: list[float] = []

    for seed in replicate_seeds:
        seed_seq_rep = np.random.SeedSequence(seed)
        param_ss, process_ss = seed_seq_rep.spawn(2)
        param_rng = np.random.default_rng(param_ss)
        rng = np.random.default_rng(process_ss)

        rep_vital_rates = vital_rates
        if cfg.uncertainty.enabled:
            rep_vital_rates = rep_vital_rates.apply_parameter_uncertainty(
                param_rng,
                sd_survival=float(cfg.uncertainty.sd_survival),
                sd_fertility=float(cfg.uncertainty.sd_fertility),
            )
        pop = Population(
            female=np.asarray(model.population.initial_females, dtype=int),
            male=np.asarray(model.population.initial_males, dtype=int),
            carrying_capacity=model.population.carrying_capacity,
            density_dependence=str(model.population.density_dependence),
            reproduction_age=model.population.reproduction_age,
            male_birth_prop=float(model.population.male_birth_prop),
        )

        records: list[dict[str, int]] = []
        records.append(
            {
                "generation": 0,
                "female": int(pop.female.sum()),
                "male": int(pop.male.sum()),
                "total": pop.total_population(),
            }
        )

        extinct_at: float = np.inf
        for gen in range(1, cfg.simulation.time_steps + 1):
            pop.advance_generation(
                rep_vital_rates,
                rng=rng,
                catastrophe=catastrophe,
                demo_noise=cfg.simulation.demo_noise,
                env_noise=cfg.simulation.env_noise,
            )
            total_size = pop.total_population()
            records.append(
                {
                    "generation": gen,
                    "female": int(pop.female.sum()),
                    "male": int(pop.male.sum()),
                    "total": int(total_size),
                }
            )
            if pop.is_quasi_extinct(cfg.simulation.q_threshold):
                extinct_at = gen
                break

        if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
            for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})

        trajectories.append(pd.DataFrame.from_records(records))
        quasi_extinction_times.append(extinct_at)

    return SimulationResult(
        trajectories=trajectories,
        quasi_extinction_times=quasi_extinction_times,
        q_threshold=cfg.simulation.q_threshold,
        replicate_seeds=replicate_seeds,
        parameter_uncertainty_enabled=bool(cfg.uncertainty.enabled),
    )
