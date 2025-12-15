# 2025-12-15 — WP-060..062: Data + estimation helpers (observation error, fit, mark–recapture)

## Summary

Completed the 0.8.x “data + estimation helpers” block:

- **WP-060**: observation error simulation + basic observed-data comparison utilities
- **WP-061**: fit helpers v1 (life table → age-structured vital rates)
- **WP-062**: minimal mark–recapture import helper (constant-parameter CJS)

This work introduces config schema **v10** (adds `observation.*`) and new CLI commands:

- `pva score` (compare run outputs to an observed total-count time series)
- `pva fit life-table` (derive vital rates from `lx`/`mx`)
- `pva fit mark-recapture` (estimate constant `phi` and `p` from capture histories)

## Verification (quality gates + builds)

- `uv run ruff format .` ✅
- `uv run ruff check .` ✅
- `uv run mypy` ✅
- `uv run pytest` ✅
- `uv run python -m build` (wheel + sdist) ✅
- `uv run mkdocs build` ✅

## Artefacts produced (local, gitignored)

Canonical run (schema v10, observation disabled by default):

- `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp060-062/`
- `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp060-062_repeat/`
  - Verified byte-identical outputs for core numeric artefacts (`summary.json`, `trajectories.csv`, `risk_by_generation.csv`, etc.).

Observation error demo (binomial detection probability):

- `artefacts/observation_error_single_run_2025-12-15_v0.3.0.dev2_wp060-062/`
- `artefacts/observation_error_single_run_2025-12-15_v0.3.0.dev2_wp060-062_repeat/`
  - Verified byte-identical outputs for new observed artefacts (`observed_trajectories.csv`, `observed_by_generation.csv`,
    `observed_vs_true_by_generation.csv`, plus plot `plots/observed_vs_true.png`).

Fit helpers:

- `artefacts/fit_life_table_2025-12-15_v0.3.0.dev2_wp060-062/` (+ `_repeat`)
- `artefacts/fit_mark_recapture_2025-12-15_v0.3.0.dev2_wp060-062/` (+ `_repeat`)

Scoring demo:

- `artefacts/score_example_2025-12-15_v0.3.0.dev2_wp060-062/`

## Interpretation / sanity notes (what I saw)

- **Observation error behaves as expected**: in the observation demo, mean observed totals are visibly lower than mean true
  totals, with observed/true median ratio ≈ **0.70**, matching `observation.detection_probability: 0.7`.
- **Observed-vs-true plot is practitioner-readable**: `plots/observed_vs_true.png` shows both mean curves and q25–q75 bands
  for the true and observed totals, which makes the measurement process visually explicit.
- **Life-table fit looks coherent**: `pva fit life-table` produced `lambda_female ≈ 0.799` for the toy life table and a
  non-degenerate stable age distribution plot (the earlier “empty plot” issue was fixed by robustly normalizing the Perron
  eigenvector sign).
- **Mark–recapture fit produces plausible values** on the toy dataset (`phi ≈ 0.843`, `p ≈ 0.672` with a grid search).
  This is intentionally a minimal on-ramp; it’s not positioned as full statistical inference.

## What’s next

- Next roadmap block is `0.9.x` reporting polish (PDF/HTML reporting packs) unless priorities change.

