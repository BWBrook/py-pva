# 2025-12-18 — WP-101: Project files (multi-scenario studies)

## Summary

Implemented a first version of **project files**: a GUI-friendly YAML format that can define and run multi-scenario
studies end-to-end.

Key pieces shipped:

- `pypva.project` implements:
  - schema/version validation (`project_schema_version: 1`)
  - migration of legacy “v0” (missing version) → v1
  - a runner that writes a single structured output folder (`scenarios/`, derived `compare/`, optional `sweeps/`, `gsa/`)
- CLI: `pva project init|validate|migrate|run`
- Docs: `docs/project_files.md`
- Tests: `tests/test_project_cli.py`

## Verification

- Tests: `uv run pytest -q tests/test_project_cli.py`
- Spot-checked artefacts produced by `pva project run` for expected folder layout + readable summary tables.

## Artefacts

- Demo project file:
  - `artefacts/project_demo_2025-12-18_wp101.yaml`
- Demo output folder (two scenarios + derived compare + HTML report packs):
  - `artefacts/project_run_2025-12-18_v0.3.0.dev2_wp101/`

## Interpretation / sanity notes

- Output structure matches the intended GUI contract:
  - per-scenario standardized run folders under `scenarios/<id>/`
  - a derived compare report under `compare/` (including `comparison_summary.csv/json` + `plots/`)
  - `project.normalized.yaml` + `project_metadata.json` support auditability and future GUI ingestion.
- In the demo, both archetype scenarios hit quasi-extinction with probability 1.0 by the horizon (stochastic toy
  examples), but the long-lived archetype shows a longer median time-to-quasi-extinction than the short-lived one,
  consistent with qualitative expectations.

## Next

- Implement WP-102 (GIS ingestion spike) to generate patch inputs and a project/config scaffold directly from simple
  raster-like habitat inputs.
