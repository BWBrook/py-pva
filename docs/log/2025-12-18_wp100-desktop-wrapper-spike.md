# 2025-12-18 — WP-100: Desktop wrapper spike

## Summary

Added a minimal **desktop runner/viewer** as a spike toward non-technical workflows.

- New console entrypoint: `pva-desktop` (Tkinter UI).
- New non-UI runner: `pypva.desktop_runner.run_desktop_job()` for scripted/GUI use.
- Desktop workflow writes standard run artefacts via the existing output contract, then optionally builds a static HTML
  report from those artefacts.

## Verification

- Tests: `uv run pytest -q tests/test_desktop_runner.py`
- Manual artefact check: ran a small example config via `run_desktop_job()` and confirmed required files exist.

## Artefacts

- Desktop-run demo (standard run folder + embedded HTML report):
  - `artefacts/desktop_run_2025-12-18_v0.3.0.dev2_wp100/`
  - `artefacts/desktop_run_2025-12-18_v0.3.0.dev2_wp100/report_html/index.html`

## Interpretation / sanity notes

- The run produced the expected standardized files (`config.normalized.yaml`, `run_metadata.json`, `summary.json`,
  `trajectories.csv`, `risk_by_generation.csv`) plus a derived `report_html/` folder.
- For the short-lived archetype demo, the quasi-extinction probability at the horizon is 1.0 with median time-to-event
  ~10 years, consistent with a fast life history plus stochasticity and occasional catastrophes.

## Next

- Implement WP-101 (project files) so the desktop wrapper can eventually load and run multi-scenario studies from a
  single file.
