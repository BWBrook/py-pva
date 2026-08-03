# 2026-08-03 — Lean core and config migration boundary

## Change

- Isolated flat legacy conversion and schema inference/migrations v1–v11 in
  `pypva._config_migrations`.
- Kept v11 parsing, dataclasses, validation, public imports, and the v1 minimum
  compatibility window in the canonical config implementation.
- Documented the stable core, experimental annex, and frozen-adapter policy.

## Verification

- TDD red: the new adapter test initially failed at collection because
  `pypva._config_migrations` did not exist.
- TDD green: `uv run pytest -q tests/test_config_migrations.py` (`1 passed`).
- Focused config/CLI checks: `49 passed`.
- Full suite: `uv run pytest -q` (`144 passed`).
- Quality: `uv run ruff check src tests`, `uv run ruff format --check src tests`,
  and `uv run mypy` all passed.
- Packaging: `uv run python -m build` produced
  `dist/py_pva-1.1.0.dev0.tar.gz` and
  `dist/py_pva-1.1.0.dev0-py3-none-any.whl`.
- Docs: `uv run mkdocs build --strict` passed (with the repository's existing
  unlisted-page notices).
- Canonical example: `artefacts/lean-core-policy-example-20260803/` wrote
  schema v11 metadata, 100 replicates, 10,100 trajectory rows, totals in
  `[0, 500]`, and risk in `[0, 0.9]`; no negative or NaN totals were found.

## Interpretation

The adapter is a compatibility boundary only; it does not participate in
simulation execution.  A future cutoff for pre-v11 schemas remains a separate
decision and should wait for evidence of actual historical-config usage.
