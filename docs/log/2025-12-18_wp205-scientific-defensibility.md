# 2025-12-18 — WP-205: Scientific defensibility pass (docs + tests + citation)

## What changed

- Clarified and reinforced documented semantics:
  - `docs/validation.md` now explicitly states the **time-step indexing** and action timing (including the special case
    that `time_step=0` actions apply before `generation=0` is recorded) and notes trigger evaluation timing.
  - `docs/interpretation.md` now explicitly states action timing relative to recorded generations and points readers to
    `docs/validation.md` for the full ordering spec.
- Added a citation surface:
  - `CITATION.cff` at repo root
  - `docs/citing.md` (how to cite + what provenance to record)
- Added “semantic invariant” tests to guard documented assumptions:
  - `tests/test_semantic_invariants.py`
    - scheduled actions apply **before** demography within a time step
    - density multipliers use **pre-step** density `N/K`
    - observation error does **not** consume the simulation RNG stream (true trajectories unchanged under noise)

## Verification (quality gates)

All gates pass locally:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run python -m build`
- `uv run mkdocs build --strict`

## Artefact Review Cycle (evidence)

Produced and inspected:

- Wheel + sdist: `dist/py_pva-1.0.0rc1*`
- Docs build: `site/`
- Canonical run artefacts referenced for semantics context:
  - `artefacts/rc1_acceptance/run/` (standard run folder)

## Interpretation notes (sanity)

- The new action-ordering invariant is intentionally constructed so that the expected `generation=1` outcome differs
  depending on whether harvest is applied before vs after survival (guarding the documented ordering).
- The density-dependence invariant is intentionally constructed so that the expected births count differs depending on
  whether the density multiplier is computed from pre-step vs post-survival density (guarding the documented
  “pre-step N/K” semantics).
- The observation-error invariant confirms that enabling observation error does not alter noisy demographic outcomes
  (i.e., observation error uses an independent RNG stream, as required for scientific defensibility).

## Next steps

- WP-206: 1.0.0 finalization commit (version bump rc → final + final acceptance artefacts).

