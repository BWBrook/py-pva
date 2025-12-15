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
schema_version: 7

simulation:
  time_steps: 100
  replicates: 100
  quasi_extinction:
    criterion: any
    total: 50
    female: null
    male: null
  demo_noise: true
  env_noise: true
  seed: 12345
  time_step_unit: years
  time_step_length: 1.0

model:
  structure:
    kind: age
  vital_rates: { ... }
  population: { ... }  # or metapopulation: { ... }
  actions: []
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

- If omitted, py-pva **infers** a schema version from the config shape and migrates forward as needed.
- If a config declares a **newer** schema version than the installed py-pva supports, py-pva fails fast with a
  clear error.

Notes:

- The current schema is `7`.
- Schema `1`–`6` configs are still accepted and will be migrated to schema `7`
  during loading and by `pva migrate`.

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

### `simulation.quasi_extinction` (mapping, default: `{criterion: any, total: 50}`)

Defines the quasi-extinction event used for stopping + risk metrics.

Threshold conditions (when the corresponding field is set):

- `total`: `female + male <= total`
- `female`: `female <= female`
- `male`: `male <= male`

The `criterion` combines the specified conditions:

- `any` (default): quasi-extinction triggers when **any** specified threshold is breached.
- `all`: quasi-extinction triggers only when **all** specified thresholds are breached.

Notes:

- Once quasi-extinction triggers, the replicate is padded with zeros for the remaining time steps in exports.
- Literal extinction is the special case: `{total: 0, female: null, male: null}`.

Constraints:

- At least one of `total`, `female`, or `male` must be set (non-null).
- Any set thresholds must be `>= 0`.

Migration note:

- Legacy `simulation.q_threshold` is migrated into `simulation.quasi_extinction.total`.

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

### `simulation.time_step_unit` (str, default: `"years"`)

A **labelling** string for the x-axis unit used in plots and tables.

- This does not change simulation logic.
- Outputs use this unit label (default: years).

### `simulation.time_step_length` (float | null, default: `1.0`)

Optional **labelling** metadata indicating how long one time step is in units of `time_step_unit`.

- This does not change simulation logic.
- Must be `> 0` when set.

## `model`

### `model.structure`

Controls whether the model is **age-structured** (Leslie-like) or **stage-structured**
(Lefkovitch-like).

Fields:

- `model.structure.kind` (str, default: `age`)
  - allowed: `age`, `stage`
- `model.structure.stages` (list[str] | null, default: null)
  - optional human-readable names for stages (only meaningful when `kind: stage`)

Notes:

- Age and stage models share the same internal stepping logic; the structure is determined
  by the configured vital rates.
- When `kind: stage`, you provide an explicit transition matrix (see below).

### `model.vital_rates`

Vital rates are defined either:

- per **age class** (`model.structure.kind: age`), or
- per **stage** (`model.structure.kind: stage`).

The number of classes/stages is defined by the length/shape of the vital rate inputs.

#### Age-structured vital rates (`kind: age`)

The number of age classes is defined by the length of `female_survival`. All other
per-age arrays must match this length.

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

#### Stage-structured vital rates (`kind: stage`)

When `model.structure.kind: stage`, you specify survival+transition probabilities as
an **unconditional transition matrix** `T` plus fertility.

Required keys:

- `model.vital_rates.female_transition_matrix` (list[list[float]])
- `model.vital_rates.male_transition_matrix` (list[list[float]])
- `model.vital_rates.female_fertility` (list[float])
- `model.vital_rates.male_fertility` (list[float])
- `model.vital_rates.env_sd_survival` (float, default: 0.0)
- `model.vital_rates.env_sd_fertility` (float, default: 0.0)

Matrix semantics (important):

- `T[i][j]` is the probability that an individual in class/stage `j`
  **survives and ends** in class/stage `i` after one time step.
- Each column sum must be in `[0, 1]`:
  - the residual `1 - sum(T[:, j])` is the probability of death from class `j`.

Orientation:

- Columns are **origin** class/stage, rows are **destination** class/stage.

Example (2 stages: juvenile → adult, adult stasis):

```yaml
model:
  structure: {kind: stage, stages: [juvenile, adult]}
  vital_rates:
    female_transition_matrix:
      - [0.0, 0.0]  # to juvenile
      - [1.0, 1.0]  # to adult
    male_transition_matrix:
      - [0.0, 0.0]
      - [1.0, 1.0]
    female_fertility: [0.0, 2.0]
    male_fertility: [0.0, 0.0]
    env_sd_survival: 0.05
    env_sd_fertility: 0.10
```

### `model.population`

Initial population and demographic settings.

#### `model.population.initial_females` / `initial_males` (list[int], required)

Initial counts per class (same number of classes as the vital rate definition).

Constraints:

- all values must be `>= 0`

#### `model.population.carrying_capacity` (int | null, default: null)

If set, enforces a strict population ceiling **after each generation update**:

- total population is always `<= carrying_capacity`

The exact density feedback depends on `model.population.density_dependence`:

- `posthoc_cap` (default): multinomial thinning across all sex×class buckets so the post-cap total is exactly `K`
- `births_cap`: births are limited to the remaining capacity after survival; if totals still exceed `K`
  (e.g., initial population already exceeds `K`), the engine falls back to post-hoc thinning to enforce the bound

Constraints:

- if set, must be `> 0`

#### `model.population.density_dependence` (str, default: `posthoc_cap`)

Controls *how* carrying capacity `K` is enforced when `model.population.carrying_capacity` is set.

Allowed values:

- `posthoc_cap` — strict post-hoc thinning across all individuals (sex×class buckets)
- `births_cap` — limit births to remaining capacity after survival (birth-limited density dependence)

Notes:

- When `carrying_capacity` is `null`, this setting has no effect (but is still accepted).

#### `model.population.reproduction_age` (int, default: 1)

Minimum age class index at which females reproduce (0-indexed).

Notes:

- If `model.population.reproduction_stages` is set, `reproduction_age` is ignored.

Constraints:

- must be `>= 0` and `< age_classes`

#### `model.population.reproduction_stages` (list[int] | null, default: null)

Optional explicit list of class indices at which females reproduce.

This is the recommended way to configure reproduction for **stage-structured** models.

Constraints:

- if set, must be a non-empty list of indices in `[0, classes)`

#### `model.population.male_birth_prop` (float, default: 0.5)

Probability that a birth is male (sex ratio at birth).

Constraints:

- must be in `[0.0, 1.0]`

### `model.metapopulation`

Metapopulation mode: multiple patches with patch-specific populations, carrying capacities, dispersal, and optional
synchrony/habitat dynamics.

Important:

- A config must set **exactly one** of:
  - `model.population` (single-population), or
  - `model.metapopulation` (multi-patch metapopulation).

#### `model.metapopulation.patches` (list[patch], required)

List of patches. Patch names must be unique.

Each patch is a mapping with:

- `name` (str, required): unique patch identifier.
- `enabled` (bool, default: true): whether the patch exists at generation 0.
- `population` (mapping, required): patch population config (same fields as `model.population`, but nested).
- `habitat` (mapping, optional): patch habitat dynamics.

Example:

```yaml
model:
  metapopulation:
    patches:
      - name: patch_a
        enabled: true
        population:
          initial_females: [50, 10]
          initial_males: [50, 10]
          carrying_capacity: 200
          density_dependence: posthoc_cap
          reproduction_age: 1
          male_birth_prop: 0.5
        habitat:
          updates:
            - generation: 10
              carrying_capacity: 150
            - generation: 20
              enabled: false
```

#### `model.metapopulation.patches[].habitat.updates` (list[update], default: empty)

Time-varying patch habitat settings.

Each update is a mapping with:

- `generation` (int, required): generation index at which the update is applied (must be `>= 0`).
- `carrying_capacity` (int | null, optional): new `K` to apply from this generation onward (if set, must be `> 0`).
- `enabled` (bool | null, optional): toggle whether the patch is enabled from this generation onward.

Constraints:

- At least one of `carrying_capacity` or `enabled` must be set in each update.
- Each generation can appear at most once per patch (no duplicate update generations).

Notes:

- Updates are applied at the **start** of the generation (before demography/dispersal).
- When a patch is disabled, its population is forced to zero and it cannot receive immigrants.

#### `model.metapopulation.dispersal` (mapping, required)

Dispersal is configured via:

- `emigration_rate_by_class` (list[float], required): per-class probability of attempting to emigrate each generation.
  - length must match number of classes (ages or stages).
  - each entry must be in `[0.0, 1.0]`
- `destination_matrix` (list[list[float]], required): row-stochastic matrix of destination probabilities.
  - shape must be `n_patches x n_patches`
  - each row must sum to 1.0

Semantics:

- For each patch (origin) and class, individuals are split into:
  - “stayers” (remain in origin), and
  - “migrants” (choose a destination patch by the corresponding destination-matrix row).

#### `model.metapopulation.env_correlation` (float, default: 0.0)

Controls correlation in environmental noise **across patches** when `simulation.env_noise: true`.

- `0.0`: patch environments are independent.
- `1.0`: environments are perfectly synchronous across patches.

Constraints:

- must be in `[0.0, 1.0]`

Notes:

- This affects only environmental noise applied via `model.vital_rates.env_sd_*`.

#### `model.metapopulation.regional_catastrophes` (list[region], default: empty)

Optional list of regional catastrophe events that affect multiple patches together.

Each region is a mapping with:

- `name` (str, required)
- `patches` (list[str], required): patch names in the region
- `probability` (float, required): per-generation probability of the regional event
- `mortality_rate` (float, required): mortality applied to affected patches when the event triggers

Constraints:

- `patches` must be a non-empty list of known patch names.
- Regions must not overlap (a patch may appear in at most one regional-catastrophe definition).
- `probability` and `mortality_rate` must be in `[0.0, 1.0]`.

### `model.catastrophe`

Optional catastrophic mortality event.

- `model.catastrophe.probability` (float, default: 0.0)
- `model.catastrophe.mortality_rate` (float, default: 0.0)

Constraints:

- both must be in `[0.0, 1.0]`

The catastrophe is considered “enabled” when **both** are `> 0.0`.

### `model.actions` (list[action], default: empty)

Ordered list of management actions (interventions).

Actions can be **scheduled** (apply at a specific time step) or **triggered** (apply when a condition is met).

Each action mapping has:

- `kind` (str, required): one of:
  - `harvest`
  - `supplementation`
  - `translocation`
- `id` (str, required): unique within the config (used in logs/outputs)
- exactly one of:
  - `at_time_step` (int, `>= 0`): apply at this time step
  - `trigger` (mapping): apply when a trigger condition is met (see below)
- `max_applications` (int, default: 1): maximum number of times this action can apply per replicate

Action ordering and timing:

- Actions are applied in the order listed in `model.actions`.
- Triggers are evaluated at the **start** of a time step (before demography).
- In metapopulation runs, habitat updates for that time step are applied **before** action triggers/actions.

Outputs:

- Applied actions are recorded in `interventions_applied.csv` in the run output folder.

#### Action triggers (`trigger`)

Trigger mapping fields:

- `metric` (str, required): one of:
  - `total`, `female`, `male` (single-pop or metapop total)
  - `occupied_patches`, `enabled_patches` (metapop only)
- `op` (str, required): one of `<`, `<=`, `>`, `>=`, `==`, `!=`
- `value` (float, required): right-hand side for the comparison
- `patch` (str | null, optional): metapop only; if set, the trigger is evaluated for the named patch (valid only for
  `total`/`female`/`male`)

#### Harvest action (`kind: harvest`)

Harvest removes individuals from selected buckets.

Fields:

- `patches` (list[str] | null, optional): metapop only; if set, harvest targets only these patches; if `null`/omitted,
  targets all patches
- `sex` (str, default: `both`): `female|male|both`
- `classes` (list[int] | null, optional): class indices to target; if `null`/omitted, targets all classes
- `mode` (str, default: `proportional`): `quota|proportional`
- `quota` (int, required when `mode: quota`): total number to remove across the targeted buckets
- `proportion` (float, required when `mode: proportional`): fraction to remove from each targeted bucket (in `[0, 1]`)

#### Supplementation action (`kind: supplementation`)

Supplementation adds cohorts to one or more populations.

Fields:

- `patches` (list[str] | null, optional): metapop only; if set, targets only these patches; if `null`/omitted, targets
  all patches
- `female_by_class` (list[int] | null, optional): counts to add by class
- `male_by_class` (list[int] | null, optional): counts to add by class

Constraints:

- At least one of `female_by_class` or `male_by_class` must be set.
- Any provided arrays must have length equal to the number of classes and contain only `>= 0` integers.

#### Translocation/reintroduction action (`kind: translocation`)

Translocation moves cohorts among patches, and `from_patch: null` represents an **external source**
(reintroduction).

Fields:

- `moves` (list[move], required): one or more move specifications

Each move mapping has:

- `from_patch` (str | null): donor patch name, or `null` for an external source
- `to_patch` (str): recipient patch name
- `female_by_class` (list[int] | null, optional): requested female counts by class
- `male_by_class` (list[int] | null, optional): requested male counts by class
- `strict` (bool, default: false): if true, error when the donor patch has insufficient individuals; if false, the move
  is capped to availability

## `outputs`

### `outputs.make_plots` (bool, default: true)

If `true`, `pva run` writes plots into `plots/` under the output directory:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`

If the config is a **metapopulation** (`model.metapopulation`), additional plots are written:

- `plots/patch_extinction_risk_over_time.png`
- `plots/occupancy_over_time.png`
- `plots/patch_carrying_capacity_over_time.png`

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
- `uncertainty.carrying_capacity_multiplier` — applied to carrying capacity `K` (single-pop or per-patch, if set)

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
- If **no** carrying capacity is configured anywhere (single-pop `K` is `null`, or all patch `K` values are `null`),
  then `carrying_capacity_multiplier` must be the identity (`{dist: fixed, value: 1.0}`), otherwise the config is
  rejected.

## Standard run output artefacts (produced by `pva run`)

Every run output directory contains:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`

If the config includes management actions (`model.actions`), it also contains:

- `interventions_applied.csv` (may be empty if no actions triggered)

If the config is a **metapopulation** (`model.metapopulation`), it also contains:

- `patch_trajectories.csv`
- `patch_risk_by_generation.csv`
- `occupancy_by_generation.csv`
- `patch_colonization_events.csv`

If plots are enabled, it also contains:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`

### `risk_by_generation.csv`

One row per generation with decision-ready summaries:

- `fraction_at_or_below_threshold`: fraction of replicates meeting the configured quasi-extinction criterion at that time
  step
- `quasi_extinction_*`: the quasi-extinction definition used (thresholds + criterion) for auditability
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

- dot-separated mapping keys (e.g., `simulation.quasi_extinction.total`)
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
pva sweep example_params.yaml --param simulation.quasi_extinction.total --values 0 10 20 50 --out sweep_q/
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
- `q_threshold` → `simulation.quasi_extinction.total`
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
