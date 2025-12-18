# Desktop Linux CI + docs refresh

Date: 2025-12-18

## Summary

This session tightened “user-facing” and “distribution” surfaces after the WP-302/WP-304 pushes:

- Added **Linux** to the desktop bundle CI workflow (PyInstaller) so we upload Windows/macOS/Linux bundles.
- Refreshed **README.md** and **GETTING_STARTED.md** to reflect the current feature envelope and to point users to the
  cookbook/teaching materials.
- Updated `docs/desktop.md` and `docs/decisions.md` to keep packaging documentation coherent.

## Evidence / verification

Quality gates run locally:

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`
- `uv run python -m build`

## Notes

- Linux desktop bundles are still “portable folders in a ZIP” (not AppImage/`.deb`/`.rpm`). This is intentional as a
  first step toward broader adoption; a more polished Linux packaging format can be evaluated later once the desktop UI
  and project workflows stabilize further.

