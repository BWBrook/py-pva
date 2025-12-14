# Roadmap

This roadmap is organized into milestones: MVP → Beta → 1.0.
Each milestone includes scope, success criteria, and explicit stop conditions.

## Milestone: MVP (0.1.0) — Installable, reproducible core + CLI

**Status:** complete as an internal milestone (0.1.0 release candidate).

### Scope

* Convert the current simulator into a standard Python package with a stable minimal API.
* Provide a practitioner-friendly CLI for YAML-driven runs.
* Standardize outputs and embed reproducibility metadata.
* Establish CI quality gates (lint/type/test/build/docs).

### Key outcomes

* `pip install .` produces an importable package and `pva` CLI.
* `pva run config.yaml --out results/` produces a complete output folder.
* Same config+seed reproduces identical results.
* Docs cover quickstart + config reference + interpretation basics.

### Work items (outcome-oriented)

* Packaging + naming:

  * introduce `pyproject.toml`, `src/` layout, and a real package name (`pypva`)
  * add a console script entrypoint `pva`
* Config schema and validation:

  * define a validated config object with YAML IO
  * add `pva init` and `pva validate`
* Reproducible simulation:

  * switch to explicit RNG handling with stable per-replicate seed schedule
  * stamp run metadata (version, config hash, seeds, env)
* Output and reporting:

  * export summary + trajectories to stable files
  * generate basic plots into `plots/`
* Quality gates:

  * ruff + mypy + pytest wired locally and in CI
  * wheel/sdist build in CI
  * docs build in CI
* Documentation:

  * README quickstart aligned with actual CLI
  * minimal docs site with config reference and interpretation notes
* Repo hygiene:

  * remove committed caches; ensure `.gitignore` does not block harness files

### Concrete MVP task breakdown (engineer-facing)

These are the concrete tasks to complete MVP, written so they can be checked off and verified with artefacts.

**Packaging / installability**

- [x] Add `pyproject.toml` (PEP 517 build) with:
  - [x] distribution name `py-pva`
  - [x] import package `pypva` under `src/`
  - [x] console script entrypoint `pva`
- [x] Move current modules from `src/*.py` to `src/pypva/` and update imports/tests.
- [x] Add versioning strategy (initial: fixed version in `pypva/__init__.py` + pyproject) and document any policy in `docs/decisions.md`.

**Config**

- [x] Implement a validated config object (dataclasses) with YAML IO:
  - [x] `pva init` writes a template config
  - [x] `pva validate` validates config and exits non-zero on error
  - [x] `pva run` loads config, runs simulation, writes outputs
- [x] Keep `example_params.yaml` as the canonical example config (may evolve schema; CLI must support it).

**Reproducibility**

- [x] Replace global `np.random.*` usage with explicit `numpy.random.Generator` threading.
- [x] Implement a stable per-replicate seed schedule (derived from a single run seed).
- [x] Stamp run metadata in outputs:
  - [x] package version
  - [x] config hash (normalized serialization)
  - [x] seed schedule
  - [x] python + platform version

**Outputs (standard folder layout)**

- [x] `pva run` produces an output directory containing:
  - [x] `config.normalized.yaml`
  - [x] `run_metadata.json`
  - [x] `summary.json`
  - [x] `trajectories.csv`
  - [x] `risk_by_generation.csv`
  - [x] `plots/trajectories.png`
  - [x] `plots/extinction_hist.png`

**Tests**

- [x] Preserve/port existing deterministic limiting-case tests under the new package layout.
- [x] Add invariants tests:
  - [x] non-negativity (no negative counts)
  - [x] no NaNs/Infs in exported numeric outputs
- [x] Add a reproducibility test: same config+seed → identical outputs.
- [x] Add CLI smoke/integration tests covering `init`, `validate`, `run` and verifying output artefacts exist.

**Quality gates / CI**

- [x] Wire ruff format + lint, mypy, pytest locally and in CI (Python 3.12).
- [x] Add package build step in CI (wheel + sdist).
- [x] Add docs build step in CI (MkDocs).

**Docs**

- [x] Add MkDocs site config (`mkdocs.yml`) using existing docs markdown as pages.
- [x] Update README quickstart to use installed CLI (`pva ...`) rather than `python main.py`.

### Success criteria

* Clean install from source works.
* CLI supports init/validate/run.
* CI green on Python 3.12.
* One canonical example run is documented and produces expected artefacts.

### Release hardening (before tagging/publishing 0.1.0)

These items are required before calling `0.1.0` “release quality” (beyond “internal MVP complete”):

- [x] Fix `pva run --seed` so the resolved config (with actual seed) is exported and hash-consistent.
- [x] Use **quasi-extinction** terminology in user-facing outputs (summary keys, CLI output, plot labels, docs).
- [x] Harden CLI error handling (non-empty output dir, export failures) with short actionable messages and stable exit codes.
- [x] Add `CHANGELOG.md` and a practitioner “Interpretation guide” page; ensure both are in the docs site.

### Stop conditions (done means)

* All MVP commands work and are tested.
* A release checklist exists and can be executed for v0.1.0.
* Artefact Review Cycle completed for the canonical example.

## Milestone: Beta foundation (0.2.x) — Scenario workflows + decision-ready summaries

**Status:** complete as an internal milestone (0.2.0 baseline).

### Scope

* Add scenario management and comparative reporting (`pva compare`).
* Export decision-ready risk-over-time summaries (`risk_by_generation.csv`).
* Add at least one additional density dependence option beyond post-hoc thinning.

### Success criteria

* `pva run ...` produces `risk_by_generation.csv` and it is documented and tested.
* Users can run multiple scenarios in one command and get a comparative report folder:
  - per-scenario standardized outputs
  - a combined comparison summary table (CSV + JSON)
  - at least one comparative plot (risk over time curves)
* At least one alternative carrying-capacity mode exists and is documented + tested.

### Stop conditions

* `pva compare` exists and is covered by integration tests.
* Comparative report artefacts are standardized and documented.
* Artefact Review Cycle includes a ≥2-scenario comparison run with interpretation notes.

## Milestone: Beta value jump (0.3.x) — Sweeps + uncertainty + fair comparisons + validation

### Scope

* Add a practitioner-facing parameter sweep workflow producing a single report folder (`pva sweep`).
* Add optional parameter uncertainty (epistemic) distinct from environmental stochasticity (process).
* Make fair comparisons the default for `pva compare` (common random numbers).
* Add a validation pack for scientific credibility (toy deterministic equivalence + edge cases).

### Success criteria

* `pva sweep` exists, is documented, and produces:
  - `sweep_summary.csv` + `.json`
  - at least one plot showing risk metric vs swept parameter
* Parameter uncertainty is configurable, documented, and reflected in outputs/config hashes.
* `pva compare` uses common random numbers by default and records the chosen seed strategy.
* Tests include:
  - deterministic matrix projection equivalence for a toy model
  - additional edge-case sanity tests

### Stop conditions

* CI gates are green.
* Artefact Review Cycle completed with:
  - a canonical sweep run folder under `artefacts/`
  - a canonical uncertainty-enabled run folder under `artefacts/`
  - a compare run demonstrating fair seeding behavior under `artefacts/`
* Interpretation notes recorded in `docs/log/`.

## Milestone: 1.0 (1.0.0) — Stable API and extension-ready core

### Scope

* Freeze public API and config schema with versioning/migrations as needed.
* Improve cross-platform robustness and packaging maturity.
* Formalize extension points for future model modules.

### Success criteria

* Users can upgrade minor versions without breaking configs.
* The library can be embedded by a future GUI without refactors.

### Stop conditions

* Public API documented and stable.
* Config schema versioning strategy implemented.
* Cross-platform install smoke tests exist in CI.

### Concrete 1.0 task breakdown (engineer-facing)

These tasks define the concrete work needed to reach the 1.0 stop conditions.

**Config schema versioning + migrations**

- [x] Add an explicit top-level `schema_version` field to configs (assume `1` if missing).
- [x] Implement a migration pipeline `schema_version -> current`:
  - [x] reject configs with a higher schema version than supported (with a clear error),
  - [x] keep migrations deterministic and auditable.
- [x] Add `pva migrate <in.yaml> --out <out.yaml>` to write an upgraded config.
- [x] Add tests covering:
  - [x] legacy config import still works,
  - [x] missing `schema_version` still works (treated as v1),
  - [x] `pva migrate` produces a valid config and preserves semantics,
  - [x] normalized config export includes `schema_version`.

**Public API stability**

- [x] Define and document the supported public API surface (`pypva.*`).
- [x] Add a small compatibility test that imports and exercises the public API.

**Cross-platform install smoke tests**

- [x] Add a CI smoke job that installs and runs `pva --help` on Linux/macOS/Windows.
- [x] Keep runtime offline-first (no network access assumed by `pva`).

## Backlog (explicitly not MVP unless promoted)

* Metapopulation structure (multiple subpopulations + dispersal)
* Genetics / inbreeding depression modules
* Harvest, supplementation, translocation actions as first-class interventions
* Parallel execution / performance optimizations beyond obvious improvements
* Desktop UI wrapper (Phase 2)
