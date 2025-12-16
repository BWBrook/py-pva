# 2025-12-16 — WP-092: Output contract v1 + backwards-compatible readers

## What changed

* Added explicit output schema versioning:
  * `run_metadata.json` now includes `output_schema_version` (separate from config `schema_version`).
  * Introduced `src/pypva/output_contract.py` defining the output schema window and required artefacts.
* Hardened readers for backwards compatibility:
  * `read_run_outputs()` supports legacy v0 run folders (missing `output_schema_version` and possibly missing derived
    artefacts).
  * `pva report --out ...` regenerates `risk_by_generation.csv` if missing and writes updated run metadata.
* Documented the output contract in `docs/output_contract.md`.

## Verification

* `uv run ruff format .`
* `uv run ruff check .`
* `uv run mypy`
* `uv run pytest`
* `uv run mkdocs build --strict`

## Notes / sanity

* Added a small “legacy output folder” fixture (`tests/fixtures/outputs/run_v0/`) to ensure older run folders remain
  readable and reportable after upgrades.
* Numeric determinism guarantees remain focused on CSV/JSON/YAML artefacts. Plot byte identity is not treated as a
  contract item.

