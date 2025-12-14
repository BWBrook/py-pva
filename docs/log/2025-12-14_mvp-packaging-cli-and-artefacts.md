# Engineering log — 2025-12-14 — MVP packaging, CLI, and artefact review

## What changed (MVP implementation)

- Added packaging via `pyproject.toml` (PEP 517) with distribution name `py-pva` and import package `pypva`.
- Implemented a stable minimal library API in `pypva`:
  - `load_config(path)` (supports both the new sectioned schema and the legacy flat YAML schema)
  - `run(config, seed=...)`
  - `write_outputs(config, result, out_dir, ...)`
- Implemented `pva` CLI (`pypva.cli`) with subcommands:
  - `pva init --out ...`
  - `pva validate ...`
  - `pva run ... --out ... [--overwrite] [--seed ...] [--no-plots]`
- Replaced global RNG usage with explicit `numpy.random.Generator` plumbing and per-replicate seeds derived from `SeedSequence(...).spawn(...)`.
- Standardized output artefacts written by `pva run`:
  - `config.normalized.yaml`
  - `run_metadata.json` (version, config hash, seed schedule, python/platform, numpy/pandas versions)
  - `summary.json`
  - `trajectories.csv`
  - `plots/trajectories.png`, `plots/extinction_hist.png` (unless `--no-plots`)

## Quality gates (local evidence)

All commands below were run on 2025-12-14 and succeeded:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`

## Build artefacts (wheel + sdist)

- Built with: `uv run python -m build`
- Outputs:
  - `dist/py_pva-0.1.0-py3-none-any.whl`
  - `dist/py_pva-0.1.0.tar.gz`

Installability check (clean venv):

- `python -m pip install dist/py_pva-0.1.0-py3-none-any.whl`
- Verified: `pva --version` prints `pva 0.1.0` and `import pypva; print(pypva.__version__)` prints `0.1.0`.

## Docs build

- Built with: `uv run mkdocs build --strict`
- Output directory: `site/`

## PI review snapshot (zip)

- Created: `py-pva_pi-review_2025-12-14.zip`
- Contents: source tree + `dist/` (wheel/sdist) + `site/` (built docs) + `artefacts/` (example run outputs), excluding VCS metadata and caches.

## Canonical example run outputs (Artefact Review Cycle)

Command (from a clean venv with only the built wheel installed):

- `pva run example_params.yaml --out artefacts/example_run_2025-12-14`

Output folder:

- `artefacts/example_run_2025-12-14/`
  - `config.normalized.yaml`
  - `run_metadata.json`
  - `summary.json`
  - `trajectories.csv`
  - `plots/trajectories.png`
  - `plots/extinction_hist.png`

Reproducibility check:

- A second run with the same config+seed produced byte-identical outputs:
  - `artefacts/example_run_2025-12-14_repeat/`
  - `diff -qr artefacts/example_run_2025-12-14 artefacts/example_run_2025-12-14_repeat` returned no differences.

## Interpretation notes (sanity)

- The trajectories plot shows replicate trajectories with a mean that trends downward over time, and a subset persisting longer; this matches a stochastic decline regime under the chosen vital rates and quasi-extinction threshold.
- Carrying capacity is respected in the exported data: maximum total observed in `trajectories.csv` is exactly 500 with `carrying_capacity: 500` (strict `<= K` bound enforced, including stochastic thinning).
- No negative population values appear in exports; quasi-extinct runs remain at zero after reaching the threshold (verified by scanning `trajectories.csv`).
- Summary metrics are plausible for the scenario: quasi-extinction probability 0.96 over 100 time steps with mean time-to-quasi-extinction ~39 (q-threshold 50).

## Next steps

- Tightened carrying-capacity enforcement so totals never exceed `K` (now strict, including in stochastic mode) and added a regression test.
- Add a lightweight config reference page to docs (field-by-field) and explain key outputs for practitioners.
- Consider making plotting an optional extra dependency if packaging size becomes a concern.
