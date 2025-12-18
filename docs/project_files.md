# Project files (multi-scenario studies)

py-pva supports a GUI-friendly **project file** format: a single YAML file that can define and run a multi-scenario
study end-to-end.

This is intended as a bridge toward desktop/GUI workflows (WP-101): rather than juggling many CLI commands and folders,
a user can define scenarios + analyses in one file and produce a single shareable output folder.

## CLI usage

Create a template:

```bash
pva project init --out my_project.yaml
```

Validate a project file:

```bash
pva project validate my_project.yaml
```

Normalize / migrate into the current project schema:

```bash
pva project migrate my_project.yaml --out my_project.normalized.yaml
```

Run the project end-to-end:

```bash
pva project run my_project.yaml --out results/my_project --overwrite
```

Optional runtime overrides:

```bash
# Use a single shared base seed across scenarios/analyses
pva project run my_project.yaml --out results/my_project --overwrite --seed 12345

# Override worker processes for simulation runs
pva project run my_project.yaml --out results/my_project --overwrite --workers 4
```

## Project schema (v1)

The schema is intentionally minimal and **strict** (unknown keys error out).

Top-level keys:

- `project_schema_version` (int): current = 1 (required; legacy files missing this are treated as v1 when migrated).
- `name` (str): project title (required).
- `description` (str|null): optional.
- `scenarios` (list): scenario definitions (required; ids must be unique).
- `compare` (mapping): compare settings (optional; defaults to enabled).
- `sweeps` (list): optional sweep definitions.
- `gsa` (list): optional GSA definitions.
- `execution` (mapping): execution settings (currently: `workers`).
- `reporting` (mapping): reporting settings (`build_html`, `build_pdf`, `no_plots`).

Example (minimal):

```yaml
project_schema_version: 1
name: My study
scenarios:
  - id: baseline
    config: baseline.yaml
  - id: intervention
    config: intervention.yaml
reporting:
  build_html: false
  build_pdf: false
  no_plots: true
```

## Output folder structure

`pva project run … --out <DIR>` writes a single report folder suitable for a GUI to consume:

- `project.normalized.yaml`: normalized snapshot of the project file (for auditability).
- `project_metadata.json`: schema + version metadata for the project run (includes `project_output_schema_version`).
- `project_scenarios.json`: one-row-per-scenario summary extracted from scenario run outputs.
- `scenarios/<scenario_id>/…`: standard per-scenario run output folders (same contract as `pva run`).
- `compare/…`: a standard compare report folder (same contract as `pva compare`, derived from the scenario folders).
- `sweeps/<sweep_id>/…`: sweep report folders (same contract as `pva sweep`).
- `gsa/<gsa_id>/…`: GSA report folders (same contract as `pva gsa`).

### Resume / caching behavior

When you re-run the same project into the same output folder (with `--overwrite`), py-pva will **reuse** existing
per-scenario run folders when the expected `config_hash` matches.

Notes:

- The config hash includes the resolved seed actually used. Passing `pva project run … --seed <X>` makes reuse
  deterministic and is recommended for fair comparisons.
- If the scenario config file does not set a seed and you do not pass `--seed`, py-pva treats an existing run folder as
  canonical and reuses its recorded `base_seed` on subsequent runs into the same output folder.
- Reuse status is recorded in `project_metadata.json` under `scenario_runs[].reused`.

## Migration guarantees (project files)

- `pva project migrate` is deterministic and safe to run repeatedly (idempotent on already-current files).
- The supported **project file schema** window is currently **v1 only** (this is a new format).

## Limitations

- The project format is a foundation for GUI workflows; it is not yet a full “study management” system (see roadmap
  WP-101).
- For simplicity, `compare` outputs are built by copying per-scenario run folders into `compare/scenarios/…` rather than
  using symlinks (more portable for ZIP bundles and Windows).
