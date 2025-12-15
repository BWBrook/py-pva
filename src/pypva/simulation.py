from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .config import PVAConfig, QuasiExtinctionConfig
from .model.catastrophe import Catastrophe
from .model.population import Population
from .model.sampling import deterministic_multinomial
from .uncertainty import apply_capacity_multiplier, sample_multiplier


@dataclass(frozen=True, slots=True)
class SimulationResult:
    trajectories: list[pd.DataFrame]
    patch_trajectories: list[pd.DataFrame] | None
    patch_names: list[str] | None
    quasi_extinction_times: list[float]
    quasi_extinction: QuasiExtinctionConfig
    replicate_seeds: list[int]
    demo_noise_enabled: bool
    env_noise_enabled: bool
    parameter_uncertainty: dict[str, Any]
    time_step_unit: str
    time_step_length: float | None
    action_events: list[dict[str, Any]]
    configured_action_ids: list[str]

    def summary_dict(self) -> dict[str, Any]:
        n_replicates = len(self.quasi_extinction_times)
        n_extinct = sum(1 for t in self.quasi_extinction_times if t < np.inf)
        quasi_extinction_probability = n_extinct / n_replicates if n_replicates else float("nan")
        times = [t for t in self.quasi_extinction_times if t < np.inf]
        mean_time = float(np.mean(times)) if times else float("nan")
        median_time = float(np.median(times)) if times else float("nan")
        payload: dict[str, Any] = {
            "replicates": n_replicates,
            "quasi_extinct": n_extinct,
            "quasi_extinction_probability": quasi_extinction_probability,
            "mean_time_to_quasi_extinction": mean_time,
            "median_time_to_quasi_extinction": median_time,
            "quasi_extinction": {
                "criterion": self.quasi_extinction.criterion,
                "total": self.quasi_extinction.total,
                "female": self.quasi_extinction.female,
                "male": self.quasi_extinction.male,
            },
            "is_literal_extinction": bool(self.quasi_extinction.is_literal_extinction()),
            "demo_noise_enabled": bool(self.demo_noise_enabled),
            "env_noise_enabled": bool(self.env_noise_enabled),
            "metapopulation_enabled": bool(self.patch_trajectories is not None),
            "parameter_uncertainty": self.parameter_uncertainty,
            "parameter_uncertainty_enabled": bool(self.parameter_uncertainty.get("enabled", False)),
            "time_step_unit": str(self.time_step_unit),
            "time_step_length": self.time_step_length,
        }

        # Management action summary (event log is exported separately).
        counts: dict[str, int] = {}
        for ev in self.action_events:
            action_id = str(ev.get("action_id", ""))
            if action_id == "":
                continue
            counts[action_id] = counts.get(action_id, 0) + 1
        payload["management_actions"] = {
            "configured_action_ids": list(self.configured_action_ids),
            "applied_event_count": len(self.action_events),
            "applied_event_count_by_action_id": dict(sorted(counts.items())),
        }

        if self.patch_trajectories is not None and self.patch_names is not None:
            patches = list(self.patch_names)
            last_gen = int(self.patch_trajectories[0]["generation"].max())

            extinct_counts: dict[str, int] = {p: 0 for p in patches}
            occupied_counts: list[int] = []
            colonization_counts: dict[str, int] = {p: 0 for p in patches}
            colonizations_per_rep: list[int] = []

            for df in self.patch_trajectories:
                occ = 0
                colon_events = 0
                for p in patches:
                    sub = df.loc[(df["patch"] == p) & (df["generation"] == last_gen), "total"]
                    total = int(sub.iloc[0]) if not sub.empty else 0
                    if total <= 0:
                        extinct_counts[p] += 1
                    else:
                        occ += 1

                    sub_full = df.loc[df["patch"] == p].sort_values("generation", kind="stable")
                    totals = sub_full["total"].to_numpy(dtype=int)
                    prev_occ = bool(totals[0] > 0)
                    for i in range(1, int(totals.shape[0])):
                        cur_occ = bool(totals[i] > 0)
                        if (not prev_occ) and cur_occ:
                            colonization_counts[p] += 1
                            colon_events += 1
                        prev_occ = cur_occ
                occupied_counts.append(occ)
                colonizations_per_rep.append(colon_events)

            payload["metapopulation"] = {
                "patches": patches,
                "patch_extinction_probability_by_end": {
                    p: extinct_counts[p] / n_replicates for p in patches
                },
                "mean_colonization_events_by_end": float(np.mean(colonizations_per_rep))
                if colonizations_per_rep
                else float("nan"),
                "mean_colonization_events_by_patch_by_end": {
                    p: colonization_counts[p] / n_replicates for p in patches
                },
                "mean_occupied_patches_by_end": float(np.mean(occupied_counts))
                if occupied_counts
                else float("nan"),
                "mean_fraction_patches_occupied_by_end": float(np.mean(occupied_counts))
                / float(len(patches))
                if occupied_counts and patches
                else float("nan"),
                "fraction_all_patches_extinct_by_end": float(
                    np.mean([1.0 if c == 0 else 0.0 for c in occupied_counts])
                )
                if occupied_counts
                else float("nan"),
            }

        return payload


def _apply_metapop_dispersal(
    pops: list[Population],
    *,
    emigration_rate_by_class: np.ndarray,
    destination_matrix: np.ndarray,
    rng: np.random.Generator,
    demo_noise: bool,
    enabled: list[bool] | None = None,
) -> None:
    """Apply dispersal in-place across patches.

    `destination_matrix` is row-stochastic: `destination_matrix[origin, dest]`.
    """
    n_patches = len(pops)
    if n_patches <= 0:
        return
    classes = int(pops[0].female.shape[0])

    new_f = [np.zeros(classes, dtype=int) for _ in range(n_patches)]
    new_m = [np.zeros(classes, dtype=int) for _ in range(n_patches)]

    if enabled is None:
        enabled = [True] * n_patches
    if len(enabled) != n_patches:
        raise ValueError("enabled mask length mismatch")

    enabled_arr = np.asarray([1.0 if e else 0.0 for e in enabled], dtype=float)

    for origin_idx, pop in enumerate(pops):
        for c in range(classes):
            p_emig = float(emigration_rate_by_class[c])

            for arr, out in [(pop.female, new_f), (pop.male, new_m)]:
                n = int(arr[c])
                if n <= 0:
                    continue

                if demo_noise:
                    migrants = int(rng.binomial(n, p_emig))
                    stay = n - migrants
                else:
                    alloc = deterministic_multinomial(n, np.array([1.0 - p_emig, p_emig]))
                    stay = int(alloc[0])
                    migrants = int(alloc[1])

                out[origin_idx][c] += stay
                if migrants <= 0:
                    continue

                probs = destination_matrix[origin_idx] * enabled_arr
                s = float(probs.sum())
                if s <= 0.0:
                    # No valid destinations available; migrants remain in the origin patch.
                    out[origin_idx][c] += migrants
                    continue
                probs = probs / s
                if demo_noise:
                    moved = rng.multinomial(migrants, probs)
                else:
                    moved = deterministic_multinomial(migrants, probs)

                for dest_idx in range(n_patches):
                    out[dest_idx][c] += int(moved[dest_idx])

    for i, pop in enumerate(pops):
        pop.female = new_f[i]
        pop.male = new_m[i]


def run_simulation(config: PVAConfig) -> SimulationResult:
    """Run the configured simulation and return trajectories + quasi-extinction stats."""
    cfg = config.resolved_seed()
    cfg.validate()

    model = cfg.model
    patch_names: list[str] | None = None
    if model.metapopulation is not None:
        patch_names = [p.name for p in model.metapopulation.patches]
    vital_rates = model.vital_rates.to_vital_rates()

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
    patch_trajectories: list[pd.DataFrame] | None = [] if model.metapopulation is not None else None
    quasi_extinction_times: list[float] = []
    action_events: list[dict[str, Any]] = []

    surv_mult_samples: list[float] = []
    fert_mult_samples: list[float] = []
    cap_mult_samples: list[float] = []
    cap_values: list[int] = []

    configured_action_ids = [a.id for a in model.actions]

    from .actions import ActionRunner

    for replicate, seed in enumerate(replicate_seeds):
        seed_seq_rep = np.random.SeedSequence(seed)
        param_ss, process_ss = seed_seq_rep.spawn(2)
        param_rng = np.random.default_rng(param_ss)
        rng = np.random.default_rng(process_ss)

        rep_vital_rates = vital_rates
        rep_surv_mult = 1.0
        rep_fert_mult = 1.0
        rep_cap_mult = 1.0
        if cfg.uncertainty.enabled:
            rep_surv_mult = float(sample_multiplier(cfg.uncertainty.survival_multiplier, param_rng))
            rep_fert_mult = float(
                sample_multiplier(cfg.uncertainty.fertility_multiplier, param_rng)
            )
            rep_cap_mult = float(
                sample_multiplier(cfg.uncertainty.carrying_capacity_multiplier, param_rng)
            )

            surv_mult_samples.append(rep_surv_mult)
            fert_mult_samples.append(rep_fert_mult)
            cap_mult_samples.append(rep_cap_mult)

            rep_vital_rates = rep_vital_rates.apply_parameter_uncertainty(
                survival_multiplier=rep_surv_mult,
                fertility_multiplier=rep_fert_mult,
            )

        if model.metapopulation is None:
            assert model.population is not None
            rep_capacity = apply_capacity_multiplier(
                model.population.carrying_capacity, rep_cap_mult
            )
            if cfg.uncertainty.enabled and rep_capacity is not None:
                cap_values.append(int(rep_capacity))
            pop = Population(
                female=np.asarray(model.population.initial_females, dtype=int),
                male=np.asarray(model.population.initial_males, dtype=int),
                carrying_capacity=rep_capacity,
                density_dependence=str(model.population.density_dependence),
                reproduction_age=model.population.reproduction_age,
                reproduction_stages=model.population.reproduction_stages,
                male_birth_prop=float(model.population.male_birth_prop),
            )

            runner = ActionRunner(actions=list(model.actions))
            action_events.extend(
                runner.apply_single(
                    pop,
                    replicate=replicate,
                    time_step=0,
                    rng=rng,
                    demo_noise=cfg.simulation.demo_noise,
                )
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

            extinct_at: float = (
                0.0 if pop.is_quasi_extinct(cfg.simulation.quasi_extinction) else np.inf
            )
            if extinct_at == np.inf:
                for gen in range(1, cfg.simulation.time_steps + 1):
                    action_events.extend(
                        runner.apply_single(
                            pop,
                            replicate=replicate,
                            time_step=gen,
                            rng=rng,
                            demo_noise=cfg.simulation.demo_noise,
                        )
                    )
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
                    if pop.is_quasi_extinct(cfg.simulation.quasi_extinction):
                        extinct_at = float(gen)
                        break

            if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
                for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                    records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})

            trajectories.append(pd.DataFrame.from_records(records))
            quasi_extinction_times.append(extinct_at)
            continue

        # Metapopulation branch.
        meta = model.metapopulation
        patches = meta.patches
        patch_index = {p.name: idx for idx, p in enumerate(patches)}
        runner = ActionRunner(actions=list(model.actions), patch_index=patch_index)

        pops: list[Population] = []
        for p in patches:
            cap = apply_capacity_multiplier(p.population.carrying_capacity, rep_cap_mult)
            if cfg.uncertainty.enabled and cap is not None:
                cap_values.append(int(cap))
            pops.append(
                Population(
                    female=np.asarray(p.population.initial_females, dtype=int),
                    male=np.asarray(p.population.initial_males, dtype=int),
                    carrying_capacity=cap,
                    density_dependence=str(p.population.density_dependence),
                    reproduction_age=p.population.reproduction_age,
                    reproduction_stages=p.population.reproduction_stages,
                    male_birth_prop=float(p.population.male_birth_prop),
                )
            )

        # Habitat dynamics state (enabled/K schedules) are applied per patch per generation.
        enabled_state = [bool(p.enabled) for p in patches]
        habitat_updates = [{u.generation: u for u in p.habitat.updates} for p in patches]

        # Apply generation-0 habitat updates before recording the initial state.
        for idx in range(len(patches)):
            u0 = habitat_updates[idx].get(0)
            if u0 is not None:
                if u0.enabled is not None:
                    enabled_state[idx] = bool(u0.enabled)
                if u0.carrying_capacity is not None:
                    pops[idx].carrying_capacity = apply_capacity_multiplier(
                        u0.carrying_capacity, rep_cap_mult
                    )
            if not enabled_state[idx]:
                pops[idx].female[:] = 0
                pops[idx].male[:] = 0

        action_events.extend(
            runner.apply_metapop(
                pops,
                enabled=enabled_state,
                replicate=replicate,
                time_step=0,
                rng=rng,
                demo_noise=cfg.simulation.demo_noise,
            )
        )

        # Precompute dispersal parameters.
        emigration = np.asarray(meta.dispersal.emigration_rate_by_class, dtype=float)
        dest = np.asarray(meta.dispersal.destination_matrix, dtype=float)

        # Record generation 0.
        meta_records: list[dict[str, int]] = []
        meta_patch_records: list[dict[str, object]] = []
        for idx, p in enumerate(patches):
            cap = pops[idx].carrying_capacity
            meta_patch_records.append(
                {
                    "generation": 0,
                    "patch": p.name,
                    "enabled": bool(enabled_state[idx]),
                    "carrying_capacity": int(cap) if cap is not None else None,
                    "female": int(pops[idx].female.sum()),
                    "male": int(pops[idx].male.sum()),
                    "total": pops[idx].total_population(),
                }
            )

        total_f = sum(int(pop.female.sum()) for pop in pops)
        total_m = sum(int(pop.male.sum()) for pop in pops)
        total = total_f + total_m
        meta_records.append(
            {"generation": 0, "female": total_f, "male": total_m, "total": int(total)}
        )

        # Precompute regional catastrophe patch indices (shared event draws).
        regional_events: list[tuple[float, list[int], Catastrophe]] = []
        for rc in meta.regional_catastrophes:
            idxs = [int(patch_index[name]) for name in rc.patches]
            regional_events.append(
                (
                    float(rc.probability),
                    idxs,
                    Catastrophe(probability=1.0, mortality_rate=float(rc.mortality_rate)),
                )
            )

        rho = float(meta.env_correlation)
        rho_resid = float(np.sqrt(max(0.0, 1.0 - rho * rho)))
        env_sd_surv = float(rep_vital_rates.env_sd_survival)
        env_sd_fert = float(rep_vital_rates.env_sd_fertility)
        classes = int(rep_vital_rates.classes)

        extinct_at = (
            0.0 if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m) else np.inf
        )
        if extinct_at == np.inf:
            for gen in range(1, cfg.simulation.time_steps + 1):
                # Apply habitat updates for this generation (before demography).
                for idx in range(len(patches)):
                    upd = habitat_updates[idx].get(gen)
                    if upd is not None:
                        if upd.enabled is not None:
                            enabled_state[idx] = bool(upd.enabled)
                        if upd.carrying_capacity is not None:
                            pops[idx].carrying_capacity = apply_capacity_multiplier(
                                upd.carrying_capacity, rep_cap_mult
                            )
                    if not enabled_state[idx]:
                        pops[idx].female[:] = 0
                        pops[idx].male[:] = 0

                action_events.extend(
                    runner.apply_metapop(
                        pops,
                        enabled=enabled_state,
                        replicate=replicate,
                        time_step=gen,
                        rng=rng,
                        demo_noise=cfg.simulation.demo_noise,
                    )
                )

                # Environmental variation (metapop only): draw correlated per-patch multipliers.
                if cfg.simulation.env_noise and (env_sd_surv > 0.0 or env_sd_fert > 0.0):
                    shared_surv = rng.normal(0.0, 1.0, size=classes)
                    shared_fert = rng.normal(0.0, 1.0, size=classes)
                    patch_surv = rng.normal(0.0, 1.0, size=(len(pops), classes))
                    patch_fert = rng.normal(0.0, 1.0, size=(len(pops), classes))

                    z_surv = rho * shared_surv[None, :] + rho_resid * patch_surv
                    z_fert = rho * shared_fert[None, :] + rho_resid * patch_fert

                    surv_mult = np.clip(1.0 + env_sd_surv * z_surv, 0.0, None)
                    fert_mult = np.clip(1.0 + env_sd_fert * z_fert, 0.0, None)
                else:
                    surv_mult = np.ones((len(pops), classes), dtype=float)
                    fert_mult = np.ones((len(pops), classes), dtype=float)

                for idx, _p in enumerate(patches):
                    if not enabled_state[idx]:
                        pops[idx].female[:] = 0
                        pops[idx].male[:] = 0
                        continue

                    eff = rep_vital_rates
                    if cfg.simulation.env_noise:
                        eff = rep_vital_rates.apply_multipliers(
                            survival_multipliers=surv_mult[idx],
                            fertility_multipliers=fert_mult[idx],
                        )

                    pops[idx].advance_generation(
                        eff,
                        rng=rng,
                        catastrophe=None,
                        demo_noise=cfg.simulation.demo_noise,
                        env_noise=False,
                        enforce_carrying_capacity=False,
                    )

                # Local (per-patch) catastrophes.
                if catastrophe is not None:
                    for idx, _p in enumerate(patches):
                        if enabled_state[idx]:
                            catastrophe.apply(
                                pops[idx].female,
                                pops[idx].male,
                                rng=rng,
                                demo_noise=cfg.simulation.demo_noise,
                            )

                # Regional catastrophes (shared event draw per region).
                for prob, idxs, cat in regional_events:
                    if rng.random() < prob:
                        for idx in idxs:
                            cat.apply_mortality(
                                pops[idx].female,
                                pops[idx].male,
                                rng=rng,
                                demo_noise=cfg.simulation.demo_noise,
                            )

                _apply_metapop_dispersal(
                    pops,
                    emigration_rate_by_class=emigration,
                    destination_matrix=dest,
                    rng=rng,
                    demo_noise=cfg.simulation.demo_noise,
                    enabled=enabled_state,
                )
                for pop in pops:
                    pop.enforce_carrying_capacity(rng=rng, demo_noise=cfg.simulation.demo_noise)

                # Record.
                total_f = 0
                total_m = 0
                for idx, p in enumerate(patches):
                    f = int(pops[idx].female.sum())
                    m = int(pops[idx].male.sum())
                    cap = pops[idx].carrying_capacity
                    total_f += f
                    total_m += m
                    meta_patch_records.append(
                        {
                            "generation": gen,
                            "patch": p.name,
                            "enabled": bool(enabled_state[idx]),
                            "carrying_capacity": int(cap) if cap is not None else None,
                            "female": f,
                            "male": m,
                            "total": int(f + m),
                        }
                    )
                total = total_f + total_m
                meta_records.append(
                    {
                        "generation": gen,
                        "female": int(total_f),
                        "male": int(total_m),
                        "total": int(total),
                    }
                )

                if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m):
                    extinct_at = float(gen)
                    break

        if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
            for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                # Continue applying habitat updates for reporting, but keep population extinct.
                for idx in range(len(patches)):
                    upd = habitat_updates[idx].get(gen2)
                    if upd is not None:
                        if upd.enabled is not None:
                            enabled_state[idx] = bool(upd.enabled)
                        if upd.carrying_capacity is not None:
                            pops[idx].carrying_capacity = apply_capacity_multiplier(
                                upd.carrying_capacity, rep_cap_mult
                            )
                    pops[idx].female[:] = 0
                    pops[idx].male[:] = 0

                for _idx, p in enumerate(patches):
                    cap = pops[_idx].carrying_capacity
                    meta_patch_records.append(
                        {
                            "generation": gen2,
                            "patch": p.name,
                            "enabled": bool(enabled_state[_idx]),
                            "carrying_capacity": int(cap) if cap is not None else None,
                            "female": 0,
                            "male": 0,
                            "total": 0,
                        }
                    )
                meta_records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})

        trajectories.append(pd.DataFrame.from_records(meta_records))
        assert patch_trajectories is not None
        patch_trajectories.append(pd.DataFrame.from_records(meta_patch_records))
        quasi_extinction_times.append(extinct_at)

    def _stats(values: list[float]) -> dict[str, float]:
        if not values:
            return {
                "mean": float("nan"),
                "sd": float("nan"),
                "min": float("nan"),
                "max": float("nan"),
            }
        arr = np.asarray(values, dtype=float)
        return {
            "mean": float(arr.mean()),
            "sd": float(arr.std(ddof=0)),
            "min": float(arr.min()),
            "max": float(arr.max()),
        }

    def _int_stats(values: list[int]) -> dict[str, float]:
        if not values:
            return {
                "mean": float("nan"),
                "sd": float("nan"),
                "min": float("nan"),
                "max": float("nan"),
            }
        arr = np.asarray(values, dtype=float)
        return {
            "mean": float(arr.mean()),
            "sd": float(arr.std(ddof=0)),
            "min": float(arr.min()),
            "max": float(arr.max()),
        }

    uncertainty_summary: dict[str, Any] = {
        "enabled": bool(cfg.uncertainty.enabled),
        "survival_multiplier": {
            "dist": cfg.uncertainty.survival_multiplier.dist,
            "stats": _stats(surv_mult_samples),
        },
        "fertility_multiplier": {
            "dist": cfg.uncertainty.fertility_multiplier.dist,
            "stats": _stats(fert_mult_samples),
        },
        "carrying_capacity_multiplier": {
            "dist": cfg.uncertainty.carrying_capacity_multiplier.dist,
            "stats": _stats(cap_mult_samples),
        },
        "carrying_capacity_value": {
            "enabled": cfg.uncertainty.enabled and bool(cap_values),
            "stats": _int_stats(cap_values),
        },
    }

    return SimulationResult(
        trajectories=trajectories,
        patch_trajectories=patch_trajectories,
        patch_names=patch_names,
        quasi_extinction_times=quasi_extinction_times,
        quasi_extinction=cfg.simulation.quasi_extinction,
        replicate_seeds=replicate_seeds,
        demo_noise_enabled=bool(cfg.simulation.demo_noise),
        env_noise_enabled=bool(cfg.simulation.env_noise),
        parameter_uncertainty=uncertainty_summary,
        time_step_unit=str(cfg.simulation.time_step_unit),
        time_step_length=cfg.simulation.time_step_length,
        action_events=action_events,
        configured_action_ids=configured_action_ids,
    )
