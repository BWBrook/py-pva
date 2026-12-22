# Architecture

## Overview

py-pva is a library-first PVA engine with a CLI wrapper. The core design goal is:
**validated simulation outputs from a structured, reproducible configuration**, suitable for later wrapping in a
desktop UI.

At a high level:

* **Config** (YAML) → validated **Config object**
* Config → **Simulation runner** → **Result object**
* Result → **Exporters** (CSV/JSON) + **Reports** (plots)
* CLI orchestrates config loading, running, exporting, and reporting

## Package layout (current)

* `pypva/`

  * `api.py` — library entrypoints (`load_config`, `run`, `write_outputs`)
  * `cli.py` — `pva` CLI public module (thin wrapper)
  * `_cli_impl.py` — CLI implementation (argparse + command handlers)
  * `config.py` — config public module (thin wrapper)
  * `_config_impl.py` — config implementation: current-schema dataclasses, defaults, validation, and YAML IO
  * `_config_migrations.py` — frozen adapter for flat legacy configs and v1–v12 schema inference/migration
  * `config_path.py` — safe dotted-path updates (sweep/gsa)
  * `result.py` — `PVAResult` types + run metadata (no I/O)
  * `simulation.py` — simulation public module (thin wrapper)
  * `_simulation_impl.py` — simulation runner implementation (single-pop and metapop), seed schedule, actions, parallel
  * `metrics.py` — risk/summary tables exported by CLI workflows
  * `reporting.py` — plotting and report generation (PNG outputs)
  * `quasi_extinction.py` — quasi-extinction criterion helpers (used consistently across outputs)
  * `uncertainty.py` — parameter uncertainty (epistemic) sampling, separate from process noise
  * `gsa.py` — global sensitivity analysis workflow helpers (LHS + PRCC)
  * `actions.py` — management actions framework (harvest/supplementation/translocation)
  * `output_contract.py` — versioned output-folder contract (separate from config schema)
  * `io/` — reading/writing standard run folders

  * `model/`

    * `vital_rates.py` — survival/fertility parameterization + noise application (incl. correlations where supported)
    * `population.py` — population state update logic (age + stage via unified transition operator)
    * `catastrophe.py` — catastrophe models
    * `sampling.py` — deterministic sampling helpers (binomial/multinomial/hypergeometric-like)

* `tests/` — unit + integration + domain sanity tests
* `docs/` — product/architecture/roadmap/workflow/release docs

## Product boundary (2026-08-03)

The stable core is intentionally compact and evolves around the documented
library API, the `pva run`, `pva compare`, `pva sweep`, and `pva gsa` workflows,
and the standard output, reader, and report consumers.  The current schema
(v12) is the canonical configuration surface; historical v1–v12 inputs are
handled by the isolated `_config_migrations.py` adapter so migration concerns
do not become simulation-engine dependencies.

The experimental annex contains `pva project`, `pva gis`, `pva fit`, `pva
score`, and `pva-desktop`.  These utilities may change as their contracts
converge and remain downstream of the stable core rather than dependencies of
the simulation engine.

## Core interfaces

### Config

A single configuration object (`PVAConfig`) captures:

* model parameters:

  * structure kind: age (Leslie-like) or stage (Lefkovitch-like)
  * initial population (female/male by class)
  * survival + transition operator and fertility (sex-specific)
  * carrying capacity (single-pop) or per-patch `K` (metapop)
  * catastrophes and density dependence mode
  * dispersal/recolonization for metapopulation runs
  * optional management actions (`model.actions`)
* simulation parameters:

  * number of time steps
  * number of replicates
  * quasi-extinction definition (structured thresholds + criterion)
  * stochasticity toggles
  * seed
  * output labelling metadata (`time_step_unit`, `time_step_length`; labels only)
* output parameters:

  * plot options and export options

Config must:

* validate lengths and ranges,
* provide defaults,
* produce clear error messages,
* round-trip to YAML in a stable normalized form.

Schema evolution:

* Config files may include a top-level `schema_version`.
* The CLI supports migration (`pva migrate`) to rewrite configs into the current schema.

### RNG and determinism

* The simulation runner should use an explicit `numpy.random.Generator`.
* Determinism strategy:

  * derive per-replicate seeds from the run seed using a stable schedule,
  * avoid using global `np.random.seed` as the primary mechanism,
  * ensure identical results on repeated runs with same seed/config.

When parameter uncertainty (epistemic uncertainty) is enabled, the engine uses a *separate derived RNG stream* per
replicate so that process-noise draws stay aligned under common-random-number comparisons.

## Simulation stepping order (high level)

py-pva is discrete-time. Internally these are **time steps** `t = 0..T`; outputs label them using
`simulation.time_step_unit` (default: “years”).

### Single population

For each replicate:

1. Initialize population state at `t=0`.
2. Apply management actions scheduled/triggered at the start of the time step.
3. Apply demography:
   - survival + transition
   - births
   - catastrophes / environmental effects (when enabled)
4. Enforce carrying capacity / density dependence (final safeguard: `total ≤ K` when `K` is set).
5. Record state and quasi-extinction status for exports/metrics.

### Metapopulation

Metapopulation runs apply the same principles per patch, with:

1. Habitat dynamics applied first (time-varying `K`, patch enable/disable schedules).
2. Management actions applied (can target a subset of patches).
3. Within-patch demography and catastrophes.
4. Carrying capacity enforcement per patch.
5. Dispersal and recolonization among patches (if configured).

This order is documented because it materially affects the interpretation of management interventions and habitat
change.

### Simulation results

A `Result` object should include:

* trajectories (prefer a stable internal representation; export to CSV/Parquet as needed)
* quasi-extinction time per replicate (or `inf` if never reached)
* computed summary statistics
* metadata:

  * package version,
  * config hash,
  * seed schedule,
  * runtime environment info.
* (when actions are configured) an interventions/event log

## Output artefacts (standard)

A CLI `pva run` generates a directory containing:

* `config.normalized.yaml`
* `run_metadata.json`
* `summary.json`
* `trajectories.csv`
* `risk_by_generation.csv`
* `plots/*.png` (including trajectories, risk-over-time, and time-to-event distribution)

If `model.actions` is configured, the run folder additionally includes:

* `interventions_applied.csv`

Metapopulation runs additionally export:

* `patch_trajectories.csv`
* `patch_risk_by_generation.csv`
* `occupancy_by_generation.csv`
* `patch_colonization_events.csv`

Analysis workflows produce single “report folders” with standardized tables and plots:

* `pva compare` → `compare_metadata.json`, `comparison_summary.csv/.json`, comparative plots, plus per-scenario run
  folders under `scenarios/`.
* `pva sweep` → `sweep_summary.csv/.json`, sweep plots, plus per-point run folders under `points/`.
* `pva gsa` → sensitivity tables/plots plus sampling metadata.

## Extension points (planned / ongoing)

The architecture should make it straightforward to add:

* additional density dependence functions and their documentation/validation,
* additional catastrophe types (duration, correlation, multiple severities),
* management actions beyond harvest/supplementation/translocation,
* optional genetics modules (off by default),
* richer reporting bundles (PDF/HTML) while staying offline-first.
