# 2025-12-14 — Beta Foundation: risk-over-time + scenarios + density dependence

## Summary

Implemented the first “Beta foundation” capabilities on top of the MVP release candidate:

- New decision-ready per-run artefact: `risk_by_generation.csv`.
- New scenario workflow: `pva compare` to generate a single comparative report folder.
- Added one alternative density dependence mode: `births_cap` (birth-limited density dependence) alongside the existing post-hoc thinning `posthoc_cap`.

## Verification (quality gates)

All local quality gates passed:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (15 passed)
- `uv run python -m build` (wheel + sdist)
- `uv run mkdocs build --strict`

## Artefacts produced (paths)

- Package build: `dist/py_pva-0.2.0-py3-none-any.whl`, `dist/py_pva-0.2.0.tar.gz`
- Docs build: `site/`
- Canonical single-scenario example outputs (and repeat for determinism):
  - `artefacts/example_run_2025-12-14_v0.2.0/`
  - `artefacts/example_run_2025-12-14_v0.2.0_repeat/`
- Two-scenario comparison outputs (and repeat for determinism):
  - `artefacts/compare_run_2025-12-14_v0.2.0/`
  - `artefacts/compare_run_2025-12-14_v0.2.0_repeat/`

## Interpretation notes

- `risk_by_generation.csv` appears coherent: at generation 0 the distribution matches the deterministic initial total (all 200 in the canonical example); over time mean/median/quantiles diverge as stochasticity accumulates.
- Comparison plot `artefacts/compare_run_2025-12-14_v0.2.0/plots/risk_over_time.png` shows a faster rise in quasi-extinction risk for `births_cap` vs `posthoc` under the chosen toy scenario.
  - This is expected because limiting births reduces “recovery” capacity compared with post-hoc thinning which can preserve a higher effective birth contribution in some replicates depending on composition.
- Determinism checks: both the canonical run and the compare run were byte-identical between repeated runs (`diff -qr`).

## Next steps

- Commit changes and generate a PI review bundle via `bash scripts/make_pi_review_zip.sh`.
