# py-pva — Product Brief

## Vision

Build an open-source, offline-first Population Viability Analysis (PVA) tool that enables conservation practitioners to
run **quasi-extinction risk screening** and intervention/scenario comparisons without needing to write code. The focus
is a library-first core with a friendly CLI and reproducible, auditable output folders. A point-and-click desktop
interface is a longer-term goal.

## Target users

* Conservation scientists and ecologists
* Students learning PVA concepts
* Practitioners/managers doing rapid extinction-risk screening and scenario comparison

## Platforms

* Primary: pip-installable Python package + CLI (offline-capable).
* Later: desktop wrapper for Windows/macOS (not required for early releases).

## Constraints

* Offline-first (no runtime network dependency)
* Deterministic/reproducible runs (seeded RNG; results include metadata)
* Strong tests and validation-oriented workflow
* Clear documentation written for non-technical users
* No sudo/system-level requirements

## Non-goals (near-term)

* Do not attempt to replicate the full feature set of Vortex/RAMAS immediately.
* Do not build the desktop GUI until the core workflow and outputs are stable.
* Do not add complex genetics/inbreeding modules until the core engine and config workflow are stable.

## What py-pva ships today (current baseline)

Core simulation capabilities:

* Discrete-time, two-sex matrix model with:
  - age structure (Leslie-like) and stage structure (Lefkovitch-like)
  - optional demographic and environmental stochasticity (seeded)
  - catastrophes (including correlated / regional events for metapopulation runs)
  - density dependence / carrying capacity with strict `total ≤ K` safeguards
* Metapopulation support:
  - patches with patch-specific `K`
  - dispersal and recolonization
  - habitat dynamics (time-varying `K`, patch enable/disable schedules)
* Quasi-extinction as a first-class, correctly named event:
  - structured thresholds (total and optional sex-specific)
  - configurable criterion (`any`/`all`)

Practitioner workflows (CLI):

* `pva run`: run a scenario and write a standardized output folder (CSV/JSON/YAML + plots)
* `pva compare`: variance-reduced scenario comparison (common random numbers by default)
* `pva sweep`: 1D parameter sweep report folder
* `pva gsa`: global sensitivity analysis (Latin hypercube + PRCC)
* `pva report`: regenerate plots from an existing run folder (no re-simulation)
* `pva migrate`: rewrite older configs into the current schema

Management actions (interventions):

* Ordered `model.actions` list with scheduled and trigger-based actions
* Harvest, supplementation, and translocation/reintroduction
* Exported audit log: `interventions_applied.csv`

Standardized run artefacts:

* Machine-readable: `summary.json`, `risk_by_generation.csv`, `trajectories.csv`, plus metapop-specific exports
* Auditability: `config.normalized.yaml`, `run_metadata.json` (includes config hash and seed schedule)
* Visuals: `plots/*.png` for quick interpretation and sharing

## Success metrics (pragmatic)

* A novice can run the example config and interpret the summary without developer help.
* The tool produces a complete output folder with metadata and plots.
* Determinism: repeated runs with the same seed match exactly.
* CI prevents regressions.

## Roadmap framing

The roadmap is intentionally incremental and quality-gated. See `docs/roadmap.md` for the current Priority Queue and
acceptance criteria for each work package.

## Stakeholders

* Human maintainer: vision, prioritization, releases
* Codex CLI agent: implementation, tests, docs, build artefacts
* PI (this harness): architecture, scope control, quality gates
