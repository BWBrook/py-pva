# 2026-05-26 - macOS dev-box readiness

## Scope

Prepared `/Users/bwbrook/git/py-pva` for local work on Barry's Mac mini after the
repository was originally set up from a WSL workflow.

## What changed

- Confirmed local `main` tracks `origin/main` and is current after `git fetch --prune`.
- Created and synced `.venv` with `uv sync --frozen --dev --group desktop --python 3.12`.
- Included both development tooling and optional desktop packaging tooling locally:
  `ruff`, `mypy`, `pytest`, `mkdocs`, `build`, `pyinstaller`, and
  `pyinstaller-hooks-contrib`.
- No tracked source, config, or lockfile changes were required.

## Environment notes

- Host: `Mac-mini.lan` / Barry's Mac mini.
- OS: macOS 26.5, arm64.
- Repo runtime: CPython 3.12.13 in `.venv`.
- `pva doctor` passed with dependency versions:
  - `numpy 2.3.5`
  - `pandas 2.3.3`
  - `matplotlib 3.10.8`
  - `PyYAML 6.0.3`

## Verification

- `uv run ruff format --check .`: passed, 87 files already formatted.
- `uv run ruff check .`: passed.
- `uv run mypy`: passed, 38 source files checked.
- `uv run pytest -q`: passed, 142 tests.
- `uv run mkdocs build --strict`: passed.
- `uv run python -m build`: passed, producing wheel and sdist in `dist/`.
- `uv run python scripts/ci_smoke_run.py`: passed.
- `uv run pva explain example_params.yaml`: confirmed schema 11, 100 time steps,
  100 replicates, annual time step, seed 12345, single-population age structure,
  carrying capacity 500, posthoc cap density dependence, demo and environmental
  stochasticity enabled.
- `uv run pva run example_params.yaml --out artefacts/macos_readiness_example --overwrite`:
  produced the standard run folder with CSV/JSON/YAML outputs and three PNG plots.

## Artefact sanity notes

- Canonical example run summary: 100 replicates, 90 quasi-extinct,
  quasi-extinction probability 0.9, mean time to quasi-extinction 41.04 years.
- `trajectories.csv` had 10,100 rows and no NaNs in female, male, or total counts.
- No negative counts were present.
- Maximum total abundance was 500, matching the configured carrying capacity.
- `risk_by_generation.csv` had 101 rows; numeric risk metric columns had no NaNs,
  and final `fraction_at_or_below_threshold` was 0.9.
- Plot artefacts were non-empty:
  `trajectories.png`, `risk_over_time.png`, and `extinction_hist.png`.

## Next

- The priority roadmap queue is fully checked through WP-304; only backlog items
  remain to be promoted before another "Follow the roadmap" pass.
