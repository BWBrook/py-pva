# 2025-12-14 — WP-002: Parameter uncertainty as distributions (schema v2)

Work package: WP-002 (docs/roadmap.md)

## Summary

Implemented schema v2 parameter uncertainty as explicit **multiplier distributions** (survival/fertility/K),
sampled once per replicate using a dedicated RNG stream, with migration support from the v1 `sd_*` fields.

## Verification (quality gates)

Ran:

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -q
```

Result: all green (27 tests).

## Artefact Review Cycle (evidence)

Build artefacts:

```bash
uv run python -m build
uv run mkdocs build -q
```

Canonical uncertainty run (schema v2 config):

```bash
uv run pva run artefacts/uncertainty_configs_2025-12-14_v0.3.0.dev1_wp002/uncertainty_v2.yaml \\
  --out artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002

uv run pva run artefacts/uncertainty_configs_2025-12-14_v0.3.0.dev1_wp002/uncertainty_v2.yaml \\
  --out artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002_repeat

diff -qr \\
  artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002 \\
  artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002_repeat
```

Result: byte-identical repeat run (no diff output).

## Interpretation notes (sanity)

Inspected:

- `artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002/plots/trajectories.png`
- `artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002/plots/extinction_hist.png`
- `artefacts/uncertainty_run_2025-12-14_v0.3.0.dev1_wp002/summary.json`

What I saw:

- Replicate trajectories separate into two visible groups: some crash to quasi-extinction early, others stabilize near
  a capacity-dependent plateau. This matches the intended effect of *between-replicate* parameter sampling.
- The histogram shows a spread of times-to-quasi-extinction (~4–21 generations) for the quasi-extinct subset; this is
  consistent with deterministic process noise being off and variation driven by parameter multipliers.
- `summary.json` contains `parameter_uncertainty` stats (mean/sd/min/max) for sampled multipliers and the resulting
  realized carrying capacities (when K uncertainty is enabled).
- No negative counts were observed, and risk exports contained no NaN/Inf strings in this run.

## Notes for next work package

- The v1 uncertainty config shape (`sd_survival`, `sd_fertility`) is still supported via migration/inference, but docs now
  describe schema v2 as the canonical form.
