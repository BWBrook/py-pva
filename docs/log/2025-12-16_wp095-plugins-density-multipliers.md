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

