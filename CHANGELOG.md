# Changelog

All notable changes to **py-pva** will be documented in this file.

This project follows semantic versioning in spirit (pre-1.0 releases may include
breaking changes as the API stabilizes).

## Unreleased

This section is a rolling “next release” buffer.

Add entries here as changes land on `main`. When cutting a release candidate or release, move the relevant bullets into
the dated release section.

### Added

- Add a browser trial (`web/`) that runs the Woodhen scenarios in the page through Pyodide and draws trajectories live.
  `simulation_replicate_done` progress events now carry `totals` and `quasi_extinct`.
- Add strict, content-addressed study bundles with verified fork lineage and a
  provisional five-scenario Woodhen reference translation.
- Add an optional localhost-only Woodhen browser workbench for the bounded
  reproduce, one-field fork, run, and matched comparison journey.
- Add `pypva.expected_growth_rate(config)`, the average yearly growth multiplier without crowding, chance or threats.
- Add optional `birth_timing`, `mating_system` and `carrying_capacity_classes` population settings, class-specific
  `lethal_equivalents_survival`, and `purging_coefficient` (config schema v12). Defaults keep existing results.

### Changed

- **Results change:** replicates now carry on after crossing the quasi-extinction threshold, so rescue actions below it
  take effect. Trajectories and abundance summaries change wherever the threshold is above zero; the first crossing
  still sets the risk. `risk_by_generation.csv` gains `fraction_ever_at_or_below_threshold`, which risk plots now use, and
  `summary.json` gains `quasi_extinct_recovered_by_end`.
- Mistyped settings now give a message naming the setting and the value. Fractions where a whole number is needed, and
  text where true or false is needed, are refused; they used to be converted silently.
- JSON result files write `null` where they used to write `NaN`.
- Move the active development/runtime baseline from Python 3.12 to Python 3.14, including package metadata, CI,
  bootstrap instructions, and local desktop build tooling.
- Share one replicate engine between serial and parallel simulation, isolate
  legacy config migrations, and route CLI/project analytical workflows through
  common library services.

### Fixed

- **Results change:** trimming to carrying capacity could add animals to a small class. It now only removes them, with
  every animal equally likely to go.
- Correct the Woodhen study so that it follows rPVA. The first revision halved recruitment and applied the summed
  inbreeding load to each of three classes, which drove captive breeding plus pig control extinct in every replicate.

## 1.0.0 — 2025-12-18

This is the **first stable 1.0 release** for py-pva.

It includes everything in `1.0.0rc1` plus onboarding/defensibility polish (cookbook + teaching pack, diagnostics
commands, and citation guidance).

### Stable vs experimental (scope)

Stable in 1.0:

- Public library API as documented in `docs/public_api.md`
- Core CLI workflows:
  - simulation and analysis: `pva run/compare/sweep/gsa`
  - reporting: `pva report/pdf/html`
  - diagnostics: `pva doctor` and `pva explain`
- Versioned config schema + migrations (`schema_version`)
- Versioned output contract + backwards-compatible readers (`output_schema_version`)

Experimental in 1.0 (included, but not part of the 1.0 compatibility promise yet):

- `pva-desktop` (desktop runner/viewer)
- `pva project` (multi-scenario project files)
- `pva gis` (offline GIS ingestion spike)
- `pva fit` / `pva score` (offline utilities)

### Added (since 1.0.0rc1)

- Practitioner onboarding docs:
  - `docs/cookbook/` (vignettes) with runnable configs under `examples/cookbook/`
  - `docs/teaching/` (offline labs) with runnable configs under `examples/teaching/`
- Diagnostics UX:
  - `pva doctor` (dependency + compatibility checks)
  - `pva explain` (plain-language config semantics summary)
- Citation surface:
  - `CITATION.cff` and `docs/citing.md`

## 1.0.0rc1 — 2025-12-18

This is the **first 1.0 release candidate** for py-pva.

### Stable vs experimental (scope)

Stable in 1.0:

- Public library API as documented in `docs/public_api.md`
- Core CLI workflows: `pva run/compare/sweep/gsa` and `pva report/pdf/html`
- Versioned config schema + migrations (`schema_version`)
- Versioned output contract + backwards-compatible readers (`output_schema_version`)

Experimental in 1.0 (included, but not part of the 1.0 compatibility promise yet):

- `pva-desktop` (desktop runner/viewer)
- `pva project` (multi-scenario project files)
- `pva gis` (offline GIS ingestion spike)
- `pva fit` / `pva score` (offline utilities)

### Added

- New CLI workflow `pva sweep` for one-parameter grid sweeps, producing:
  - per-point outputs under `points/`
  - `sweep_summary.csv` + `.json`
  - a plot of quasi-extinction probability vs swept parameter (numeric sweeps)
- Observation error support (`observation.*`, schema v10) producing standardized `observed_*.csv` outputs plus an
  observed-vs-true plot (`plots/observed_vs_true.png`).
- New CLI command `pva score` to compare run outputs to an observed total-count time series (RMSE/MAE + merged table).
- New CLI command `pva fit`:
  - `pva fit life-table` derives age-structured vital rates from a minimal `lx`/`mx` life table.
  - `pva fit mark-recapture` estimates constant-parameter CJS values (`phi`, `p`) from a wide-format capture history CSV.
- Management actions framework (`model.actions`) with standardized intervention logging:
  - scheduled and trigger-based actions
  - action types: harvest, supplementation, translocation/reintroduction
  - `interventions_applied.csv` (event log)
- Optional genetics proxy module (`model.genetics`, schema v9) with standardized outputs:
  - `genetics_trajectories.csv` / `genetics_by_generation.csv` (and metapop patch variants)
  - genetics plots (`plots/genetics_over_time.png`, `plots/patch_genetics_over_time.png`)
  - optional inbreeding depression and genetic rescue via introductions/translocations
- New CLI command `pva migrate` to rewrite legacy/current configs into the current schema (adds `schema_version`).
- Optional parameter uncertainty (`uncertainty.*`) sampled once per replicate, distinct from environmental noise.
- `pva compare` fair-comparison default (common random numbers) with deterministic seed derivation and `--independent-seeds`.
- Validation pack additions: deterministic toy matrix equivalence and additional edge-case tests.

### Changed

- Config schema now includes an `uncertainty` section (defaults to disabled).
- Config schema now supports top-level `schema_version` for explicit, auditable migrations.
- Config schema v7 introduces:
  - `simulation.quasi_extinction` (structured thresholds + criterion)
  - `simulation.time_step_unit` / `simulation.time_step_length` (labelling metadata)
  - `model.actions` (management actions)
- `risk_by_generation.csv` is now computed against the configured quasi-extinction definition and includes
  `quasi_extinction_*` columns for auditability.

## 0.2.0 — 2025-12-14 (internal milestone)

### Added

- New decision-ready run artefact: `risk_by_generation.csv` (risk over time + distribution summaries).
- Scenario comparison workflow: `pva compare ... --out comparison/` producing:
  - per-scenario output subfolders under `scenarios/`
  - `comparison_summary.csv` and `comparison_summary.json`
  - `plots/risk_over_time.png`
- Alternative carrying-capacity mode: `model.population.density_dependence: births_cap` (birth-limited density dependence).

### Changed

- Config schema now includes `model.population.density_dependence` (default `posthoc_cap`).

## 0.1.0 — 2025-12-14 (release candidate)

### Added

- Packaged distribution (`pyproject.toml`) with `src/` layout and import package `pypva`.
- Practitioner CLI `pva` with subcommands:
  - `pva init` (write a template config)
  - `pva validate` (validate a config)
  - `pva run` (run a simulation and write standardized outputs)
- Standardized run output folder:
  - `config.normalized.yaml`, `run_metadata.json`, `summary.json`, `trajectories.csv`, `plots/*.png`
- Deterministic reproducibility controls:
  - explicit `numpy.random.Generator` usage
  - per-replicate seed schedule recorded in `run_metadata.json`
- CI quality gates (format/lint/type/tests/build/docs) via GitHub Actions.
- MkDocs documentation site, including a config reference and interpretation guide.

### Changed

- Stopping condition and reported metrics are now labeled as **quasi-extinction** (threshold `q_threshold`)
  to avoid implying biological extinction unless `q_threshold == 0`.

### Fixed

- `pva run --seed ...` now consistently writes the resolved config (including the actual seed used) and
  avoids config-hash mismatches during export.
- Carrying capacity enforcement is a strict bound (`total <= K`) even in stochastic mode.
