# Engineering log — 2025-12-14 — Inherited repo state

## Snapshot

This entry records the inherited state of the repository as found on **2025-12-14** (before any MVP restructuring work).

## What exists and appears to work

- A functional, script-first simulator (`main.py`) driving model logic in `src/`:
  - age-structured, two-sex population update (`src/population.py`)
  - vital rates with optional environmental noise (`src/vital_rates.py`)
  - catastrophe events (`src/catastrophe.py`)
  - replicate runner and a pandas-based summary (`src/simulation.py`)
  - basic plotting via matplotlib (`src/reporter.py`)
- A YAML example config file (`example_params.yaml`) matching `main.py` flags.
- A small pytest suite (`tests/test_simulation.py`) focused on deterministic limiting cases (noise off).
- A GitHub Actions workflow (`.github/workflows/ci.yml`) running `pytest` on Python 3.12.

## Gaps vs the stated mission (library-first + packaged + reproducible outputs)

- No `pyproject.toml` / build backend → not yet a pip-installable distribution with a console entrypoint.
- `src/` is currently used as an import package name, which conflicts with standard packaging conventions and the repo’s stated target import name `pypva`.
- Simulation uses global `numpy.random` state (via `np.random.seed(...)` and module-level random draws), which is deterministic but not composable and will complicate future parallelism.
- CLI does not yet produce a standardized output folder (normalized config, run metadata, trajectories export, plots) as required by the docs.
- CI does not enforce formatting/linting/type checks, and does not build the package or docs as quality gates.
- No `docs/log/` directory existed prior to this entry.

## Next steps (planned immediately)

1. Run the current tests and record results with exact command output in the next log entry.
2. Design and implement the MVP packaging layout:
   - move code under `src/pypva/`
   - add `pyproject.toml` with console script `pva`
   - introduce a minimal stable library API (`load_config`, `run`, `write_outputs`)
3. Replace global RNG usage with explicit `numpy.random.Generator` flow and a stable per-replicate seed schedule.
4. Add standardized CLI outputs (summary, trajectories export, plots, run metadata including version + config hash + seed schedule).
5. Extend CI to run ruff, mypy, pytest, build wheel/sdist, and build docs.

