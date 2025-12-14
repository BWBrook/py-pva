# 2025-12-14 — WP-004: Validation pack v1 (toy matrix equivalence + edge cases)

Work package: WP-004 (docs/roadmap.md)

## Summary

Added a first “validation pack” focused on scientific credibility and edge-case stability:

- strengthened the deterministic toy matrix-equivalence test
- added edge-case tests (`time_steps=0`, initial quasi-extinct at generation 0, catastrophe p=1/m=1, and K-bounding)
- documented the model event ordering and what the validation does/does not guarantee

## Verification (quality gates)

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -q
```

Result: all green (32 tests).

## Artefact Review Cycle (evidence)

Build artefacts:

```bash
uv run python -m build
uv run mkdocs build -q
```

Canonical run (reproducibility check):

```bash
uv run pva run example_params.yaml --out artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004
uv run pva run example_params.yaml --out artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004_repeat
diff -qr artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004 artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004_repeat
```

Result: byte-identical repeat run (no diff output).

## Interpretation notes (sanity)

Inspected:

- `artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004/plots/trajectories.png`
- `artefacts/example_run_2025-12-14_v0.3.0.dev1_wp004/plots/extinction_hist.png`

What I saw:

- Trajectories show a wide spread: many replicates crash below the threshold (padded to zero afterward), while some
  persist at moderate/high abundance under `K=500`. This is qualitatively consistent with environmental + demographic
  noise being enabled in the canonical example.
- Time-to-quasi-extinction histogram is broad with a tail to late times, matching the trajectory spread.
- Reproducibility remains strict (byte-identical outputs with the fixed seed).

## Docs

- Added `docs/validation.md` and linked it in MkDocs navigation.
- Documented the within-step event order and the post-survival (“post-breeding”) census timing assumption.
