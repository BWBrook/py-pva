# 2025-12-15 — WP-070..072: Reporting packs + example library expansion

## Scope

- WP-070: PDF manager report pack
- WP-071: Static HTML manager report pack
- WP-072: Example library expansion + validation guardrails

## What changed

- Added `pva pdf` and `pva html` CLI subcommands to generate shareable reports from:
  - a **run** output folder, or
  - a **compare** output folder.
- Reports are built **without re-running simulations**:
  - tables are rendered from standardized CSV/JSON artefacts,
  - plots are regenerated from run artefacts into the report outputs.
- Expanded `examples/` with two additional archetype configs:
  - `examples/archetype_short_lived.yaml`
  - `examples/archetype_long_lived.yaml`
- Added a test to ensure example configs (excluding non-run datasets like `life_table_toy.yaml`) always load and validate
  against the current schema.

## Artefacts produced (Artefact Review Cycle)

Build artefacts:

- `dist/py_pva-0.3.0.dev2-py3-none-any.whl`
- `dist/py_pva-0.3.0.dev2.tar.gz`
- `site/` (MkDocs build)

Canonical run + report packs:

- Run (no plots): `artefacts/wp070-072_run_2025-12-15/`
- PDF report: `artefacts/wp070-072_run_report_2025-12-15.pdf`
- HTML report: `artefacts/wp070-072_run_report_2025-12-15_html/`

Canonical compare + report packs:

- Compare (no plots): `artefacts/wp070-072_compare_2025-12-15/`
- PDF report: `artefacts/wp070-072_compare_report_2025-12-15.pdf`
- HTML report: `artefacts/wp070-072_compare_report_2025-12-15_html/`

## Sanity / interpretation notes

- The run report regenerated the standard plots from the run folder and produced expected shapes:
  - trajectories show strong stochastic variation and a declining mean total,
  - quasi-extinction risk curve increases over time and reaches ~0.9 by the horizon for the canonical example,
  - time-to-quasi-extinction histogram is concentrated in mid-to-late years, with some late failures near the horizon.
- The compare report showed clear scenario separation:
  - `actions_single` has substantially lower quasi-extinction risk by its shorter horizon than the baseline,
  - the comparative risk-over-time plot in the report reflects that difference cleanly.
- PDF and HTML outputs are self-contained and suitable for offline sharing (no server required).

## Verification

- `uv run ruff format`
- `uv run ruff check`
- `uv run mypy`
- `uv run pytest`
- `uv run python -m build`
- `uv run mkdocs build`

## Next

- Roadmap proceeds to the next unchecked WP block after 0.9.x reporting polish.
