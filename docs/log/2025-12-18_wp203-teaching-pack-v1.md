# 2025-12-18 — WP-203: Student teaching pack (labs + exercises)

## What changed

- Added an offline teaching section:
  - `docs/teaching/` (labs + glossary + overview)
  - Wired into MkDocs navigation for discoverability.
- Added teaching configs under `examples/teaching/` (validated in CI):
  - Lab 1: deterministic vs stochastic (`compare`)
  - Lab 2: parameter sweep (`sweep`)
  - Lab 3: metapop dispersal compare (`compare`)
  - Lab 4: actions + audit compare (`compare`)
- Added a single regeneration script:
  - `scripts/run_teaching_pack_v1.py` → writes canonical outputs under `artefacts/teaching/`

## Verification (quality gates)

All gates pass locally:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run python -m build`
- `uv run mkdocs build --strict`

## Artefact Review Cycle (evidence)

Produced and inspected:

- Wheel + sdist: `dist/py_pva-1.0.0rc1*`
- Docs build: `site/`
- Canonical teaching artefacts:
  - `artefacts/teaching/` (generated via `scripts/run_teaching_pack_v1.py`)

## Interpretation notes (sanity)

- **Lab 1 (deterministic vs stochastic)**: compare risk curve
  (`artefacts/teaching/lab01_deterministic_vs_stochastic/plots/risk_over_time.png`) shows deterministic risk staying at
  **0.0**, while the stochastic scenario rises to **~0.25 by year 40** (expected: risk emerges from variability even
  when deterministic dynamics are stable).
- **Lab 2 (sweep)**: sweep plot
  (`artefacts/teaching/lab02_sweep_k/plots/quasi_extinction_probability_vs_param.png`) shows quasi-extinction
  probability decreasing as carrying capacity increases (expected direction; Monte Carlo noise can still cause minor
  non-monotonicity at low replicate counts).
- **Lab 3 (metapop dispersal)**: occupancy plots show the expected qualitative difference:
  - no dispersal: occupancy stays flat at **1 patch**
    (`artefacts/teaching/lab03_metapop_dispersal_compare/scenarios/no_dispersal/plots/occupancy_over_time.png`)
  - dispersal: occupancy increases toward **3 patches** via recolonization
    (`artefacts/teaching/lab03_metapop_dispersal_compare/scenarios/dispersal/plots/occupancy_over_time.png`)
- **Lab 4 (actions + audit)**: the harvest scenario’s risk curve is visibly higher than baseline after the action time,
  and the event log
  (`artefacts/teaching/lab04_actions_compare/scenarios/harvest/interventions_applied.csv`) contains exactly one
  scheduled harvest event per replicate at the configured time step (auditability check).
- No negative counts or NaNs were observed in the numeric outputs for the lab scenarios.

## Next steps

- WP-204: add “doctor/explain” UX to reduce confusion and support load.

