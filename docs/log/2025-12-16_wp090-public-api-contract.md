# 2025-12-16 — WP-090: Public API contract + compatibility policy

## What changed

* Defined an explicit public API contract for `import pypva`:
  * added `pypva.__api_version__`
  * exported `ConfigError`, `PVAConfig`, `PVAResult`, `RunMetadata` from the top-level namespace
  * documented the supported surface and a SemVer-style compatibility policy in `docs/public_api.md`
* Added CI enforcement:
  * a contract test locks the public symbol set (`pypva.__all__`) and checks key call signatures.

## Verification

* `uv run ruff format .`
* `uv run ruff check .`
* `uv run mypy`
* `uv run pytest`

## Notes

* This WP is aimed at reducing “API drift” risk before 1.0. The contract test makes additions/changes deliberate (and
  forces the docs to be updated in the same PR).

