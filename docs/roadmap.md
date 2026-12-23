# Roadmap — 1.0 Release + Practitioner Onboarding + Platform Hardening

## Woodhen reference-study foundation (2026-08-08)

- [x] Strict-v1 content-addressed study bundles, explicit forks, and
  study-linked project-run metadata.
- [x] Provisional five-scenario Woodhen translation with provenance and
  assumption crosswalk; no parity or validation claim.

## Woodhen alignment with rPVA (2026-12-23)

- [x] Match rPVA's recruitment, breeding census, pairing, carrying-capacity scope and class-specific inbreeding load,
  and record both models' results in the study provenance.

## Guided model builder (next)

- [x] Browser trial: the engine runs inside a web page with nothing to install, drawing each trajectory as it finishes
  (`web/`, `scripts/build_web.py`).
- [x] Check the trial's speed on a laptop: 7.9 s for 1,000 pig-control futures in Safari on a MacBook Neo.
- [x] Engine changes: carry on below the threshold, trim without adding animals, average growth rate, plain messages.
- [ ] Review the clickable draft of the six steps (`design/builder-draft/`; its stored results come from
  `scripts/build_draft_data.py`). The draft estimates growth in the page; the working builder must ask the engine.
- [ ] Plan, then build, a browser workflow for non-specialists: choose a species type, enter vital rates with
  plain-language help, add threats and actions, and compare options. This now takes priority over further Woodhen work.

## Local Woodhen workbench (2026-08-09)

- [x] Optional NiceGUI browser slice: verify/open, reproduce, one bounded
  cyclone-probability fork, run, and matched `no_mgmt` comparison.
- [ ] Future work may broaden the workbench only after scientific review; it
  must not silently turn a provisional translation into validation evidence.

This roadmap is built for the operating mode:

> “Follow the roadmap.”

The engineer agent must pick the **first unchecked Work Package (WP)** in the Priority Queue and ship it end-to-end (code/tests/docs/artefacts), keeping CI green.

We are now past the “capability accumulation” phase. The priority is:
- ship a credible 1.0 release line (RC → final),
- make the tool usable by naïve practitioners and students,
- harden the platform features (project/desktop/GIS) without destabilizing the core.

---

## Operating mode: “Follow the roadmap”

When instructed to follow the roadmap:

1) Pick the **first unchecked WP** in the Priority Queue.
2) Implement end-to-end:
   - tests + docs + artefact review cycle
   - decisions recorded in `docs/decisions.md` when non-trivial
   - log entry in `docs/log/` describing evidence and sanity checks
3) Keep CI green at all times.
4) Mark WP complete.

Do not ask the human questions unless blocked. If blocked, decide a default and record it.

---

## Work Package Definition of Done (WP‑DoD)

A WP is “done” only when:
- Acceptance criteria are met and tested.
- Docs updated (at minimum where relevant):
  - `docs/index.md` (discoverability)
  - `docs/interpretation.md` (what outputs mean)
  - `docs/config_reference.md` (schema + examples)
  - `docs/output_contract.md` (if outputs change)
- Artefact Review Cycle completed and logged:
  - wheel + sdist build
  - docs build
  - canonical artefacts under `artefacts/` demonstrating the WP
  - interpretation notes recorded in `docs/log/`
- If schema changes: bump schema version and migration tests.
- If output structure changes: bump output schema version and reader tests.

---

# Priority Queue — 1.0 release line (do these in order)

## WP-200 — Release line strategy (branching + version semantics)
- [x] Define and implement a clean 1.0 release line without muddling dev work.

**Outcome**
A reader can answer: “What is 1.0?”, “What commit is it?”, “What’s experimental?”, “What’s stable?”

**Acceptance criteria**
- Document a release strategy in `docs/release_process.md`:
  - release branch naming
  - how RCs are produced
  - how main continues after 1.0
- Decide and document what is **Stable vs Experimental** in 1.0:
  - core CLI and library API (stable)
  - plugins (stable interface, but optional ecosystem)
  - desktop/project/GIS features (default: experimental unless explicitly stabilized)
- Implement repo structure needed for this strategy (engineer chooses approach):
  - either release branches, or
  - tags + protected workflow + version discipline

**Stop condition**
A human can cut a 1.0 RC without guesswork.

---

## WP-201 — 1.0.0rc1 candidate commit (version bump + changelog + artefacts)
- [x] Produce a real 1.0.0rc1 candidate state.

**Outcome**
A single commit is “the RC”.

**Acceptance criteria**
- Bump version to `1.0.0rc1` using the repo’s tooling.
- Update `CHANGELOG.md` with a coherent RC entry:
  - what’s in 1.0
  - what’s explicitly experimental
  - any migration notes
- Ensure release artefact build is clean (wheel/sdist + docs).
- Produce canonical artefacts under `artefacts/rc1_acceptance/`:
  - run
  - compare
  - sweep
  - gsa
  - (optional) metapop run
- Add a single scripted “RC acceptance runner” that regenerates these artefacts deterministically.

**Stop condition**
A maintainer could tag rc1 immediately after reviewing artefacts.

---

## WP-202 — Practitioner onboarding pack v1 (cookbook + vignettes)
- [x] Make the package usable by naïve users without tribal knowledge.

**Outcome**
A conservation manager can follow a short guide and get interpretable results.

**Scope**
Create a docs section: `docs/cookbook/` with short vignettes.

**Acceptance criteria**
- At least 10 vignettes, each with:
  - plain-language goal
  - the config used (from `examples/` or generated)
  - one command to run
  - what artefacts to look at
  - a short interpretation section (“what does this mean?”)
- Mandatory vignette topics:
  1) quickstart single-pop risk screening
  2) scenario comparison (intervention vs baseline)
  3) parameter sweep (“what lever matters?”)
  4) uncertainty vs variability (epistemic vs process)
  5) metapopulation with dispersal
  6) catastrophe correlation / synchrony example
  7) harvest impact
  8) supplementation impact
  9) Allee effect example
  10) genetics toggle example + interpretation caveats
- MkDocs nav updated so these are easy to find.
- Include “manager workflow” pages: run → report → pdf/html.

**Stop condition**
A reader can run the cookbook end-to-end and understand outputs.

---

## WP-203 — Student teaching pack (labs + exercises)
- [x] Provide teaching-ready materials that can be run offline.

**Outcome**
A course can use py-pva without bespoke instructor scaffolding.

**Acceptance criteria**
- A `docs/teaching/` section with:
  - 3–5 structured lab exercises
  - expected qualitative outcomes (not exact numbers)
  - questions/prompts for students
- Provide pre-generated artefacts for labs under `artefacts/teaching/` so students can compare.
- Include a short glossary page defining key PVA terms as used in py-pva.

**Stop condition**
A TA can deliver a lab with minimal setup.

---

## WP-204 — “Doctor / explain” UX for non-technical users
- [x] Reduce user confusion and support load.

**Outcome**
Users get actionable errors and sanity hints.

**Acceptance criteria**
- Add a CLI command (or subcommand) that:
  - validates environment and dependencies (offline)
  - confirms matplotlib/pandas/numpy versions satisfy requirements
  - checks config schema and output contract versions
- Add `pva explain config.yaml` (or equivalent) that prints:
  - resolved time step unit
  - quasi-extinction criterion used
  - major stochasticity toggles
  - K/density dependence mode
  - management actions schedule summary (if present)

**Stop condition**
Common “why did this happen?” questions are answered by the tool.

---

## WP-205 — Scientific defensibility pass (docs + tests)
- [x] Make assumptions and semantics impossible to misread.

**Outcome**
The tool is defendable in a methods section.

**Acceptance criteria**
- Expand `docs/validation.md` and `docs/interpretation.md` with:
  - explicit time-step event ordering (single + metapop)
  - clear definition of quasi-extinction criterion (total vs sex-specific)
  - explanation of how actions are applied and logged
- Add at least 3 new “semantic invariants” tests:
  - action schedules are applied exactly at documented times
  - density dependence is applied exactly as documented
  - observation error does not affect true trajectories (only observed)
- Add a `CITATION.cff` file and a `docs/citing.md` page.

**Stop condition**
Assumptions are explicit, test-backed, and citeable.

---

## WP-206 — 1.0.0 finalization commit
- [x] Prepare the final 1.0.0 state.

**Outcome**
Everything is ready for the human maintainer to tag and publish 1.0.0.

**Acceptance criteria**
- Version bumped from rc1 → `1.0.0`.
- Changelog updated with 1.0.0 date + contents.
- Release checklist passes and is logged.
- Final acceptance artefacts under `artefacts/1.0.0_acceptance/`.

**Stop condition**
Human can tag `v1.0.0` with confidence.

---

# Priority Queue — Post‑1.0 platform hardening (start after 1.0.0)

## WP-300 — Project output contract (versioned) + caching/resume
- [x] Make `pva project` outputs as stable as run outputs.

**Outcome**
Projects become durable study artefacts.

**Acceptance criteria**
- Define `project_output_schema_version` and a compatibility window.
- Readers/reporters work on older project outputs.
- Add caching/resume:
  - if a scenario already exists and matches config hash, skip or reuse
  - record reuse in project metadata
- Tests cover resume behavior and contract versioning.

---

## WP-301 — Progress/events streaming (CLI + desktop + project)
- [x] Provide a unified progress mechanism for GUIs and CLI.

**Outcome**
Long runs are usable without “is it stuck?” anxiety.

**Acceptance criteria**
- Add a progress callback/event stream interface to the simulation runner(s).
- CLI uses it for progress output (quiet by default; opt-in verbosity).
- Desktop uses it for a progress bar and status text.
- Project runner uses it to report scenario-level progress.
- Deterministic behavior preserved (progress reporting must not alter ordering/RNG).

---

## WP-302 — Desktop packaging (real app artefacts)
- [x] Turn the desktop spike into distributable installers.

**Outcome**
A practitioner can download and run without installing Python.

**Acceptance criteria**
- Provide packaging scripts (e.g., PyInstaller) for Windows and macOS.
- Document a build recipe and produce artefacts in CI (where feasible).
- Keep core library installable without desktop tooling.
- Desktop remains clearly labeled experimental unless explicitly stabilized.

---

## WP-303 — GIS ingestion semantics + validation expansion
- [x] Make GIS ingestion scientifically interpretable and harder to misuse.

**Acceptance criteria**
- Document K aggregation semantics explicitly (sum/mean/area-weighted) with defaults and rationale.
- Add at least 2 validation fixtures:
  - synthetic grids with known patch outputs
  - a “realistic-ish” case with interpretation notes
- Provide a minimal round-trip:
  - ingest → generate project → run project → report

---

## WP-304 — Expand plugin categories (actions + catastrophes)
- [x] Move from “density plugins only” to a real extension platform.

**Acceptance criteria**
- Add plugin entry points for:
  - management actions
  - catastrophe types
- Provide at least one example plugin per category with tests and docs.
- Define a narrow deterministic interface (no hidden RNG calls outside the controlled seed policy).

---

## WP-305 — macOS/Python 3.14 development baseline
- [x] Move active development from the stale Python 3.12 baseline to Python 3.14 on the Mac mini.

**Outcome**
The repo can be developed, tested, packaged, and locally bundled on Barry's Mac mini using Python 3.14 as the default
bedrock.

**Acceptance criteria**
- Package metadata, CI, bootstrap docs, and local tooling target Python 3.14.
- `uv.lock` is refreshed for the Python 3.14 baseline.
- Dev, docs, package build, CLI smoke, desktop bundle, and canonical example artefacts pass locally on macOS.
- The decision and artefact review are recorded in `docs/decisions.md` and `docs/log/`.

---

# Backlog (promote later if needed)

- IUCN/Red-List oriented screening report pack
- Interop bridges (import/export helpers for matrix models and legacy formats)
- Spatially explicit modelling beyond patches (only if justified)
- Individual-based engine backend (opt-in; large scope)
- Policy search / adaptive management tooling
