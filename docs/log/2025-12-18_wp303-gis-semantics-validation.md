# WP-303 — GIS ingestion semantics + validation expansion (2025-12-18)

## Summary

- Added explicit K aggregation modes to `pva gis ascii`: `sum`, `mean`, and `area_weighted`.
- Added strict grid alignment checks (dims + cellsize + origin type + origin coordinates) to prevent silent misalignment.
- Added GIS validation fixtures + tests for aggregation modes and common misuse (misaligned cellsize).
- Produced round-trip artefacts: ingest → generate project → run project → generate report.

## Evidence

- Tests: `uv run pytest -q tests/test_gis_ascii.py`
- Round-trip artefacts: `uv run python scripts/run_wp303_gis_roundtrip_demo.py --out artefacts/wp303_gis_roundtrip --overwrite`

## Interpretation / sanity checks

- Aggregation behaves as intended (see `artefacts/wp303_gis_roundtrip/k0_aggregation_comparison.json`):
  - `sum` produces patch-level K that scales with patch size (sum over cells).
  - `mean` produces patch-level K that is independent of patch size (area ignored; deliberate opt-in).
  - `area_weighted` scales `sum` by `cell_area = cellsize^2` (treats K grid as a density surface).
- In the round-trip project run (`artefacts/wp303_gis_roundtrip/project_run/scenarios/gis_demo`), patch 2 carrying
  capacity drops from 86 → 50 at generation 10 (visible in `patch_trajectories.csv` and
  `plots/patch_carrying_capacity_over_time.png`), and the patch population shows a matching drop at that time step.
- The self-contained report folder (`artefacts/wp303_gis_roundtrip/scenario_report`) regenerates plots without
  re-simulation and is suitable for sharing.
- No NaNs/negative K values were observed in the demo run; the misalignment guardrail is covered by a test and produces
  a short actionable error (cellsize mismatch).

