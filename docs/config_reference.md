# Config reference

This page documents the **MVP YAML configuration schema** used by:

- `pva init --out config.yaml`
- `pva validate config.yaml`
- `pva migrate config.yaml --out migrated.yaml`
- `pva run config.yaml --out results/`
- `pva report results/`
- `pva compare config_a.yaml config_b.yaml --out comparison/`
- `pva sweep config.yaml --param ... --values ... --out sweep/`
- `pva gsa config.yaml --spec gsa_spec.yaml --out gsa/`

The canonical example is `example_params.yaml` in the repo root.

## High-level structure

A config is a YAML mapping with these top-level keys:

- `schema_version`: config schema version (int)
- `simulation`: replicate/time-step settings and reproducibility controls
- `model`: model parameters (vital rates, initial population, catastrophes)
- `outputs`: run output preferences
- `uncertainty`: optional parameter uncertainty controls

Example:

```yaml
schema_version: 2

simulation:
  time_steps: 100
  replicates: 100
  q_threshold: 50
  demo_noise: true
  env_noise: true
  seed: 12345

model:
  vital_rates: { ... }
  population: { ... }
  catastrophe: { ... }

outputs:
  make_plots: true

uncertainty:
  enabled: false
  survival_multiplier: {dist: fixed, value: 1.0}
  fertility_multiplier: {dist: fixed, value: 1.0}
  carrying_capacity_multiplier: {dist: fixed, value: 1.0}
```

## `schema_version`

`schema_version` is an integer that version-controls the YAML schema.

- If omitted, py-pva assumes the current supported schema version.
- If a config declares a **newer** schema version than the installed py-pva supports, py-pva fails fast with a
  clear error.

Notes:

- The current schema is `2`.
- Schema `1` configs are still accepted and will be migrated to schema `2` during loading and by `pva migrate`.

To rewrite an older config into the current schema (including filling default sections/fields), use:

```bash
pva migrate config.yaml --out migrated.yaml
```

## `simulation`

### `simulation.time_steps` (int, default: 100)

Number of discrete time steps (a.k.a. “generations”) to simulate per replicate.

- Must be `>= 0`.

### `simulation.replicates` (int, default: 100)

Number of replicate simulations to run.

- Must be `> 0`.

### `simulation.q_threshold` (int, default: 50)

Quasi-extinction threshold. A replicate is considered **quasi-extinct** once:

- `female + male <= q_threshold`

and the replicate is padded with zeros for the remaining time steps in exports.

- Must be `>= 0`.

### `simulation.demo_noise` (bool, default: true)

If `true`, demographic stochasticity is enabled (binomial survival, Poisson births).
If `false`, survival and births are computed deterministically via rounding.

### `simulation.env_noise` (bool, default: true)

If `true`, environmental noise is applied to vital rates using the standard deviations
in `model.vital_rates.env_sd_*`.

### `simulation.seed` (int | null, default: null)

Base seed for reproducibility.

- If set, repeated runs with the same config and seed produce identical outputs.
- If `null`, `pva run` generates a random 32-bit base seed and records it in
  `run_metadata.json` so the run can be reproduced later.

Notes:

- The runner derives a **per-replicate seed schedule** from the base seed using
  `numpy.random.SeedSequence(...).spawn(replicates)` and records the resulting
  `replicate_seeds` in `run_metadata.json`.

## `model`

### `model.vital_rates`

Vital rates are defined per age class.

The **number of age classes** is defined by the length of `female_survival`.
All other per-age arrays must match this length.

#### Required arrays

- `model.vital_rates.female_survival` (list[float])
- `model.vital_rates.male_survival` (list[float])
- `model.vital_rates.female_fertility` (list[float])
- `model.vital_rates.male_fertility` (list[float]) *(present for completeness; not used in MVP reproduction logic)*

Constraints:

- survival probabilities must be in `[0.0, 1.0]`
- fertility rates must be `>= 0.0`
- all arrays must have the same length, and must contain at least 1 entry

#### Environmental noise parameters

- `model.vital_rates.env_sd_survival` (float, default: 0.0)
- `model.vital_rates.env_sd_fertility` (float, default: 0.0)

If `simulation.env_noise` is true and an SD is `> 0`, the engine multiplies each rate
by a Normal(`mean=1.0`, `sd=env_sd_*`) deviate per time step and clips:

- survival to `[0.0, 1.0]`
- fertility to `>= 0.0`

### `model.population`

Initial population and demographic settings.

#### `model.population.initial_females` / `initial_males` (list[int], required)

Initial counts per age class (same length as the vital rate arrays).

Constraints:

- all values must be `>= 0`

#### `model.population.carrying_capacity` (int | null, default: null)

If set, enforces a strict population ceiling **after each generation update**:

- total population is always `<= carrying_capacity`

The exact density feedback depends on `model.population.density_dependence`:

- `posthoc_cap` (default): multinomial thinning across all sex×age buckets so the post-cap total is exactly `K`
- `births_cap`: births are limited to the remaining capacity after survival; if totals still exceed `K`
  (e.g., initial population already exceeds `K`), the engine falls back to post-hoc thinning to enforce the bound

Constraints:

- if set, must be `> 0`

#### `model.population.density_dependence` (str, default: `posthoc_cap`)

Controls *how* carrying capacity `K` is enforced when `model.population.carrying_capacity` is set.

Allowed values:

- `posthoc_cap` — strict post-hoc thinning across all individuals (sex×age buckets)
- `births_cap` — limit births to remaining capacity after survival (birth-limited density dependence)

Notes:

- When `carrying_capacity` is `null`, this setting has no effect (but is still accepted).

#### `model.population.reproduction_age` (int, default: 1)

Minimum age class index at which females reproduce (0-indexed).

Constraints:

- must be `>= 0` and `< age_classes`

#### `model.population.male_birth_prop` (float, default: 0.5)

Probability that a birth is male (sex ratio at birth).

Constraints:

- must be in `[0.0, 1.0]`

### `model.catastrophe`

Optional catastrophic mortality event.

- `model.catastrophe.probability` (float, default: 0.0)
- `model.catastrophe.mortality_rate` (float, default: 0.0)

Constraints:

- both must be in `[0.0, 1.0]`

The catastrophe is considered “enabled” when **both** are `> 0.0`.

## `outputs`

### `outputs.make_plots` (bool, default: true)

If `true`, `pva run` writes plots into `plots/` under the output directory:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`

You can also disable plots at runtime with `pva run --no-plots`.

## `uncertainty` (parameter uncertainty; optional)

This section controls **epistemic uncertainty** (parameter uncertainty) on the *mean* vital rates.
It is distinct from environmental stochasticity (`simulation.env_noise`):

- **Parameter uncertainty**: sampled once per replicate and held constant over time.
- **Environmental noise**: applied each time step (generation).

### `uncertainty.enabled` (bool, default: false)

If `true`, the engine samples per-replicate multipliers for the vital rates.

### Multiplier distribution specs

Parameter uncertainty is expressed as **positive multipliers around 1.0**.
Each multiplier can be configured as a small distribution spec:

- `uncertainty.survival_multiplier` — applied to both female and male survival arrays
- `uncertainty.fertility_multiplier` — applied to both female and male fertility arrays
- `uncertainty.carrying_capacity_multiplier` — applied to `model.population.carrying_capacity` (if set)

Each multiplier is sampled **once per replicate** (from a dedicated RNG stream derived from the replicate seed)
and then held fixed across time steps.

Supported distributions (`dist`):

- `fixed`: return `value` (default: 1.0)
- `normal`: Normal(mean=1.0, sd=`sd`), truncated at `>= 0` to avoid sign flips
- `lognormal`: LogNormal with mean forced to 1.0 using `sigma`
- `uniform`: Uniform(`low`, `high`)

Distribution fields:

- `dist` (str): `fixed|normal|lognormal|uniform`
- `value` (float): for `fixed` only
- `sd` (float): for `normal` only
- `sigma` (float): for `lognormal` only
- `low`, `high` (float): for `uniform` only

Example (v2):

```yaml
uncertainty:
  enabled: true
  survival_multiplier: {dist: normal, sd: 0.10}
  fertility_multiplier: {dist: normal, sd: 0.20}
  carrying_capacity_multiplier: {dist: lognormal, sigma: 0.10}
```

Notes / constraints:

- Survival probabilities are clipped to `[0.0, 1.0]` after applying the multiplier.
- Fertility rates are clipped to `>= 0.0` after applying the multiplier.
- Carrying capacity is scaled as `round(K * multiplier)` and clamped to `>= 1`.
- If `model.population.carrying_capacity` is `null`, then `carrying_capacity_multiplier`
  must be the identity (`{dist: fixed, value: 1.0}`), otherwise the config is rejected.

## Standard run output artefacts (produced by `pva run`)

Every run output directory contains:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`

If plots are enabled, it also contains:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`

### `risk_by_generation.csv`

One row per generation with decision-ready summaries:

- `fraction_at_or_below_threshold`: fraction of replicates with `total <= q_threshold` at that time step
- `mean_total`, `median_total`
- quantiles of total population size (`q05_total`, `q25_total`, `q75_total`, `q95_total`)

## Scenario comparison report (produced by `pva compare`)

`pva compare` creates a single output folder containing:

- `scenarios/<scenario_name>/` (standard per-run artefacts for each scenario)
- `comparison_summary.csv` and `comparison_summary.json`
- `compare_metadata.json`
- `plots/risk_over_time.png` (when plotting is enabled)

Seeding note (fair comparisons by default):

- By default, `pva compare` uses **common random numbers** (a shared base seed) to reduce Monte Carlo noise in
  scenario differences.
- To opt out and use each scenario’s own seed, pass `--independent-seeds`.

### `compare_metadata.json`

`compare_metadata.json` records reproducibility details for the comparison run:

- `seed_strategy`: one of:
  - `cli_override` (user provided `--seed`)
  - `config_seed_common` (all configs share the same `simulation.seed`)
  - `derived_common_seed` (deterministic seed derived from the configs)
  - `independent` (user requested independent seeds)
- `common_base_seed`: the shared base seed when using common random numbers, otherwise `null`
- `scenarios`: list of per-scenario summary rows (also written to `comparison_summary.json`)

## Sweep report (produced by `pva sweep`)

`pva sweep` creates a single output folder containing:

- `points/<value>/` (standard per-run artefacts for each sweep point)
- `sweep_summary.csv` and `sweep_summary.json`
- `sweep_metadata.json`
- `plots/quasi_extinction_probability_vs_param.png` (when plotting is enabled and values are numeric)

### Sweep parameter path notation (`--param`)

`pva sweep` targets a single config field using a **dot-path**:

- dot-separated mapping keys (e.g., `simulation.q_threshold`)
- list indexes using square brackets (e.g., `model.vital_rates.female_survival[0]`)

Rules:

- The path must refer to an existing field in the config.
- Indexes must be in range for the target list.

Examples:

```bash
# Sweep the carrying capacity K
pva sweep example_params.yaml --param model.population.carrying_capacity --values 100 200 300 400 500 --out sweep_K/

# Sweep a vital-rate entry (juvenile female survival)
pva sweep example_params.yaml --param model.vital_rates.female_survival[0] --values 0.6 0.7 0.8 --out sweep_surv/
```

### Sweep values (`--values`)

`--values` accepts one or more **YAML scalars**, so you can pass integers, floats, booleans, or `null`:

```bash
pva sweep example_params.yaml --param simulation.q_threshold --values 0 10 20 50 --out sweep_q/
```

For **integer** parameters, you can also use an inclusive integer range shorthand:

- `start:stop` (step defaults to `+1` or `-1` depending on direction)
- `start:stop:step`

Example:

```bash
pva sweep example_params.yaml --param model.population.carrying_capacity --values 100:500:100 --out sweep_K/
```

## Legacy config schema (supported)

For backwards compatibility with the early `main.py` prototype, the config loader
also accepts a **flat** schema (top-level keys like `years`, `n_sim`, etc.).

To convert a legacy config into the current structured schema, use:

```bash
pva migrate legacy.yaml --out migrated.yaml
```

Mapping to the new schema:

- `years` → `simulation.time_steps`
- `n_sim` → `simulation.replicates`
- `q_threshold` → `simulation.q_threshold`
- `no_demo_noise` → `simulation.demo_noise` (inverted)
- `no_env_noise` → `simulation.env_noise` (inverted)
- `seed` → `simulation.seed`
- `female_survival` → `model.vital_rates.female_survival`
- `male_survival` → `model.vital_rates.male_survival`
- `female_fertility` → `model.vital_rates.female_fertility`
- `male_fertility` → `model.vital_rates.male_fertility`
- `env_sd_survival` → `model.vital_rates.env_sd_survival`
- `env_sd_fertility` → `model.vital_rates.env_sd_fertility`
- `initial_females` → `model.population.initial_females`
- `initial_males` → `model.population.initial_males`
- `carrying_capacity` → `model.population.carrying_capacity`
- `catastrophe_prob` → `model.catastrophe.probability`
- `catastrophe_mort` → `model.catastrophe.mortality_rate`

The legacy key `plot_dir` is accepted only to preserve old configs; plots are now
controlled by `outputs.make_plots` and `pva run --no-plots`.

## Results reader (produced by `pva report`)

`pva report` regenerates plots from an existing run output folder without rerunning simulations.

CLI:

```bash
pva report <run_dir>
pva report <run_dir> --out <report_dir>
```

Behavior:

- Without `--out`, plots are (re)written into `<run_dir>/plots/`.
- With `--out`, a self-contained report folder is created that copies the core run artefacts and writes a fresh `plots/`
  directory (useful for sharing plots/tables without rerunning).

The report plot set matches the standard run plots:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`

## Global sensitivity analysis report (produced by `pva gsa`)

`pva gsa` runs a global sensitivity analysis using:

- Latin hypercube sampling (LHS) over parameter ranges, and
- PRCC (partial rank correlation coefficients) as the sensitivity index.

CLI:

```bash
pva gsa example_params.yaml --spec gsa_spec.yaml --out gsa_report/
```

### GSA spec file (`--spec`)

`--spec` is a small YAML file describing the sampling plan:

```yaml
method: prcc
samples: 50
metric: quasi_extinction_probability
parameters:
  - path: model.population.carrying_capacity
    dist: uniform
    low: 100
    high: 500
    dtype: int
  - path: model.vital_rates.env_sd_survival
    dist: uniform
    low: 0.0
    high: 0.10
    dtype: float
```

Notes:

- `parameters[].path` uses the same dot-path notation as `pva sweep --param` (including list indexes like `[0]`).
- Supported `dist` values:
  - `uniform` (float or int)
  - `loguniform` (requires `low > 0`)
- PRCC requires `samples > (#parameters + 2)`.

### GSA outputs

The output folder contains:

- `gsa_samples.csv`: one row per sampled parameter set, including the evaluated metric
- `gsa_indices.csv`: one row per parameter with PRCC and |PRCC|
- `gsa_metadata.json`: sampling method, seed strategy, base seed, and parameter definitions
- `plots/prcc_bar.png`: a quick-look bar chart of PRCC values (when plots are enabled)
