# Roadmap — 1.0 Stabilization + Post‑1.0 Platform Work

This roadmap is designed for the “Follow the roadmap” operating mode:
the engineer agent selects the **highest-priority unchecked work package (WP)** and ships it end‑to‑end.

We have already delivered the feature envelope up through the prior “0.9.x line”.
The remaining work before 1.0 is **contracts, stability, and maintainability**.

---

## Operating mode: “Follow the roadmap”

When instructed to follow the roadmap:

1) Pick the first unchecked WP in the Priority Queue.
2) Implement end-to-end:
   - code + tests
   - docs updates
   - artefact review cycle + log entry
   - update `docs/decisions.md` for non-trivial decisions
3) Keep CI green.
4) Mark WP complete.
5) Do not ask the human questions unless blocked; decide defaults and record them.

---

## Work Package Definition of Done (WP‑DoD)

A WP is done only when:

- Acceptance criteria are met and tested.
- Docs updated (as relevant):
  - `docs/public_api.md`
  - `docs/config_reference.md`
  - `docs/interpretation.md`
  - `docs/validation.md`
  - `docs/performance.md`
- Artefact Review Cycle completed and logged:
  - wheel + sdist build
  - docs build
  - canonical artefacts under `artefacts/` demonstrating the WP
  - interpretation notes recorded in `docs/log/`
- If config schema changes: bump schema version, migration updated, migration tests added.
- If output schema changes: output contract updated + compatibility story implemented and tested.

---

# Priority Queue — 1.0 Stabilization Line (do these in order)

## WP-090 — Public API freeze + backwards compatibility policy
- [x] Implement a **versioned public API contract** and enforce it with tests.

**Outcome**
External callers can rely on a stable set of library entrypoints without chasing internals.

**Scope**
- Define exactly what is “public and supported”:
  - module(s)
  - functions
  - datatypes (including what fields are stable in result metadata)
- Define a compatibility policy:
  - what can change in patch/minor versions
  - deprecation policy (timeline + warnings)
- Add tests that lock public API surface (symbol list + smoke behaviors).

**Acceptance criteria**
- `docs/public_api.md` defines the stable API surface and compatibility policy.
- Public API is available via a single stable import path (explicitly documented).
- CI includes a “public API contract test” that fails if the surface changes unexpectedly.
- Any intentionally breaking changes require:
  - changelog entry
  - a decision record
  - version bump consistent with policy.

**Stop condition**
Public API changes are now deliberate, reviewable events rather than accidents.

---

## WP-091 — Config schema stability policy + migration guarantees
- [x] Make config stability explicit and enforceable.

**Outcome**
Practitioners can keep old configs and reliably migrate them forward.

**Scope**
- Define supported schema window:
  - e.g., “1.0 supports schema versions >= X and <= CURRENT; older versions must migrate via `pva migrate`”
- Formalize migration guarantees:
  - deterministic migration
  - migration preserves semantics (or explicitly flags semantic shifts)
- Add migration fixtures and tests that lock in behavior.

**Acceptance criteria**
- `docs/config_reference.md` includes:
  - schema version policy
  - supported versions policy
  - migration guarantees + limitations
- `pva migrate` is treated as stable, documented functionality.
- Tests cover:
  - migrating a representative config from each supported legacy schema
  - rejection of newer-than-supported configs
  - idempotence of migrating an already-current config.

**Stop condition**
Config evolution is now “safe by design”, not “works until it doesn’t”.

---

## WP-092 — Output contract v1 + backwards-compatible readers
- [x] Treat run outputs as a stable, versioned data product.

**Outcome**
Old run folders remain readable and reportable after upgrades.

**Scope**
- Define an explicit **output schema version** (separate from config schema).
- Add compatibility logic in the run-output reader(s) so:
  - old run folders can still be loaded
  - missing artefacts are handled with helpful errors
- Document required/optional artefacts per output version.

**Acceptance criteria**
- `run_metadata.json` (or equivalent) includes `output_schema_version`.
- `pva report`, `pva pdf`, `pva html` work on older output folders within the supported window.
- Docs define:
  - required artefacts for a run
  - required artefacts for a compare/sweep/gsa report
  - compatibility window and failure modes.
- Tests include at least one archived “older output folder” fixture exercised by readers.

**Stop condition**
Outputs are now a stable interface suitable for GUIs and long-lived studies.

---

## WP-093 — Internal modularization (de-risk the monoliths)
- [x] Refactor large modules into maintainable submodules with stable internal interfaces.

**Outcome**
The codebase becomes easier to extend without regressions.

**Scope**
Split along responsibility lines (example target decomposition, engineer chooses exact layout):
- config:
  - schema dataclasses
  - validation
  - migration
  - template generation
- simulation:
  - single-pop runner
  - metapop runner
  - RNG/seed policy utilities
  - parallel execution harness
  - event logging utilities
- cli:
  - command registration by submodule (keep argparse if preferred)

**Acceptance criteria**
- No user-facing behavior changes without explicit doc + changelog note.
- All tests pass unchanged (or updated only where behavior is intentionally clarified).
- MyPy remains clean.
- New structure is documented in `docs/architecture.md`.

**Stop condition**
Key files are no longer multi-thousand-line “do everything” scripts.

---

## WP-094 — Reproducibility policy + cross-platform runtime smoke
- [x] Make reproducibility guarantees explicit and verify runtime across OS.

**Outcome**
We stop pretending PNGs are bit-identical everywhere and instead guarantee the right things.

**Scope**
- Define reproducibility policy in docs:
  - what is guaranteed bitwise (CSV/JSON)
  - what is guaranteed semantically (plots)
  - parallel vs serial equivalence definition
- Add CI runtime smoke (tiny run) on Linux/macOS/Windows:
  - must complete successfully
  - must produce required artefacts
  - numeric summaries must match expected ranges (not exact floats across OS unless proven).

**Acceptance criteria**
- `docs/workflow.md` and/or `docs/interpretation.md` contains the policy.
- CI includes a minimal `pva run` smoke on all OS targets (very small settings).
- Determinism tests focus on numeric artefacts; plots are excluded or compared by stable metadata-free approach if implemented.

**Stop condition**
Reproducibility is now a credible promise, not a fragile party trick.

---

## WP-095 — Plugin/extension points v1
- [x] Introduce minimal, safe extension points.

**Outcome**
py-pva becomes a platform: new actions/density/catastrophe types can be added without editing core.

**Scope**
Implement at least one extensibility mechanism (engineer decides the best fit):
- Python entry points (recommended) OR
- “plugin modules” referenced in config and imported dynamically

Target extension categories:
- density dependence functions
- catastrophe event generators/types
- management action types

**Acceptance criteria**
- A documented plugin interface exists for at least one category.
- A working in-repo example plugin is provided and tested.
- Failure modes are friendly (clear errors if plugin not found / invalid).
- Security stance is explicit: plugins are code execution; offline does not mean harmless.

**Stop condition**
A third party can add a new action type without a core PR.

---

## WP-096 — Release engineering for 1.0
- [x] Make tagging/publishing routine and safe.

**Outcome**
A 1.0 release is reproducible, documented, and low-drama.

**Scope**
- Enforce changelog discipline:
  - convert “Unreleased” into a proper rolling section
  - add release sections with dates and content
- Add release checklist steps that are executable/verifiable
- Decide versioning path:
  - move from dev versions → 1.0.0rc1 → 1.0.0
- Ensure packaging metadata is complete (classifiers, urls, etc.)

**Acceptance criteria**
- `CHANGELOG.md` is structured and consistent.
- `docs/release_checklist.md` covers:
  - version bump
  - tag
  - build artefacts
  - docs publish recipe
  - verification steps
- A `1.0.0rc1` (or equivalent) process is documented and testable.

**Stop condition**
We can cut a release without tribal knowledge.

---

## WP-097 — 1.0.0rc1 → 1.0.0 stabilization pass
- [x] Run a release-candidate hardening loop.

**Outcome**
1.0 is stable and defensible.

**Scope**
- Freeze public API and output contract.
- Fix bugs found by:
  - running the full example library end-to-end
  - exercising report packs on multiple output types (run/compare/sweep/gsa/metapop)
- Tighten docs for practitioner clarity (not more features).

**Acceptance criteria**
- A full “example library run” script exists (or documented manual procedure).
- At least one “manager workflow” is validated end-to-end:
  - init → run → report → pdf/html
  - compare → report → pdf/html
- CI green.
- No open “P0/P1” bugs.

**Stop condition**
Tag 1.0.0.

---

# Post‑1.0 Priority Queue (Phase 2 and beyond)

## WP-100 — Desktop wrapper spike
- [x] Build a minimal desktop runner/viewer.

**Outcome**
Non-technical users can run configs and open results without a terminal.

**Acceptance criteria**
- Select config → run → show progress → open plots/report
- Uses output contract (no special internal hooks)
- Offline-first

---

## WP-101 — Project files (multi-scenario studies)
- [x] Define a GUI-friendly “project” format.

**Outcome**
A single file can define scenarios, sweeps, uncertainty, and reporting outputs.

**Acceptance criteria**
- Project file schema + migration
- CLI can run a project file end-to-end
- Output folders are structured predictably for a GUI

---

## WP-102 — GIS ingestion spike
- [x] Minimal offline GIS-to-patches pipeline.

**Outcome**
Turn habitat rasters into patch definitions and K time series.

**Acceptance criteria**
- Simple input format supported first (documented)
- Output is a generated project/config + patch files
- Explicit limitations; treat as spike until validated

---

# Notes on scope control

- 1.0 is not “feature parity with Vortex/RAMAS”. It is:
  - stable API
  - stable configs
  - stable outputs
  - reproducible runs
  - credible validation and documentation

- Any new science features discovered during stabilization should be queued post‑1.0 unless they fix correctness.

---

# Backlog (not promoted; add to Priority Queue only when ready)

- Individual-based simulation backend (IBM) as an alternative engine (opt-in)
- Multi-species aggregated risk workflows
- IUCN Red List-oriented reporting pack (criteria-aligned outputs)
- Spatially explicit habitat suitability modeling beyond patch-based abstraction
- Bayesian parameter estimation or integration with external statistical tooling
- Advanced adaptive management (policy search, robust decision-making)
- Import/export compatibility bridges for common legacy tools (where feasible and legal)
