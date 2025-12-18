# GIS ingestion (spike)

py-pva includes a minimal, **offline-first** GIS ingestion helper intended as a spike toward habitat-to-metapopulation
workflows (WP-102).

The goal is to turn simple raster-like habitat inputs into:

- patch definitions (names, cell counts, K at generation 0),
- a per-patch K time series (time-varying habitat),
- a generated **metapopulation config** (`generated_metapop_config.yaml`),
- a generated **project file** (`generated_project.yaml`) that a GUI can run.

## Supported input format (v1)

Only **ESRI ASCII grids** (`.asc`) are supported in this spike.

Inputs:

- A *patch-id* grid: positive integer patch ids (`> 0`).
  - `0` and negative values are treated as background.
  - `NODATA_value` cells are ignored.
- One or more *K grids* (carrying capacity per cell), aligned to the patch-id grid.
  - K must be provided for **generation 0** and may be provided for additional generations.
  - See **K aggregation** below for how per-cell values are converted to patch-level `K_patch(t)`.

## CLI usage

```bash
# Generate patch summaries + a metapop config + a project file.
pva gis ascii \
  --patch-id patch_id.asc \
  --k 0:k0.asc \
  --k 10:k10.asc \
  --base-config example_params.yaml \
  --out results/gis_study \
  --overwrite
```

Optional flags:

```bash
# Copy inputs into <out>/inputs for shareable bundles
--copy-inputs

# Custom patch name prefix (default: patch_)
--patch-prefix patch_

# Scenario id used in the generated project (default: gis_metapop)
--scenario-id gis_metapop

# K aggregation mode (default: sum)
--k-aggregation sum|mean|area_weighted
```

## Outputs

The output directory contains:

- `patches.csv`: one row per patch (id, name, cell count, area, K0)
- `k_by_patch.csv`: long-format per-patch carrying capacity by generation
- `gis_metadata.json`: provenance + assumptions
- `generated_metapop_config.yaml`: metapopulation config with:
  - `model.metapopulation.patches[]` derived from the patch grid
  - patch `habitat.updates[]` derived from the K time series
  - default dispersal = no emigration + identity destination matrix
- `generated_project.yaml`: project file with one scenario pointing at the generated config

## Semantics and assumptions (spike)

- **Patch ids:** only positive integer ids are treated as patches.
- **K aggregation:** patch carrying capacity `K_patch(t)` is computed by aggregating per-cell values within each patch.
  Modes:
  - `sum` (default): `K_patch = round(sum(K_cell))`
    - Use this when the K grid values are already in “individuals per cell” units.
  - `mean`: `K_patch = round(mean(K_cell))`
    - Use this when per-cell values represent a patch-level K repeated across cells, or when you explicitly want
      patch K to be independent of patch area (uncommon; be explicit in reports).
  - `area_weighted`: `K_patch = round(sum(K_cell * cell_area))`, where `cell_area = cellsize^2`.
    - Use this when K grid values represent a density per unit area (e.g., individuals per km²) and the cellsize is
      meaningful.
- **Alignment:** to prevent silent spatial misalignment, all K grids must match the patch-id grid on:
  - `nrows x ncols`,
  - `cellsize`,
  - origin type (`xllcorner/yllcorner` vs `xllcenter/yllcenter`),
  - origin coordinates (`xll`, `yll`).
  K must not be NODATA, NaN, or negative in cells where a patch id is present.
- **Habitat dynamics:** when `K_patch(t)` changes across generations, an entry is added to
  `patches[].habitat.updates[]`.
  - If `K_patch(t) == 0`, the patch is treated as disabled from that generation onward.
- **Dispersal:** not inferred in this spike. Generated configs default to no dispersal (safe baseline).
- **Initial population:** derived from the `--base-config` initial age/stage distribution and allocated across patches in
  proportion to `K0` (clipped so `N0_patch ≤ K0_patch`).

## Limitations (spike)

- No CRS handling, no polygon geometry, and no adjacency/dispersal inference.
- Only ESRI ASCII grids are supported (no GeoTIFF/rasterio/geopandas in this spike).
- Patch K is treated as integer-valued carrying capacity; any fractional values are rounded during aggregation.

This is a starting point intended for validation and iteration, not a polished GIS pipeline.
