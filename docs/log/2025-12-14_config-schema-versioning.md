# 2025-12-14 — Config schema versioning + `pva migrate`

## Summary

Implemented explicit config schema versioning (`schema_version`) and a migration CLI command so older configs can be
rewritten into the current structured schema in a deterministic, auditable way.

## Changes

- Added top-level `schema_version` to configs (assumed current when omitted).
- Added `pva migrate <in.yaml> --out <out.yaml>` to rewrite legacy/current configs into the current schema.
- Added integration tests covering migration behavior and “newer schema version” rejection.
- Updated docs and README to document `schema_version` and `pva migrate`.
- Bumped dev version to `0.3.0.dev1` and refreshed `uv.lock`.

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (23 passed)
- `uv run python -m build` (wheel + sdist)
- `uv run mkdocs build -q`

## Artefacts produced + interpretation notes

- `artefacts/example_run_2025-12-14_v0.3.0.dev1/` and `_repeat/` (byte-identical via `diff -qr`)
  - `config.normalized.yaml` now includes `schema_version: 1` (sorted YAML, key may not appear at the top).
  - `run_metadata.json` reports `package_version: 0.3.0.dev1`; outputs contain no NaNs and no negative counts.
  - Quasi-extinction probability and risk-over-time curves look qualitatively consistent with prior runs (no model
    logic changes in this work package).

## Next

- Implement the next 1.0 roadmap items:
  - define and document the supported public API surface and add a compatibility test,
  - add cross-platform install smoke tests in CI (Linux/macOS/Windows).

