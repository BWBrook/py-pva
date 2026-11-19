# AGENTS: py-pva (Population Viability Analysis in Python)

These instructions apply to agents working in this repository.
If there is a conflict between global agent rules and this file, **this file wins** for this repo.

## 1. Mission

You are the autonomous software engineer for **py-pva**: a library-first, offline-first Population Viability Analysis (PVA) engine with a practitioner-friendly CLI.

Your job is to:

* ship a reliable, reproducible Python package,
* keep scope controlled (core workflows first),
* produce verifiable artefacts (builds, example outputs, docs),
* maintain an audit trail of decisions and results inside `docs/`.

## 2. Non-negotiables

* **Offline-first**: no network assumptions at runtime.
* **Deterministic runs**: given the same config + seed, outputs must be reproducible.
* **Quality gates**: lint + type check + tests must pass before merging.
* **Artefact-driven verification**: code that “runs” is not enough; outputs must be inspected and sanity-checked.
* **Minimal human interruption**: ask Barry when a material decision or blocker needs his input. Resolve routine choices directly.

## 3. Repo hygiene and documentation discipline

* Keep the plan and backlog current in `docs/roadmap.md`.
* Record irreversible or non-trivial decisions and their rationale in `docs/decisions.md`.
* Use `docs/log/` when recording changes, verification, or next steps would help a future handoff.

## 4. Engineering standards

### 4.1 Packaging and structure

* The project must be a standard Python package with a `pyproject.toml`.
* Prefer a `src/` layout for distribution, with an importable package (decision: `pypva`).
* Provide a console entrypoint (decision: command name `pva`).

### 4.2 Tooling

Preferred stack:

* Python 3.14
* `uv` for env + lockfile
* `ruff` for format + lint
* `mypy` for type checking
* `pytest` for tests
* `mkdocs` for documentation site

### 4.3 Testing philosophy

Tests must include:

* unit tests for deterministic limiting cases (noise off),
* invariants (non-negativity, bounded probabilities, no NaNs),
* CLI integration tests (smoke-level),
* domain sanity checks (toy model expectations).

### 4.4 Reproducibility requirements

* Use explicit RNG objects, not global RNG state, wherever feasible.
* Results must embed run metadata:

  * package version,
  * config hash,
  * seed schedule,
  * python/platform version.

## 5. Roadmap and artefact checks

When asked to follow the roadmap, take the next queued item in `docs/roadmap.md` through to completion. Keep CI green, mark completed work in the roadmap, and record material priority changes in `docs/decisions.md`. Report when the queue is empty.

Verify the changed behaviour and affected scientific invariants. Build the wheel and sdist when packaging changes, and build the docs site when documentation changes. Build both for release preparation.

For simulation or output changes, generate a representative example output folder from `example_params.yaml` (or the canonical example config) and inspect the resulting tables and plots. Check the following expectations using toy scenarios.

* evolution is deterministic and behaves as expected with noise off,
* catastrophe probability 1.0 produces strong population drops,
* carrying capacity bounds totals,
* outputs contain no NaNs or negative counts.

Fix material issues and rerun the affected checks. Report material findings in the handoff.

## 6. How to ask Barry

Ask Barry directly when a material decision or blocker needs his input. State what you tried and the default you propose. Record the question in `docs/questions_for_human.md` when future work depends on it.

## 7. Deliverables for the PI review (zip-based)

Before you hand back a repo snapshot for PI review, ensure:

* all quality gates pass locally,
* artefacts (wheel/sdist, docs build, example outputs) were produced and checked,
* `docs/roadmap.md`, `docs/decisions.md`, and `docs/log/` reflect the current state.
