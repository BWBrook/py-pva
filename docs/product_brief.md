# py-pva — Product Brief

## Vision

Build an open-source, offline-first Population Viability Analysis (PVA) tool that enables conservation practitioners to run extinction-risk screening without needing to write code. The near-term focus is a library-first core with a friendly CLI. A point-and-click desktop interface is a longer-term goal.

## Target users

* Conservation scientists and ecologists
* Students learning PVA concepts
* Practitioners/managers doing rapid extinction-risk screening and scenario comparison

## Platforms

* Phase 1: pip-installable Python package + CLI (offline-capable).
* Phase 2: desktop wrapper for Windows/macOS (not required for v1).

## Constraints

* Offline-first (no runtime network dependency)
* Deterministic/reproducible runs (seeded RNG; results include metadata)
* Strong tests and validation-oriented workflow
* Clear documentation written for non-technical users
* No sudo/system-level requirements

## Non-goals (near-term)

* Do not attempt to replicate the full feature set of Vortex/RAMAS immediately.
* Do not build the desktop GUI in the initial MVP unless it becomes trivial as a wrapper.
* Do not add complex genetics/inbreeding modules until the core engine and config workflow are stable.

## MVP (0.1.0) goals

A user can:

* install the package,
* create or edit a YAML config,
* run a PVA with a single CLI command,
* obtain standardized outputs (summary + trajectories + plots),
* reproduce results exactly with a fixed seed,
* understand outputs via docs.

Core model (MVP):

* Discrete-time, age-structured, two-sex population model
* Survival and fertility by age class
* Demographic stochasticity (optional)
* Environmental stochasticity (optional)
* Catastrophes (optional)
* Carrying capacity / density feedback (at least one method)

## Success metrics (pragmatic)

* A novice can run the example config and interpret the summary without developer help.
* The tool produces a complete output folder with metadata and plots.
* Determinism: repeated runs with the same seed match exactly.
* CI prevents regressions.

## Stakeholders

* Human maintainer: vision, prioritization, releases
* Codex CLI agent: implementation, tests, docs, build artefacts
* PI (this harness): architecture, scope control, quality gates
