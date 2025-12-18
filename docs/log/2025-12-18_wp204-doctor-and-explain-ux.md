# 2025-12-18 — WP-204: “Doctor / explain” UX for non-technical users

## What changed

- Added two offline diagnostics commands to the CLI:
  - `pva doctor` — prints dependency versions and compatibility windows (config schema + output schema) and can
    optionally inspect:
    - a config (`--config`)
    - an existing outputs folder (`--output-dir`)
  - `pva explain <config.yaml>` — prints a plain-language summary of key config semantics:
    - time step labelling (`time_step_unit`, `time_step_length`)
    - quasi-extinction criterion + thresholds
    - major stochasticity toggles (demo/env noise, uncertainty, observation error)
    - density dependence mode + Allee toggle
    - a compact management action schedule summary (when present)
- Added a small script to generate text artefacts for PI bundles/offline review:
  - `scripts/run_doctor_explain_demo.py` → writes `artefacts/doctor_explain/*.txt`
- Updated docs discoverability:
  - `docs/index.md` and `docs/workflow.md` now point users at `pva doctor` and `pva explain`.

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
- Canonical diagnostics artefacts:
  - `artefacts/doctor_explain/doctor.txt`
  - `artefacts/doctor_explain/explain_example_params.txt`
  - `artefacts/doctor_explain/explain_actions_harvest.txt`

## Interpretation notes (sanity)

- `doctor.txt` reports dependency versions meeting the pinned minimums, and confirms the local build supports config
  schema `1..10` and output schema `0..1` (expected).
- `explain_actions_harvest.txt` shows the harvest action scheduled at `time_step=10` and summarizes the config’s key
  risk semantics (quasi-extinction thresholds and stochasticity toggles), making it easy to audit the intended run
  without reading full YAML.

## Next steps

- WP-205: scientific defensibility pass (explicit event ordering docs + semantic invariant tests + citation files).

