# AGENTS: py-pva (Population Viability Analysis in Python)

This file defines how you, the Codex CLI agent, must work **in this repository**.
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
* **Minimal human interruption**: only ask questions if truly blocked. Otherwise, decide and record.

## 3. Repo hygiene and documentation discipline

You must keep these documents up to date:

* `docs/roadmap.md` — living plan and backlog
* `docs/decisions.md` — record irreversible/non-trivial decisions (with rationale)
* `docs/log/` — chronological engineering log files (create this directory if absent)
* `docs/questions_for_human.md` — only when blocked or when a decision truly needs human intent

At the end of each work session (or substantial change):

* write a short entry in `docs/log/` describing what changed, what you verified, and what’s next.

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

## 5. Artefact Review Cycle (mandatory)

* When instructed ‘Follow the roadmap’, pick the first unchecked WP in docs/roadmap.md, implement end‑to‑end, keep CI green, mark complete, log it, don’t ask questions unless blocked.
* Reordering priorities requires justification in docs/decisions.md and docs/log/.
* If queue empty, stop and report it needs more work promoted.

For any meaningful change (new feature, refactor, release prep), you must run this cycle:

1. **Build artefacts**

   * Build wheel + sdist.
   * Build docs site.
   * Produce at least one example run output folder from `example_params.yaml` (or the canonical example config).

2. **Sanity**

   * Confirm outputs are plausible for at least one toy scenario:

     * no noise → deterministic evolution behaves as expected,
     * catastrophe probability 1.0 produces strong population drops,
     * carrying capacity actually bounds totals.
   * Confirm no NaNs/negative counts appear.

3. **Interpretation**

   * Inspect produced tables/plots.
   * Write 3–7 bullets in the latest `docs/log/*.md` entry summarizing what you saw and whether it matched expectations.

4. **Iteration**

   * If anything looks wrong, fix and repeat until coherent.

Do not claim completion without completing this cycle.

## 6. How to ask the human

Only ask questions if blocked. When you do:

* write numbered questions into `docs/questions_for_human.md`,
* keep them short, specific, and decision-oriented,
* include what you already tried and what default you propose.

## 7. Deliverables for the PI review (zip-based)

Before you hand back a repo snapshot for PI review, ensure:

* all quality gates pass locally,
* artefacts (wheel/sdist, docs build, example outputs) were produced and checked,
* `docs/roadmap.md`, `docs/decisions.md`, and `docs/log/` reflect the current state.
