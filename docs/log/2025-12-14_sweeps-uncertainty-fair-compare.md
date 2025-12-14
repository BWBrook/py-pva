# 2025-12-14 — 0.3.x Work Package: sweeps + uncertainty + fair compare defaults

## Summary

Implemented the next practitioner value block on top of the Beta foundation:

- Parameter sweep workflow: `pva sweep`
- Optional parameter uncertainty (epistemic) distinct from environmental stochasticity (process)
- Fair comparisons by default for `pva compare` (common random numbers), with deterministic common seed derivation
- Validation pack additions (toy deterministic equivalence + edge case tests)

## Verification (quality gates)

All local quality gates passed:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (20 passed)
- `uv run mkdocs build --strict`
- `uv run python -m build` (wheel + sdist)

## Artefacts produced (paths)

### Sweep run (canonical)

- `artefacts/sweep_run_2025-12-14_v0.3.0.dev0/`
- `artefacts/sweep_run_2025-12-14_v0.3.0.dev0_repeat/`

Key files:

- `sweep_summary.csv`, `sweep_metadata.json`
- per-point outputs under `points/`
- `plots/quasi_extinction_probability_vs_param.png`

### Uncertainty-enabled run (canonical)

- `artefacts/uncertainty_run_2025-12-14_v0.3.0.dev0/`
- `artefacts/uncertainty_run_2025-12-14_v0.3.0.dev0_repeat/`

Key files:

- Standard run artefacts, plus `summary.json` includes `parameter_uncertainty_enabled: true`.

### Fair-compare run (canonical)

- `artefacts/compare_fairseed_2025-12-14_v0.3.0.dev0/`
- `artefacts/compare_fairseed_2025-12-14_v0.3.0.dev0_repeat/`

Key files:

- `compare_metadata.json` contains:
  - `seed_strategy: derived_common_seed`
  - `common_base_seed: <uint32>`
- scenario outputs under `scenarios/`
- `plots/risk_over_time.png`

## Interpretation notes

- Sweep example (carrying capacity values 100→500) showed a monotone decrease in quasi-extinction probability over the chosen horizon, as expected.
- Fair-compare plot shows stable separation between scenarios; seed strategy is explicitly recorded, and both scenarios share the same base seed in `run_metadata.json`.
- Parameter uncertainty run produced a broader time-to-quasi-extinction distribution even with demo/env noise disabled, consistent with “uncertainty about mean rates” being the driver.

## Next steps

- Commit and push the changes.
- Generate a PI review bundle via `bash scripts/make_pi_review_zip.sh` and upload the `.zip` + `.sha256`.
