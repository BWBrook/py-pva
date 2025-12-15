# 2025-12-15 — WP-040..044 Advanced stochasticity + density dependence

Work completed: WP-040 (density dependence library), WP-041 (environmental covariance), WP-042 (time trends),
WP-043 (catastrophe system v2), WP-044 (Allee effects / depensation).

## What changed

- Added structured density dependence options beyond caps (`beverton_holt`, `ricker`, `theta_logistic`) with optional
  class targeting and clear semantics for which rates are modified.
- Added optional Allee effects (`model.population.allee`) as a saturating multiplier that can target fertility and/or
  survival.
- Added environmental covariance support (`model.vital_rates.env_correlation`) via correlation matrices (and optional
  survival–fertility correlation).
- Added time trends/regime shifts (`model.trends`) with `step` and `linear` time-varying multipliers for survival,
  fertility, and/or carrying capacity.
- Replaced the old catastrophe settings with catastrophe system v2 (`model.catastrophe.events`) supporting:
  - multiple event types,
  - optional multi-year duration distributions,
  - global/regional/local scope,
  - multipliers (including “bonanzas”) and/or post-demography mortality,
  - exported start-event logs (`catastrophe_events.csv`).
- Bumped config schema to `v8` and added migration for v7 metapop regional catastrophes into the v8 event list.
- Updated canonical and example configs to schema v8 and added an advanced-stochasticity example config.

## Verification (quality gates)

Ran and passed:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run python -m build`
- `uv run mkdocs build --strict`

## Artefacts produced (and inspected)

Build artefacts:

- `dist/py_pva-0.3.0.dev2-py3-none-any.whl`
- `dist/py_pva-0.3.0.dev2.tar.gz`
- `site/` (MkDocs build output)

Canonical run outputs (byte-identical repeats confirmed via `diff -r`):

- `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp040-044/`
- `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp040-044_repeat/`

Advanced stochasticity demo (byte-identical repeat confirmed via `diff -r`):

- `artefacts/advanced_stochasticity_run_2025-12-15_v0.3.0.dev2_wp040-044/`
- `artefacts/advanced_stochasticity_run_2025-12-15_v0.3.0.dev2_wp040-044_repeat/`

Metapop run exercising regional/local catastrophes under v2 (byte-identical repeat confirmed via `diff -r`):

- `artefacts/metapop_run_2025-12-15_v0.3.0.dev2_wp040-044/`
- `artefacts/metapop_run_2025-12-15_v0.3.0.dev2_wp040-044_repeat/`

## Interpretation / sanity notes (3–7 bullets)

- Canonical example (`example_params.yaml`): risk-over-time curve is non-decreasing, trajectories show plausible
  stochastic decline toward quasi-extinction in most replicates; no negative counts observed in exports.
- Advanced stochasticity demo: trajectories collapse rapidly to quasi-extinction (median time ~5 years), consistent with
  a strong Allee effect plus environmental noise and multi-year catastrophes; `catastrophe_events.csv` shows a plausible
  number of start events given probabilities and durations.
- Metapop run: patch occupancy increases from 1 occupied patch at `t=0` to 3 by ~year 10, consistent with dispersal +
  habitat enable schedule; patch-level “extinction risk” starts at 1.0 for initially-empty patches and declines as they
  are colonized (expected given the per-time-step definition `total == 0`).
- Habitat K plot matches config updates: patch_a increases K at year 20; patch_b decreases K at year 25; patch_c remains
  constant.
- Regional catastrophe events are logged with `scope=regional` and blank patch (shared region event), while local events
  include a concrete `patch` field; this matches the intended audit semantics.

## Next steps

- Expand examples/docs further as new advanced features build on these primitives (e.g., more biologically detailed
  density dependence and catastrophe parameterizations).

