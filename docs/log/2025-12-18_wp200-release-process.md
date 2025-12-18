# 2025-12-18 — WP-200: Release line strategy (branching + version semantics)

## What changed

- Added `docs/release_process.md` documenting:
  - version semantics (`.devN`, `rcN`, final),
  - release branch strategy (`release/1.0`),
  - and **Stable vs Experimental** scope for 1.0.
- Wired the new page into MkDocs nav (`mkdocs.yml`) and the docs home (`docs/index.md`).
- Labeled experimental CLI entry points in help output (`pva project`, `pva gis`, `pva fit`, `pva score`) to align UX
  with the stability tiers documented for 1.0.
- Recorded the release-line + stability-tier decision in `docs/decisions.md`.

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

- Wheel + sdist: `dist/`
- Docs build: `site/`
- Canonical run outputs: `artefacts/wp200_example_run/`

### Interpretation notes (sanity)

- Risk-over-time curve is monotone increasing and ends near ~0.9 by year 100, consistent with the quasi-extinction
  probability in `summary.json`.
- Trajectories are non-negative and show mixed fates across replicates (some persisting, many declining), consistent
  with the histogram of time-to-quasi-extinction.
- No NaNs or negative counts are present in the numeric outputs (`trajectories.csv`, `risk_by_generation.csv`,
  `summary.json`), aside from expected blank threshold columns when sex-specific thresholds are not configured.

## Next steps

- WP-201: bump version to `1.0.0rc1`, write a coherent `CHANGELOG.md` RC entry, and add a scripted acceptance-runner
  that regenerates the `artefacts/rc1_acceptance/` bundle deterministically.

