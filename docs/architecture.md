# Architecture

## Overview

py-pva is a library-first PVA engine with a CLI wrapper. The core design goal is: **validated simulation outputs from a structured, reproducible configuration**, suitable for later wrapping in a desktop UI.

At a high level:

* **Config** (YAML) → validated **Config object**
* Config → **Simulation runner** → **Result object**
* Result → **Exporters** (CSV/JSON) + **Reports** (plots)
* CLI orchestrates config loading, running, exporting, and reporting

## Proposed package layout (target)

* `pypva/`

  * `config.py` — config schema, defaults, validation, YAML IO
  * `model/`

    * `vital_rates.py` — survival/fertility parameterization + noise application
    * `population.py` — population state update logic
    * `catastrophe.py` — catastrophe models (extensible)
    * `density.py` — density dependence / carrying capacity options (extensible)
  * `simulation.py` — replicate execution, seed schedule, result object
  * `result.py` — result types + metadata + summaries (no plotting)
  * `reporting.py` — plotting and human-facing summaries (optional dependencies allowed)
  * `io/`

    * `export.py` — write outputs to disk with stable filenames
  * `cli.py` — CLI entrypoint (subcommands: run/init/validate)
* `tests/` — unit + integration + domain sanity tests
* `docs/` — product/architecture/roadmap/workflow/release docs

## Core interfaces

### Config

A single configuration object (e.g., `PVAConfig`) should capture:

* model parameters:

  * age classes, initial population (female/male arrays)
  * survival and fertility arrays
  * sex ratio at birth
  * reproduction age
  * density dependence parameters
  * catastrophe parameters
* simulation parameters:

  * number of time steps
  * number of replicates
  * quasi-extinction threshold
  * stochasticity toggles
  * seed
* output parameters:

  * output directory behavior
  * plot options
  * export formats

Config must:

* validate lengths and ranges,
* provide defaults,
* produce clear error messages,
* round-trip to YAML in a stable normalized form.

### RNG and determinism

* The simulation runner should use an explicit `numpy.random.Generator`.
* Determinism strategy:

  * derive per-replicate seeds from the run seed using a stable schedule,
  * avoid using global `np.random.seed` as the primary mechanism,
  * ensure identical results on repeated runs with same seed/config.

### Simulation results

A `Result` object should include:

* trajectories (prefer a stable internal representation; export to CSV/Parquet as needed)
* quasi-extinction time per replicate (or `inf` if not quasi-extinct)
* computed summary statistics
* metadata:

  * package version,
  * config hash,
  * seed schedule,
  * runtime environment info.

## Output artefacts (standard)

A CLI `run` should generate a directory containing:

* `config.normalized.yaml`
* `run_metadata.json`
* `summary.json`
* `trajectories.csv` (or a documented alternative)
* `plots/trajectories.png`
* `plots/extinction_hist.png`

## Extension points (post-MVP)

The architecture should make it straightforward to add:

* alternative density dependence models,
* alternative catastrophe models,
* parameter uncertainty sampling,
* multi-scenario runs and comparative reports,
* (later) metapopulation structure.
