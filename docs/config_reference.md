# Config reference (MVP)

This page documents the **MVP YAML configuration schema** used by:

- `pva init --out config.yaml`
- `pva validate config.yaml`
- `pva migrate config.yaml --out migrated.yaml`
- `pva run config.yaml --out results/`
- `pva compare config_a.yaml config_b.yaml --out comparison/`
- `pva sweep config.yaml --param ... --values ... --out sweep/`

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
schema_version: 1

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
  sd_survival: 0.0
  sd_fertility: 0.0
```

## `schema_version`

`schema_version` is an integer that version-controls the YAML schema.

- If omitted, py-pva assumes the current supported schema version.
- If a config declares a **newer** schema version than the installed py-pva supports, py-pva fails fast with a
  clear error.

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

You can also disable plots at runtime with `pva run --no-plots`.

## `uncertainty` (parameter uncertainty; optional)

This section controls **epistemic uncertainty** (parameter uncertainty) on the *mean* vital rates.
It is distinct from environmental stochasticity (`simulation.env_noise`):

- **Parameter uncertainty**: sampled once per replicate and held constant over time.
- **Environmental noise**: applied each time step (generation).

### `uncertainty.enabled` (bool, default: false)

If `true`, the engine samples per-replicate multipliers for the vital rates.

### `uncertainty.sd_survival` (float, default: 0.0)

Standard deviation of the multiplicative Normal noise applied to survival rates (once per replicate).

### `uncertainty.sd_fertility` (float, default: 0.0)

Standard deviation of the multiplicative Normal noise applied to fertility rates (once per replicate).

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

## Sweep report (produced by `pva sweep`)

`pva sweep` creates a single output folder containing:

- `points/<value>/` (standard per-run artefacts for each sweep point)
- `sweep_summary.csv` and `sweep_summary.json`
- `sweep_metadata.json`
- `plots/quasi_extinction_probability_vs_param.png` (when plotting is enabled and values are numeric)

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
