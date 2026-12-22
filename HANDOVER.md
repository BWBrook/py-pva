# Py-PVA successor handover

**As of:** 2026-09-05

**For:** a fresh primary Codex thread started in `/Users/bwbrook/git/py-pva`

Read the repository `AGENTS.md` first. This note is a compact project-state
bridge, not a replacement for current instructions or live inspection. The old
Chief of Staff, Goal Composer, named action-agent, and delegate-then-stop
machinery is retired. Work directly in Py-PVA with native subagents when they
provide real parallelism or an independent check.

> **Update, 2026-12-23.** Barry has changed the order of work. The Woodhen study now follows rPVA (see
> `docs/log/2026-12-23_woodhen-rpva-alignment.md`), and a guided model builder for non-specialists comes next. Where the
> sections below defer general model building, or describe Woodhen as going extinct in every replicate, they are out of
> date.

## The project in one paragraph

Py-PVA is intended to become a professional, offline-first population
viability analysis workbench: a fast, reproducible Python engine with a strong
library, YAML, and CLI foundation, exposed through a browser GUI that makes
serious PVA accessible without hiding assumptions or provenance. It should
eventually offer a modern alternative to ageing proprietary tools such as
Vortex and RAMAS. The browser is an interface over one authoritative Python
execution path, not a second implementation. Start as a local single-user
scientific workbench; distributable and broader deployment can follow after the
science and workflow are credible.

This is distinct from Barry's `/Users/bwbrook/git/rPVA`: rPVA is a
teaching-first, server-hosted R/Shiny application. It is an important source of
tested Woodhen assumptions and UI lessons, but Py-PVA is not meant to clone its
pedagogical organisation or R implementation.

## Scientific and product anchors

- **Woodhen** is the first reference and learning case. It is used to test
  whether Py-PVA can represent a non-trivial, well-understood historical PVA
  and to drive the first reproduce -> fork -> compare GUI journey.
- **Maugean skate** is the later stretch case: a contemporary,
  conservation-relevant PVA that could support a scientific paper and a
  portable reproducible pack for researchers and policymakers.
- A published reference analysis must be immutable and content-addressed.
  Exploratory changes must create an explicit descendant fork; they must never
  silently alter or relabel the reference result.
- General blank-study authoring is deliberately deferred until the Woodhen
  workflow has taught us what the professional GUI actually needs.

## Live version-control state

Verify all of this before acting.

```text
/Users/bwbrook/git/py-pva
branch: main
expected state: clean, main == origin/main, no other local or remote branches
```

The former `codex/py-pva-*` staging branches and their worktrees were
consolidated into `main` and removed at closeout. The older divergent
`codex/refactor-surface-workflow-decomposition` branch was deliberately not
merged: its broad alternate decomposition was superseded by the later lean,
tested implementation now on `main`. If live Git state disagrees with this
note, treat live state and newer commits as authoritative.

Useful first commands:

```bash
git status --short --branch
git branch -a
git worktree list
git log -8 --oneline --decorate
```

## What has been established

1. **Python 3.14 baseline.** The package, lockfile, CI, docs, build, canonical
   example, and macOS desktop bundle were brought onto Python 3.14 and recorded
   before the later branches.
2. **Lean core.** Serial and parallel simulation share one replicate engine.
   CLI and project compare/sweep/GSA/report paths share library workflow
   services rather than re-entering the CLI. Schema v11 is canonical; v1-v11
   migration is isolated in a frozen internal adapter. Keep the legacy window
   only until actual historical-config usage is known; do not let it spread
   into simulation code.
3. **Woodhen reference foundation.** `studies/woodhen/` contains five scenarios
   with a strict manifest, SHA-256 content identity, locked-to-working fork
   lineage, source notes, a parameter inventory, and an assumption crosswalk.
   Horizons are 40/40/40/5/75 years with 1,000 replicates and seed 8727.
4. **First browser slice.** The optional NiceGUI workbench opens the
   locked Woodhen bundle, reproduces all five scenarios, creates exactly one
   bounded `no_mgmt` cyclone-probability fork, runs it, and compares matched
   outputs. It calls `StudyBundle` and project services directly and binds only
   to `127.0.0.1`.
5. **Provenance repair.** An independent review initially found forgeable cache
   receipts, a bypass of the one-field fork invariant, and a comparison-output
   symlink escape. The repair validates schemas, lineage, config/output hashes,
   required files, seed schedules, and the exact 1,000 x 41 `no_mgmt` output
   shape; it also confines workspace paths and recomputes the semantic fork
   diff. The same reviewer then returned PASS.

The 2026-09-05 closeout gate reran all 179 tests, Ruff, mypy, strict
MkDocs, wheel/sdist builds, the installed workbench entry point, and a canonical
example sanity check. The earlier workbench review also covered a real
reopen/compare/tamper probe, desktop and 390 px mobile browser journeys, and the
browser console. Generated screenshots were not retained in Git because they
are reproducible review artefacts. Treat these checks as evidence for that
revision, not a substitute for fresh checks after future code changes.

## Scientific limits that must remain visible

The Woodhen bundle is a **provisional reference translation**, not rPVA parity,
independent validation, a forecast, a causal estimate, or policy advice. Its
crosswalk explicitly records unresolved or approximate semantics, including:

- monogamy and mate limitation;
- environmental beta/lognormal draw families and RNG-stream differences;
- annual Normal carrying capacity and the provisional pair-to-individual cap;
- intervention timing and availability-limited removals;
- dynamic lethal-equivalent purging;
- heterogeneous historical observations and count interpretation.

In the first real browser comparison, both the canonical `no_mgmt` run and a
cyclone-probability fork reached terminal literal-extinction risk 1.0 by year
40, with median simulated time to literal extinction of 8 years. That endpoint
is saturated, so the risk trajectory and extinction timing are more
informative than the terminal number. The UI correctly labels replicate
percentiles and finite-replicate Monte Carlo intervals and states what they do
not measure. Do not tune this result away merely because it is inconvenient;
first determine whether it reflects an intended Woodhen scenario, a translation
gap, or an engine-semantic problem.

## Recommended restart and next gold stamp

1. Confirm the clean `main` state, then read `docs/workbench.md`,
   `docs/log/2026-08-09_woodhen-workbench.md`, and the Woodhen provenance
   files. Do not repeat broad checks unless code changes or a new material risk
   justify them.
2. Begin a bounded Woodhen fidelity programme against live rPVA. Compare
   semantics before stochastic output: classify each mechanism as exact, defensibly
   approximate, or unsupported; test deterministic skeletons first; then use
   equivalent ensembles and Monte Carlo-aware comparisons. Different R/Python
   RNGs do not require byte-identical trajectories.
3. Change the engine only for gaps that materially affect the Woodhen question
   or unlock professional PVA use. Surface those changes through the same
   library/CLI/workbench path. Avoid adding general forms, cloud machinery, or
   speculative framework code.

The next meaningful gold stamp is a decision-grade Woodhen correspondence
assessment plus any narrowly justified engine/workbench repairs, with the GUI
able to reproduce and explore the case without overstating biological
validation. Return to Barry when a scientific modelling choice affects the
meaning of the case, when the evidence changes publication strategy, or when
the workbench is ready for substantive domain use. Routine implementation and
verification choices do not need his attention.

## High-value reading order

Inside the canonical Py-PVA checkout:

1. `AGENTS.md`, `README.md`, `docs/roadmap.md`, `docs/decisions.md`
2. `docs/log/2026-08-03_lean-core-policy.md`
3. `docs/log/2026-08-03_simulation-engine-deduplication.md`
4. `docs/log/2026-08-03_workflow-services.md`
5. `docs/log/2026-08-08_woodhen-study-foundation.md`
6. `docs/log/2026-08-09_woodhen-workbench.md`, `docs/workbench.md`
7. `studies/woodhen/provenance/source_notes.md`
8. `studies/woodhen/provenance/assumption_crosswalk.yaml`
9. `studies/woodhen/provenance/source_parameter_inventory.yaml`

For targeted rPVA comparison, begin with
`/Users/bwbrook/git/rPVA/inst/extdata/woodhen/`, then
`R/run_pva_core.R`, `R/woodhen_investigation_spec.R`,
`R/woodhen_investigation_evidence.R`, and
`R/woodhen_investigation_catalog.R`. Verify rPVA's live branch before relying
on it. Do not ingest its entire history or teaching UI unless the current
question needs it.

## Skills and operating style

- Use
  [`twilight-laboratory`](/Users/bwbrook/.codex/skills/twilight-laboratory/SKILL.md)
  as the primary programme discipline: agree the consequential scientific
  destination, stage coherent advances, define a gold stamp, and preserve
  Barry's attention for decisions where his ecological judgment matters.
- Use
  [`kill-your-darlings`](/Users/bwbrook/.codex/skills/kill-your-darlings/SKILL.md)
  before broadening architecture or retaining legacy paths: make each module,
  compatibility surface, test, and GUI control earn its recurring complexity.
- Use `playwright-interactive` or `playwright` for real browser checks, and a
  product-design or data-visualization audit only when the question genuinely
  concerns workflow or scientific communication.

Be assertive, scientifically sceptical, and economical. Worker reports are
leads; inspect their evidence. Complete one coherent high-value tranche, make
one serious review/repair pass, and stop when further work is polish rather
than a changed scientific or product decision.
