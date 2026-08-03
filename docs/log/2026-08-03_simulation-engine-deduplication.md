# 2026-08-03 - Simulation engine de-duplication

Collapsed serial and parallel simulation execution onto `_run_one_replicate`, with one shared result-collection path and one parameter-uncertainty statistics implementation. Added a narrow serial-engine invariant test while retaining the existing bitwise serial/parallel CLI regression.

Verification:

- Focused invariant: 1 passed after the expected pre-refactor failure.
- Simulation/CLI/progress regression set: 12 passed.
- Broader stochastic, metapopulation, genetics, observation, action, plugin, and CLI set: 59 passed.
- Full suite: `uv run pytest -q` -> 143 passed.
- Ruff check passed; Ruff format applied to the two touched Python files.

Residual risk is limited to behavior not represented in the existing test matrix; no public signatures, seed derivation, ordering, progress events, or output fields were intentionally changed.
