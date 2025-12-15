# 2025-12-15 — WP-020..023 Management actions (schedule + harvest + supplementation + translocation)

Implemented the first Vortex-class management actions workflow: scheduled and trigger-based interventions for both
single-population and metapopulation runs, with a standardized interventions log exported alongside the usual run
artefacts.

## What changed

- **Config schema v7**
  - Added `simulation.quasi_extinction` (structured thresholds + `criterion: any|all`) and migrated legacy
    `simulation.q_threshold` → `simulation.quasi_extinction.total`.
  - Added `simulation.time_step_unit` / `simulation.time_step_length` for output labelling (math remains unit-agnostic).
  - Added `model.actions` as an ordered list of interventions.
- **Action framework**
  - Implemented scheduled actions (`time_step`) and conditional actions (`trigger`) with per-action `max_applications`.
  - Added a standardized audit log export: `interventions_applied.csv`.
- **Actions implemented**
  - **Harvest** (`quota` / `proportional`) with optional targeting by sex + class indices and (for metapop) patch list.
  - **Supplementation** (stocking/head-start cohorts) adding individuals by sex×class.
  - **Translocation / reintroduction** as structured moves:
    - patch→patch moves with donor constraints (`strict` vs cap-to-available),
    - optional `from_patch: null` for “external source” releases.
- **Engine integration**
  - Actions apply at the **start of each time step**, after habitat updates in metapopulation runs and before demography.
  - Derived metrics (`risk_by_generation.csv`, time-to-event, summaries) respect the configured quasi-extinction
    thresholds/criterion.
- **Examples + tests**
  - Added example configs: `examples/actions_single.yaml`, `examples/actions_metapop.yaml`.
  - Added tests covering: schema migration, selective harvest, trigger-based supplementation, translocation strict/cap,
    and reproducibility including `interventions_applied.csv`.

## Verification (quality gates)

Ran locally:

- `uv run ruff format`
- `uv run ruff check`
- `uv run mypy`
- `uv run pytest -q`
- `uv run python -m build`
- `uv run mkdocs build --strict`

## Artefacts produced

New run folders under `artefacts/` (with `_repeat` runs for byte-identical reproducibility checks):

- `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp020-023/`
- `artefacts/actions_single_run_2025-12-15_v0.3.0.dev2_wp020-023/`
- `artefacts/actions_metapop_run_2025-12-15_v0.3.0.dev2_wp020-023/`

## Interpretation notes (sanity)

- **Scheduled harvest** produced an immediate visible drop in the single-population mean trajectory at the scheduled
  time step, and the risk-over-time curve rose earlier compared to baseline (plausible directionality).
- **Trigger-based supplementation** fired only when the configured threshold condition was met and was recorded in
  `interventions_applied.csv` with the observed metric value at time of triggering.
- **Metapopulation translocation** increased occupancy as expected when habitat-enabled patches became available; patch
  extinction risk curves dropped after recolonization and remained at 0 when patches stayed occupied.
- **Habitat dynamics and actions interacted coherently**: patch `K` schedules were reflected in the exported
  per-patch `carrying_capacity` series and the population responded without NaNs or negative counts.
- **Terminology and labelling**: plots/exports use quasi-extinction wording and label the x-axis using
  `simulation.time_step_unit` (default “years”).

## Next

- Promote WP-040 (density dependence library) once we have a clear biologically motivated set of functions and tests
  that preserve determinism and metapop compatibility.

