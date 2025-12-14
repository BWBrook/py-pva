# 2025-12-14 — Public API documentation + cross-platform CI smoke

## Summary

Documented the supported `pypva` public API surface and added a library-level smoke test. Extended CI with a
cross-platform install smoke job to catch packaging/entrypoint regressions on macOS and Windows.

## Changes

- Added `docs/public_api.md` describing the stable `pypva.*` API surface and a minimal library usage example.
- Added `tests/test_public_api.py` to exercise `pypva.load_config`, `pypva.run`, and `pypva.write_outputs`.
- Updated `.github/workflows/ci.yml` with an `install_smoke` job (Linux/macOS/Windows) that runs `pva --help`.
- Updated MkDocs navigation and the engineering log index to include new pages/entries.

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (24 passed)
- `uv run mkdocs build -q`

## Notes

- No simulation/model logic or output formats changed in this work package, so no new canonical run folders were
  generated beyond the previous cycle.

