# 2025-12-16 — WP-091: Config schema policy + migration guarantees

## What changed

* Made the supported config schema window explicit in code and docs:
  * added `MIN_SUPPORTED_SCHEMA_VERSION` in the config loader (currently supports v1..v10).
  * clarified migration guarantees in `docs/config_reference.md`.
* Added migration fixtures and tests to prevent accidental schema drift:
  * fixtures for schema versions v1..v10 under `tests/fixtures/configs/`
  * tests enforce forward migration, idempotence for current schema, and rejection of newer-than-supported configs.

## Verification

* `uv run ruff format .`
* `uv run ruff check .`
* `uv run mypy`
* `uv run pytest`

## Notes

* The fixtures are intentionally minimal (tiny time horizon / replicates) and are meant to act as “golden inputs” for
  future schema evolution. If a migration ever requires semantic adjustment, it should be accompanied by:
  - a decision record,
  - a changelog note,
  - and an updated fixture/test explaining the change.

