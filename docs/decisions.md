# Decisions

## 2026-12-23 — Quasi-extinction is an event, not an end point

**Decision:** Crossing the threshold sets a replicate's time to quasi-extinction once, and the replicate then carries on.
Risk is still the share of replicates that ever crossed. A recovery is reported separately and does not lower the risk.
An empty population stops early only when no actions are configured, because nothing could bring it back.

**Rationale:** Stopping at the threshold meant that a last-ditch release could never be tested, and wrote zeros for
populations that still had animals.

**Consequences:** Abundance results change for thresholds above zero. Results for literal extinction are unaffected.

## 2026-12-23 — The guided builder runs in the visitor's browser

**Decision:** The builder will be a static web page that runs the Python engine in a web worker through Pyodide, with
nothing to install. Trajectories are drawn as each replicate finishes. NiceGUI remains the fallback.

**Evidence:** See `docs/log/2026-12-23_browser-trial.md`. Extinction counts match the command line in all five Woodhen
scenarios, at roughly half the native speed.

**Consequences:** The page draws numbers but never calculates results; those come from the engine or `pypva.live`. The
trial downloads Pyodide from a public CDN, so the page needs a connection when it loads. The offline-first rule still
holds for the package and command line. A bundled copy of Pyodide would remove the dependency.

## 2026-12-23 — rPVA is the Woodhen reference; guided model building comes next

**Decision:** Barry confirmed that rPVA holds the correct Woodhen setup and that a guided model builder follows a short
Woodhen fix, ahead of further fidelity work. Schema v12 adds the optional settings that the fix needs. Their defaults
reproduce v11 results.

**Where the translation still departs from rPVA:** rPVA's purging update takes `max()` over the class-specific load, so
from the second year the largest value applies to every class. Py-PVA keeps the configured class values. Py-PVA also
limits breeding by the males present and draws each birth 50:50, whereas rPVA draws recruits from the current sex ratio.

**Rationale:** These settings are ordinary PVA choices that other studies will need. Copying the `max()` step would
contradict the configured lethal equivalents.

## 2026-08-08 — Strict-v1 content-addressed study identity

**Decision:** Keep study identity in a separate `StudyBundle`/`StudyRevision`
layer. A locked revision hashes a canonical manifest plus SHA-256 digests for
every declared relative file; forks are working revisions with explicit parent
hashes. `PVAProject` remains the execution recipe.

**Rationale:** Reproducible reference studies need relocation and tamper
detection without conflating scientific content identity with execution
orchestration. The Woodhen translation is explicitly provisional.

This document records non-trivial or potentially irreversible decisions.
Add a new entry whenever you make a choice that meaningfully constrains future work.

## 2026-08-09 — Local Woodhen workbench boundary

**Decision:** Keep the first browser workbench as an optional NiceGUI adapter
over the existing Python study/project services. It binds to localhost, writes
only to an external revision-addressed workspace, and permits exactly one
cyclone-probability sensitivity fork from the locked Woodhen revision.

**Rationale:** A thin, service-backed journey makes provenance and confinement
visible without introducing a second simulation path or an unrestricted model
editor. The comparison is explicitly within-model evidence for a provisional
translation, not rPVA parity or empirical validation.

## 2026-08-03 — Lean core and frozen config migration adapter

**Decision:** Keep the v11 schema as the canonical stable configuration
surface and isolate flat legacy conversion plus v1–v11 inference/migration in
an internal, frozen adapter.  Preserve the existing `MIN_SUPPORTED_SCHEMA_VERSION = 1`
window and current `from_dict`/`load_config` behavior until actual historical
usage is known.  The stable product core is the documented library API,
`pva run`/`compare`/`sweep`/`gsa`, and standard output/readers/report consumers;
`pva project`, `pva gis`, `pva fit`, `pva score`, and `pva-desktop` remain an
experimental annex.

**Rationale:** A small stable surface keeps scientific semantics and output
contracts legible while preserving existing configs and artefacts.  Keeping
the adapter separate prevents compatibility bookkeeping from becoming a
dependency of the simulation engine.  Any future compatibility cutoff is a
separate decision that should be based on observed usage and migration
evidence.

## 2025-12-14 — License

**Decision:** Keep the existing MIT License for the project.
**Rationale:** MIT is already present in the repo and aligns with the stated preference for permissive open-source adoption.

## 2025-12-14 — Package and CLI naming

**Decision:** Use distribution name `py-pva` (project name) and Python import package name `pypva`. Provide CLI command `pva`.
**Rationale:** Hyphens are not valid in import names; `pypva` is short and unambiguous. `pva` is the natural CLI name for practitioners.

## 2025-12-14 — Build and dependency management

**Decision:** Use `pyproject.toml` with `uv` as the primary environment/lock workflow, committing `uv.lock`.
**Rationale:** Deterministic, modern packaging and dependency locking; aligns with preferred stack and offline-first constraints.

## 2025-12-14 — Linting/formatting/type checking

**Decision:** Use `ruff` for formatting and linting; use `mypy` for type checking.
**Rationale:** Fast, widely adopted tooling; matches preferred stack.

## 2025-12-14 — Documentation system

**Decision:** Use MkDocs for docs site generation.
**Rationale:** Simple, readable, and low-friction for maintaining user documentation and reference material.

## 2025-12-14 — Config schema shape (MVP)

**Decision:** Use a structured YAML config with top-level sections: `simulation`, `model`, and `outputs`, parsed into typed dataclasses with explicit validation.
**Rationale:** A sectioned schema is easier to extend without breaking users, enables clearer validation errors, and aligns with the architecture doc.

## 2025-12-14 — Reproducibility RNG strategy

**Decision:** Use explicit `numpy.random.Generator` objects throughout the simulation. Derive per-replicate RNG streams from a single run seed using `numpy.random.SeedSequence(...).spawn(n_replicates)`.
**Rationale:** Avoids reliance on global RNG state, improves composability (and future parallelization), and yields a stable, audit-friendly seed schedule that can be recorded in run metadata.

## 2025-12-14 — Standard output formats (MVP)

**Decision:** Standardize CLI outputs as:

* `config.normalized.yaml` (normalized config serialization)
* `run_metadata.json` (version, config hash, seed schedule, runtime env)
* `summary.json` (key metrics for practitioners)
* `trajectories.csv` (replicate × generation trajectories; tidy tabular format)
* `plots/*.png` (optional plots; enabled by default in CLI)

**Rationale:** YAML/JSON/CSV/PNG are widely supported offline formats and easy to inspect and version for audit trails.

## 2025-12-14 — CLI implementation approach

**Decision:** Implement the `pva` CLI using the Python standard library (`argparse`) with subcommands `init`, `validate`, and `run`.
**Rationale:** Keeps runtime dependencies minimal while still providing a clear, conventional UX; avoids adding an additional CLI framework dependency in MVP.

## 2025-12-14 — Carrying capacity enforcement (strict `<= K`)

**Decision:** Enforce carrying capacity as a strict bound on total population after each generation update.

* In stochastic mode (`demo_noise: true`), apply multinomial thinning across sex×age counts so totals equal `K` exactly.
* In deterministic mode (`demo_noise: false`), apply proportional scaling with deterministic remainder allocation so totals equal `K` exactly.

**Rationale:** Prevents occasional overshoot due to independent binomial thinning across buckets; makes the model behavior easier to reason about and test (invariants), while keeping the qualitative “proportional scaling” behavior.

## 2025-12-14 — Quasi-extinction terminology (user-facing)

**Decision:** Treat the stopping threshold (`female + male <= q_threshold`) as **quasi-extinction** in user-facing outputs and docs.

* Exported `summary.json` uses keys like `quasi_extinction_probability`.
* Plot labels/titles refer to quasi-extinction unless `q_threshold == 0` (literal extinction).

**Rationale:** Avoids misinterpretation by practitioners; quasi-extinction thresholds are decision-relevant and common in PVAs, but must not be presented as biological extinction unless `q_threshold == 0`.

## 2025-12-14 — Quasi-extinction can occur at generation 0

**Decision:** If the initial population is already at/below the quasi-extinction threshold, record:

- `time_to_quasi_extinction = 0`, and
- pad the remaining generations with zeros in exported trajectories (consistent with post-threshold behavior).

**Rationale:** This avoids an off-by-one artifact where a replicate that starts below the threshold would be reported as
quasi-extinct at generation 1 (or never, when `time_steps=0`). It also aligns the engine with the standard interpretation
of “time to (quasi-)extinction” in discrete-time PVAs.

## 2025-12-14 — Seed override is a resolved-config change

**Decision:** `pva run --seed X` is treated as producing a single resolved config (including seed), and that resolved config is:

* written to `config.normalized.yaml`, and
* used for the config hash match during export.

**Rationale:** Prevents confusing export failures when users override a seed at runtime; ensures the output folder faithfully records the configuration that actually produced the results.

## 2025-12-14 — CLI error handling and exit codes

**Decision:** The CLI prints short, actionable error messages for common runtime/IO failures (no stack traces) and uses stable non-zero exit codes:

* `2`: config/validation errors
* `3`: runtime/export/IO errors (e.g., output dir not empty without `--overwrite`)

**Rationale:** The CLI is practitioner-facing; failures should be interpretable and fixable without Python traceback literacy.

## 2025-12-14 — Results reader workflow (`pva report`)

**Decision:** Provide a results reader command `pva report` that regenerates standard plots from an existing run output
folder without rerunning simulations.

Behavior:

- Default: write plots into `<run_dir>/plots/` (refresh in place).
- With `--out <dir>`: write a self-contained report folder by copying core run artefacts
  (`config.normalized.yaml`, `run_metadata.json`, `summary.json`, `trajectories.csv`, `risk_by_generation.csv`) and
  writing regenerated plots under `plots/`.

**Rationale:** Practitioners often need to regenerate visuals offline (or after disabling plots during a large run)
without re-running simulations; keeping the report folder self-contained supports sharing and audit trails.

## 2025-12-14 — Global sensitivity analysis method (LHS + PRCC)

**Decision:** Implement the first global sensitivity workflow (`pva gsa`) using:

- Latin hypercube sampling (LHS) over user-defined parameter ranges
- PRCC (partial rank correlation coefficient) as the sensitivity index for `quasi_extinction_probability`

The workflow is driven by a separate YAML spec file (`--spec`) rather than expanding the core run config schema.

**Rationale:** PRCC + LHS is a widely used, offline-friendly screening method that is relatively cheap compared to
variance-based Sobol indices, and can be implemented deterministically without heavy dependencies. Keeping the GSA spec
separate avoids frequent breaking changes to the main simulation config schema.

## 2025-12-14 — PI review ZIP naming convention

**Decision:** Name PI review snapshot ZIP files with the package version and git commit hash:

* `py-pva_pi-review_v{version}_g{gitsha}_{YYYY-MM-DD}.zip`
* plus a sidecar checksum file `...zip.sha256`

**Rationale:** Keeps review bundles uniquely identifiable and makes it easy to correlate a ZIP back to a specific code state.

## 2025-12-14 — Risk-over-time run artefact (`risk_by_generation.csv`)

**Decision:** Every `pva run` exports `risk_by_generation.csv` with one row per generation summarizing:

* fraction of replicates at/under `q_threshold`
* mean/median total population size
* selected quantiles of total population size (`q05`, `q25`, `q75`, `q95`)

**Rationale:** Practitioners often need “risk by time horizon” and distribution-over-time summaries, not just a single end-of-run probability.

## 2025-12-14 — Scenario comparison workflow (`pva compare`)

**Decision:** Add a CLI subcommand `pva compare` that accepts multiple config files and writes a single report folder:

* `scenarios/<name>/` subfolders with standard per-run outputs
* `comparison_summary.csv` and `comparison_summary.json`
* `plots/risk_over_time.png` (risk curves)

**Rationale:** Comparative workflows are the next highest-leverage practitioner capability after single-run reproducible outputs.

## 2025-12-14 — Alternative carrying capacity mode (`births_cap`)

**Decision:** Add `model.population.density_dependence` with:

* `posthoc_cap` (default): post-hoc thinning across sex×age buckets to enforce `total <= K`
* `births_cap`: limit births to remaining capacity after survival (birth-limited density dependence)

**Rationale:** Provides a biologically interpretable alternative to “instant density-dependent mortality” while keeping deterministic, auditable behavior.

## 2025-12-14 — Versioning policy for development vs release

**Decision:** Use a PEP 440 development suffix on `main` when changes have not been tagged/published
(e.g., `0.3.0.dev0`), and use dated changelog sections for milestone snapshots.

**Rationale:** Avoids confusion where package version implies a released state while the changelog says “Unreleased”.
It also makes PI review bundles clearly identifiable as development snapshots.

## 2025-12-14 — Fair comparisons default for `pva compare` (common random numbers)

**Decision:** `pva compare` defaults to **common random numbers**:

* If `--seed` is provided, it is used for all scenarios.
* Else, if all scenarios share the same configured seed, use that.
* Else, derive a deterministic shared base seed from the configs (with seeds normalized) and use it for all scenarios.
* Users can opt out with `--independent-seeds`.

**Rationale:** Variance-reduced comparisons are more stable and decision-relevant; deterministic seed derivation preserves
reproducibility even when configs disagree on seeds.

## 2025-12-14 — Parameter uncertainty semantics (epistemic vs process)

**Decision:** Add an `uncertainty` config section representing **parameter uncertainty** (epistemic uncertainty):

* sampled once per replicate as multiplicative **multiplier distributions** on mean vital rates (and optionally `K`)
* held constant across time steps
* implemented using a *separate RNG stream* derived from each replicate seed (so process-noise RNG draws remain aligned)

**Rationale:** Separates parameter uncertainty from environmental stochasticity (`simulation.env_noise`), keeps runs
deterministic, and preserves common random numbers for fair scenario comparisons.

## 2025-12-14 — Stage structure + unified transition-matrix internals (schema v3)

**Decision:** Represent both age-structured (Leslie-like) and stage-structured (Lefkovitch-like) demography using a
single internal form:

- an **unconditional survival+transition matrix** `T` with
  - `T[i, j] = P(class j survives and ends in class i after one step)`
  - each column sum in `[0, 1]` (death is the residual `1 - sum(T[:, j])`)
- fertility handled separately as births added to class 0

Expose this in config schema v3 via:

- `model.structure.kind: age|stage` (default: `age`)
- `model.vital_rates`:
  - age form: `female_survival`/`male_survival` arrays (converted into `T` with a plus-group)
  - stage form: explicit `female_transition_matrix`/`male_transition_matrix` (unconditional `T`)
- `model.population.reproduction_stages` as an explicit list of reproducing classes (recommended for stage models).

**Rationale:** Stage structure is a RAMAS/Vortex-class requirement. A unified transition-matrix representation keeps
the simulator logic consistent across age vs stage, avoids duplication, and makes later extensions (metapopulation,
correlated environment, habitat dynamics) easier to implement and test.

## 2025-12-14 — Deterministic multinomial allocation for class transitions

**Decision:** When demographic noise is disabled (`demo_noise: false`), use a deterministic analogue of multinomial
sampling (floor + largest remainders) for:

- allocating survivors across destination classes (including “death” as a bucket), and
- enforcing strict carrying capacity by deterministic redistribution.

**Rationale:** Deterministic runs must conserve totals exactly and be reproducible while remaining faithful to the
probabilistic structure used in stochastic mode. This approach avoids drift from repeated rounding while keeping the
mechanics audit-friendly.

## 2025-12-14 — Metapopulation engine v1 semantics (schema v4–v6)

**Decision:** Add `model.metapopulation` as an alternative to `model.population`.

- A config must set **exactly one** of `model.population` (single population) or `model.metapopulation` (multi-patch).
- Metapopulation patches each contain their own `population` block (initial counts, K, density dependence, reproduction
  settings), plus optional habitat dynamics.

Core semantics:

- **Habitat updates** (`patches[].habitat.updates`) are applied at the **start** of each generation (including
  generation 0) and can toggle:
  - `enabled` (patch exists / habitat available), and/or
  - `carrying_capacity` (K).
- **Environmental noise synchrony** is controlled by `model.metapopulation.env_correlation`:
  - `0.0` = independent patch multipliers,
  - `1.0` = perfectly synchronous multipliers across patches,
  - applied as per-class multipliers to survival/fertility (clipped to valid ranges).
- **Regional catastrophes** are configured via `model.catastrophe.events` with `scope: regional` and a `patches` list.
  These are modeled as a shared event draw per region, with effects applied to all patches in the region when the event
  is active.
- **Dispersal** is modeled as:
  - per-class emigration probability (`emigration_rate_by_class`),
  - followed by destination choice using a row-stochastic `destination_matrix[origin, dest]`.
  - Disabled destination patches are excluded and the remaining probabilities are renormalized; if no destination is
    available, migrants remain in the origin patch.
- **Carrying capacity** is enforced per patch after demography + catastrophes + dispersal.

**Rationale:** Metapopulation dynamics (patch structure + dispersal + habitat change + synchrony) are required for
RAMAS-class workflows. These semantics keep the engine deterministic under fixed seeds, keep configuration explicit and
auditable, and preserve a clear stepping order for later intervention scheduling.

## 2025-12-15 — Advanced stochasticity + density dependence (schema v8)

**Decision:** Bump the config schema to `v8` to support a richer (still deterministic) stochasticity and density feedback
library:

- **Density dependence library** via structured `model.population.density_dependence`:
  - keep legacy string shorthands (`posthoc_cap`, `births_cap`) for backwards compatibility
  - add multiplier-based options (`beverton_holt`, `ricker`, `theta_logistic`) that can target survival and/or fertility,
    optionally for specific classes
  - keep a strict `total <= K` safeguard as the final step whenever `carrying_capacity` is set
- **Allee effects / depensation** via `model.population.allee`:
  - implement a saturating multiplier `m(N) = N^k / (N^k + A^k)` applied to fertility/survival/both
- **Environmental covariance** via `model.vital_rates.env_correlation`:
  - allow class-by-class correlation matrices for survival and fertility environmental deviations
  - allow an additional survival–fertility correlation parameter (`survival_fertility_rho`)
- **Time trends / regime shifts** via `model.trends`:
  - apply time-varying multipliers (step or linear) to survival, fertility, and/or carrying capacity `K`
- **Catastrophe system v2** via `model.catastrophe.events`:
  - multiple event types, optional multi-year duration distributions, and scoping (`global|regional|local`)
  - events can apply survival/fertility/K multipliers (“bonanzas” allowed) and/or post-demography mortality
  - export start-event logs to `catastrophe_events.csv`

Schema migration:

- v7 `model.metapopulation.regional_catastrophes` is migrated into `model.catastrophe.events` entries with
  `scope: regional`.

Reproducibility decisions:

- Split stochastic sub-systems into dedicated RNG streams per replicate (parameter uncertainty, demography,
  environment, catastrophes, management actions) so adding one mechanism does not perturb the others under fixed seeds.
- Environmental-noise draws are structured so that “no effect” parameter settings (e.g. SD = 0) do not change whether an
  RNG stream is consumed, preserving determinism across config edits.

**Rationale:** Advanced PVA workflows require correlated environments, structured catastrophes, and interpretable density
feedback beyond post-hoc capping. The v8 schema keeps these features explicit, auditable, and reproducible while
preserving backwards compatibility via migration.

## 2025-12-14 — Metapopulation outputs v1 (occupancy, patch risk, colonization)

**Decision:** For metapopulation runs, export additional standardized artefacts:

- `patch_trajectories.csv` — per-patch counts over time, including `enabled` and `carrying_capacity`.
- `patch_risk_by_generation.csv` — per-patch extinction risk over time (`total == 0`), plus mean/median/quantiles.
- `occupancy_by_generation.csv` — occupied-patches summaries over time, including occupancy fractions and enabled-patch
  context.
- `patch_colonization_events.csv` — detected colonization events (transition from `total <= 0` to `total > 0`).

Also include metapopulation summary keys in `summary.json` (e.g., per-patch extinction probability by end and mean
occupied patches by end).

**Rationale:** Practitioners often need patch occupancy and per-patch risk curves, not just metapop totals. These
artefacts keep the “manager workflow” reportable and auditable without forcing users to write ad-hoc post-processing.

## 2025-12-14 — Parameter uncertainty distributions (schema v2)

**Decision:** Express epistemic uncertainty as **multiplier distribution specs** (positive multipliers around 1.0):

* `uncertainty.survival_multiplier` (applied to female+male survival arrays)
* `uncertainty.fertility_multiplier` (applied to female+male fertility arrays)
* `uncertainty.carrying_capacity_multiplier` (applied to carrying capacity `K`, if set)

Supported `dist` values: `fixed`, `normal`, `lognormal`, `uniform`.

Schema changes:

* bump config `schema_version` from `1` → `2`
* accept/migrate v1 uncertainty keys (`sd_survival`, `sd_fertility`) into v2 multiplier specs

**Rationale:** Moving from “just SDs” to explicit distribution objects makes the uncertainty mechanism extensible
(without repeated schema breaks), allows `K` uncertainty in the same framework, keeps determinism (seeded sampling),
and keeps configs self-describing for audit/reproducibility.

## 2025-12-14 — Parameter sweep workflow (`pva sweep`)

**Decision:** Add a CLI command `pva sweep` that varies a single config field over a grid and writes one report folder:

* per-point outputs under `points/<value>/` (standard artefacts)
* `sweep_summary.csv` + `.json` and a plot of quasi-extinction probability vs parameter (numeric sweeps)

**Rationale:** Parameter sensitivity screening is a core practitioner workflow; implementing it as a first-class CLI
command keeps the workflow reproducible and shareable.

## 2025-12-14 — Sweep value range shorthand (integers only)

**Decision:** Support an inclusive integer range shorthand in `pva sweep --values`:

- `start:stop` (step defaults to `+1` or `-1` depending on direction)
- `start:stop:step`

This shorthand expands only when all three components are integers; other values continue to be parsed as YAML scalars.

**Rationale:** Many practitioner sweeps are over integer controls (e.g., carrying capacity `K`, thresholds, horizon).
Restricting the shorthand to integers avoids floating-point representation surprises in normalized YAML/config hashing
and keeps sweep grids deterministic and easy to reason about.

## 2025-12-14 — Config schema versioning (`schema_version`) and migration command

**Decision:** Add a top-level integer `schema_version` to YAML configs (current supported version: `2`) and provide
`pva migrate` to rewrite configs into the current schema.

* If `schema_version` is omitted, treat the config as the current supported schema.
* If a config declares a newer `schema_version` than supported, fail fast with a clear error.
* If a config is schema `1`, migrate it to schema `2` (including v1 uncertainty fields).
* Legacy flat configs (pre-`simulation`/`model` structure) are treated as an older format and can be rewritten into
  the current schema via `pva migrate`.

**Rationale:** Schema versioning provides an explicit, auditable upgrade path as the config evolves, reduces the risk
of silent misinterpretation, and supports long-term reproducibility (archived `config.normalized.yaml` includes the
schema version used by the toolchain).

## Open decisions (to resolve later)

* Config schema migration policy beyond v1 (support window, breaking vs non-breaking schema changes)
* Whether to keep `pandas` as a required dependency vs optional extra
* Output formats (CSV vs Parquet; single file vs per-replicate files)

## 2025-12-15 — PI policy alignment (binding)

These decisions are treated as **binding policy** for future work. Do not re-litigate unless there is concrete
breakage.

### Time-step terminology and units

**Decision:** Internals use **time steps** (unit-agnostic); user-facing default label is **years**.

**Guidelines:**

- Keep simulation maths unit-agnostic (`t = 0..T`).
- Add/maintain output labelling metadata fields:
  - `time_step_unit: "years"` (default), and optionally
  - `time_step_length: 1.0`
  These are for labelling/interpretation only (not simulation logic).
- CLI/docs should say “time steps (default: years)”. Outputs (plots/CSVs) should use the unit label when present.

### Quasi-extinction definition (thresholds and criteria)

**Decision:** Default quasi-extinction remains a **total population threshold**, but py-pva must support **optional
sex-specific thresholds**.

**Guidelines:**

- Introduce a structured config block that can express thresholds for: `total`, `female`, `male`, plus a combination
  rule like `criterion: any|all` (default: `any` = breach of any specified threshold triggers quasi-extinction).
- Backward compatibility: legacy `simulation.q_threshold` must map to `quasi_extinction.total` via schema migration (no
  silent semantic drift).
- All derived metrics (`risk_by_generation`, time-to-event, summaries) must be computed against the chosen criterion and
  recorded in run metadata.

### Practitioner-centric outputs (what matters most)

**Decision:** The “core” practitioner outputs are:

- risk-over-time curve (fraction at/below threshold by time step) — headline artefact
- quasi-extinction probability at horizon `T` (final time step)
- time-to-quasi-extinction distribution (at least median; ideally also quantiles and “never reached” count)
- trajectory summaries (mean/quantiles of `N` over time) plus raw/rectangular exports

**Guidelines:**

- Keep everything machine-readable (`summary.json`, `risk_by_generation.csv`, `trajectories.csv`) plus at least one plot.
- If we add “probability below threshold by year `T`”, treat it as a view over `risk_by_generation` (not a bespoke
  mechanism).

### Default density dependence

**Decision:** Default remains `posthoc_cap` (strictly enforce `total ≤ K`). Alternative modes are opt-in.

**Guidelines:**

- Safety-first: all modes must still guarantee `total ≤ K` as a final safeguard.
- When adding biologically “nicer” forms, prefer **vital-rate modification** (fecundity/survival multipliers) over
  “culling”, and document exactly when in the step it is applied and to which rates.

### Age-structured vs stage-structured scope

**Decision:** Keep **age-structured** as the default/primary model through the 0.3.x “analysis workbench” phase; stage
structure (Lefkovitch) is a deliberate 0.4.x-class capability (high priority, but not at the expense of credibility and
workbench features).

**Guidelines:**

- Unify both under a common “state vector + transition operator” internal representation.
- Do not start an individual-based engine until the matrix-based family is rock-solid and validated.

## 2025-12-15 — Schema v7: quasi-extinction definition + time-step labels + management actions

**Decision:** Bump the config schema to **v7** to implement the PI policy alignment items in code:

- `simulation.quasi_extinction` (structured thresholds + `criterion: any|all`)
- `simulation.time_step_unit` / `simulation.time_step_length` (labelling metadata)
- `model.actions` (management actions / interventions)

Legacy `simulation.q_threshold` is migrated into `simulation.quasi_extinction.total` (no silent semantic drift).

**Rationale:** The prior single-threshold field (`q_threshold`) could not represent sex-specific viability thresholds or
criterion semantics cleanly. Actions require a first-class, ordered intervention framework, and the run outputs must be
self-describing for audit/reproducibility.

## 2025-12-15 — Management actions semantics and intervention logging

**Decision:** Represent interventions as an ordered list `model.actions` and apply them:

- at the **start** of each time step (before demography),
- after habitat updates in metapopulation runs, and
- in config order (later actions observe earlier action effects within the same time step).

Applied interventions are logged as a standardized CSV:

- `interventions_applied.csv` (written when `model.actions` is non-empty; may be empty if no actions triggered)

Translocation policy:

- `strict: true` raises an error if a move exceeds donor availability
- `strict: false` caps moved counts to availability (deterministic in deterministic mode)

**Rationale:** This is the minimum viable Vortex-class workflow: interventions must be reproducible, auditable, and easy
to interpret offline without reading code or reconstructing action timing by hand.

## 2025-12-15 — Genetics proxy module (schema v9) + inbreeding depression

**Decision:** Implement genetics as an **optional, proxy-based module** suitable for matrix PVA workflows (not a full
population genetics model).

When `model.genetics.enabled: true`, the engine tracks per replicate (and per patch in metapopulation runs):

- `inbreeding_coefficient` (`F` proxy; 0..1)
- `gene_diversity` (`H` proxy; 0..1; expected heterozygosity relative to baseline)
- `ne_proxy` (integer effective size proxy used for drift)

**Drift model (deterministic, given census):**

- `Ne_proxy = floor(ne_n_ratio * harmonic_mean(N over ne_window time steps))`
- `F_{t+1} = F_t + (1 - F_t) / (2 * Ne_proxy)`
- `H_{t+1} = H_t * (1 - 1 / (2 * Ne_proxy))`

**Mixing / gene flow (proxy):**

- Introductions and immigration mix genetics via **census-weighted averages** of the source and recipient values.
- Metapopulation dispersal also mixes patch genetics via the realized (seeded) dispersal flows.

**Extinction/empty-pop handling (stability):**

- When census is `0`, set `F=1.0`, `H=0.0`, and `Ne_proxy=0` to avoid NaNs/Infs in outputs.
- When recolonization occurs (census transitions `0 -> >0`), reset the `Ne` window to avoid a history dominated by
  zeros.

**Inbreeding depression:**

- Implemented as multiplicative fitness penalties based on current `F`:
  - survival multiplier for selected classes: `exp(-B_s * F)`
  - fertility multiplier for selected classes: `exp(-B_f * F)` where `B_f = B_s * b_on_fertility`
- `model.genetics.inbreeding_depression.enabled` requires `model.genetics.enabled` (explicit, no silent “half-on” mode).

**Genetic rescue via actions:**

- `supplementation.source_genetics` and external translocation (`from_patch: null`) allow specifying a source genetics
  state.
- Patch-to-patch translocation uses the donor patch genetics state automatically.
- Specifying `source_genetics` requires `model.genetics.enabled`.

**Standard outputs (when genetics enabled):**

- `genetics_trajectories.csv`, `genetics_by_generation.csv`, `plots/genetics_over_time.png`
- metapop only: `patch_genetics_trajectories.csv`, `patch_genetics_by_generation.csv`,
  `plots/patch_genetics_over_time.png`

**Rationale:** Practitioners need a credible, deterministic “genetics risk signal” (and genetic rescue workflow) without
adding an individual-based engine or allele-frequency machinery. The proxy approach supports triage, sensitivity, and
management planning while keeping the core simulation reproducible and offline-first.

## 2025-12-15 — Observation error + observed-data utilities (schema v10)

**Decision:** Add an optional, output-only observation error model (`observation.*`) that generates synthetic
“observed total abundance” time series without affecting the demographic simulation.

Observation model semantics:

- Observation error is simulated **after** each replicate’s true trajectory is produced (no feedback into dynamics).
- Observation RNG is derived deterministically from each replicate seed using a dedicated stream (does not perturb the
  simulation seed schedule).
- Supported `observation.kind` models (basic, transparent):
  - `binomial`: `observed ~ Binomial(true_total, detection_probability)`
  - `lognormal`: `observed ~ round(true_total * LogNormal(mean=1, cv=lognormal_cv))`
  - `poisson`: `observed ~ Poisson(true_total)`
- `observation.apply_to` controls scope (`total|patches|both`) to support metapopulation workflows.

Standard artefacts when enabled:

- `observed_trajectories.csv`, `observed_by_generation.csv`, `observed_vs_true_by_generation.csv`
- metapop only: `patch_observed_trajectories.csv`, `patch_observed_by_generation.csv`
- plot: `plots/observed_vs_true.png`

Also add a minimal CLI scoring tool:

- `pva score <run_dir> --observed observed.csv --out score/` producing `score.json` and a simple observed-vs-simulated
  plot (optional).

**Rationale:** Practitioners frequently need to reason about both “true” abundance (model state) and “observed”
abundance (measurement process). Making this explicit avoids mixing process noise with observation noise, while keeping
the engine offline-first and reproducible.

## 2025-12-15 — Fit helpers v1: life tables and mark–recapture on-ramps

**Decision:** Provide minimal, offline helper workflows under `pva fit` for deriving model-ready parameters from common
data formats, without claiming full statistical inference.

Life-table helper:

- `pva fit life-table <life_table.yaml> --out ...` derives age-specific survival from a survivorship curve `lx` via:
  `S_i = lx[i+1] / lx[i]` (with an explicit `plus_group_survival` for the terminal class).
- Produces a projection-matrix summary consistent with py-pva’s **post-survival** reproduction semantics (births from
  survivors).

Mark–recapture helper:

- `pva fit mark-recapture <capture_history.csv> --out ...` reads a minimal wide-format capture history table (0/1 by
  occasion) and estimates constant-parameter CJS values:
  - `phi` (apparent survival)
  - `p` (detection probability)
  using a deterministic grid search (no SciPy dependency).

**Rationale:** This is the smallest credible “on-ramp” from field-style inputs to a model configuration, while keeping
the project dependency footprint small and results reproducible. Full statistical inference can be layered later without
changing the core simulation engine.

## 2025-12-15 — Manager report packs: PDF + static HTML (offline)

**Decision:** Provide manager-friendly reporting as two optional, offline report packs built from existing run outputs:

- `pva pdf <run_dir|compare_dir> --out report.pdf` (single-file PDF)
- `pva html <run_dir|compare_dir> --out report_html/` (static HTML folder)

Implementation choices:

- PDF generation uses `matplotlib.backends.backend_pdf.PdfPages` (no new dependencies).
- HTML generation produces a plain `index.html` + `assets/` (CSS + PNG plots) + `data/` (copied raw CSV/JSON/YAML).
- Report packs do **not** re-run simulations; they regenerate plots from standardized run artefacts as needed.

Reproducibility policy:

- The *simulation outputs* remain the source of truth for deterministic verification (`summary.json`, CSV exports, etc.).
- The report packs are considered *presentation artefacts*; their binary bytes are not required to be identical across
  repeated builds, but the included tables/plots must reflect the same underlying run data.

**Rationale:** Practitioners often need a single file (PDF) or a self-contained shareable folder (HTML) for managers and
stakeholders who will not inspect raw CSVs. Using matplotlib keeps the dependency footprint small and the workflow
offline-first.

## 2025-12-15 — Deterministic parallel replicates (`--workers`)

**Decision:** Add an execution-time parallelization option for replicate simulations that preserves determinism.

User-facing behavior:

- `pva run ... --workers N` runs replicate simulations in parallel worker processes when `N > 1`.
- `pva compare`, `pva sweep`, and `pva gsa` also accept `--workers` to apply the same parallel replicate strategy to each
  underlying run.

Reproducibility policy:

- With the same config + base seed, `--workers 1` and `--workers N` **must** produce **byte-identical** core run outputs
  (CSV/JSON/YAML artefacts written by `pva run` when `--no-plots` is used).
- `--workers` is treated as an **execution knob**, not a model parameter:
  - it is not included in the config hash, and
  - it is not recorded in the run metadata used for byte-identity checks.

Implementation:

- Parallelism uses `concurrent.futures.ProcessPoolExecutor` and a per-replicate seed schedule derived from the base seed.
- Results are gathered and aggregated in **replicate index order** to avoid any ordering-dependent floating-point
  aggregation differences.

**Rationale:** Practitioners need faster runs for large replicate counts, but scientific reproducibility and auditability
are non-negotiable. Parallelism is safe here because replicates are independent given explicit per-replicate RNG streams.

## 2025-12-15 — Benchmark + profiling harness (offline, non-gated)

**Decision:** Track performance via an offline benchmark/profiling harness rather than CI runtime thresholds.

- Benchmark/profiling script: `scripts/benchmark.py`
  - writes `benchmark.json` (timing summaries across worker counts)
  - optional cProfile outputs (`profile_workers_*.pstats` and `.txt`)

CI policy:

- CI enforces **determinism and correctness** (including a bitwise identity test for `--workers 1` vs `--workers 2`).
- CI does **not** enforce hard runtime thresholds (CI hardware is too variable); performance is tracked via artefact
  runs and engineering logs.

**Rationale:** This provides practical guardrails (the harness stays runnable and results are recorded) without flaky
timing failures.

## 2025-12-16 — Public API contract versioning (`__api_version__`)

**Decision:** Treat the top-level `pypva` namespace as the stable public API surface and version it explicitly.

Implementation:

- Add `pypva.__api_version__ = 1` as the **public API contract version**.
- Define the supported library surface via `pypva.__all__` and enforce it with a CI test.
- Export the core types/exceptions/functions from the stable import path:
  - `ConfigError`, `PVAConfig`, `PVAResult`, `RunMetadata`
  - `load_config`, `validate_config`, `run`, `write_outputs`

Compatibility policy:

- Additive changes (new functions, new optional keyword parameters) are allowed in minor releases.
- Breaking changes require an explicit decision record + changelog note, and a version bump consistent with SemVer.

**Rationale:** At the current feature envelope size, accidental API drift is a major maintainability risk. An explicit
API contract with a failing test makes changes deliberate, reviewable, and auditable for a 1.0 stabilization line.

## 2025-12-16 — Config schema support window (v1..current)

**Decision:** For the 1.0 stabilization line, py-pva supports configuration schema versions **1 through the current
schema** (currently `10`) and will deterministically migrate older supported schemas forward.

Guarantees (within the supported window):

- deterministic migration (`pva migrate` output is reproducible),
- idempotence for already-current configs,
- explicit failure for configs declaring a schema newer than supported.

Implementation:

- Introduce `MIN_SUPPORTED_SCHEMA_VERSION` alongside `CURRENT_SCHEMA_VERSION`.
- Add migration fixtures + tests for every supported legacy schema version.

**Rationale:** Long-lived PVA studies often persist configs for years. A clear schema policy + test fixtures prevent
silent drift and makes future schema changes deliberate and reviewable.

## 2025-12-16 — Output contract versioning (`output_schema_version`)

**Decision:** Treat run output folders as a versioned data product, separate from the config schema.

Implementation:

- Add `output_schema_version` to `run_metadata.json` (via `RunMetadata`), starting at **v1**.
- Define a supported compatibility window for readers: **v0..v1**, where v0 is “legacy outputs” that predate explicit
  versioning.
- Make readers (`pva report`, `pva pdf`, `pva html`) robust to missing derived artefacts in v0 by regenerating tables
  and plots from core exports.

**Rationale:** Practitioners need to keep and re-report old run folders after upgrades. An explicit output contract
turns output folders into a stable interface suitable for GUIs and long-lived studies.

## 2025-12-16 — Stabilization modularization: thin public modules + internal impl

**Decision:** During 1.0 stabilization, keep stable import paths (`pypva.config`, `pypva.simulation`, `pypva.cli`) but
move the large implementations into clearly internal modules:

- `pypva._config_impl`
- `pypva._simulation_impl`
- `pypva._cli_impl`

The public modules become thin wrappers.

**Rationale:** This reduces the maintenance risk of “novel-sized” modules by clarifying boundaries:
public modules remain stable and small, while internal implementation can be refactored further without churn to
import paths or entrypoints (`pva` → `pypva.cli:main`).

## 2025-12-16 — Reproducibility policy: numeric artefacts vs plots (cross-platform)

**Decision:** Treat CSV/JSON/YAML outputs as the reproducibility contract, and treat plots/reports as derived
presentation artefacts.

Policy:

- Determinism is defined in terms of the **normalized config** (`config.normalized.yaml`) and base seed.
- For fixed config+seed, core *numeric* outputs from `pva run` are expected to be reproducible. CI enforces strict
  byte-identity for numeric outputs when plots are disabled (`--no-plots`).
- Plot outputs (PNG/PDF) are **not** required to be byte-identical across machines (fonts/backends/metadata). They must
  be regenerable from numeric exports and be visually/semantically consistent.
- Parallel execution (`--workers`) must not change numeric results; worker count is treated as an execution setting.

Implementation:

- Add a tiny cross-platform `pva run` smoke in CI (Linux/macOS/Windows) that verifies the CLI can run and writes the
  required artefacts, using sanity-range checks rather than strict float-string identity across OS wheels.

**Rationale:** Scientific reproducibility should be defined around audit-ready numeric artefacts. PNG/PDF bytes are not
a reliable contract across platforms, but the underlying tables/plots must remain reproducible and interpretable.

## 2025-12-16 — Plugins v1: density multipliers via Python entry points

**Decision:** Introduce a minimal plugin/extension mechanism for *density-dependence multiplier functions* using Python
entry points.

Interface:

- Plugins register callables under entry-point group: `pypva.density_multipliers`.
- Each plugin provides a function:
  - `fn(ratio: float, alpha: float, theta: float) -> float`
  - returns a finite multiplier in **[0, 1]** (enforced at runtime).
- Users reference the plugin by name via:
  - `model.population.density_dependence.kind: <entry-point-name>`

Policy:

- Built-in kinds remain validated strictly.
- Unknown kinds fail fast at config validation with a clear error.
- Plugin load failures are surfaced as configuration errors (no stack traces in the CLI).
- Security stance is explicit: plugins are arbitrary code execution; install only trusted plugins.

**Rationale:** This provides a concrete “platform” extension point without exploding the stable schema or forcing core
PRs for every new density function. Density multipliers are a contained interface and a common customization request.

## 2025-12-16 — Release engineering policy for 1.0 (changelog + version path)

**Decision:** Adopt a simple, auditable release process using PEP 440 pre-releases and a disciplined changelog layout.

Version policy:

- Development work may use `.devN` versions (e.g., `0.3.0.dev2`).
- Release candidates use `rcN` (e.g., `1.0.0rc1`).
- Final releases use plain SemVer versions (e.g., `1.0.0`).

Changelog policy:

- `CHANGELOG.md` keeps a rolling top `## Unreleased` section for *future* work.
- When cutting a release candidate or release, move the relevant bullets into a dated release section
  (`## <version> — YYYY-MM-DD`).

Tooling:

- Add `scripts/set_version.py` to bump `pyproject.toml` and `src/pypva/_version.py` together to avoid version skew.

**Rationale:** A 1.0 tag should be defensible with a clear audit trail: which version contained which changes, and an
easy-to-follow, low-drama release ceremony.

## 2025-12-18 — Desktop wrapper (WP-100): Tkinter spike built on output contract

**Decision:** Implement a minimal desktop runner/viewer using **Tkinter** (stdlib) and a non-UI runner function
(`pypva.desktop_runner.run_desktop_job`) that delegates to the existing library API + output contract.

Design choices:

- GUI uses Tkinter to avoid adding non-stdlib GUI dependencies.
- Progress is an **indeterminate** spinner (no simulation progress callbacks yet).
- The desktop workflow writes a standard run folder via `pypva.api.write_outputs`, then builds a static HTML report
  from the run folder (no special hooks, offline-first).
- Provide a separate console entrypoint `pva-desktop` so the main `pva` CLI remains terminal-oriented and stable.

**Rationale:** This keeps the desktop experience aligned with the same stable artefact contract used by the CLI and
future GUIs, while keeping dependency footprint low. Treating this as a spike makes limitations explicit (e.g., no rich
wizard yet), but establishes a usable “no-terminal” path for non-technical users.

## 2025-12-18 — Project files v1 (WP-101): strict YAML schema + predictable outputs

**Decision:** Introduce a GUI-friendly **project file** format (schema v1) with a strict, versioned YAML schema and a
single CLI entrypoint (`pva project …`) to run multi-scenario studies end-to-end.

Key design points:

- Project files have their own schema version: `project_schema_version` (currently v1).
- Parsing/validation is **strict**: unknown keys are rejected to prevent silent typos.
- Paths are resolved relative to the project file’s directory for portability.
- Project runs write a predictable output folder structure:
  - `scenarios/<id>/` contains standard run folders (same contract as `pva run`)
  - `compare/` contains a derived compare folder (same contract as `pva compare`)
  - `sweeps/<id>/` and `gsa/<id>/` are produced using the existing CLI output contracts.
- For portability (ZIP bundles, Windows), compare folders are built by **copying** scenario run folders rather than
  using symlinks.

Error policy:

- `ProjectConfigError` is treated as a user/config/schema problem (CLI exit code 2).
- `ProjectRunError` is treated as an execution/export/reporting failure (CLI exit code 3).

**Rationale:** A project file is an interface intended for GUIs and long-lived studies. Strict schemas and predictable
folder structures reduce user error, simplify GUI integration, and make it easier to share/review complete studies.

## 2025-12-18 — GIS ingestion spike (WP-102): ESRI ASCII grid → metapop config + project scaffold

**Decision:** Implement a minimal offline GIS ingestion helper based on **ESRI ASCII grids** (`.asc`) only, producing
patch-level summaries and a generated metapopulation config + project file.

Interface:

- CLI: `pva gis ascii --patch-id <patch.asc> --k <gen>:<k.asc>... --base-config <config.yaml> --out <dir>`
- Required inputs:
  - patch-id grid with positive integer patch ids (`> 0`)
  - at least one K grid, including generation 0 (`--k 0:<...>`)
  - a base *single-pop* config to copy vital rates and initial structure from

Core semantics:

- Patch ids are **positive integers only**; `0` and negative values are treated as background.
- Patch carrying capacity is aggregated as `K_patch(t) = sum(K_cell)` over all cells in that patch.
- Habitat dynamics are encoded as `patches[].habitat.updates[]` whenever K changes by generation.
  - If `K_patch(t) == 0`, the patch is disabled from that generation onward.
- Generated dispersal defaults to **no emigration + identity destination matrix** (safe baseline; not inferred).

**Rationale:** For an offline-first spike, ESRI ASCII grids are a simple, dependency-light way to prototype the GIS →
metapopulation pipeline. The primary value is establishing a repeatable contract and output structure; scientific
validation and richer GIS formats can be added later once this interface is proven useful.

## 2025-12-18 — 1.0 release line strategy + stability tiers (WP-200)

**Decision:** Adopt an explicit release-branch strategy for the 1.0 line and document “Stable vs Experimental” surface
area for practitioners.

Release strategy:

- `main` remains the development branch and should use PEP 440 `.devN` versions when not tagged/published.
- Create `release/1.0` as the stabilization + patch line for the 1.0 series.
- Cut release candidates (`v1.0.0rcN`) and final `v1.0.0` tags from `release/1.0`.
- After tagging `v1.0.0`, merge `release/1.0` back into `main` and bump `main` to the next dev line (typically
  `1.1.0.dev0`) to keep version semantics unambiguous.

Stability tiers:

- **Stable in 1.0:** the public library API in `docs/public_api.md`, core CLI workflows (`pva run/compare/sweep/gsa`
  plus report/pdf/html), config schema + migrations, and the output contract + readers.
- **Experimental in 1.0:** desktop/project/GIS spikes and “offline utilities” (`pva project`, `pva gis`, `pva fit`,
  `pva score`, `pva-desktop`).

Implementation policy:

- Experimental CLI commands are labeled as such in `pva --help`.
- Experimental features may change faster than the 1.0 compatibility promise; stable surfaces must not.

**Rationale:** The repository contains 1.0-grade engineering, but also contains post‑1.0 spikes on the same mainline.
Explicit release-line semantics and stability tiers prevent “compatibility bloodbaths,” keep practitioner expectations
aligned with what is tested/documented, and make it possible to cut a 1.0 RC without guesswork.

## 2025-12-18 — Cookbook v1 structure (WP-202)

**Decision:** Add a practitioner-facing cookbook section in the docs and keep its runnable configs under
`examples/cookbook/`, with a single script to regenerate canonical cookbook artefacts.

Design choices:

- Docs live under `docs/cookbook/` and are wired into MkDocs navigation.
- Cookbook configs live under `examples/cookbook/` (validated by CI alongside other examples).
- Canonical cookbook outputs are generated by `scripts/run_cookbook_v1.py` into `artefacts/cookbook_v1/` and include:
  - at least one `pva run` folder,
  - at least one `pva compare` folder,
  - a sweep folder,
  - a metapopulation run folder,
  - and both PDF + HTML report packs for a run and a compare folder.

**Rationale:** A cookbook is only useful if it is runnable, stable, and kept in sync with schema evolution. Keeping the
configs under `examples/` lets CI enforce drift prevention; keeping outputs as derived artefacts under `artefacts/`
supports PI review bundles and offline teaching without forcing every reader to re-run simulations.

## 2025-12-18 — Teaching pack v1 structure (WP-203)

**Decision:** Add an offline teaching pack section in the docs and keep its runnable lab configs under
`examples/teaching/`, with a single script to regenerate canonical teaching artefacts.

Design choices:

- Teaching docs live under `docs/teaching/` and are wired into MkDocs navigation.
- Teaching lab configs live under `examples/teaching/` (validated in CI alongside other examples).
- Canonical teaching outputs are generated by `scripts/run_teaching_pack_v1.py` into `artefacts/teaching/` and include:
  - Lab 1: deterministic vs stochastic (`pva compare`)
  - Lab 2: parameter sweep (`pva sweep`)
  - Lab 3: metapopulation dispersal (`pva compare`)
  - Lab 4: management actions + audit (`pva compare`)

**Rationale:** Teaching materials must be runnable offline, stable across schema evolution, and reproducible under fixed
seeds. Keeping configs under `examples/` lets CI catch drift; keeping pre-generated outputs under `artefacts/` supports
offline labs and PI review bundles without requiring students to run long simulations during class.

## 2025-12-18 — CLI diagnostics commands (`doctor` and `explain`) (WP-204)

**Decision:** Add two stable, offline-first diagnostics commands:

- `pva doctor` — prints dependency versions and compatibility windows (config schema + output schema) and can optionally
  inspect a config (`--config`) and an existing outputs folder (`--output-dir`).
- `pva explain <config.yaml>` — prints the key semantics implied by a config (time step unit, quasi-extinction
  thresholds/criterion, major stochasticity toggles, density dependence mode, and a summary of any action schedules).

**Rationale:** Most practitioner support load is “why did this happen?” and “is my environment compatible?”.
Giving users a single offline command to validate their environment and a single offline command to summarize config
semantics reduces confusion, prevents avoidable tracebacks, and makes runs more auditable (especially when configs are
shared by email or attached to reports).

## 2025-12-18 — Project output contract + resume semantics (WP-300)

**Decision:** Treat `pva project run` output folders as a **versioned data product** with an explicit
`project_output_schema_version`, and implement **caching/resume** for per-scenario run folders based on config hashes.

Contract:

- Project output folders include `project_metadata.json` with:
  - `project_output_schema_version` (project folder contract)
  - `output_schema_version` (the *nested* per-scenario run folder contract version)
  - `scenario_runs[]` with `reused` flags for auditability
- `pva doctor --output-dir <project_dir>` reports `project_output_schema_version` separately from run outputs.

Resume semantics (default):

- When re-running a project into an existing output folder, per-scenario run folders are **reused** when the expected
  `config_hash` matches.
- If a scenario config has **no explicit seed** and the user does not pass `pva project run --seed`, an existing run
  folder is treated as canonical and its recorded `base_seed` is reused on subsequent runs into the same output folder.

**Rationale:** Project files are intended for long-lived studies and future GUI workflows. Versioned output contracts
and deterministic resume behavior prevent accidental recomputation, reduce CPU burn, and make it possible to share a
single project folder with clear provenance and repeatability.

## 2025-12-18 — Progress/events streaming interface (WP-301)

**Decision:** Introduce a small, stable **progress event** interface (`ProgressEvent` + `ProgressCallback`) and plumb it
through the simulation runner and key front-ends (CLI, desktop spike, project runner).

Design:

- New module: `src/pypva/progress.py`
  - `ProgressEvent` is a small structured record (kind + optional counts + optional scenario id).
  - `ProgressCallback` is a callable receiving `ProgressEvent` objects.
- Simulation: `pypva.simulation.run_simulation(..., progress=...)` emits:
  - `simulation_start`
  - `simulation_replicate_done` (replicate-level only; deterministic points)
  - `simulation_done`
- CLI: `--progress` prints throttled progress to stderr (opt-in; default remains quiet).
- Desktop spike: switches from indeterminate spinner to a determinate progress bar driven by events.
- Project runner: emits `project_scenario_start/done` and forwards simulation events with a scenario label.

**Rationale:** Long runs fail practitioner UX when users can’t tell whether the tool is progressing. A structured event
stream provides a single integration point for CLI, GUIs, and future “project” workflows while preserving determinism
and keeping the core simulation logic unit-testable.

## 2025-12-18 — GIS K aggregation modes + alignment checks (WP-303)

**Decision:** In `pva gis ascii`, make the raster-to-patch carrying-capacity semantics explicit and verifiable by:

- adding an explicit `--k-aggregation {sum,mean,area_weighted}` mode, and
- enforcing strict grid alignment checks to avoid silent misalignment.

Semantics:

- `sum` → `sum_over_cells`: `K_patch = round(sum(K_cell))`
  - Interprets grid values as “individuals per cell” (default).
- `mean` → `mean_over_cells`: `K_patch = round(mean(K_cell))`
  - Interprets grid values as a patch-level K repeated across cells, or a deliberate “ignore patch area” choice.
- `area_weighted` → `area_weighted_sum`: `K_patch = round(sum(K_cell * cell_area))`, where `cell_area = cellsize^2`
  - Interprets grid values as a density per unit area.

Validation:

- All K grids must match the patch-id grid on `nrows/ncols`, `cellsize`, origin type
  (`xllcorner/yllcorner` vs `xllcenter/yllcenter`), and origin coordinates (`xll`, `yll`).
- K values must be finite and non-negative in habitat cells.
- The chosen mode is recorded in `gis_metadata.json` under `assumptions.k_aggregation`.

**Rationale:** GIS ingestion is easy to misuse if aggregation assumptions are implicit. Making aggregation explicit,
recorded, and guarded by alignment checks improves scientific interpretability and prevents “looks fine but wrong” runs.

## 2025-12-18 — Desktop packaging via PyInstaller (WP-302)

**Decision:** Implement experimental “download-and-run” desktop bundles using **PyInstaller**, with build tooling and CI
artefacts, while keeping the core library installable without desktop tooling.

Design choices:

- Desktop build tooling is isolated under a separate dependency group:
  - `dependency-groups.desktop` includes `pyinstaller` and `pyinstaller-hooks-contrib`.
- Build outputs are produced by a single cross-platform script:
  - `scripts/build_desktop_bundle.py` builds both:
    - `pva` (CLI; console)
    - `pva-desktop` (Tk UI; windowed)
  - The script writes a zip bundle and a `bundle_metadata.json` for auditability.
- CI uses a dedicated workflow:
  - `.github/workflows/desktop-build.yml` runs on `workflow_dispatch` and on tag pushes (`v*`), and uploads artefacts.
  - The main CI quality gates remain fast and unchanged; desktop packaging is not required for every PR.

**Rationale:** For adoption by students and practitioners, “no Python install required” is a major UX improvement.
PyInstaller is the fastest path to produce distributable binaries while we continue to iterate on UX. Keeping the
desktop build dependencies and CI workflow separate prevents desktop packaging concerns from destabilizing the core
library/test gates.

## 2025-12-18 — Expand plugin categories (actions + catastrophes) (WP-304)

**Decision:** Expand the plugin/entry-point system beyond density multipliers to support:

- management action plugins (`model.actions[].kind`)
- catastrophe type plugins (`model.catastrophe.events[].kind`)

Entry-point groups (stable names):

- `pypva.density_multipliers` (existing)
- `pypva.management_actions` (new)
- `pypva.catastrophe_types` (new)

Config schema change:

- Bump config schema to **v11**.
- Add optional fields:
  - `model.actions[].params` (plugin actions only)
  - `model.catastrophe.events[].kind` (default `standard`) and `.params` (plugin catastrophes only)

Determinism contract:

- Plugins must be deterministic given the provided inputs.
- Any randomness must use the **provided** `numpy.random.Generator` (no global RNG, no hidden seeding).
- Catastrophe type plugins are called **at event start** and return a `CatastropheEffect`; the sampled effect is held
  constant over the event’s configured duration.

Safety/clarity guardrails:

- Plugin action kinds must not shadow built-ins (`harvest`, `supplementation`, `translocation`) to avoid ambiguous
  semantics.
- Plugin action outputs are normalized into the existing `interventions_applied.csv` schema (extra detail goes in
  `note`).

**Rationale:** The core toolchain is now feature-complete enough that long-run progress depends on extension points.
Entry points provide a controlled, auditable mechanism for adding bespoke interventions and catastrophe dynamics
without destabilizing the core engine or its reproducibility guarantees.

## 2025-12-18 — Add Linux desktop bundle builds in CI (WP-302 follow-up)

**Decision:** Extend the desktop packaging workflow (`.github/workflows/desktop-build.yml`) to build and upload a Linux
desktop bundle in addition to Windows and macOS.

Implementation choices:

- CI runner: `ubuntu-22.04` (matrix build alongside `windows-latest` and `macos-latest`)
- Linux build deps: install `python3-tk` and `patchelf` via `apt-get` before running PyInstaller
- Artefact format: **ZIP** containing onedir bundles (portable folder), same as other platforms

**Rationale:** Practitioners on Linux should have an “unzip-and-run” option even before we decide on distro-native
installer formats (AppImage / `.deb` / `.rpm`). Keeping this as a separate workflow avoids slowing core CI.

## 2026-05-29 — Python 3.14 active development baseline (WP-305)

**Decision:** Move the active py-pva development and local validation baseline from Python 3.12 to **Python 3.14**.

Implementation choices:

- `pyproject.toml` now declares `requires-python = ">=3.14"`, Python 3.14 classifiers, Ruff `py314`, and mypy
  `python_version = "3.14"`.
- `.python-version` pins local `uv` workflows to 3.14.
- CI and desktop bundle workflows request Python 3.14.
- `bootstrap_env.sh` uses `uv sync --frozen --dev --group desktop --python 3.14` so a fresh Mac mini checkout gets the
  CLI, quality gates, docs tooling, and local desktop packaging tooling together.

**Rationale:** The project is still in an active R&D phase, and Barry's Mac mini already has Homebrew Python 3.14 and a
modern `uv` toolchain. Using 3.14 as the single local bedrock reduces stale-version drift, catches forward-compatibility
issues early, and matches the intended Mac mini development environment.
