# Engineering log — WP-093 internal modularization

Date: 2025-12-16

## Summary

De-risked the largest “monolith” modules by moving their implementation bodies into explicitly-internal modules, while
preserving stable import paths for users.

## What changed

- Public wrapper modules are now thin/stable:
  - `pypva.config` → imports from `pypva._config_impl`
  - `pypva.simulation` → imports from `pypva._simulation_impl`
  - `pypva.cli` → imports from `pypva._cli_impl`
- The internal modules contain the full implementations and are labeled as internal (not part of the public contract).
- `docs/architecture.md` describes the wrapper/impl layout so future refactors can proceed without breaking external
  callers.

## Verification

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`

## Interpretation / sanity notes

- No user-facing behavior changes were intended; this was a packaging/maintainability change to make future internal
  refactors safer.
- Public import paths (`import pypva`, `from pypva import cli`, etc.) remained stable.
- All tests passed after the refactor, including CLI integration tests and determinism checks.

