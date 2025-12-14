# 2025-12-14 — WP-010: Stage-structured support + unified internals (schema v3)

Completed WP-010 by unifying age-structured and stage-structured demography under a single internal transition-matrix
representation and extending the config schema to support explicit stage models.

## What changed

- Added `model.structure.kind: age|stage` (default `age`) to select age vs stage structure.
- Added stage-structured vital rates form (`female_transition_matrix` / `male_transition_matrix`) using **unconditional**
  survival+transition probabilities with per-column sums `<= 1` (death is the residual).
- Added `model.population.reproduction_stages` to explicitly select reproducing classes (recommended for stage models).
- Refactored stepping logic to allocate survivors via multinomial across destination classes (+ death bucket), with a
  deterministic analogue (floor + largest remainders) when demographic noise is off.
- Updated tests and docs for schema v3 + stage structure.

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (all tests passing)
- `uv run mkdocs build -q`

## Artefacts produced and inspected

- Stage-structured canonical run:
  - `artefacts/wp010_stage_run_2025-12-14/`
  - inspected plots:
    - `artefacts/wp010_stage_run_2025-12-14/plots/trajectories.png`
    - `artefacts/wp010_stage_run_2025-12-14/plots/risk_over_time.png`
    - `artefacts/wp010_stage_run_2025-12-14/plots/extinction_hist.png`

## Interpretation notes (sanity)

- The stage example grows rapidly until it hits `K=500`, then stays exactly at `K` as expected (strict `<=K` bound).
- Quasi-extinction risk is identically 0.0 in this scenario (threshold `q_threshold=20`), consistent with sustained high
  abundance; the histogram correctly reports no quasi-extinctions observed.
- No negative counts or NaNs observed in exports; `risk_by_generation.csv` shows sensible early growth then plateaus.

## Next

- Proceed to WP-011: metapopulation engine v1 (patches + dispersal + recolonization + patch-specific K).
