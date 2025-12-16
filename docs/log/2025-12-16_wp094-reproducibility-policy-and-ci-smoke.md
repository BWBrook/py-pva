# Engineering log — WP-094 reproducibility policy + cross-platform smoke

Date: 2025-12-16

## Summary

Made reproducibility promises explicit (numeric contract vs plots) and added a tiny cross-platform runtime smoke that
actually runs `pva run` on Linux/macOS/Windows in CI.

## What changed

- Docs now state an explicit reproducibility policy:
  - numeric artefacts (CSV/JSON/YAML) are the reproducibility contract,
  - plots are derived/presentation artefacts and not required to be bit-identical across platforms.
  - parallel replicates (`--workers`) must preserve numeric results (when plots disabled).
- Added `scripts/ci_smoke_run.py` and wired it into `.github/workflows/ci.yml` for the OS matrix smoke.

## Verification

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`
- `uv run python scripts/ci_smoke_run.py`

## Interpretation / sanity notes

- The new CI smoke uses `--no-plots` and checks required artefacts + basic numeric sanity (probabilities in [0,1]),
  avoiding brittle “plot bytes must match” assumptions across OS/font backends.
- The smoke run produced a valid output folder including `run_metadata.json` with `output_schema_version`.

*** Add File: docs/log/2025-12-16_wp095-plugins-density-multipliers.md
# Engineering log — WP-095 plugins/extension points v1

Date: 2025-12-16

## Summary

Introduced a minimal, documented plugin mechanism (v1) so third parties can add new density-dependence multiplier
functions without editing core.

## What changed

- New module: `pypva.plugins`
  - loads density multiplier plugins via Python entry points (`pypva.density_multipliers`)
  - supports programmatic registration for notebook/interactive workflows
- Density dependence config now accepts plugin-provided `kind` names in addition to built-ins.
- Docs added: `docs/plugins.md` (interface + security stance).
- In-repo examples: `examples/plugins/` and a test-only plugin module under `tests/plugins/`.

## Verification

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`

## Interpretation / sanity notes

- The plugin interface is intentionally narrow (multiplier in [0,1] as a function of `N/K`) to preserve determinism and
  probability semantics for survival transitions.
- Unknown plugin names fail fast at config validation with a clear message; plugin load failures are surfaced without
  CLI stack traces.

*** Update File: docs/log/README.md
@@
 - 2025-12-16_wp091-config-schema-policy-and-tests.md
 - 2025-12-16_wp092-output-contract-v1-and-readers.md
 - 2025-12-16_wp093-modularization.md
+- 2025-12-16_wp094-reproducibility-policy-and-ci-smoke.md
+- 2025-12-16_wp095-plugins-density-multipliers.md
