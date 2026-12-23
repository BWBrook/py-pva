# Interpretation guide (MVP)

This page is written for practitioners and students. It explains what the outputs mean
and how to interpret them responsibly.

## Important terminology: quasi-extinction vs extinction

py-pva defines (quasi-)extinction using the configured **quasi-extinction criterion**:

`simulation.quasi_extinction` can specify thresholds on:

- `total` (female + male)
- `female`
- `male`

and combines them using `criterion: any|all` (default: `any`).

This is a **quasi-extinction definition**, not necessarily biological extinction:

- If the quasi-extinction definition is `{total: 0, female: null, male: null}`, the event is literal **extinction**
  (no individuals remain).
- Otherwise, the model is reporting **quasi-extinction** events (a practical viability threshold).

## What the summary metrics mean (`summary.json`)

The output directory always contains a `summary.json` with key metrics.

### `quasi_extinction_probability`

The fraction of replicates that reached quasi-extinction within the simulated time window.

- Example: `0.25` means 25% of replicates crossed the threshold at or before the final time step.

### `quasi_extinct`

The number of replicates that reached quasi-extinction.

### `quasi_extinct_recovered_by_end`

How many of those replicates were above the threshold again at the final time step. They still count towards
`quasi_extinction_probability`.

### `mean_time_to_quasi_extinction` and `median_time_to_quasi_extinction`

These summarize the distribution of **times-to-quasi-extinction** across replicates.

Important caveat:

- These statistics are computed **only for replicates that did reach quasi-extinction**.
- If no replicates reached quasi-extinction, these values are `null`.

Interpretation tip:

- A high probability with a long median time can still be serious if your management horizon is short.
- A low probability can still be concerning if quasi-extinction happens very quickly in the few runs that fail.

### `genetics_enabled` and `genetics.*` (optional)

If the run enables genetics (`model.genetics.enabled: true`), `summary.json` will include:

- `genetics_enabled: true`
- `genetics.mean_inbreeding_coefficient_by_end` (mean of the final-generation `F` proxy across replicates)
- `genetics.mean_gene_diversity_by_end` (mean of the final-generation `H` proxy across replicates)

These values are **proxies** intended for screening/triage, not a replacement for a full population genetics model.

### `observation_enabled` and `observation.*` (optional)

If the run enables observation error (`observation.enabled: true`), `summary.json` will include:

- `observation_enabled: true`
- `observation.kind`, `observation.apply_to` and the configured parameters
- `observation.mean_true_total_by_end` and `observation.mean_observed_total_by_end` (when total observations are enabled)

Interpretation note:

- “Observed” values here are **synthetic measurements** produced from the simulated “true” totals. They do not feed back
  into the demographic dynamics.

## Choosing a sensible quasi-extinction threshold

The quasi-extinction thresholds should represent the population level below which the population is effectively
non-viable
given your study system and decision context.

Common choices:

- `{total: 0}`: literal extinction (most conservative definition; may understate risk when Allee effects exist).
- A small positive value (e.g., 10–50): a practical viability threshold (often more decision-relevant).
- Sex-specific thresholds (e.g., `{female: 10}`) when reproductive viability is the key constraint.

Practical approach:

1. Pick thresholds that match your species/system (e.g., minimum viable females, or total population).
2. Run sensitivity checks by varying the thresholds (e.g., total 0, 10, 20, 50) and see how conclusions change.

## Trajectories (`trajectories.csv`)

`trajectories.csv` is a tidy table with columns:

- `replicate`: replicate index (0-based)
- `generation`: time step index (0..time_steps)
- `female`, `male`, `total`: population counts

Notes:

- The exported `female`/`male` counts are **totals across all classes** (age classes or stages).
  Class-by-class exports are not yet part of the standardized artefact set.
- A replicate carries on after it reaches quasi-extinction. Zeros mean that no animals are left.
- If you set a carrying capacity `K`, totals are strictly bounded: `total <= K`.
- Plots label the x-axis using `simulation.time_step_unit` (default: years).

## Observation error outputs (`observation.*`)

If observation error is enabled (`observation.enabled: true`), the run folder includes additional artefacts:

- `observed_trajectories.csv`: observed total counts per replicate per time step
- `observed_by_generation.csv`: mean/median/quantiles of observed totals across replicates
- `observed_vs_true_by_generation.csv`: a convenience join of simulated true summaries and observed summaries
- `plots/observed_vs_true.png`: a quick visual check of how observation error distorts the totals

Interpretation note:

- These artefacts are for **observation-model realism** and for creating synthetic “field data” to test workflows.
  They do not imply that the simulator is “fitting” to observed data.

## Comparing to observed counts (`pva score`)

If you have a real (or synthetic) observed time series of total counts, you can generate a small scoring report:

```bash
pva score <run_dir> --observed observed_counts.csv --out score_report/
```

This produces:

- `observed_vs_simulated.csv` (observed series merged with simulated summaries)
- `score.json` with basic error metrics (RMSE/MAE against mean and median trajectories)
- `plots/observed_vs_simulated.png` (unless `--no-plots`)

## Density dependence and carrying capacity (`model.population.*`)

py-pva can enforce a strict carrying capacity `K` and optionally apply density-dependent feedback to vital rates.

Key points:

- When `model.population.carrying_capacity` is set, the engine always enforces a strict bound at the end of each time step:
  `total <= K`.
- The `model.population.density_dependence` mode determines *how* density affects the step:
  - `posthoc_cap` (default): post-hoc thinning (“culling”) to exactly reach `K` when needed.
  - `births_cap`: limits births to remaining capacity after survival (a less culling-like mechanism).
  - `beverton_holt`, `ricker`, `theta_logistic`: apply a deterministic multiplier based on density `N/K` to survival
    and/or fertility (still with a final strict `total <= K` safeguard).

Interpretation tip:

- If you are presenting results to practitioners, be explicit about the density dependence mode: post-hoc thinning can be
  biologically “ugly” but is often a conservative ceiling; vital-rate scaling can be more interpretable but requires
  parameter choices (`alpha`, `theta`) that should be justified or sensitivity-tested.

## Allee effects / depensation (`model.population.allee`)

If enabled, the Allee effect applies a *saturating* multiplier:

> `m(N) = N^k / (N^k + A^k)`

This can be applied to fertility and/or survival.

Interpretation notes:

- Allee effects make “literal extinction” (`total == 0`) an overly strict definition of risk for many systems; a small
  quasi-extinction threshold can be more decision-relevant when Allee dynamics exist.
- If an Allee effect is enabled, sensitivity-testing the threshold parameter `A` is recommended.

## Time trends and regime shifts (`model.trends`)

`model.trends` allows you to apply global, time-varying multipliers to:

- survival,
- fertility, and/or
- carrying capacity `K`.

This supports:

- **step changes** (regime shifts), and
- **linear trends** (gradual change over time).

Interpretation note:

- Trends are a modelling assumption about the future; treat them as scenario inputs and compare alternative plausible
  trajectories.

## Catastrophes (`model.catastrophe.events`) and `catastrophe_events.csv`

The catastrophe system supports multiple event types, optional multi-year duration, and patch scoping in metapopulation
models.

Events can apply:

- pre-demography multipliers (survival/fertility/K), and/or
- additional post-demography mortality (`mortality_rate`).

The output folder includes `catastrophe_events.csv` when catastrophes are configured. This file records **start events
only** (one row each time an event starts), including the sampled duration and the configured parameters.

Interpretation tip:

- A multi-year event will not generate a row for every active year; use the logged start time + duration to reconstruct
  its active window if needed.

## Management actions log (`interventions_applied.csv`)

If you configure management actions (`model.actions`), the output directory includes:

- `interventions_applied.csv`

This file is a tidy table of **what interventions actually happened**, per replicate and time step.

Timing note:

- Actions are applied at the **start** of a time step (before demography).
- `time_step = 0` actions are applied to the initial state **before** `generation = 0` is recorded.
- For `time_step >= 1`, `generation = time_step` is recorded after demography; the action log tells you what was applied
  on the way to that recorded state.

For full details, see the ordering specification in `docs/validation.md`.

Columns:

- `replicate`: replicate index (0-based)
- `time_step`: time step index at which the event was applied
- `action_id`: the configured action identifier
- `kind`: `harvest`, `supplementation`, or `translocation`
- `patch`: target patch name for patch-scoped events (metapop), else blank
- `from_patch`, `to_patch`: for translocation events (blank when not applicable)
- `female_by_class`, `male_by_class`: JSON arrays giving counts removed/added/moved by class
- `note`: whether the event was scheduled or triggered (and trigger details, when applicable)

Interpretation tips:

- One configured action can produce multiple rows (e.g., a harvest targeting multiple patches).
- For translocation, `from_patch` being blank means an **external source** (reintroduction).

## Genetics (optional; off by default)

If `model.genetics.enabled: true`, the run outputs include additional artefacts describing genetics proxies:

- `genetics_trajectories.csv` (per replicate): time series of:
  - `inbreeding_coefficient` (`F` proxy; 0..1)
  - `gene_diversity` (`H` proxy; 0..1)
  - `ne_proxy` (effective size proxy used for drift; integer)
- `genetics_by_generation.csv`: mean/median/quantiles of those proxies over time.

For metapopulation runs, the run folder also includes:

- `patch_genetics_trajectories.csv`
- `patch_genetics_by_generation.csv`

### What these proxies mean

This is a deliberately simplified genetics layer for matrix-based PVA workflows:

- Drift is applied deterministically using an `Ne` proxy derived from census size.
- Introductions/rescue (supplementation / external translocation) mix genetics via weighted averages
  by the number of incoming individuals.

Interpretation tips:

- `F` tends to increase over time in small populations (more inbreeding).
- `H` tends to decrease over time in small populations (loss of gene diversity).
- A rescue action from a low-`F` / high-`H` source should produce an immediate drop in `F` and increase in `H`.

### Inbreeding depression

If `model.genetics.inbreeding_depression.enabled: true`, the simulator applies multiplicative fitness penalties:

- survival multiplier (selected classes): `exp(-B_s * F)`
- fertility multiplier (selected classes): `exp(-B_f * F)`, where `B_f = B_s * b_on_fertility`

`B_s` can differ by class, and `purging_coefficient` lets it fall as inbreeding accumulates.

This can cause demographic feedback loops in small populations: as `F` increases, survival/fertility decline, which
reduces census size and can accelerate drift.

## Metapopulation outputs (multi-patch runs)

If the config uses `model.metapopulation`, the run directory includes additional artefacts that describe patch-level
dynamics and metapop “occupancy” outcomes.

### Patch trajectories (`patch_trajectories.csv`)

`patch_trajectories.csv` is a tidy table with columns:

- `replicate`: replicate index (0-based)
- `generation`: time step index (0..time_steps)
- `patch`: patch name
- `enabled`: `1` if the patch is enabled at that generation, else `0`
- `carrying_capacity`: patch carrying capacity `K` at that generation (blank if unlimited / `null`)
- `female`, `male`, `total`: patch population counts

Notes:

- When a patch is disabled (`enabled=0`), its population is forced to zero and it cannot receive immigrants.
- This export gives you the *effective* `K` that was used in the simulation (including any habitat updates and any
  carrying-capacity uncertainty multiplier, if enabled).

### Patch extinction risk over time (`patch_risk_by_generation.csv`)

This is a decision-ready summary per patch and per generation.

Key fields:

- `fraction_extinct`: fraction of replicates where the patch has `total <= extinction_threshold`
- `extinction_threshold`: currently exported as `0` (literal patch extinction)
- `mean_total`, `median_total`, and quantiles of total population size within the patch

Important terminology note:

- Patch “extinction” here means **no individuals remain in the patch** (`total == 0`), not global quasi-extinction.

### Metapopulation occupancy over time (`occupancy_by_generation.csv`)

Occupancy is defined here as a patch having `total > 0`.

The table summarizes, at each generation:

- `mean_occupied_patches` / `median_occupied_patches`: how many patches are occupied
- `mean_fraction_patches_occupied`: occupied-patches count divided by total number of patches
- `mean_enabled_patches`: how many patches are enabled (useful when habitat enable/disable schedules are used)
- `mean_fraction_enabled_patches_occupied`: occupied divided by enabled (NaN if no patches are enabled)
- `fraction_all_extinct`: fraction of replicates where **no patches are occupied**

Interpretation tip:

- Use `mean_fraction_enabled_patches_occupied` when patches can be disabled (habitat removal), so you don’t confuse
  “no habitat available” with “metapopulation extinction”.

### Colonization events (`patch_colonization_events.csv`)

This file lists detected colonization events as:

> a transition from `total <= 0` to `total > 0` in a patch.

It contains one row per event:

- `replicate`
- `patch`
- `generation`

This supports “recolonization” dynamics emerging from dispersal without requiring a separate colonization model.

## Risk over time (`risk_by_generation.csv`)

`risk_by_generation.csv` summarizes the simulation at each time step (generation) across replicates.

It includes:

- `fraction_at_or_below_threshold`: fraction of replicates meeting the configured quasi-extinction criterion at that time
  step
- `fraction_ever_at_or_below_threshold`: fraction that have met the criterion at or before that time step
- summary statistics of `total` across replicates:
  - `mean_total`, `median_total`
  - selected quantiles (`q05_total`, `q25_total`, `q75_total`, `q95_total`)

Important interpretation note:

- Risk plots use `fraction_ever_at_or_below_threshold`, which never falls and ends at `quasi_extinction_probability`.
  `fraction_at_or_below_threshold` can fall when populations recover. A gap between them shows recovery.

## Parameter uncertainty vs environmental stochasticity

py-pva supports two distinct sources of variability:

1. **Parameter uncertainty** (`uncertainty.*`): uncertainty about the *mean* vital rates.
   - Sampled **once per replicate** and held constant across time steps.
   - Useful for representing epistemic uncertainty (limited data, measurement error, model uncertainty).
2. **Environmental stochasticity** (`simulation.env_noise`): time-varying environmental variation.
   - Applied **each time step** to the vital rates using `model.vital_rates.env_sd_*`.
   - Useful for representing inter-annual variation in survival/fecundity.

These are not interchangeable and should be interpreted differently in decision contexts.

### Environmental covariance (within a population)

If you configure `model.vital_rates.env_correlation`, you can represent correlation in environmental deviations:

- among survival deviations across classes (a correlation matrix),
- among fertility deviations across classes (a correlation matrix),
- and optionally a survival–fertility correlation (`survival_fertility_rho`).

This is useful when environmental conditions affect multiple rates together.

### Spatial environmental correlation (across patches)

In metapopulation runs, `model.metapopulation.env_correlation` controls synchrony across patches:

- `0.0`: patch environments are independent
- `1.0`: perfectly synchronous environments

Interpretation note:

- Higher synchrony often increases metapopulation risk by reducing “rescue effects” driven by asynchronous dynamics.

### How to configure parameter uncertainty (schema v8+)

Parameter uncertainty is expressed as **positive multipliers around 1.0** that are sampled once per replicate:

- `uncertainty.survival_multiplier` (applied to female+male survival arrays)
- `uncertainty.fertility_multiplier` (applied to female+male fertility arrays)
- `uncertainty.carrying_capacity_multiplier` (applied to `K` where configured: single-pop or per patch)

Example:

```yaml
uncertainty:
  enabled: true
  survival_multiplier: {dist: normal, sd: 0.10}
  fertility_multiplier: {dist: normal, sd: 0.20}
  carrying_capacity_multiplier: {dist: fixed, value: 1.0}
```

This is a “separate axis” of variability from process noise:

- environmental noise is applied per time step (when enabled),
- parameter uncertainty is applied once per replicate and held constant.

### How uncertainty appears in outputs

When parameter uncertainty is enabled, `summary.json` includes:

- `parameter_uncertainty_enabled`: convenience boolean
- `parameter_uncertainty`: a structured object describing the configured distributions and the observed
  **between-replicate** variation in sampled multipliers (mean/sd/min/max across replicates)

Interpretation tip:

- If `parameter_uncertainty.fertility_multiplier.stats.sd` is large, differences between replicates are driven in part
  by uncertainty in the mean fertility rates, not only by time-varying environment or demographic randomness.

## Plots (`plots/`)

If plotting is enabled, you will also see:

- `plots/trajectories.png`: replicate trajectories in grey, mean trajectory in blue.
- `plots/extinction_hist.png`: a histogram of **time to quasi-extinction** (or extinction when the threshold definition
  is literal extinction).
- `plots/risk_over_time.png`: the fraction of replicates at/below the threshold by generation.
- `plots/observed_vs_true.png` (when observation error is enabled): mean observed vs mean true totals over time.
- `plots/genetics_over_time.png` (when genetics is enabled): mean genetics proxies (`F` and `H`) over time.

For metapopulation runs, additional plots are produced:

- `plots/patch_extinction_risk_over_time.png`: per-patch extinction curves (`total == 0`).
- `plots/occupancy_over_time.png`: mean number of occupied patches over time.
- `plots/patch_carrying_capacity_over_time.png`: `K` over time by patch (shown for replicate 0).
- `plots/patch_genetics_over_time.png` (when genetics is enabled): per-patch mean genetics proxies over time.

## Regenerating plots (`pva report`)

If you have a run folder but plots are missing (or you want to regenerate them), use:

```bash
pva report <run_dir>
```

This recreates the standard `plots/` outputs from `trajectories.csv`, `summary.json`, and `risk_by_generation.csv`
(and `patch_trajectories.csv` / genetics artefacts when present) without rerunning simulations.

To write a self-contained report folder elsewhere:

```bash
pva report <run_dir> --out <report_dir>
```

## Manager report packs (`pva pdf`, `pva html`)

If you need a shareable, manager-friendly report without rerunning simulations, use:

```bash
# Run folder → single PDF
pva pdf <run_dir> --out report.pdf

# Run folder → static HTML pack (open index.html in a browser; no server)
pva html <run_dir> --out report_html/
```

These commands also work on a `pva compare` output folder:

```bash
pva pdf <compare_dir> --out compare_report.pdf
pva html <compare_dir> --out compare_report_html/
```

Notes:

- The report packs are **offline** (they do not require a server or an internet connection).
- Plots are regenerated from the CSV/JSON artefacts when needed; the input run folder is not modified.
- Use `--no-plots` to skip plot generation (tables and metadata are still included).

## Deriving model inputs from data (`pva fit`)

py-pva includes minimal, offline helper workflows to turn common field-style inputs into model-ready parameters.

### Life table → age-structured vital rates (`pva fit life-table`)

This helper converts a minimal life table (survivorship `lx` and fecundity `mx`) into:

- derived survival probabilities by age class, and
- a projection-matrix summary consistent with the engine’s **post-survival** reproduction semantics.

Run:

```bash
pva fit life-table examples/life_table_toy.yaml --out fit_life_table/
```

Key outputs:

- `derived_vital_rates.yaml` (snippet you can copy into a run config)
- `projection_matrix_female.csv` (expected female-only projection under deterministic assumptions)
- `fit_summary.json` (includes `lambda_female` and a stable age distribution)

### Mark–recapture import helper (`pva fit mark-recapture`)

This helper reads a wide-format capture history table (0/1 by occasion) and estimates:

- `phi`: apparent survival per interval
- `p`: detection/recapture probability per occasion

using a simple grid-search fit of a **constant-parameter CJS model** (Cormack–Jolly–Seber).

Run:

```bash
pva fit mark-recapture examples/data/mark_recapture_toy.csv --out fit_mark_recapture/
```

Important caveats:

- This is a **minimal on-ramp** (not a full statistical analysis pipeline).
- The fitted `phi` is *apparent* survival and is confounded with permanent emigration.
- The model is time-constant (`phi` and `p` do not vary by year/occasion).

## Scenario comparisons (`pva compare`)

`pva compare` runs multiple scenarios and writes one comparative report folder.

Interpretation tip:

- By default, `pva compare` uses **common random numbers** (a shared base seed across scenarios) to reduce Monte Carlo
  noise in differences between scenarios. This makes comparisons more stable.
- You can opt out and use independent seeds with `pva compare --independent-seeds`.

## Parameter sweeps (`pva sweep`)

`pva sweep` varies one parameter over a grid and writes a single report folder.

Key outputs:

- `sweep_summary.csv` / `sweep_summary.json`: one row per sweep point with key risk metrics.
- `plots/quasi_extinction_probability_vs_param.png`: a quick look at how risk changes across the sweep.

Interpretation tips:

- A sweep is **one-at-a-time** (OAT): it varies one parameter while holding the rest fixed. This is useful for quick
  sensitivity screening, but it does not replace multi-parameter uncertainty analysis.
- By default, `pva sweep` uses **common random numbers** (a shared base seed across sweep points) to reduce Monte Carlo
  noise in differences between points. The chosen seed strategy is recorded in `sweep_metadata.json`.
- If you want each point to have independent Monte Carlo noise, use `pva sweep --independent-seeds`.

## Global sensitivity analysis (`pva gsa`)

`pva gsa` is intended for “global” sensitivity screening: it varies multiple parameters simultaneously over
user-specified ranges using **Latin hypercube sampling** and summarizes sensitivity using **PRCC**
(partial rank correlation coefficients).

Interpretation tips:

- PRCC is most interpretable when the relationship between each parameter and the metric is approximately
  **monotonic** over the sampled range. Strong non-linear or non-monotonic relationships can yield misleading PRCCs.
- PRCC values are in `[-1, 1]`:
  - positive PRCC suggests increasing the parameter tends to increase the risk metric
  - negative PRCC suggests increasing the parameter tends to decrease the risk metric
- GSA can be computationally expensive: each sample runs a full simulation (with multiple replicates). Start with
  small settings (fewer samples and/or replicates) and scale up once the workflow is correct.

## Reproducibility (`run_metadata.json`)

To reproduce a run exactly, keep:

- the YAML config (or, preferably, `config.normalized.yaml`)
- the base seed recorded in `run_metadata.json`

The run metadata includes:

- `package_version`
- `config_hash`
- `base_seed` and `replicate_seeds`
- python/platform/numpy/pandas versions

Note:

- `config.normalized.yaml` is written in the *current* config schema and includes `schema_version`. If you have an
  older config, use `pva migrate` to rewrite it into the current schema before long-term archiving.

## Responsible use

py-pva is intended for screening and scenario exploration. It is not a substitute for:

- expert elicitation and validation against field data
- sensitivity analysis and uncertainty quantification
- careful review of model assumptions (density dependence, catastrophes, etc.)
