# Engineering log — WP-097 1.0.0rc1 → 1.0 stabilization pass

Date: 2025-12-16

## Summary

Ran an explicit stabilization loop focused on contract-setting and “manager workflow” reliability:

- validated the example library end-to-end (covers most feature surfaces),
- validated practitioner workflows end-to-end (init→run→report→pdf/html; compare→report→pdf/html),
- tightened `pva report` to support non-run folders (compare/sweep/gsa) without stack traces.

## Artefacts produced

- Example library run: `artefacts/wp097_example_library_2025-12-16/`
  - contains per-example standardized run outputs + plots
- Manager workflow run: `artefacts/wp097_manager_workflow_2025-12-16/`
  - includes:
    - `run/` (init→run→report output + plots)
    - `run_report.pdf`
    - `run_report_html/`
    - `compare/` (compare→report output + plots)
    - `compare_report.pdf`
    - `compare_report_html/`

## Interpretation / sanity notes (3–7 bullets)

- Canonical example (`example_params.yaml`) produced coherent risk-over-time and trajectories plots; quasi-extinction risk
  increased over time and trajectories showed expected variability under stochasticity.
- Stage-structured example (`examples/stage_params.yaml`) stayed viable under the configured parameters; no
  quasi-extinctions observed (as expected for a high-survival/high-fertility toy model).
- Metapopulation examples produced occupancy and per-patch outputs; correlated catastrophes generated synchronized shocks
  as configured.
- Manager workflow smoke used a deliberately small config; it quasi-went-extinct immediately (threshold too high for that
  tiny initial population), which is acceptable for a smoke test but highlights why templates should be edited before
  real use.
- PDF/HTML report packs were generated successfully from both run and compare folders.
- `pva report` now regenerates plots for run/compare/sweep/gsa output folders; this reduces brittleness for practitioner
  workflows that often start from an output folder rather than a config.

## Verification

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`
- `uv run python -m build`

