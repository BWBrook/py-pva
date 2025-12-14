# Engineering log — 2025-12-14 — Tests and gap audit

## Test evidence (pre-MVP refactor)

### Attempt 1 (system Python, no env)

- Command: `python -m pytest -q`
- Result: failed because `pytest` was not installed (`No module named pytest`).

### Attempt 2 (repo-local venv via uv)

- Created a virtual environment: `uv venv --python 3.12 .venv`
- Installed deps from `requirements.txt` and `requirements.lock` (pre-`pyproject.toml` migration):
  - `uv pip install -r requirements.txt -r requirements.lock`
- Test run:

  - Command: `pytest -q`
  - Result: `5 passed in 2.81s`

## Packaging / CI gaps observed (relative to MVP docs)

- **No `pyproject.toml`** yet → cannot build a wheel/sdist or install as a real distribution with an entrypoint.
- **Import/package layout mismatch**: current code imports as `src.*`, but the documented target import name is `pypva`.
- **RNG reproducibility** relies on global `numpy.random` state:
  - deterministic with a fixed seed, but not composable and will not parallelize safely.
- **Outputs are not standardized**:
  - `main.py` prints a pandas summary and optionally writes two plots, but does not write a full output folder with normalized config + run metadata + trajectories export.
- **CI is incomplete as a quality gate**:
  - `.github/workflows/ci.yml` runs `pytest` but does not run ruff formatting/linting, mypy, package build, or docs build.
- **Dependency locking is inconsistent**:
  - `requirements.lock` currently looks like a dev-tool lock, while runtime deps are in `requirements.txt`.
  - The repo’s own docs state an intent to move to `pyproject.toml` + `uv.lock` (implemented later on 2025-12-14).

## Next engineering action (immediate)

Proceed to implement the MVP packaging + CLI + standardized outputs as described in `docs/roadmap.md`, while updating `docs/decisions.md` for any non-trivial design choices and keeping a verifiable artefact trail in `docs/log/`.
