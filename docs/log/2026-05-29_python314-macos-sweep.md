# 2026-05-29 - Python 3.14 macOS sweep

## Scope

Moved py-pva from the stale Python 3.12 development baseline to Python 3.14 on Barry's Mac mini, refreshed the locked
dependency set, rebuilt local artefacts, and ran a broad macOS functionality sweep.

## What changed

- Upgraded Homebrew `uv` from 0.11.16 to 0.11.17.
- Added `.python-version` with `3.14`.
- Updated active package/tooling metadata to Python 3.14:
  - `pyproject.toml` `requires-python`, classifier, Ruff target, and mypy target.
  - GitHub CI and desktop build workflows.
  - `bootstrap_env.sh`, README, Getting Started, desktop docs, user manual, and repo AGENTS guidance.
- Refreshed `uv.lock` with `uv lock --upgrade --python 3.14`.
- Rebuilt `.venv` from scratch with `uv sync --frozen --dev --group desktop --python 3.14`.
- Recorded the migration as WP-305 in `docs/roadmap.md` and as a decision in `docs/decisions.md`.
- Cleaned stale CPython 3.12 `__pycache__` files left from the earlier local readiness pass.

## Environment

- Host: `Mac-mini.lan` / Barry's Mac mini.
- OS: macOS 26.5, arm64.
- Runtime: CPython 3.14.4 in `.venv`.
- Tooling: `uv 0.11.17`, `ruff 0.15.15`, `mypy 2.1.0`, `pytest 9.0.3`, `pyinstaller 6.20.0`.
- Core runtime packages after refresh:
  - `numpy 2.4.6`
  - `pandas 3.0.3`
  - `matplotlib 3.10.9`
  - `PyYAML 6.0.3`

## Verification

- `uv lock --check`: passed.
- `uv sync --frozen --dev --group desktop --python 3.14 --dry-run`: no changes needed.
- `uv run pva doctor`: passed on Python 3.14.4.
- `uv run ruff format .`: reformatted 2 files for the newer Ruff style.
- `uv run ruff format --check .`: passed.
- `uv run ruff check .`: passed.
- `uv run mypy`: passed, 38 source files checked.
- `uv run pytest -q`: passed, 142 tests.
- `actionlint`: passed.
- `uv run mkdocs build --strict`: passed.
- `uv run python -m build`: produced wheel and sdist in `dist/`.
- `uv run python scripts/ci_smoke_run.py`: passed.

## Artefacts

Generated or regenerated:

- `artefacts/py314_example_run`
- `artefacts/1.0.0_acceptance`
- `artefacts/py314_manager_workflow`
- `artefacts/py314_cookbook_v1`
- `artefacts/py314_teaching`
- `artefacts/py314_example_library`
- `artefacts/py314_doctor_explain`
- `artefacts/py314_wp300_project_resume`
- `artefacts/py314_wp301_progress`
- `artefacts/py314_wp303_gis_roundtrip`
- `artefacts/py314_benchmarks`
- `artefacts/py314_sanity`
- `artefacts/py314_desktop_bundle_macos`

Desktop bundle:

- Built `py-pva_desktop_macos-arm64_v1.1.0.dev0_gafd40ad_2026-05-29.zip` using PyInstaller 6.20.0.
- Verified bundled `pva --help`, bundled `pva --version`, and bundled `pva-desktop --help`.
- PyInstaller reported optional platform-conditional warnings such as `user32`/`msvcrt`; the built CLI and desktop
  entrypoints still launched for smoke-level checks.

## Artefact sanity notes

- Canonical example run: 100 replicates, quasi-extinction probability 0.9, no NaNs in trajectory counts or risk metric
  columns, no negative counts, and max total 500.
- Acceptance bundle regenerated `run`, `compare`, `sweep`, `gsa`, and `metapop_run`; the metapop run had
  quasi-extinction probability 0.0 and no trajectory-count NaNs or negative counts.
- Deterministic no-noise sanity case kept all three replicates identical by generation.
- Catastrophe probability 1.0 sanity case dropped mean total from 200.0 at generation 0 to 22.0 at generation 1.
- Carrying-capacity sanity case confirmed post-update totals were bounded at 60; generation 0 still records the
  configured initial state before K enforcement, as expected.
- Active WSL/path drift scan found no live `/mnt/...`, `/home/bwbrook`, or WSL-specific runtime paths outside historical
  log notes.

## Next

- Continue R&D on Python 3.14 as the local baseline.
- If desktop bundle size matters later, review PyInstaller exclusions; it is currently functional but conservative.
