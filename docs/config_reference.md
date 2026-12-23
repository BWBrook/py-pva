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
- `pva score results/ --observed observed.csv --out score/`
- `pva fit ...` (data/estimation helpers; does not consume the main run config)

The canonical example is `example_params.yaml` in the repo root.

## High-level structure

A config is a YAML mapping with these top-level keys:

- `schema_version`: config schema version (int)
- `simulation`: replicate/time-step settings and reproducibility controls
- `model`: model parameters (vital rates, initial population, catastrophes)
- `outputs`: run output preferences
- `uncertainty`: optional parameter uncertainty controls
- `observation`: optional observation-error model for simulated “observed N”

Example:

```yaml
schema_version: 12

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
  trends: {}
  vital_rates: { ... }
  population: { ... }  # or metapopulation: { ... }
  actions: []
  catastrophe: {events: []}

outputs:
  make_plots: true

uncertainty:
  enabled: false
  survival_multiplier: {dist: fixed, value: 1.0}
  fertility_multiplier: {dist: fixed, value: 1.0}
  carrying_capacity_multiplier: {dist: fixed, value: 1.0}

observation:
  enabled: false
```

## `schema_version`

`schema_version` is an integer that version-controls the YAML schema.

- If omitted, py-pva **infers** a schema version from the config shape and migrates forward as needed.
- If a config declares a **newer** schema version than the installed py-pva supports, py-pva fails fast with a
  clear error.

Notes:

- The current schema is `11`.
- Supported window (1.0 stabilization policy): **schema `1`–`11`**.
  Older schemas (if any) are rejected.
- Schema `1`–`10` configs are accepted and will be migrated to schema `11`
  during loading and by `pva migrate`.

### Migration guarantees (within the supported window)

Within the supported schema window:

- Migration is **deterministic**: given the same input config file, `pva migrate` produces the same output.
- Migration is **idempotent**: migrating an already-current config yields no semantic change (and typically identical
  normalized YAML).
- Migration preserves documented semantics; if a migration ever implies a semantic change, it must be called out in
  release notes and `docs/decisions.md`.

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

Defines the quasi-extinction event used for risk metrics.

Threshold conditions (when the corresponding field is set):

- `total`: `female + male <= total`
- `female`: `female <= female`
- `male`: `male <= male`

The `criterion` combines the specified conditions:

- `any` (default): quasi-extinction triggers when **any** specified threshold is breached.
- `all`: quasi-extinction triggers only when **all** specified thresholds are breached.

Notes:

- The first crossing sets the time to quasi-extinction. The replicate then carries on, so later rescue actions still
  happen and the population may recover. The crossing still counts towards the risk.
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

#### Environmental covariance (`model.vital_rates.env_correlation`, mapping | null, default: null)

Optional correlation structure for environmental noise **within a population** when `simulation.env_noise: true`.

Fields:

- `survival` (list[list[float]] | null): correlation matrix among survival/transition deviations across origin classes
  (transition-matrix columns)
- `fertility` (list[list[float]] | null): correlation matrix among fertility deviations across classes
- `survival_fertility_rho` (float, default: 0.0): correlation between survival and fertility deviations for the *same*
  class index using a simple block correlation (`rho * I`)

Notes / constraints:

- Matrices must be square with shape `classes x classes`, symmetric, and have ones on the diagonal.
- Correlations must be in `[-1, 1]`.
- The combined correlation must be positive semi-definite (PSD); py-pva validates this at load time.
- If omitted, identity matrices are used (independent components).

Example (perfectly correlated survival deviations across all classes):

```yaml
model:
  vital_rates:
    env_sd_survival: 0.10
    env_sd_fertility: 0.0
    env_correlation:
      survival:
        - [1.0, 1.0]
        - [1.0, 1.0]
```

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

### `model.trends`

Optional global time-varying multipliers (“trends” and “regime shifts”) applied at each time step.

This enables:

- **linear trends** (e.g., gradual habitat loss decreasing `K`), and
- **step changes** (e.g., a sudden regime shift).

The trends are **multipliers** (positive floats) applied on top of the configured baseline values:

- `model.trends.survival_multiplier` multiplies survival/transition probabilities (then survival is clipped to `[0, 1]`)
- `model.trends.fertility_multiplier` multiplies fertility rates (then fertility is clipped to `>= 0`)
- `model.trends.carrying_capacity_multiplier` multiplies carrying capacity `K` (rounded to int and clamped to `>= 1`)

Each of these is a `TimeTrendConfig` mapping with:

- `kind`: `none|step|linear` (default: `none`)

For `kind: step`:

- `steps`: list of `{time_step: int, multiplier: float}` applied from that time step onward.

For `kind: linear`:

- `start_time_step`, `end_time_step` (ints, `>= 0`)
- `start_multiplier`, `end_multiplier` (floats, `> 0`)

Notes:

- Trends are evaluated by **time step index** (`t = 0..time_steps`).
- `time_step_unit` (default: years) labels plots/tables but does not affect logic.

Example (halve `K` starting at year 50):

```yaml
model:
  trends:
    carrying_capacity_multiplier:
      kind: step
      steps:
        - time_step: 50
          multiplier: 0.5
```

### `model.genetics` (optional; schema v9+)

Optional genetics proxy module (off by default).

This module is **proxy-based** (matrix-model friendly). It tracks:

- `inbreeding_coefficient` (`F` proxy, 0..1)
- `gene_diversity` (`H` proxy, 0..1; expected heterozygosity relative to a baseline)

The drift update uses an effective-size proxy `Ne` derived from census size:

- `Ne_proxy = floor(ne_n_ratio * harmonic_mean(N over the last ne_window time steps))`
- `F_{t+1} = F_t + (1 - F_t) / (2 * Ne_proxy)`
- `H_{t+1} = H_t * (1 - 1 / (2 * Ne_proxy))`

Notes:

- When a population census size is `0`, outputs are kept stable (no NaNs) by setting
  `F=1.0`, `H=0.0`, and `ne_proxy=0` until recolonization/rescue occurs.
- Introductions (supplementation / external translocation) mix genetics via weighted averages
  by the number of incoming individuals.

Fields:

- `enabled` (bool, default: false): enable genetics tracking + outputs
- `initial_inbreeding_coefficient` (float, default: 0.0): in `[0, 1]`
- `initial_gene_diversity` (float | null, default: null): if null, defaults to `1 - initial_inbreeding_coefficient`
- `ne_n_ratio` (float, default: 1.0): in `(0, 1]`; effective-to-census ratio
- `ne_window` (int, default: 1): `>= 1`; window size for harmonic mean `Ne` proxy
- `external_source` (mapping, default: `{inbreeding_coefficient: 0.0, gene_diversity: 1.0}`):
  genetics state used when an action draws from an external source (unless overridden)
- `inbreeding_depression` (mapping): optional fitness penalties (see below)

#### `model.genetics.inbreeding_depression`

Applies multiplicative penalties based on current `F`:

- survival multiplier (selected classes): `exp(-B_s * F)`
- fertility multiplier (selected classes): `exp(-B_f * F)`, where `B_f = B_s * b_on_fertility`

Fields:

- `enabled` (bool, default: false)
- `lethal_equivalents_survival` (float | list[float], default: 0.0): `B_s`, must be `>= 0`. One number applies the
  **full** value to every class in `survival_classes`; it is not shared among them. A list gives one value per entry of
  `survival_classes`, and each fertility class then uses its own `B_s` (0 if it is not in `survival_classes`)
- `b_on_fertility` (float, default: 0.0): scales survival LE onto fertility, must be `>= 0`
- `survival_classes` (list[int], default: `[0]`): origin classes whose survival/transition is penalized
- `fertility_classes` (list[int] | null, default: null): fertility classes to penalize; if null, fertility is not
  penalized
- `purging_coefficient` (float, default: 0.0): `kappa`, must be `>= 0`. Each time step the remaining load is multiplied
  by `max(0, 1 - kappa * (1 - F) / (2 * Ne))`, so load falls as inbreeding accumulates

Example:

```yaml
model:
  genetics:
    enabled: true
    initial_inbreeding_coefficient: 0.2
    ne_n_ratio: 0.8
    ne_window: 10
    external_source: {inbreeding_coefficient: 0.0, gene_diversity: 1.0}
    inbreeding_depression:
      enabled: true
      lethal_equivalents_survival: 2.0
      b_on_fertility: 0.1
      survival_classes: [0]   # default: juvenile survival
      fertility_classes: [1]  # example: adult fertility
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

- `posthoc_cap` (default): random removal, with every animal equally likely to go, so the post-cap total is exactly `K`
- `births_cap`: births are limited to the remaining capacity after survival; if totals still exceed `K`
  (e.g., initial population already exceeds `K`), the engine falls back to post-hoc thinning to enforce the bound
- `beverton_holt`, `ricker`, `theta_logistic`: apply a deterministic, density-dependent multiplier as a function of `N/K`
  to survival and/or fertility (still with a final strict `total <= K` safeguard)

Constraints:

- if set, must be `> 0`

#### `model.population.density_dependence` (str | mapping, default: `posthoc_cap`)

Controls density feedback when `model.population.carrying_capacity` is set.

This can be specified as:

- a string shorthand (e.g., `posthoc_cap`), or
- a structured mapping with `kind` and parameters.

Allowed values:

- `posthoc_cap` — strict post-hoc thinning across all individuals (sex×class buckets)
- `births_cap` — limit births to remaining capacity after survival (birth-limited density dependence)
- `beverton_holt` — multiplier `m = 1 / (1 + alpha * (N/K)^theta)`
- `ricker` — multiplier `m = exp(-alpha * (N/K)^theta)`
- `theta_logistic` — multiplier `m = max(0, 1 - (N/K)^theta)`
- plugin-provided kinds — additional multiplier functions can be provided by installed plugins
  (entry-point group `pypva.density_multipliers`; see `docs/plugins.md`)

Notes:

- When `carrying_capacity` is `null`, density dependence has no effect (but the config is still accepted).
- For the multiplier-based kinds (`beverton_holt`, `ricker`, `theta_logistic`), the multiplier is applied at each time step
  to:
  - survival columns (origin classes) and/or
  - fertility classes,
  depending on `apply_to`.
- Regardless of mode, a strict `total <= K` safeguard is always applied at the end of the time step when `K` is set.

Structured form fields:

- `kind` (str): one of the allowed values above
- `apply_to` (str, default: `fertility`): `fertility|survival|both`
- `alpha` (float, default: 1.0): strength parameter (used by `beverton_holt`/`ricker`)
- `theta` (float, default: 1.0): shape parameter (used by all multiplier-based kinds)
- `survival_classes` (list[int] | null): origin-class indices whose survival is modified (default: all)
- `fertility_classes` (list[int] | null): class indices whose fertility is modified (default: all)

Example:

```yaml
model:
  population:
    carrying_capacity: 200
    density_dependence:
      kind: beverton_holt
      apply_to: fertility
      alpha: 5.0
      theta: 1.0
```

#### `model.population.allee` (mapping, default: `{enabled: false}`)

Optional depensation / Allee effect implemented as a saturating multiplier:

> `m(N) = N^k / (N^k + A^k)`

where:

- `N` is the current total population size (`female + male`)
- `A` is the configured threshold
- `k` is the configured exponent

Fields:

- `enabled` (bool, default: false)
- `kind` (str, default: `saturating`) *(currently the only supported kind)*
- `threshold` (float, default: 50.0): Allee threshold parameter `A` (must be `> 0`)
- `exponent` (float, default: 1.0): exponent `k` (must be `> 0`)
- `apply_to` (str, default: `fertility`): `fertility|survival|both`
- `survival_classes` / `fertility_classes` (list[int] | null): optional class targeting (default: all)

Notes:

- The Allee multiplier is applied deterministically given the current state.
- When `m(N)` is near 0, reproduction and/or survival are strongly suppressed.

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

`female_fertility` counts births of **both** sexes. If your source reports daughters per female, divide it by
`1 - male_birth_prop` (double it for an even sex ratio).

Constraints:

- must be in `[0.0, 1.0]`

#### `model.population.birth_timing` (str, default: `after_survival`)

Which animals breed in a time step:

- `after_survival`: those that survived the step, in the class they have reached
- `before_survival`: those present at the start of the step, in their starting class

Newborns enter class 0 at the end of the step under both settings.

#### `model.population.mating_system` (str, default: `unrestricted`)

- `unrestricted`: births depend on females only
- `monogamous`: births are multiplied by `min(1, males / females)`, counting the breeding classes only

#### `model.population.carrying_capacity_classes` (list[int] | null, default: null)

Classes that count towards `carrying_capacity` and are trimmed when it is exceeded. The default counts every class. Use
it when only some animals hold territories: `[1, 2, 3]` leaves class 0 (juveniles) uncapped, so the **total** can exceed
`K`. Requires `density_dependence: posthoc_cap`.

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

#### Regional catastrophes (schema v8+)

In schema v8, *regional catastrophes* are configured via `model.catastrophe.events` using:

- `scope: regional`
- `patches: [patch_a, patch_b, ...]`

Notes:

- The legacy field `model.metapopulation.regional_catastrophes` is migrated automatically to the v8 event list when
  loading older configs.

### `model.catastrophe`

Catastrophe system v2: one or more stochastic event types with optional multi-year duration.

Top-level field:

- `model.catastrophe.events` (list[event], default: empty)

Each event mapping has:

- `id` (str, required): unique identifier (used in logs/outputs)
- `kind` (str, default: `standard`): catastrophe effect type
  - `standard`: built-in “multipliers + mortality” effect (uses the fields below)
  - otherwise: treated as a plugin catastrophe type (see `docs/plugins.md`)
- `params` (mapping, optional): plugin parameters (only valid when `kind != standard`)
- `probability` (float, required): per-time-step probability of starting the event when it is not already active
- `duration` (mapping, default: `{dist: fixed, value: 1}`): positive integer duration distribution
  - `dist`: `fixed|geometric|uniform_int`
  - when `fixed`: `value` (int, `>= 1`)
  - when `geometric`: `p` (float, in `(0, 1]`) and optional `max_duration` (int, `>= 1`)
  - when `uniform_int`: `low`, `high` (ints, `>= 1`)
- `scope` (str, default: `global`): `global|regional|local`
  - `global`: shared across all patches (or the single population)
  - `regional`: shared across a specific subset of patches (`patches` required; metapop only)
  - `local`: independent per patch (metapop only)
- `patches` (list[str] | null): required when `scope: regional`, otherwise must be null/omitted

Effects (all optional; defaults shown):

- `survival_multiplier` (float, default: 1.0): multiplicative modifier applied to survival/transition probabilities
- `fertility_multiplier` (float, default: 1.0): multiplicative modifier applied to fertility rates
- `carrying_capacity_multiplier` (float, default: 1.0): multiplicative modifier applied to carrying capacity `K` for the
  affected population(s) at that time step
- `mortality_rate` (float, default: 0.0): additional post-demography mortality fraction applied to the affected
  population(s)

Semantics:

- When an event is active, its effects apply each time step and the remaining duration decreases by 1.
- Once the duration ends, the event can start again in a future time step according to its probability.
- Multipliers can exceed 1.0 (\"bonanzas\"), and `mortality_rate` can be combined with multipliers.

Constraints:

- `probability` and `mortality_rate` must be in `[0.0, 1.0]`.
- Multipliers must be `>= 0` (and `carrying_capacity_multiplier > 0`).
- For metapopulation configs, regional event patch groups must not overlap.

Backward compatibility:

- Older configs may specify `model.catastrophe.probability` and `model.catastrophe.mortality_rate` directly.
  These are converted to a single `events` entry with:
  - `id: legacy_catastrophe`
  - `scope: global`
  - `duration: {dist: fixed, value: 1}`

### `model.actions` (list[action], default: empty)

Ordered list of management actions (interventions).

Actions can be **scheduled** (apply at a specific time step) or **triggered** (apply when a condition is met).

Each action mapping has:

- `kind` (str, required): one of:
  - built-ins: `harvest`, `supplementation`, `translocation`
  - or a plugin action kind (see `docs/plugins.md`, entry-point group `pypva.management_actions`)
- `id` (str, required): unique within the config (used in logs/outputs)
- exactly one of:
  - `at_time_step` (int, `>= 0`): apply at this time step
  - `trigger` (mapping): apply when a trigger condition is met (see below)
- `max_applications` (int, default: 1): maximum number of times this action can apply per replicate
- `patches` (list[str] | null, optional): metapop only; supported by `harvest`/`supplementation` and also available for
  plugin actions as a target filter
- `params` (mapping, optional): plugin parameters (only valid for plugin action kinds)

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
- `source_genetics` (mapping | null, optional; genetics-enabled runs only): genetics state for the introduced cohort.
  If omitted, uses `model.genetics.external_source`.

Constraints:

- At least one of `female_by_class` or `male_by_class` must be set.
- Any provided arrays must have length equal to the number of classes and contain only `>= 0` integers.
- If `source_genetics` is set, `model.genetics.enabled` must be `true`.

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
- `source_genetics` (mapping | null, optional; external moves only): genetics state for an external source cohort.
  Only valid when `from_patch: null`. If omitted for an external move, uses `model.genetics.external_source`.

## `outputs`

### `outputs.make_plots` (bool, default: true)

If `true`, `pva run` writes plots into `plots/` under the output directory:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`
- `plots/genetics_over_time.png` (when `model.genetics.enabled: true`)

If the config is a **metapopulation** (`model.metapopulation`), additional plots are written:

- `plots/patch_extinction_risk_over_time.png`
- `plots/occupancy_over_time.png`
- `plots/patch_carrying_capacity_over_time.png`
- `plots/patch_genetics_over_time.png` (when `model.genetics.enabled: true`)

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

## `observation` (observation error; optional)

This section controls a **synthetic observation model** for “observed total abundance” (`observed N`).

Key points:

- Observation error is applied **after** the demographic simulation.
- It does **not** affect the underlying dynamics (it is output-only).
- It is deterministic/reproducible given the base seed + config (uses a dedicated RNG stream derived from replicate
  seeds).

### `observation.enabled` (bool, default: false)

If `true`, `pva run` will produce additional `observed_*.csv` outputs and a plot comparing observed vs true totals.

### `observation.kind` (str, default: `binomial`)

Supported observation error models:

- `binomial`: `observed ~ Binomial(true_total, detection_probability)`
- `lognormal`: `observed ~ round(true_total * LogNormal(mean=1, cv=lognormal_cv))`
- `poisson`: `observed ~ Poisson(true_total)`

### `observation.apply_to` (str, default: `total`)

Where to apply observation error:

- `total`: overall total population only (single-pop or metapop totals)
- `patches`: per-patch totals (metapop only)
- `both`: total + per-patch (metapop only)

### `observation.detection_probability` (float, default: 1.0)

Used when `kind: binomial`. Must be in `[0, 1]`.

### `observation.lognormal_cv` (float, default: 0.0)

Used when `kind: lognormal`. Must be `>= 0`.

## Standard run output artefacts (produced by `pva run`)

Every run output directory contains:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`

If the config includes management actions (`model.actions`), it also contains:

- `interventions_applied.csv` (may be empty if no actions triggered)

If the config includes catastrophes (`model.catastrophe.events`), it also contains:

- `catastrophe_events.csv` (start events only; may be empty if no events triggered)

If the config is a **metapopulation** (`model.metapopulation`), it also contains:

- `patch_trajectories.csv`
- `patch_risk_by_generation.csv`
- `occupancy_by_generation.csv`
- `patch_colonization_events.csv`

If an observation model is enabled (`observation.enabled: true`), it also contains:

- `observed_trajectories.csv` (when `observation.apply_to: total|both`)
- `observed_by_generation.csv` (when `observation.apply_to: total|both`)
- `observed_vs_true_by_generation.csv` (when `observation.apply_to: total|both`)
- `patch_observed_trajectories.csv` (metapop only; when `observation.apply_to: patches|both`)
- `patch_observed_by_generation.csv` (metapop only; when `observation.apply_to: patches|both`)

If plots are enabled, it also contains:

- `plots/trajectories.png`
- `plots/extinction_hist.png`
- `plots/risk_over_time.png`
- `plots/observed_vs_true.png` (when `observation.enabled: true`)
- `plots/genetics_over_time.png` (when `model.genetics.enabled: true`)

### `risk_by_generation.csv`

One row per generation with decision-ready summaries:

- `fraction_at_or_below_threshold`: fraction of replicates meeting the configured quasi-extinction criterion at that time
  step (this can fall if populations recover)
- `fraction_ever_at_or_below_threshold`: fraction that have met the criterion at or before that time step (the risk curve)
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
- `catastrophe_prob` → `model.catastrophe.events[0].probability` *(a single `legacy_catastrophe` event)*
- `catastrophe_mort` → `model.catastrophe.events[0].mortality_rate` *(same event)*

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
## Study bundle recipes

Study identity is intentionally separate from `PVAProject` execution recipes.
See `docs/study_bundles.md` for the strict-v1 manifest and CLI commands.
