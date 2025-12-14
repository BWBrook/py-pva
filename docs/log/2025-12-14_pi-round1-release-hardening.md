# Engineering log — 2025-12-14 — PI Round 1 release hardening

This entry records changes made in response to “PI Review — Round 1” to move the repo from “internal MVP complete” to “0.1.0 release-candidate quality”.

## What changed

### Seed override correctness

- `pva run --seed X` now produces a single resolved config (including the actual seed used) and exports that resolved config to `config.normalized.yaml`.
- Export now remains hash-consistent when a user overrides the seed at runtime.

### Quasi-extinction terminology

- User-facing summary metrics now use quasi-extinction terminology:
  - `quasi_extinction_probability`, `mean_time_to_quasi_extinction`, etc.
- Plot labeling avoids implying literal extinction unless `q_threshold == 0`.

### CLI error handling

- Common runtime/export errors now print short, actionable messages without tracebacks and exit with code `3` (config errors remain exit code `2`).
- Running into a non-empty output directory without `--overwrite` is handled cleanly and tested.

### Release artefacts docs

- Added `CHANGELOG.md` for the pending `0.1.0` release candidate.
- Added a practitioner-facing interpretation guide: `docs/interpretation.md` and linked it into MkDocs.

## Verification (quality gates)

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`

## Artefact Review Cycle (canonical example)

Built artefacts:

- Wheel/sdist built via `uv run python -m build` (outputs in `dist/`).
- Docs built via `uv run mkdocs build --strict` (output in `site/`).

Canonical example run (installed wheel in a clean venv):

- `pva run example_params.yaml --out artefacts/example_run_2025-12-14`
- Reproducibility check: a second run to `artefacts/example_run_2025-12-14_repeat` was byte-identical (verified via `diff -qr`).

Interpretation notes:

- Summary reports quasi-extinction probability 0.96 for `q_threshold: 50` with mean time-to-quasi-extinction ~39.
- Carrying capacity is strictly respected (`max_total == 500` in exported trajectories).
- Plots are coherent and correctly labeled as quasi-extinction.

