# 2025-12-18 — WP-102: GIS ingestion spike (ASCII grid → patches + K series)

## Summary

Implemented a minimal, offline-first GIS ingestion pipeline (spike) that converts **ESRI ASCII grids** into:

- patch summaries (`patches.csv`)
- per-patch carrying capacity time series (`k_by_patch.csv`)
- a generated metapopulation config (`generated_metapop_config.yaml`)
- a generated project file (`generated_project.yaml`)

CLI entrypoint:

```bash
pva gis ascii --patch-id <patch.asc> --k 0:<k.asc> --k 10:<k.asc> --base-config <config.yaml> --out <dir>
```

## Verification

- Tests: `uv run pytest -q tests/test_gis_ascii.py`
- Manual artefacts:
  - ran `pva gis ascii` on a tiny 5x5 synthetic grid set
  - ran `pva project run` on the generated project file to confirm it is runnable end-to-end

## Artefacts

- Demo inputs (ASCII grids):
  - `artefacts/gis_inputs_2025-12-18_wp102/`
- GIS ingestion outputs:
  - `artefacts/gis_ingestion_2025-12-18_v0.3.0.dev2_wp102/`
- Run-from-generated-project (sanity check):
  - `artefacts/gis_project_run_2025-12-18_v0.3.0.dev2_wp102/`

## Interpretation / sanity notes

- Patch K0 values match the expected sum-over-cells aggregation:
  - patch_1 = 120, patch_2 = 160, patch_3 = 80 at generation 0
- Habitat dynamics are reflected as patch updates:
  - patch_2 decreases at generation 10 (160 → 80)
  - patch_3 increases at generation 10 (80 → 120)
- The generated config and project file load cleanly and the generated project can be executed via `pva project run`,
  producing standard run artefacts under `scenarios/`.

## Limitations observed (expected for a spike)

- No spatial geometry/CRS semantics beyond a simple `cellsize`-based area calculation.
- Dispersal is not inferred; generated configs default to no emigration and an identity destination matrix.
