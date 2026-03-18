# 2026-03-18 - macOS compatibility pass

## What changed

- Reworked `src/pypva/desktop_runner.py` to dispatch file-manager launches via `platform.system()` instead of `sys.platform`.
- This keeps the Windows, macOS, and Linux behavior the same at runtime while avoiding a macOS-specific `mypy` unreachable-branch failure.

## What I verified

- `uv sync --dev`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`
- `uv run python -m build`
- `uv run pva doctor`
- `uv run pva run example_params.yaml --out <temp>/example_run`

## Artefact sanity notes

- The canonical example run produced the expected output contract artefacts: normalized config, metadata, summary, trajectories, risk table, and plots.
- `summary.json` reported 100 replicates with quasi-extinction probability `0.9`, which is plausible for the stochastic canonical example rather than an obvious degenerate result.
- `risk_by_generation.csv` started at zero risk in generation 0 and increased over time, which matches the intended interpretation of cumulative pressure through the run.
- `trajectories.csv` used the expected rectangular columns `replicate,generation,female,male,total`.
- A spot check of the first rows showed non-negative counts and no obvious structural corruption in the export.

## Next

- If a true macOS desktop packaging pass is needed later, exercise the Tkinter desktop UI and PyInstaller bundle path directly on this host.
