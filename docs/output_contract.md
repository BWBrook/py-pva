# Output contract (versioned run folders)

py-pva treats output folders (from `pva run`, `pva compare`, `pva sweep`, `pva gsa`, and report packs)
as **versioned data products**.

Why:

- **Config schema** versioning controls *inputs* (`schema_version` in YAML).
- **Output schema** versioning controls *on-disk artefacts* (CSV/JSON/YAML files under an output directory).

This makes old runs usable after upgrades, which is essential for long-lived PVA studies.

## Output schema version

Run output folders include an `output_schema_version` integer in `run_metadata.json`.

- Current output schema: **v1**
- Supported window (1.0 stabilization policy): **v0..v1**

Notes:

- v0 refers to “legacy” output folders that predate explicit output schema versioning.
- Readers (`pva report`, `pva pdf`, `pva html`) must remain compatible within the supported window.

## Run outputs (`pva run ... --out <dir>`)

### Required artefacts (v1)

- `config.normalized.yaml` — the resolved config actually used (normalized + migrated)
- `run_metadata.json` — run metadata, including `output_schema_version`
- `summary.json` — key run metrics + configuration summary fields
- `trajectories.csv` — rectangular replicate-by-time export (female/male/total)
- `risk_by_generation.csv` — decision-ready risk-over-time table

Values that could not be calculated, such as the median time to quasi-extinction when no replicate reached it, are
`null` in JSON files. Folders written before this change may contain `NaN`, which strict JSON readers reject; py-pva
still reads them.

### Optional artefacts (v1)

Depending on config features, a run folder may also contain:

- `plots/*.png` (presentation artefacts)
- `observed_trajectories.csv`, `observed_by_generation.csv`, `observed_vs_true_by_generation.csv`
- `genetics_trajectories.csv`, `genetics_by_generation.csv`
- Metapopulation:
  - `patch_trajectories.csv`
  - `patch_risk_by_generation.csv`
  - `occupancy_by_generation.csv`
  - `patch_colonization_events.csv`
- Management actions and catastrophes:
  - `interventions_applied.csv`
  - `catastrophe_events.csv`

### Legacy run outputs (v0)

Legacy run folders may be missing some derived artefacts (for example `risk_by_generation.csv`).

Compatibility policy:

- `pva report` / `pva pdf` / `pva html` must still work by reconstructing a `PVAResult` from the core artefacts
  and regenerating derived tables/plots as needed.

## Compare outputs (`pva compare ... --out <dir>`)

Required artefacts:

- `compare_metadata.json` — scenarios + seed strategy
- `comparison_summary.csv` and `comparison_summary.json`
- `scenarios/<scenario_name>/...` — each scenario is a run output folder (v1 recommended)

Optional:

- `plots/risk_over_time.png`

## Sweep outputs (`pva sweep ... --out <dir>`)

Required artefacts:

- `sweep_metadata.json`
- `sweep_summary.csv` and `sweep_summary.json`
- `points/<value>/...` — each point is a run output folder

Optional:

- `plots/quasi_extinction_probability_vs_param.png`

## GSA outputs (`pva gsa ... --out <dir>`)

Required artefacts:

- `gsa_metadata.json`
- `gsa_samples.csv` (sampled inputs)
- `gsa_indices.csv` (computed indices; e.g., PRCC)

Optional:

- `plots/prcc_bar.png`

## Project outputs (`pva project run ... --out <dir>`)

Project output folders are produced by the **experimental** `pva project` workflow. They are still versioned, because a
future GUI needs a stable on-disk structure to consume.

Project output schema version lives in `project_metadata.json` under `project_output_schema_version`.

- Current project output schema: **v1**
- Supported window: **v0..v1**

Required artefacts (root):

- `project_metadata.json` — project-level metadata, including `project_output_schema_version`
- `project.normalized.yaml` — normalized project snapshot for auditability
- `project_scenarios.json` — one-row-per-scenario summary extracted from the per-scenario run outputs
- `scenarios/<scenario_id>/...` — per-scenario run folders (same contract as `pva run`)

Optional (root), depending on project definition:

- `compare/...` — same contract as `pva compare`
- `sweeps/<id>/...` — same contract as `pva sweep`
- `gsa/<id>/...` — same contract as `pva gsa`

## Failure modes (what to expect)

- If an output folder declares a schema version **newer** than this build supports, commands fail fast with a clear
  message telling you to upgrade py-pva.
- If required artefacts are missing, commands fail with a clear “missing file” message.
## Study-linked metadata

Runs produced through `pva study run` retain the normal run contract and add
study identity fields (`study_id`, `study_revision`, optional parent revision,
status, and lineage) to `run_metadata.json`; the same fields are recorded in
`project_metadata.json`.
