# 2025-12-18 — WP-300: Project output contract + caching/resume

## What changed

- Added a versioned **project output contract** for `pva project run`:
  - New module: `src/pypva/project_output_contract.py`
  - `project_metadata.json` now carries `project_output_schema_version` as the contract version.
  - `pva doctor --output-dir <project_dir>` reports project output schema compatibility separately from run outputs.
- Implemented **scenario-level caching/resume** for project runs:
  - Per-scenario run folders under `scenarios/<id>/` are reused when the expected `config_hash` matches.
  - If the scenario config has no explicit seed and the user does not pass `--seed`, an existing scenario folder is
    treated as canonical and its recorded `base_seed` is reused on subsequent runs into the same project output folder.
  - Reuse status is recorded in `project_metadata.json` under `scenario_runs[].reused`.

## Verification (tests + checks)

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q tests/test_project_cli.py`

## Artefacts (evidence)

Generated a small resume demo that runs the same project twice into the same output folder:

- Script: `scripts/run_wp300_project_resume_demo.py`
- Outputs: `artefacts/wp300_project_resume/`
  - `artefacts/wp300_project_resume/outputs/` (project output folder)
  - `artefacts/wp300_project_resume/resume_check.json` (captures reused flags pre/post)

### Interpretation notes (sanity)

- First run shows `scenario_runs[].reused == false` (fresh simulation).
- Second run shows `scenario_runs[].reused == true` for both scenarios (reuse hit).
- Scenario folders remain stable (no re-simulation) when config hash matches, which is the intended “resume” behavior.

