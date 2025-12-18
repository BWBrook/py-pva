# 2025-12-18 — WP-301: Progress/events streaming (CLI + desktop + project)

## What changed

- Added a structured progress event interface:
  - `src/pypva/progress.py` (`ProgressEvent`, `ProgressCallback`)
- Simulation runner emits progress events without affecting determinism:
  - `pypva.simulation.run_simulation(..., progress=...)`
  - events: `simulation_start`, `simulation_replicate_done`, `simulation_done`
- CLI progress (opt-in):
  - `pva run --progress`
  - `pva compare --progress` (per-scenario prefix)
  - `pva project run --progress` (scenario-level + per-scenario replicate progress)
- Desktop spike now uses determinate progress updates (no more “spinner only”):
  - `src/pypva/desktop.py` wires progress events from `run_desktop_job` into the Tk UI queue.

## Verification (tests + checks)

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (includes:
  - `tests/test_progress_events.py` ensures progress callbacks do not change results,
  - CLI integration checks for `--progress`,
  - desktop runner progress callback smoke.)

## Artefacts (evidence)

Generated a progress demo bundle:

- Script: `scripts/run_wp301_progress_demo.py`
- Outputs: `artefacts/wp301_progress_demo/`
  - `cli_run_stderr.txt` shows replicate progress for `pva run --progress`
  - `cli_project_stderr.txt` shows scenario-level + replicate progress for `pva project run --progress`
  - `desktop_progress_events.json` captures structured progress events emitted during a desktop-runner job

### Interpretation notes (sanity)

- CLI progress is **opt-in** and prints to stderr; standard stdout outputs remain unchanged.
- Numeric artefacts are unchanged by enabling progress (verified by `tests/test_progress_events.py`).
- Project progress provides both scenario boundaries and within-scenario replicate progress, which is the right granularity
  for GUI integration.

