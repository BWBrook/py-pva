"""Internal simulation implementation.

The public/stable import path for the simulation engine is `pypva.simulation`.
"""

from __future__ import annotations

import concurrent.futures
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .actions import ActionRunner
from .config import ObservationErrorConfig, PVAConfig, QuasiExtinctionConfig
from .genetics import GeneticsState
from .model.catastrophe import CatastropheEngine
from .model.population import Population
from .model.sampling import deterministic_multinomial
from .model.vital_rates import VitalRates
from .observation import observation_rng, simulate_observed_totals
from .progress import ProgressCallback, ProgressEvent
from .uncertainty import apply_capacity_multiplier, sample_multiplier


@dataclass(frozen=True, slots=True)
class SimulationResult:
    trajectories: list[pd.DataFrame]
    genetics_trajectories: list[pd.DataFrame] | None
    observed_trajectories: list[pd.DataFrame] | None
    patch_trajectories: list[pd.DataFrame] | None
    patch_names: list[str] | None
    patch_genetics_trajectories: list[pd.DataFrame] | None
    patch_observed_trajectories: list[pd.DataFrame] | None
    quasi_extinction_times: list[float]
    quasi_extinction: QuasiExtinctionConfig
    observation: ObservationErrorConfig
    replicate_seeds: list[int]
    demo_noise_enabled: bool
    env_noise_enabled: bool
    parameter_uncertainty: dict[str, Any]
    time_step_unit: str
    time_step_length: float | None
    action_events: list[dict[str, Any]]
    configured_action_ids: list[str]
    catastrophe_events: list[dict[str, Any]]
    configured_catastrophe_ids: list[str]

    def summary_dict(self) -> dict[str, Any]:
        n_replicates = len(self.quasi_extinction_times)
        n_extinct = sum(1 for t in self.quasi_extinction_times if t < np.inf)
        quasi_extinction_probability = n_extinct / n_replicates if n_replicates else float("nan")
        times = [t for t in self.quasi_extinction_times if t < np.inf]
        mean_time = float(np.mean(times)) if times else float("nan")
        median_time = float(np.median(times)) if times else float("nan")

        obs_enabled = bool(self.observation.enabled)
        obs_kind = str(self.observation.kind)
        obs_apply_to = str(self.observation.apply_to)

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
            "genetics_enabled": bool(self.genetics_trajectories is not None),
            "observation_enabled": obs_enabled,
            "parameter_uncertainty": self.parameter_uncertainty,
            "parameter_uncertainty_enabled": bool(self.parameter_uncertainty.get("enabled", False)),
            "time_step_unit": str(self.time_step_unit),
            "time_step_length": self.time_step_length,
        }

        payload["observation"] = {
            "enabled": obs_enabled,
            "kind": obs_kind,
            "apply_to": obs_apply_to,
            "detection_probability": float(self.observation.detection_probability),
            "lognormal_cv": float(self.observation.lognormal_cv),
        }

        if self.observed_trajectories is not None:
            obs_end: list[float] = []
            true_end: list[float] = []
            for df_true, df_obs in zip(self.trajectories, self.observed_trajectories, strict=True):
                if df_true.empty or df_obs.empty:
                    continue
                true_end.append(float(df_true.iloc[-1]["total"]))
                obs_end.append(float(df_obs.iloc[-1]["observed_total"]))
            payload["observation"]["mean_true_total_by_end"] = (
                float(np.mean(true_end)) if true_end else float("nan")
            )
            payload["observation"]["mean_observed_total_by_end"] = (
                float(np.mean(obs_end)) if obs_end else float("nan")
            )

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

        # Catastrophe summary (event log is exported separately).
        cat_counts: dict[str, int] = {}
        for ev in self.catastrophe_events:
            event_id = str(ev.get("event_id", ""))
            if event_id == "":
                continue
            cat_counts[event_id] = cat_counts.get(event_id, 0) + 1
        payload["catastrophes"] = {
            "configured_event_ids": list(self.configured_catastrophe_ids),
            "start_event_count": len(self.catastrophe_events),
            "start_event_count_by_event_id": dict(sorted(cat_counts.items())),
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

        if self.genetics_trajectories is not None:
            f_end: list[float] = []
            gd_end: list[float] = []
            ne_end: list[float] = []
            for df in self.genetics_trajectories:
                if df.empty:
                    continue
                f_end.append(float(df.iloc[-1]["inbreeding_coefficient"]))
                gd_end.append(float(df.iloc[-1]["gene_diversity"]))
                if "ne_proxy" in df.columns:
                    ne_end.append(float(df.iloc[-1]["ne_proxy"]))

            payload["genetics"] = {
                "mean_inbreeding_coefficient_by_end": float(np.mean(f_end))
                if f_end
                else float("nan"),
                "mean_gene_diversity_by_end": float(np.mean(gd_end)) if gd_end else float("nan"),
                "mean_ne_proxy_by_end": float(np.mean(ne_end)) if ne_end else float("nan"),
            }

        return payload


@dataclass(frozen=True, slots=True)
class _ReplicateResult:
    trajectory: pd.DataFrame
    genetics_trajectory: pd.DataFrame | None
    observed_trajectory: pd.DataFrame | None
    patch_trajectory: pd.DataFrame | None
    patch_genetics_trajectory: pd.DataFrame | None
    patch_observed_trajectory: pd.DataFrame | None
    quasi_extinction_time: float
    action_events: list[dict[str, Any]]
    catastrophe_events: list[dict[str, Any]]
    surv_mult: float
    fert_mult: float
    cap_mult: float
    cap_values: list[int]


_WORKER_CFG: PVAConfig | None = None
_WORKER_VITAL_RATES: VitalRates | None = None


def _init_replicate_worker(cfg: PVAConfig, vital_rates: VitalRates) -> None:
    global _WORKER_CFG, _WORKER_VITAL_RATES
    _WORKER_CFG = cfg
    _WORKER_VITAL_RATES = vital_rates


def _run_replicate_worker(args: tuple[int, int]) -> _ReplicateResult:
    replicate, seed = args
    cfg = _WORKER_CFG
    vital_rates = _WORKER_VITAL_RATES
    if cfg is None or vital_rates is None:
        raise RuntimeError("Parallel worker was not initialized")
    return _run_one_replicate(cfg, vital_rates=vital_rates, replicate=replicate, seed=seed)


def _run_one_replicate(
    cfg: PVAConfig,
    *,
    vital_rates: VitalRates,
    replicate: int,
    seed: int,
) -> _ReplicateResult:
    """Run one replicate (seeded) and return replicate-local outputs.

    This function is used by both the serial and parallel replicate runners.
    """
    model = cfg.model

    seed_seq_rep = np.random.SeedSequence(seed)
    param_ss, demo_ss, env_ss, cat_ss, action_ss = seed_seq_rep.spawn(5)
    param_rng = np.random.default_rng(param_ss)
    demo_rng = np.random.default_rng(demo_ss)
    env_rng = np.random.default_rng(env_ss)
    cat_rng = np.random.default_rng(cat_ss)
    action_rng = np.random.default_rng(action_ss)

    rep_vital_rates = vital_rates
    rep_surv_mult = 1.0
    rep_fert_mult = 1.0
    rep_cap_mult = 1.0
    cap_values: list[int] = []

    if cfg.uncertainty.enabled:
        rep_surv_mult = float(sample_multiplier(cfg.uncertainty.survival_multiplier, param_rng))
        rep_fert_mult = float(sample_multiplier(cfg.uncertainty.fertility_multiplier, param_rng))
        rep_cap_mult = float(
            sample_multiplier(cfg.uncertainty.carrying_capacity_multiplier, param_rng)
        )
        rep_vital_rates = rep_vital_rates.apply_parameter_uncertainty(
            survival_multiplier=rep_surv_mult,
            fertility_multiplier=rep_fert_mult,
        )

    rep_action_events: list[dict[str, Any]] = []
    rep_catastrophe_events: list[dict[str, Any]] = []

    if model.metapopulation is None:
        assert model.population is not None
        trend_cap0 = float(model.trends.carrying_capacity_multiplier.multiplier_for_time_step(0))
        rep_capacity = apply_capacity_multiplier(
            model.population.carrying_capacity, rep_cap_mult * trend_cap0
        )
        if cfg.uncertainty.enabled and rep_capacity is not None:
            cap_values.append(int(rep_capacity))

        pop = Population(
            female=np.asarray(model.population.initial_females, dtype=int),
            male=np.asarray(model.population.initial_males, dtype=int),
            carrying_capacity=rep_capacity,
            density_dependence=model.population.density_dependence,
            allee=model.population.allee,
            reproduction_age=model.population.reproduction_age,
            reproduction_stages=model.population.reproduction_stages,
            male_birth_prop=float(model.population.male_birth_prop),
        )

        genetics_state = (
            GeneticsState.from_config(model.genetics, initial_census=pop.total_population())
            if model.genetics.enabled
            else None
        )

        runner = ActionRunner(actions=list(model.actions))
        cat_engine = CatastropheEngine.from_config(model.catastrophe, patch_names=["single"])
        rep_action_events.extend(
            runner.apply_single(
                pop,
                replicate=replicate,
                time_step=0,
                rng=action_rng,
                demo_noise=cfg.simulation.demo_noise,
                genetics=genetics_state,
                external_source=model.genetics.external_source,
            )
        )

        records: list[dict[str, int]] = []
        gen_records: list[dict[str, object]] = []
        records.append(
            {
                "generation": 0,
                "female": int(pop.female.sum()),
                "male": int(pop.male.sum()),
                "total": pop.total_population(),
            }
        )
        if genetics_state is not None:
            gen_records.append(
                {
                    "generation": 0,
                    "inbreeding_coefficient": float(genetics_state.inbreeding_coefficient),
                    "gene_diversity": float(genetics_state.gene_diversity),
                    "ne_proxy": int(genetics_state.last_ne),
                }
            )

        extinct_at: float = 0.0 if pop.is_quasi_extinct(cfg.simulation.quasi_extinction) else np.inf
        if extinct_at == np.inf:
            for gen in range(1, cfg.simulation.time_steps + 1):
                trend_surv = float(model.trends.survival_multiplier.multiplier_for_time_step(gen))
                trend_fert = float(model.trends.fertility_multiplier.multiplier_for_time_step(gen))
                trend_cap = float(
                    model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen)
                )

                cat_surv, cat_fert, cat_cap, mort_surv, rows = cat_engine.step(
                    replicate=replicate,
                    time_step=gen,
                    rng=cat_rng,
                )
                rep_catastrophe_events.extend(rows)
                pop.carrying_capacity = apply_capacity_multiplier(
                    model.population.carrying_capacity,
                    rep_cap_mult * trend_cap * float(cat_cap[0]),
                )

                rep_action_events.extend(
                    runner.apply_single(
                        pop,
                        replicate=replicate,
                        time_step=gen,
                        rng=action_rng,
                        demo_noise=cfg.simulation.demo_noise,
                        genetics=genetics_state,
                        external_source=model.genetics.external_source,
                    )
                )

                eff_vital = rep_vital_rates.apply_parameter_uncertainty(
                    survival_multiplier=trend_surv * float(cat_surv[0]),
                    fertility_multiplier=trend_fert * float(cat_fert[0]),
                )
                if (
                    genetics_state is not None
                    and model.genetics.inbreeding_depression.enabled
                    and float(genetics_state.inbreeding_coefficient) > 0.0
                ):
                    g_surv, g_fert = genetics_state.inbreeding_depression_multipliers(
                        model.genetics.inbreeding_depression,
                        classes=int(eff_vital.classes),
                    )
                    eff_vital = eff_vital.apply_multipliers(
                        survival_multipliers=g_surv,
                        fertility_multipliers=g_fert,
                        keep_env_sd=True,
                    )

                pop.advance_generation(
                    eff_vital,
                    rng=demo_rng,
                    env_rng=env_rng,
                    catastrophe=None,
                    demo_noise=cfg.simulation.demo_noise,
                    env_noise=cfg.simulation.env_noise,
                    enforce_carrying_capacity=False,
                )

                # Apply additional catastrophe mortality (post-demography).
                if float(mort_surv[0]) < 1.0:
                    sf = float(mort_surv[0])
                    for i in range(int(pop.female.shape[0])):
                        if cfg.simulation.demo_noise:
                            pop.female[i] = cat_rng.binomial(int(pop.female[i]), sf)
                            pop.male[i] = cat_rng.binomial(int(pop.male[i]), sf)
                        else:
                            pop.female[i] = round(float(pop.female[i]) * sf)
                            pop.male[i] = round(float(pop.male[i]) * sf)

                pop.enforce_carrying_capacity(rng=demo_rng, demo_noise=cfg.simulation.demo_noise)
                total_size = pop.total_population()
                records.append(
                    {
                        "generation": gen,
                        "female": int(pop.female.sum()),
                        "male": int(pop.male.sum()),
                        "total": int(total_size),
                    }
                )

                if genetics_state is not None:
                    genetics_state.drift_step(census=int(total_size))
                    gen_records.append(
                        {
                            "generation": gen,
                            "inbreeding_coefficient": float(genetics_state.inbreeding_coefficient),
                            "gene_diversity": float(genetics_state.gene_diversity),
                            "ne_proxy": int(genetics_state.last_ne),
                        }
                    )

                if pop.is_quasi_extinct(cfg.simulation.quasi_extinction):
                    extinct_at = float(gen)
                    break

        if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
            for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})
                if genetics_state is not None:
                    gen_records.append(
                        {
                            "generation": gen2,
                            "inbreeding_coefficient": 1.0,
                            "gene_diversity": 0.0,
                            "ne_proxy": 0,
                        }
                    )

        df = pd.DataFrame.from_records(records)
        genetics_df = pd.DataFrame.from_records(gen_records) if genetics_state is not None else None

        observed_total_df: pd.DataFrame | None = None
        if cfg.observation.enabled and cfg.observation.apply_to in {"total", "both"}:
            obs_rng = observation_rng(seed, stream=0)
            obs = simulate_observed_totals(
                df["total"].to_numpy(dtype=int),
                model=cfg.observation,
                rng=obs_rng,
            )
            observed_total_df = pd.DataFrame(
                {
                    "generation": df["generation"].to_numpy(dtype=int),
                    "observed_total": obs,
                }
            )

        return _ReplicateResult(
            trajectory=df,
            genetics_trajectory=genetics_df,
            observed_trajectory=observed_total_df,
            patch_trajectory=None,
            patch_genetics_trajectory=None,
            patch_observed_trajectory=None,
            quasi_extinction_time=extinct_at,
            action_events=rep_action_events,
            catastrophe_events=rep_catastrophe_events,
            surv_mult=rep_surv_mult,
            fert_mult=rep_fert_mult,
            cap_mult=rep_cap_mult,
            cap_values=cap_values,
        )

    # Metapopulation branch.
    meta = model.metapopulation
    assert meta is not None
    patches = meta.patches
    patch_index = {p.name: idx for idx, p in enumerate(patches)}
    runner = ActionRunner(actions=list(model.actions), patch_index=patch_index)
    cat_engine = CatastropheEngine.from_config(
        model.catastrophe, patch_names=[p.name for p in patches]
    )

    pops: list[Population] = []
    base_caps: list[int | None] = []
    for p in patches:
        cap = apply_capacity_multiplier(p.population.carrying_capacity, rep_cap_mult)
        if cfg.uncertainty.enabled and cap is not None:
            cap_values.append(int(cap))
        base_caps.append(cap)
        pops.append(
            Population(
                female=np.asarray(p.population.initial_females, dtype=int),
                male=np.asarray(p.population.initial_males, dtype=int),
                carrying_capacity=cap,
                density_dependence=p.population.density_dependence,
                allee=p.population.allee,
                reproduction_age=p.population.reproduction_age,
                reproduction_stages=p.population.reproduction_stages,
                male_birth_prop=float(p.population.male_birth_prop),
            )
        )

    enabled_state = [bool(p.enabled) for p in patches]
    habitat_updates = [{u.generation: u for u in p.habitat.updates} for p in patches]

    trend_cap0 = float(model.trends.carrying_capacity_multiplier.multiplier_for_time_step(0))
    for idx in range(len(patches)):
        u0 = habitat_updates[idx].get(0)
        if u0 is not None:
            if u0.enabled is not None:
                enabled_state[idx] = bool(u0.enabled)
            if u0.carrying_capacity is not None:
                base_caps[idx] = apply_capacity_multiplier(u0.carrying_capacity, rep_cap_mult)
        pops[idx].carrying_capacity = apply_capacity_multiplier(base_caps[idx], trend_cap0)
        if not enabled_state[idx]:
            pops[idx].female[:] = 0
            pops[idx].male[:] = 0

    genetics_states = (
        [
            GeneticsState.from_config(model.genetics, initial_census=pops[idx].total_population())
            for idx in range(len(patches))
        ]
        if model.genetics.enabled
        else None
    )

    rep_action_events.extend(
        runner.apply_metapop(
            pops,
            enabled=enabled_state,
            replicate=replicate,
            time_step=0,
            rng=action_rng,
            demo_noise=cfg.simulation.demo_noise,
            genetics=genetics_states,
            external_source=model.genetics.external_source,
        )
    )

    emigration = np.asarray(meta.dispersal.emigration_rate_by_class, dtype=float)
    dest = np.asarray(meta.dispersal.destination_matrix, dtype=float)

    meta_records: list[dict[str, int]] = []
    meta_patch_records: list[dict[str, object]] = []
    meta_gen_records: list[dict[str, object]] = []
    meta_patch_gen_records: list[dict[str, object]] = []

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
        if genetics_states is not None:
            meta_patch_gen_records.append(
                {
                    "generation": 0,
                    "patch": p.name,
                    "inbreeding_coefficient": float(genetics_states[idx].inbreeding_coefficient),
                    "gene_diversity": float(genetics_states[idx].gene_diversity),
                    "ne_proxy": int(genetics_states[idx].last_ne),
                }
            )

    total_f = sum(int(pop.female.sum()) for pop in pops)
    total_m = sum(int(pop.male.sum()) for pop in pops)
    total = total_f + total_m
    meta_records.append({"generation": 0, "female": total_f, "male": total_m, "total": int(total)})
    if genetics_states is not None:
        if int(total) > 0:
            f0 = float(
                sum(
                    pops[idx].total_population()
                    * float(genetics_states[idx].inbreeding_coefficient)
                    for idx in range(len(pops))
                )
            ) / float(total)
            gd0 = float(
                sum(
                    pops[idx].total_population() * float(genetics_states[idx].gene_diversity)
                    for idx in range(len(pops))
                )
            ) / float(total)
            ne0 = float(
                sum(
                    pops[idx].total_population() * float(genetics_states[idx].last_ne)
                    for idx in range(len(pops))
                )
            ) / float(total)
        else:
            f0 = 1.0
            gd0 = 0.0
            ne0 = 0.0
        meta_gen_records.append(
            {
                "generation": 0,
                "inbreeding_coefficient": float(f0),
                "gene_diversity": float(gd0),
                "ne_proxy": round(ne0),
            }
        )

    rho = float(meta.env_correlation)
    rho_resid = float(np.sqrt(max(0.0, 1.0 - rho * rho)))
    classes = int(rep_vital_rates.classes)
    env_sd_surv = float(rep_vital_rates.env_sd_survival)
    env_sd_fert = float(rep_vital_rates.env_sd_fertility)

    corr_surv = rep_vital_rates.env_corr_survival
    corr_fert = rep_vital_rates.env_corr_fertility
    if corr_surv is None:
        corr_surv = np.eye(classes, dtype=float)
    if corr_fert is None:
        corr_fert = np.eye(classes, dtype=float)
    rho_sf = float(rep_vital_rates.env_rho_surv_fertility)
    joint = np.block(
        [
            [corr_surv, rho_sf * np.eye(classes, dtype=float)],
            [rho_sf * np.eye(classes, dtype=float), corr_fert],
        ]
    )
    try:
        joint_chol = np.linalg.cholesky(joint + (1e-12 * np.eye(2 * classes)))
    except np.linalg.LinAlgError:
        joint_chol = np.linalg.cholesky(joint + (1e-8 * np.eye(2 * classes)))

    extinct_at = (
        0.0 if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m) else np.inf
    )
    if extinct_at == np.inf:
        for gen in range(1, cfg.simulation.time_steps + 1):
            trend_surv = float(model.trends.survival_multiplier.multiplier_for_time_step(gen))
            trend_fert = float(model.trends.fertility_multiplier.multiplier_for_time_step(gen))
            trend_cap = float(
                model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen)
            )

            for idx in range(len(patches)):
                upd = habitat_updates[idx].get(gen)
                if upd is not None:
                    if upd.enabled is not None:
                        enabled_state[idx] = bool(upd.enabled)
                    if upd.carrying_capacity is not None:
                        base_caps[idx] = apply_capacity_multiplier(
                            upd.carrying_capacity, rep_cap_mult
                        )
                if not enabled_state[idx]:
                    pops[idx].female[:] = 0
                    pops[idx].male[:] = 0

            cat_surv, cat_fert, cat_cap, mort_surv, rows = cat_engine.step(
                replicate=replicate,
                time_step=gen,
                rng=cat_rng,
                enabled=enabled_state,
            )
            rep_catastrophe_events.extend(rows)
            for idx in range(len(patches)):
                pops[idx].carrying_capacity = apply_capacity_multiplier(
                    base_caps[idx], trend_cap * float(cat_cap[idx])
                )

            rep_action_events.extend(
                runner.apply_metapop(
                    pops,
                    enabled=enabled_state,
                    replicate=replicate,
                    time_step=gen,
                    rng=action_rng,
                    demo_noise=cfg.simulation.demo_noise,
                    genetics=genetics_states,
                    external_source=model.genetics.external_source,
                )
            )

            if cfg.simulation.env_noise:
                shared = joint_chol @ env_rng.normal(0.0, 1.0, size=2 * classes)
                local = env_rng.normal(0.0, 1.0, size=(len(pops), 2 * classes)) @ joint_chol.T
                z = rho * shared[None, :] + rho_resid * local
                z_surv = z[:, :classes]
                z_fert = z[:, classes:]
                env_surv_mult = np.clip(1.0 + env_sd_surv * z_surv, 0.0, None)
                env_fert_mult = np.clip(1.0 + env_sd_fert * z_fert, 0.0, None)
            else:
                env_surv_mult = np.ones((len(pops), classes), dtype=float)
                env_fert_mult = np.ones((len(pops), classes), dtype=float)

            for idx, _p in enumerate(patches):
                if not enabled_state[idx]:
                    pops[idx].female[:] = 0
                    pops[idx].male[:] = 0
                    continue

                surv_mult = env_surv_mult[idx] * (trend_surv * float(cat_surv[idx]))
                fert_mult = env_fert_mult[idx] * (trend_fert * float(cat_fert[idx]))
                if (
                    genetics_states is not None
                    and model.genetics.inbreeding_depression.enabled
                    and float(genetics_states[idx].inbreeding_coefficient) > 0.0
                ):
                    g_surv, g_fert = genetics_states[idx].inbreeding_depression_multipliers(
                        model.genetics.inbreeding_depression,
                        classes=int(classes),
                    )
                    surv_mult = surv_mult * g_surv
                    fert_mult = fert_mult * g_fert
                eff = rep_vital_rates.apply_multipliers(
                    survival_multipliers=surv_mult,
                    fertility_multipliers=fert_mult,
                )

                pops[idx].advance_generation(
                    eff,
                    rng=demo_rng,
                    env_rng=env_rng,
                    catastrophe=None,
                    demo_noise=cfg.simulation.demo_noise,
                    env_noise=False,
                    enforce_carrying_capacity=False,
                )

            for idx in range(len(pops)):
                if enabled_state[idx] and float(mort_surv[idx]) < 1.0:
                    sf = float(mort_surv[idx])
                    for i in range(int(pops[idx].female.shape[0])):
                        if cfg.simulation.demo_noise:
                            pops[idx].female[i] = cat_rng.binomial(int(pops[idx].female[i]), sf)
                            pops[idx].male[i] = cat_rng.binomial(int(pops[idx].male[i]), sf)
                        else:
                            pops[idx].female[i] = round(float(pops[idx].female[i]) * sf)
                            pops[idx].male[i] = round(float(pops[idx].male[i]) * sf)

            contrib = _apply_metapop_dispersal(
                pops,
                emigration_rate_by_class=emigration,
                destination_matrix=dest,
                rng=demo_rng,
                demo_noise=cfg.simulation.demo_noise,
                enabled=enabled_state,
                return_contributions=genetics_states is not None,
            )
            if genetics_states is not None and contrib is not None:
                old_f = [float(s.inbreeding_coefficient) for s in genetics_states]
                old_gd = [float(s.gene_diversity) for s in genetics_states]
                for dest_idx in range(len(genetics_states)):
                    col = contrib[:, dest_idx]
                    total_in = int(col.sum())
                    if total_in <= 0:
                        continue
                    f_mix = float(
                        sum(int(col[i]) * float(old_f[i]) for i in range(len(old_f)))
                    ) / float(total_in)
                    gd_mix = float(
                        sum(int(col[i]) * float(old_gd[i]) for i in range(len(old_gd)))
                    ) / float(total_in)
                    genetics_states[dest_idx].inbreeding_coefficient = min(1.0, max(0.0, f_mix))
                    genetics_states[dest_idx].gene_diversity = min(1.0, max(0.0, gd_mix))

            for pop in pops:
                pop.enforce_carrying_capacity(rng=demo_rng, demo_noise=cfg.simulation.demo_noise)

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
                if genetics_states is not None:
                    genetics_states[idx].drift_step(census=int(f + m))
                    meta_patch_gen_records.append(
                        {
                            "generation": gen,
                            "patch": p.name,
                            "inbreeding_coefficient": float(
                                genetics_states[idx].inbreeding_coefficient
                            ),
                            "gene_diversity": float(genetics_states[idx].gene_diversity),
                            "ne_proxy": int(genetics_states[idx].last_ne),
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
            if genetics_states is not None:
                if int(total) > 0:
                    f_mix = float(
                        sum(
                            pops[idx].total_population()
                            * float(genetics_states[idx].inbreeding_coefficient)
                            for idx in range(len(pops))
                        )
                    ) / float(total)
                    gd_mix = float(
                        sum(
                            pops[idx].total_population()
                            * float(genetics_states[idx].gene_diversity)
                            for idx in range(len(pops))
                        )
                    ) / float(total)
                    ne_mix = float(
                        sum(
                            pops[idx].total_population() * float(genetics_states[idx].last_ne)
                            for idx in range(len(pops))
                        )
                    ) / float(total)
                else:
                    f_mix = 1.0
                    gd_mix = 0.0
                    ne_mix = 0.0
                meta_gen_records.append(
                    {
                        "generation": gen,
                        "inbreeding_coefficient": float(f_mix),
                        "gene_diversity": float(gd_mix),
                        "ne_proxy": round(ne_mix),
                    }
                )

            if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m):
                extinct_at = float(gen)
                break

    if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
        for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
            trend_cap = float(
                model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen2)
            )
            for idx in range(len(patches)):
                upd = habitat_updates[idx].get(gen2)
                if upd is not None:
                    if upd.enabled is not None:
                        enabled_state[idx] = bool(upd.enabled)
                    if upd.carrying_capacity is not None:
                        base_caps[idx] = apply_capacity_multiplier(
                            upd.carrying_capacity, rep_cap_mult
                        )
                pops[idx].carrying_capacity = apply_capacity_multiplier(base_caps[idx], trend_cap)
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
                if genetics_states is not None:
                    meta_patch_gen_records.append(
                        {
                            "generation": gen2,
                            "patch": p.name,
                            "inbreeding_coefficient": 1.0,
                            "gene_diversity": 0.0,
                            "ne_proxy": 0,
                        }
                    )
            meta_records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})
            if genetics_states is not None:
                meta_gen_records.append(
                    {
                        "generation": gen2,
                        "inbreeding_coefficient": 1.0,
                        "gene_diversity": 0.0,
                        "ne_proxy": 0,
                    }
                )

    meta_df = pd.DataFrame.from_records(meta_records)
    genetics_df = (
        pd.DataFrame.from_records(meta_gen_records) if genetics_states is not None else None
    )
    patch_df = pd.DataFrame.from_records(meta_patch_records)
    patch_genetics_df = (
        pd.DataFrame.from_records(meta_patch_gen_records) if genetics_states is not None else None
    )

    observed_df: pd.DataFrame | None = None
    patch_observed_df: pd.DataFrame | None = None
    if cfg.observation.enabled and cfg.observation.apply_to in {"total", "both"}:
        obs_rng = observation_rng(seed, stream=0)
        obs = simulate_observed_totals(
            meta_df["total"].to_numpy(dtype=int), model=cfg.observation, rng=obs_rng
        )
        observed_df = pd.DataFrame(
            {
                "generation": meta_df["generation"].to_numpy(dtype=int),
                "observed_total": obs,
            }
        )
    if cfg.observation.enabled and cfg.observation.apply_to in {"patches", "both"}:
        obs_rng = observation_rng(seed, stream=1)
        obs = simulate_observed_totals(
            patch_df["total"].to_numpy(dtype=int), model=cfg.observation, rng=obs_rng
        )
        patch_observed_df = pd.DataFrame(
            {
                "generation": patch_df["generation"].to_numpy(dtype=int),
                "patch": patch_df["patch"].astype(str),
                "observed_total": obs,
            }
        )

    return _ReplicateResult(
        trajectory=meta_df,
        genetics_trajectory=genetics_df,
        observed_trajectory=observed_df,
        patch_trajectory=patch_df,
        patch_genetics_trajectory=patch_genetics_df,
        patch_observed_trajectory=patch_observed_df,
        quasi_extinction_time=extinct_at,
        action_events=rep_action_events,
        catastrophe_events=rep_catastrophe_events,
        surv_mult=rep_surv_mult,
        fert_mult=rep_fert_mult,
        cap_mult=rep_cap_mult,
        cap_values=cap_values,
    )


def _apply_metapop_dispersal(
    pops: list[Population],
    *,
    emigration_rate_by_class: np.ndarray,
    destination_matrix: np.ndarray,
    rng: np.random.Generator,
    demo_noise: bool,
    enabled: list[bool] | None = None,
    return_contributions: bool = False,
) -> np.ndarray | None:
    """Apply dispersal in-place across patches.

    `destination_matrix` is row-stochastic: `destination_matrix[origin, dest]`.
    """
    n_patches = len(pops)
    if n_patches <= 0:
        return None
    classes = int(pops[0].female.shape[0])

    new_f = [np.zeros(classes, dtype=int) for _ in range(n_patches)]
    new_m = [np.zeros(classes, dtype=int) for _ in range(n_patches)]
    contrib = np.zeros((n_patches, n_patches), dtype=int) if bool(return_contributions) else None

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
                if contrib is not None:
                    contrib[origin_idx, origin_idx] += int(stay)
                if migrants <= 0:
                    continue

                probs = destination_matrix[origin_idx] * enabled_arr
                s = float(probs.sum())
                if s <= 0.0:
                    # No valid destinations available; migrants remain in the origin patch.
                    out[origin_idx][c] += migrants
                    if contrib is not None:
                        contrib[origin_idx, origin_idx] += int(migrants)
                    continue
                probs = probs / s
                if demo_noise:
                    moved = rng.multinomial(migrants, probs)
                else:
                    moved = deterministic_multinomial(migrants, probs)

                for dest_idx in range(n_patches):
                    out[dest_idx][c] += int(moved[dest_idx])
                    if contrib is not None:
                        contrib[origin_idx, dest_idx] += int(moved[dest_idx])

    for i, pop in enumerate(pops):
        pop.female = new_f[i]
        pop.male = new_m[i]
    return contrib


def run_simulation(
    config: PVAConfig,
    *,
    workers: int | None = None,
    progress: ProgressCallback | None = None,
) -> SimulationResult:
    """Run the configured simulation and return trajectories + quasi-extinction stats."""
    cfg = config.resolved_seed()
    cfg.validate()

    def _emit(ev: ProgressEvent) -> None:
        if progress is None:
            return
        try:
            progress(ev)
        except Exception:
            # Progress reporting must never change the simulation result; treat it as best-effort.
            return

    model = cfg.model
    patch_names: list[str] | None = None
    if model.metapopulation is not None:
        patch_names = [p.name for p in model.metapopulation.patches]
    vital_rates = model.vital_rates.to_vital_rates()

    base_seed = int(cfg.simulation.seed) if cfg.simulation.seed is not None else 0
    seed_seq = np.random.SeedSequence(base_seed)
    children = seed_seq.spawn(cfg.simulation.replicates)
    replicate_seeds = [int(ss.generate_state(1, dtype=np.uint32)[0]) for ss in children]
    _emit(
        ProgressEvent(
            kind="simulation_start",
            total=int(cfg.simulation.replicates),
            message="Simulation started",
        )
    )

    trajectories: list[pd.DataFrame] = []
    genetics_trajectories: list[pd.DataFrame] | None = [] if model.genetics.enabled else None
    patch_trajectories: list[pd.DataFrame] | None = [] if model.metapopulation is not None else None
    observed_trajectories: list[pd.DataFrame] | None = (
        [] if cfg.observation.enabled and cfg.observation.apply_to in {"total", "both"} else None
    )
    quasi_extinction_times: list[float] = []
    patch_genetics_trajectories: list[pd.DataFrame] | None = (
        [] if (model.genetics.enabled and model.metapopulation is not None) else None
    )
    patch_observed_trajectories: list[pd.DataFrame] | None = (
        []
        if (
            model.metapopulation is not None
            and cfg.observation.enabled
            and cfg.observation.apply_to in {"patches", "both"}
        )
        else None
    )
    action_events: list[dict[str, Any]] = []
    catastrophe_events: list[dict[str, Any]] = []

    surv_mult_samples: list[float] = []
    fert_mult_samples: list[float] = []
    cap_mult_samples: list[float] = []
    cap_values: list[int] = []

    configured_action_ids = [a.id for a in model.actions]
    configured_catastrophe_ids = [e.id for e in model.catastrophe.events]

    worker_count = int(workers) if workers is not None else 1
    if worker_count < 1:
        raise ValueError("workers must be >= 1")

    if worker_count > 1 and cfg.simulation.replicates > 1:
        tasks = [(replicate, seed) for replicate, seed in enumerate(replicate_seeds)]
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=worker_count,
            initializer=_init_replicate_worker,
            initargs=(cfg, vital_rates),
        ) as executor:
            for completed, ((replicate, _seed), rep) in enumerate(
                zip(tasks, executor.map(_run_replicate_worker, tasks), strict=True),
                start=1,
            ):
                trajectories.append(rep.trajectory)
                if genetics_trajectories is not None:
                    assert rep.genetics_trajectory is not None
                    genetics_trajectories.append(rep.genetics_trajectory)
                if observed_trajectories is not None:
                    assert rep.observed_trajectory is not None
                    observed_trajectories.append(rep.observed_trajectory)
                if patch_trajectories is not None:
                    assert rep.patch_trajectory is not None
                    patch_trajectories.append(rep.patch_trajectory)
                if patch_genetics_trajectories is not None:
                    assert rep.patch_genetics_trajectory is not None
                    patch_genetics_trajectories.append(rep.patch_genetics_trajectory)
                if patch_observed_trajectories is not None:
                    assert rep.patch_observed_trajectory is not None
                    patch_observed_trajectories.append(rep.patch_observed_trajectory)

                quasi_extinction_times.append(rep.quasi_extinction_time)
                action_events.extend(rep.action_events)
                catastrophe_events.extend(rep.catastrophe_events)

                if cfg.uncertainty.enabled:
                    surv_mult_samples.append(rep.surv_mult)
                    fert_mult_samples.append(rep.fert_mult)
                    cap_mult_samples.append(rep.cap_mult)
                    cap_values.extend(rep.cap_values)
                _emit(
                    ProgressEvent(
                        kind="simulation_replicate_done",
                        current=completed,
                        total=int(cfg.simulation.replicates),
                        replicate=int(replicate),
                    )
                )

        def _stats_parallel(values: list[float]) -> dict[str, float]:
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

        def _int_stats_parallel(values: list[int]) -> dict[str, float]:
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

        uncertainty_summary_parallel: dict[str, Any] = {
            "enabled": bool(cfg.uncertainty.enabled),
            "survival_multiplier": {
                "dist": cfg.uncertainty.survival_multiplier.dist,
                "stats": _stats_parallel(surv_mult_samples),
            },
            "fertility_multiplier": {
                "dist": cfg.uncertainty.fertility_multiplier.dist,
                "stats": _stats_parallel(fert_mult_samples),
            },
            "carrying_capacity_multiplier": {
                "dist": cfg.uncertainty.carrying_capacity_multiplier.dist,
                "stats": _stats_parallel(cap_mult_samples),
            },
            "carrying_capacity_value": {
                "enabled": cfg.uncertainty.enabled and bool(cap_values),
                "stats": _int_stats_parallel(cap_values),
            },
        }

        _emit(
            ProgressEvent(
                kind="simulation_done",
                current=int(cfg.simulation.replicates),
                total=int(cfg.simulation.replicates),
                message="Simulation complete",
            )
        )
        return SimulationResult(
            trajectories=trajectories,
            genetics_trajectories=genetics_trajectories,
            observed_trajectories=observed_trajectories,
            patch_trajectories=patch_trajectories,
            patch_names=patch_names,
            patch_genetics_trajectories=patch_genetics_trajectories,
            patch_observed_trajectories=patch_observed_trajectories,
            quasi_extinction_times=quasi_extinction_times,
            quasi_extinction=cfg.simulation.quasi_extinction,
            observation=cfg.observation,
            replicate_seeds=replicate_seeds,
            demo_noise_enabled=bool(cfg.simulation.demo_noise),
            env_noise_enabled=bool(cfg.simulation.env_noise),
            parameter_uncertainty=uncertainty_summary_parallel,
            time_step_unit=str(cfg.simulation.time_step_unit),
            time_step_length=cfg.simulation.time_step_length,
            action_events=action_events,
            configured_action_ids=configured_action_ids,
            catastrophe_events=catastrophe_events,
            configured_catastrophe_ids=configured_catastrophe_ids,
        )

    from .actions import ActionRunner

    for replicate, seed in enumerate(replicate_seeds):
        seed_seq_rep = np.random.SeedSequence(seed)
        param_ss, demo_ss, env_ss, cat_ss, action_ss = seed_seq_rep.spawn(5)
        param_rng = np.random.default_rng(param_ss)
        demo_rng = np.random.default_rng(demo_ss)
        env_rng = np.random.default_rng(env_ss)
        cat_rng = np.random.default_rng(cat_ss)
        action_rng = np.random.default_rng(action_ss)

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
            trend_cap0 = float(
                model.trends.carrying_capacity_multiplier.multiplier_for_time_step(0)
            )
            rep_capacity = apply_capacity_multiplier(
                model.population.carrying_capacity, rep_cap_mult * trend_cap0
            )
            if cfg.uncertainty.enabled and rep_capacity is not None:
                cap_values.append(int(rep_capacity))
            pop = Population(
                female=np.asarray(model.population.initial_females, dtype=int),
                male=np.asarray(model.population.initial_males, dtype=int),
                carrying_capacity=rep_capacity,
                density_dependence=model.population.density_dependence,
                allee=model.population.allee,
                reproduction_age=model.population.reproduction_age,
                reproduction_stages=model.population.reproduction_stages,
                male_birth_prop=float(model.population.male_birth_prop),
            )

            genetics_state = (
                GeneticsState.from_config(model.genetics, initial_census=pop.total_population())
                if model.genetics.enabled
                else None
            )

            runner = ActionRunner(actions=list(model.actions))
            cat_engine = CatastropheEngine.from_config(model.catastrophe, patch_names=["single"])
            action_events.extend(
                runner.apply_single(
                    pop,
                    replicate=replicate,
                    time_step=0,
                    rng=action_rng,
                    demo_noise=cfg.simulation.demo_noise,
                    genetics=genetics_state,
                    external_source=model.genetics.external_source,
                )
            )

            records: list[dict[str, int]] = []
            gen_records: list[dict[str, object]] = []
            records.append(
                {
                    "generation": 0,
                    "female": int(pop.female.sum()),
                    "male": int(pop.male.sum()),
                    "total": pop.total_population(),
                }
            )
            if genetics_state is not None:
                gen_records.append(
                    {
                        "generation": 0,
                        "inbreeding_coefficient": float(genetics_state.inbreeding_coefficient),
                        "gene_diversity": float(genetics_state.gene_diversity),
                        "ne_proxy": int(genetics_state.last_ne),
                    }
                )

            extinct_at: float = (
                0.0 if pop.is_quasi_extinct(cfg.simulation.quasi_extinction) else np.inf
            )
            if extinct_at == np.inf:
                for gen in range(1, cfg.simulation.time_steps + 1):
                    trend_surv = float(
                        model.trends.survival_multiplier.multiplier_for_time_step(gen)
                    )
                    trend_fert = float(
                        model.trends.fertility_multiplier.multiplier_for_time_step(gen)
                    )
                    trend_cap = float(
                        model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen)
                    )

                    cat_surv, cat_fert, cat_cap, mort_surv, rows = cat_engine.step(
                        replicate=replicate,
                        time_step=gen,
                        rng=cat_rng,
                    )
                    catastrophe_events.extend(rows)
                    pop.carrying_capacity = apply_capacity_multiplier(
                        model.population.carrying_capacity,
                        rep_cap_mult * trend_cap * float(cat_cap[0]),
                    )

                    action_events.extend(
                        runner.apply_single(
                            pop,
                            replicate=replicate,
                            time_step=gen,
                            rng=action_rng,
                            demo_noise=cfg.simulation.demo_noise,
                            genetics=genetics_state,
                            external_source=model.genetics.external_source,
                        )
                    )
                    eff_vital = rep_vital_rates.apply_parameter_uncertainty(
                        survival_multiplier=trend_surv * float(cat_surv[0]),
                        fertility_multiplier=trend_fert * float(cat_fert[0]),
                    )
                    if (
                        genetics_state is not None
                        and model.genetics.inbreeding_depression.enabled
                        and float(genetics_state.inbreeding_coefficient) > 0.0
                    ):
                        g_surv, g_fert = genetics_state.inbreeding_depression_multipliers(
                            model.genetics.inbreeding_depression,
                            classes=int(eff_vital.classes),
                        )
                        eff_vital = eff_vital.apply_multipliers(
                            survival_multipliers=g_surv,
                            fertility_multipliers=g_fert,
                            keep_env_sd=True,
                        )
                    pop.advance_generation(
                        eff_vital,
                        rng=demo_rng,
                        env_rng=env_rng,
                        catastrophe=None,
                        demo_noise=cfg.simulation.demo_noise,
                        env_noise=cfg.simulation.env_noise,
                        enforce_carrying_capacity=False,
                    )
                    # Apply additional catastrophe mortality (post-demography).
                    if float(mort_surv[0]) < 1.0:
                        sf = float(mort_surv[0])
                        for i in range(int(pop.female.shape[0])):
                            if cfg.simulation.demo_noise:
                                pop.female[i] = cat_rng.binomial(int(pop.female[i]), sf)
                                pop.male[i] = cat_rng.binomial(int(pop.male[i]), sf)
                            else:
                                pop.female[i] = round(float(pop.female[i]) * sf)
                                pop.male[i] = round(float(pop.male[i]) * sf)

                    pop.enforce_carrying_capacity(
                        rng=demo_rng, demo_noise=cfg.simulation.demo_noise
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
                    if genetics_state is not None:
                        genetics_state.drift_step(census=int(total_size))
                        gen_records.append(
                            {
                                "generation": gen,
                                "inbreeding_coefficient": float(
                                    genetics_state.inbreeding_coefficient
                                ),
                                "gene_diversity": float(genetics_state.gene_diversity),
                                "ne_proxy": int(genetics_state.last_ne),
                            }
                        )
                    if pop.is_quasi_extinct(cfg.simulation.quasi_extinction):
                        extinct_at = float(gen)
                        break

            if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
                for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                    records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})
                    if genetics_state is not None:
                        gen_records.append(
                            {
                                "generation": gen2,
                                "inbreeding_coefficient": 1.0,
                                "gene_diversity": 0.0,
                                "ne_proxy": 0,
                            }
                        )

            df = pd.DataFrame.from_records(records)
            trajectories.append(df)
            if genetics_trajectories is not None:
                genetics_trajectories.append(pd.DataFrame.from_records(gen_records))
            if observed_trajectories is not None:
                obs_rng = observation_rng(seed, stream=0)
                obs = simulate_observed_totals(
                    df["total"].to_numpy(dtype=int),
                    model=cfg.observation,
                    rng=obs_rng,
                )
                observed_trajectories.append(
                    pd.DataFrame(
                        {
                            "generation": df["generation"].to_numpy(dtype=int),
                            "observed_total": obs,
                        }
                    )
                )
            quasi_extinction_times.append(extinct_at)
            _emit(
                ProgressEvent(
                    kind="simulation_replicate_done",
                    current=int(replicate) + 1,
                    total=int(cfg.simulation.replicates),
                    replicate=int(replicate),
                )
            )
            continue

        # Metapopulation branch.
        meta = model.metapopulation
        patches = meta.patches
        patch_index = {p.name: idx for idx, p in enumerate(patches)}
        runner = ActionRunner(actions=list(model.actions), patch_index=patch_index)
        cat_engine = CatastropheEngine.from_config(
            model.catastrophe, patch_names=[p.name for p in patches]
        )

        pops: list[Population] = []
        base_caps: list[int | None] = []
        for p in patches:
            cap = apply_capacity_multiplier(p.population.carrying_capacity, rep_cap_mult)
            if cfg.uncertainty.enabled and cap is not None:
                cap_values.append(int(cap))
            base_caps.append(cap)
            pops.append(
                Population(
                    female=np.asarray(p.population.initial_females, dtype=int),
                    male=np.asarray(p.population.initial_males, dtype=int),
                    carrying_capacity=cap,
                    density_dependence=p.population.density_dependence,
                    allee=p.population.allee,
                    reproduction_age=p.population.reproduction_age,
                    reproduction_stages=p.population.reproduction_stages,
                    male_birth_prop=float(p.population.male_birth_prop),
                )
            )

        # Habitat dynamics state (enabled/K schedules) are applied per patch per generation.
        enabled_state = [bool(p.enabled) for p in patches]
        habitat_updates = [{u.generation: u for u in p.habitat.updates} for p in patches]

        # Apply generation-0 habitat updates before recording the initial state.
        trend_cap0 = float(model.trends.carrying_capacity_multiplier.multiplier_for_time_step(0))
        for idx in range(len(patches)):
            u0 = habitat_updates[idx].get(0)
            if u0 is not None:
                if u0.enabled is not None:
                    enabled_state[idx] = bool(u0.enabled)
                if u0.carrying_capacity is not None:
                    base_caps[idx] = apply_capacity_multiplier(u0.carrying_capacity, rep_cap_mult)
            pops[idx].carrying_capacity = apply_capacity_multiplier(base_caps[idx], trend_cap0)
            if not enabled_state[idx]:
                pops[idx].female[:] = 0
                pops[idx].male[:] = 0

        genetics_states = (
            [
                GeneticsState.from_config(
                    model.genetics, initial_census=pops[idx].total_population()
                )
                for idx in range(len(patches))
            ]
            if model.genetics.enabled
            else None
        )

        action_events.extend(
            runner.apply_metapop(
                pops,
                enabled=enabled_state,
                replicate=replicate,
                time_step=0,
                rng=action_rng,
                demo_noise=cfg.simulation.demo_noise,
                genetics=genetics_states,
                external_source=model.genetics.external_source,
            )
        )

        # Precompute dispersal parameters.
        emigration = np.asarray(meta.dispersal.emigration_rate_by_class, dtype=float)
        dest = np.asarray(meta.dispersal.destination_matrix, dtype=float)

        # Record generation 0.
        meta_records: list[dict[str, int]] = []
        meta_patch_records: list[dict[str, object]] = []
        meta_gen_records: list[dict[str, object]] = []
        meta_patch_gen_records: list[dict[str, object]] = []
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
            if genetics_states is not None:
                meta_patch_gen_records.append(
                    {
                        "generation": 0,
                        "patch": p.name,
                        "inbreeding_coefficient": float(
                            genetics_states[idx].inbreeding_coefficient
                        ),
                        "gene_diversity": float(genetics_states[idx].gene_diversity),
                        "ne_proxy": int(genetics_states[idx].last_ne),
                    }
                )

        total_f = sum(int(pop.female.sum()) for pop in pops)
        total_m = sum(int(pop.male.sum()) for pop in pops)
        total = total_f + total_m
        meta_records.append(
            {"generation": 0, "female": total_f, "male": total_m, "total": int(total)}
        )
        if genetics_states is not None:
            if int(total) > 0:
                f0 = float(
                    sum(
                        pops[idx].total_population()
                        * float(genetics_states[idx].inbreeding_coefficient)
                        for idx in range(len(pops))
                    )
                ) / float(total)
                gd0 = float(
                    sum(
                        pops[idx].total_population() * float(genetics_states[idx].gene_diversity)
                        for idx in range(len(pops))
                    )
                ) / float(total)
                ne0 = float(
                    sum(
                        pops[idx].total_population() * float(genetics_states[idx].last_ne)
                        for idx in range(len(pops))
                    )
                ) / float(total)
            else:
                f0 = 1.0
                gd0 = 0.0
                ne0 = 0.0
            meta_gen_records.append(
                {
                    "generation": 0,
                    "inbreeding_coefficient": float(f0),
                    "gene_diversity": float(gd0),
                    "ne_proxy": round(ne0),
                }
            )

        rho = float(meta.env_correlation)
        rho_resid = float(np.sqrt(max(0.0, 1.0 - rho * rho)))
        classes = int(rep_vital_rates.classes)
        env_sd_surv = float(rep_vital_rates.env_sd_survival)
        env_sd_fert = float(rep_vital_rates.env_sd_fertility)

        corr_surv = rep_vital_rates.env_corr_survival
        corr_fert = rep_vital_rates.env_corr_fertility
        if corr_surv is None:
            corr_surv = np.eye(classes, dtype=float)
        if corr_fert is None:
            corr_fert = np.eye(classes, dtype=float)
        rho_sf = float(rep_vital_rates.env_rho_surv_fertility)
        joint = np.block(
            [
                [corr_surv, rho_sf * np.eye(classes, dtype=float)],
                [rho_sf * np.eye(classes, dtype=float), corr_fert],
            ]
        )
        try:
            joint_chol = np.linalg.cholesky(joint + (1e-12 * np.eye(2 * classes)))
        except np.linalg.LinAlgError:
            joint_chol = np.linalg.cholesky(joint + (1e-8 * np.eye(2 * classes)))

        extinct_at = (
            0.0 if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m) else np.inf
        )
        if extinct_at == np.inf:
            for gen in range(1, cfg.simulation.time_steps + 1):
                trend_surv = float(model.trends.survival_multiplier.multiplier_for_time_step(gen))
                trend_fert = float(model.trends.fertility_multiplier.multiplier_for_time_step(gen))
                trend_cap = float(
                    model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen)
                )

                # Apply habitat updates for this generation (before demography).
                for idx in range(len(patches)):
                    upd = habitat_updates[idx].get(gen)
                    if upd is not None:
                        if upd.enabled is not None:
                            enabled_state[idx] = bool(upd.enabled)
                        if upd.carrying_capacity is not None:
                            base_caps[idx] = apply_capacity_multiplier(
                                upd.carrying_capacity, rep_cap_mult
                            )
                    if not enabled_state[idx]:
                        pops[idx].female[:] = 0
                        pops[idx].male[:] = 0

                cat_surv, cat_fert, cat_cap, mort_surv, rows = cat_engine.step(
                    replicate=replicate,
                    time_step=gen,
                    rng=cat_rng,
                    enabled=enabled_state,
                )
                catastrophe_events.extend(rows)
                for idx in range(len(patches)):
                    pops[idx].carrying_capacity = apply_capacity_multiplier(
                        base_caps[idx], trend_cap * float(cat_cap[idx])
                    )

                action_events.extend(
                    runner.apply_metapop(
                        pops,
                        enabled=enabled_state,
                        replicate=replicate,
                        time_step=gen,
                        rng=action_rng,
                        demo_noise=cfg.simulation.demo_noise,
                        genetics=genetics_states,
                        external_source=model.genetics.external_source,
                    )
                )

                # Environmental variation (metapop only): draw correlated per-patch multipliers.
                if cfg.simulation.env_noise:
                    shared = joint_chol @ env_rng.normal(0.0, 1.0, size=2 * classes)
                    local = env_rng.normal(0.0, 1.0, size=(len(pops), 2 * classes)) @ joint_chol.T
                    z = rho * shared[None, :] + rho_resid * local
                    z_surv = z[:, :classes]
                    z_fert = z[:, classes:]
                    env_surv_mult = np.clip(1.0 + env_sd_surv * z_surv, 0.0, None)
                    env_fert_mult = np.clip(1.0 + env_sd_fert * z_fert, 0.0, None)
                else:
                    env_surv_mult = np.ones((len(pops), classes), dtype=float)
                    env_fert_mult = np.ones((len(pops), classes), dtype=float)

                for idx, _p in enumerate(patches):
                    if not enabled_state[idx]:
                        pops[idx].female[:] = 0
                        pops[idx].male[:] = 0
                        continue

                    surv_mult = env_surv_mult[idx] * (trend_surv * float(cat_surv[idx]))
                    fert_mult = env_fert_mult[idx] * (trend_fert * float(cat_fert[idx]))
                    if (
                        genetics_states is not None
                        and model.genetics.inbreeding_depression.enabled
                        and float(genetics_states[idx].inbreeding_coefficient) > 0.0
                    ):
                        g_surv, g_fert = genetics_states[idx].inbreeding_depression_multipliers(
                            model.genetics.inbreeding_depression,
                            classes=int(classes),
                        )
                        surv_mult = surv_mult * g_surv
                        fert_mult = fert_mult * g_fert
                    eff = rep_vital_rates.apply_multipliers(
                        survival_multipliers=surv_mult,
                        fertility_multipliers=fert_mult,
                    )

                    pops[idx].advance_generation(
                        eff,
                        rng=demo_rng,
                        env_rng=env_rng,
                        catastrophe=None,
                        demo_noise=cfg.simulation.demo_noise,
                        env_noise=False,
                        enforce_carrying_capacity=False,
                    )

                # Apply additional catastrophe mortality (post-demography, pre-dispersal).
                for idx in range(len(pops)):
                    if enabled_state[idx] and float(mort_surv[idx]) < 1.0:
                        sf = float(mort_surv[idx])
                        for i in range(int(pops[idx].female.shape[0])):
                            if cfg.simulation.demo_noise:
                                pops[idx].female[i] = cat_rng.binomial(int(pops[idx].female[i]), sf)
                                pops[idx].male[i] = cat_rng.binomial(int(pops[idx].male[i]), sf)
                            else:
                                pops[idx].female[i] = round(float(pops[idx].female[i]) * sf)
                                pops[idx].male[i] = round(float(pops[idx].male[i]) * sf)

                contrib = _apply_metapop_dispersal(
                    pops,
                    emigration_rate_by_class=emigration,
                    destination_matrix=dest,
                    rng=demo_rng,
                    demo_noise=cfg.simulation.demo_noise,
                    enabled=enabled_state,
                    return_contributions=genetics_states is not None,
                )
                if genetics_states is not None and contrib is not None:
                    old_f = [float(s.inbreeding_coefficient) for s in genetics_states]
                    old_gd = [float(s.gene_diversity) for s in genetics_states]
                    for dest_idx in range(len(genetics_states)):
                        col = contrib[:, dest_idx]
                        total_in = int(col.sum())
                        if total_in <= 0:
                            continue
                        f_mix = float(
                            sum(int(col[i]) * float(old_f[i]) for i in range(len(old_f)))
                        ) / float(total_in)
                        gd_mix = float(
                            sum(int(col[i]) * float(old_gd[i]) for i in range(len(old_gd)))
                        ) / float(total_in)
                        genetics_states[dest_idx].inbreeding_coefficient = min(1.0, max(0.0, f_mix))
                        genetics_states[dest_idx].gene_diversity = min(1.0, max(0.0, gd_mix))
                for pop in pops:
                    pop.enforce_carrying_capacity(
                        rng=demo_rng, demo_noise=cfg.simulation.demo_noise
                    )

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
                    if genetics_states is not None:
                        genetics_states[idx].drift_step(census=int(f + m))
                        meta_patch_gen_records.append(
                            {
                                "generation": gen,
                                "patch": p.name,
                                "inbreeding_coefficient": float(
                                    genetics_states[idx].inbreeding_coefficient
                                ),
                                "gene_diversity": float(genetics_states[idx].gene_diversity),
                                "ne_proxy": int(genetics_states[idx].last_ne),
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
                if genetics_states is not None:
                    if int(total) > 0:
                        f_mix = float(
                            sum(
                                pops[idx].total_population()
                                * float(genetics_states[idx].inbreeding_coefficient)
                                for idx in range(len(pops))
                            )
                        ) / float(total)
                        gd_mix = float(
                            sum(
                                pops[idx].total_population()
                                * float(genetics_states[idx].gene_diversity)
                                for idx in range(len(pops))
                            )
                        ) / float(total)
                        ne_mix = float(
                            sum(
                                pops[idx].total_population() * float(genetics_states[idx].last_ne)
                                for idx in range(len(pops))
                            )
                        ) / float(total)
                    else:
                        f_mix = 1.0
                        gd_mix = 0.0
                        ne_mix = 0.0
                    meta_gen_records.append(
                        {
                            "generation": gen,
                            "inbreeding_coefficient": float(f_mix),
                            "gene_diversity": float(gd_mix),
                            "ne_proxy": round(ne_mix),
                        }
                    )

                if cfg.simulation.quasi_extinction.is_met(female=total_f, male=total_m):
                    extinct_at = float(gen)
                    break

        if extinct_at < np.inf and extinct_at < cfg.simulation.time_steps:
            for gen2 in range(int(extinct_at) + 1, cfg.simulation.time_steps + 1):
                # Continue applying habitat updates for reporting, but keep population extinct.
                trend_cap = float(
                    model.trends.carrying_capacity_multiplier.multiplier_for_time_step(gen2)
                )
                for idx in range(len(patches)):
                    upd = habitat_updates[idx].get(gen2)
                    if upd is not None:
                        if upd.enabled is not None:
                            enabled_state[idx] = bool(upd.enabled)
                        if upd.carrying_capacity is not None:
                            base_caps[idx] = apply_capacity_multiplier(
                                upd.carrying_capacity, rep_cap_mult
                            )
                    pops[idx].carrying_capacity = apply_capacity_multiplier(
                        base_caps[idx], trend_cap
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
                    if genetics_states is not None:
                        meta_patch_gen_records.append(
                            {
                                "generation": gen2,
                                "patch": p.name,
                                "inbreeding_coefficient": 1.0,
                                "gene_diversity": 0.0,
                                "ne_proxy": 0,
                            }
                        )
                meta_records.append({"generation": gen2, "female": 0, "male": 0, "total": 0})
                if genetics_states is not None:
                    meta_gen_records.append(
                        {
                            "generation": gen2,
                            "inbreeding_coefficient": 1.0,
                            "gene_diversity": 0.0,
                            "ne_proxy": 0,
                        }
                    )

        meta_df = pd.DataFrame.from_records(meta_records)
        trajectories.append(meta_df)
        if genetics_trajectories is not None:
            genetics_trajectories.append(pd.DataFrame.from_records(meta_gen_records))
        assert patch_trajectories is not None
        patch_df = pd.DataFrame.from_records(meta_patch_records)
        patch_trajectories.append(patch_df)
        if patch_genetics_trajectories is not None:
            patch_genetics_trajectories.append(pd.DataFrame.from_records(meta_patch_gen_records))
        if observed_trajectories is not None:
            obs_rng = observation_rng(seed, stream=0)
            obs = simulate_observed_totals(
                meta_df["total"].to_numpy(dtype=int),
                model=cfg.observation,
                rng=obs_rng,
            )
            observed_trajectories.append(
                pd.DataFrame(
                    {
                        "generation": meta_df["generation"].to_numpy(dtype=int),
                        "observed_total": obs,
                    }
                )
            )
        if patch_observed_trajectories is not None:
            obs_rng = observation_rng(seed, stream=1)
            obs = simulate_observed_totals(
                patch_df["total"].to_numpy(dtype=int),
                model=cfg.observation,
                rng=obs_rng,
            )
            patch_observed_trajectories.append(
                pd.DataFrame(
                    {
                        "generation": patch_df["generation"].to_numpy(dtype=int),
                        "patch": patch_df["patch"].astype(str),
                        "observed_total": obs,
                    }
                )
            )
        quasi_extinction_times.append(extinct_at)
        _emit(
            ProgressEvent(
                kind="simulation_replicate_done",
                current=int(replicate) + 1,
                total=int(cfg.simulation.replicates),
                replicate=int(replicate),
            )
        )

    _emit(
        ProgressEvent(
            kind="simulation_done",
            current=int(cfg.simulation.replicates),
            total=int(cfg.simulation.replicates),
            message="Simulation complete",
        )
    )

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
        genetics_trajectories=genetics_trajectories,
        observed_trajectories=observed_trajectories,
        patch_trajectories=patch_trajectories,
        patch_names=patch_names,
        patch_genetics_trajectories=patch_genetics_trajectories,
        patch_observed_trajectories=patch_observed_trajectories,
        quasi_extinction_times=quasi_extinction_times,
        quasi_extinction=cfg.simulation.quasi_extinction,
        observation=cfg.observation,
        replicate_seeds=replicate_seeds,
        demo_noise_enabled=bool(cfg.simulation.demo_noise),
        env_noise_enabled=bool(cfg.simulation.env_noise),
        parameter_uncertainty=uncertainty_summary,
        time_step_unit=str(cfg.simulation.time_step_unit),
        time_step_length=cfg.simulation.time_step_length,
        action_events=action_events,
        configured_action_ids=configured_action_ids,
        catastrophe_events=catastrophe_events,
        configured_catastrophe_ids=configured_catastrophe_ids,
    )
