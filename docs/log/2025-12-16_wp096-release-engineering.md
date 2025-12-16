# Engineering log — WP-096 release engineering for 1.0

Date: 2025-12-16

## Summary

Made “cut a release” a routine, auditable procedure: changelog discipline, version bump tooling, and packaging metadata
polish.

## What changed

- `CHANGELOG.md` now has a clear rolling `## Unreleased` buffer and a planned `1.0.0rc1` section.
- `docs/release_checklist.md` is upgraded to cover:
  - rc vs final release steps
  - executable quality gates
  - artefact review expectations
  - docs publish recipe (optional / network-dependent)
- Added `scripts/set_version.py` to bump `pyproject.toml` and `src/pypva/_version.py` together.
- Filled out packaging metadata in `pyproject.toml` (classifiers + URLs).

## Verification

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`
- `uv run python -m build`

## Interpretation / sanity notes

- The release checklist now points to concrete commands so the “release ceremony” is repeatable and low-risk.
- Packaging metadata is now sufficient for PyPI/GitHub releases to display useful project links.

