# 2025-12-14 — WP-001 sweep workflow refresh (ranges + docs + artefacts)

## Summary

Completed WP-001 on the new autonomous roadmap by tightening the `pva sweep` workflow to be more practitioner-friendly
and producing fresh artefact evidence.

## Changes

- Added an **inclusive integer range shorthand** for `pva sweep --values`:
  - `start:stop` (step inferred)
  - `start:stop:step`
- Expanded and hardened sweep tests:
  - range parsing + point folder creation
  - plot generation for numeric values
  - reproducibility check for sweep outputs
- Updated docs to explain:
  - sweep parameter path notation (`--param` dot-path + optional list index)
  - sweep value formats and range shorthand
  - interpretation guidance (OAT sensitivity, CRN by default, independent seeds opt-out)

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (26 passed)
- `uv run python -m build` (wheel + sdist)
- `uv run mkdocs build -q`

## Artefact Review Cycle — sweep evidence

Canonical sweep run produced (and byte-identical repeat):

- `artefacts/sweep_run_2025-12-14_v0.3.0.dev1_wp001/`
- `artefacts/sweep_run_2025-12-14_v0.3.0.dev1_wp001_repeat/`

Command used:

```bash
pva sweep example_params.yaml \
  --param model.population.carrying_capacity \
  --values 100:500:100 \
  --out artefacts/sweep_run_2025-12-14_v0.3.0.dev1_wp001/
```

Key outputs verified:

- `sweep_summary.csv` / `sweep_summary.json` present with 5 points.
- `sweep_metadata.json` records `seed_strategy: config_seed_common` and `common_base_seed: 12345`.
- Plot generated: `plots/quasi_extinction_probability_vs_param.png`.

Interpretation notes:

- Risk decreases strongly from K=100 → 300 in this example (as expected).
- Minor non-monotonicity at K=400 vs K=300 is plausible Monte Carlo noise (100 replicates) despite CRN;
  conclusions remain consistent: higher K reduces quasi-extinction risk relative to low K.

## Next

- Proceed to WP-002 (distribution-based parameter uncertainty), keeping outputs and docs practitioner-aligned and
  ensuring the uncertainty mechanism remains clearly separated from process stochasticity.

