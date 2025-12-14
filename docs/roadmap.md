# Roadmap

This roadmap is organized into milestones: MVP → Beta → 1.0.
Each milestone includes scope, success criteria, and explicit stop conditions.

## Milestone: MVP (0.1.0) — Installable, reproducible core + CLI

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

- [ ] Add `pyproject.toml` (PEP 517 build) with:
  - [ ] distribution name `py-pva`
  - [ ] import package `pypva` under `src/`
  - [ ] console script entrypoint `pva`
- [ ] Move current modules from `src/*.py` to `src/pypva/` and update imports/tests.
- [ ] Add versioning strategy (initial: fixed version in `pypva/__init__.py` + pyproject) and document any policy in `docs/decisions.md`.

**Config**

- [ ] Implement a validated config object (dataclasses) with YAML IO:
  - [ ] `pva init` writes a template config
  - [ ] `pva validate` validates config and exits non-zero on error
  - [ ] `pva run` loads config, runs simulation, writes outputs
- [ ] Keep `example_params.yaml` as the canonical example config (may evolve schema; CLI must support it).

**Reproducibility**

- [ ] Replace global `np.random.*` usage with explicit `numpy.random.Generator` threading.
- [ ] Implement a stable per-replicate seed schedule (derived from a single run seed).
- [ ] Stamp run metadata in outputs:
  - [ ] package version
  - [ ] config hash (normalized serialization)
  - [ ] seed schedule
  - [ ] python + platform version

**Outputs (standard folder layout)**

- [ ] `pva run` produces an output directory containing:
  - [ ] `config.normalized.yaml`
  - [ ] `run_metadata.json`
  - [ ] `summary.json`
  - [ ] `trajectories.csv`
  - [ ] `plots/trajectories.png`
  - [ ] `plots/extinction_hist.png`

**Tests**

- [ ] Preserve/port existing deterministic limiting-case tests under the new package layout.
- [ ] Add invariants tests:
  - [ ] non-negativity (no negative counts)
  - [ ] no NaNs/Infs in exported numeric outputs
- [ ] Add a reproducibility test: same config+seed → identical outputs.
- [ ] Add CLI smoke/integration tests covering `init`, `validate`, `run` and verifying output artefacts exist.

**Quality gates / CI**

- [ ] Wire ruff format + lint, mypy, pytest locally and in CI (Python 3.12).
- [ ] Add package build step in CI (wheel + sdist).
- [ ] Add docs build step in CI (MkDocs).

**Docs**

- [ ] Add MkDocs site config (`mkdocs.yml`) using existing docs markdown as pages.
- [ ] Update README quickstart to use installed CLI (`pva ...`) rather than `python main.py`.

### Success criteria

* Clean install from source works.
* CLI supports init/validate/run.
* CI green on Python 3.12.
* One canonical example run is documented and produces expected artefacts.

### Stop conditions (done means)

* All MVP commands work and are tested.
* A release checklist exists and can be executed for v0.1.0.
* Artefact Review Cycle completed for the canonical example.

## Milestone: Beta (0.5.0) — Practitioner workflows (scenarios + richer models)

### Scope

* Add scenario management and comparative reporting.
* Add at least one additional density dependence option.
* Separate parameter uncertainty from environmental stochasticity (optional feature).

### Success criteria

* Users can run multiple scenarios and get a comparative report folder.
* Docs include “How to compare interventions” walkthrough.

### Stop conditions

* Scenario runner command exists and is covered by tests.
* Comparative report artefacts are standardized and documented.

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

## Backlog (explicitly not MVP unless promoted)

* Metapopulation structure (multiple subpopulations + dispersal)
* Genetics / inbreeding depression modules
* Harvest, supplementation, translocation actions as first-class interventions
* Parallel execution / performance optimizations beyond obvious improvements
* Desktop UI wrapper (Phase 2)
