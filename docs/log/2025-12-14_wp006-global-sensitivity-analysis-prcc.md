# 2025-12-14 — WP-006: Global sensitivity analysis (GSA) workflow (PRCC)

Work package: WP-006 (docs/roadmap.md)

## Summary

Implemented a seeded, offline global sensitivity workflow:

- new CLI: `pva gsa <config.yaml> --spec <gsa_spec.yaml> --out <dir>`
- method: Latin hypercube sampling (LHS) + PRCC sensitivity indices
- outputs: `gsa_samples.csv`, `gsa_indices.csv`, `gsa_metadata.json`, and `plots/prcc_bar.png`

## Verification (quality gates)

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -q
uv run python -m build
uv run mkdocs build -q
```

Result: all green (35 tests).

## Artefact Review Cycle (evidence)

Canonical GSA run:

```bash
uv run pva gsa \\
  artefacts/gsa_configs_2025-12-14_v0.3.0.dev1_wp006/base.yaml \\
  --spec artefacts/gsa_configs_2025-12-14_v0.3.0.dev1_wp006/gsa_spec.yaml \\
  --out artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006

uv run pva gsa \\
  artefacts/gsa_configs_2025-12-14_v0.3.0.dev1_wp006/base.yaml \\
  --spec artefacts/gsa_configs_2025-12-14_v0.3.0.dev1_wp006/gsa_spec.yaml \\
  --out artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006_repeat

diff -qr \\
  artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006 \\
  artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006_repeat
```

Result: byte-identical repeat run (no diff output).

## Interpretation notes (sanity)

Inspected:

- `artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006/gsa_indices.csv`
- `artefacts/gsa_run_2025-12-14_v0.3.0.dev1_wp006/plots/prcc_bar.png`

What I saw:

- Carrying capacity `K` has a negative PRCC (higher K → lower quasi-extinction probability), which matches intuitive
  expectations for this toy scenario.
- Environmental survival SD shows a positive PRCC (more variability → higher risk), also plausible.
- PRCC magnitudes are modest with only 30 samples; this is expected for a quick canonical run (and should be increased
  for real analyses).

## Docs

- `docs/config_reference.md` documents the GSA spec file format and outputs.
- `docs/interpretation.md` includes practitioner guidance on interpreting PRCC results.
