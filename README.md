# py-pva — Population Viability Analysis in Python

> **Status:** developed in the open as a working record. This is work in progress: contents may change, and nothing here is peer-reviewed unless stated.

py-pva is an **offline-first**, **reproducible** Population Viability Analysis (PVA) toolkit aimed at conservation
practitioners, students, and ecologists.

It ships as:

- a library (`import pypva`) for reproducible simulation and export, and
- a practitioner-facing CLI (`pva`) that produces **standardized, shareable output folders**.

The long-term intent is an open, extensible alternative to proprietary PVA tools, with a focus on:

- deterministic, audit-friendly runs (config + seed → reproducible numeric artefacts),
- manager-friendly “one folder per study” workflows (compare/sweep/reports),
- explicit contracts for schema/output compatibility over time.

## Start here

- Try it in your browser, nothing to install (early trial): <https://bwbrook.github.io/py-pva/>
- Quickstart: `GETTING_STARTED.md`
- Docs (MkDocs): `docs/` (build locally with `mkdocs build` or `mkdocs serve`)
- Config schema reference: `docs/config_reference.md`
- Output interpretation (practitioner-facing): `docs/interpretation.md`
- Output contract (versioned run folders): `docs/output_contract.md`
- Cookbook vignettes (run → inspect → interpret): `docs/cookbook/`
- Teaching pack (labs/exercises): `docs/teaching/`

## What it can do (high level)

### Core simulation model

- Discrete-time, two-sex, class-structured matrix model:
  - age structure (Leslie-like)
  - stage structure (Lefkovitch-like)
- Single population and metapopulation (patches, dispersal, recolonization, patch-specific K)
- Stochasticity (all seeded / reproducible):
  - demographic stochasticity
  - environmental stochasticity (including correlation/synchrony for metapopulations)
  - parameter uncertainty (epistemic uncertainty distinct from process variation)
- Density dependence library (multiple functions; stage/age-specific targeting)
- Catastrophes system v2 (multiple event types, duration, spatial scope; bonanzas supported)
- Habitat dynamics (time-varying K and optional patch enable/disable schedules)
- Quasi-extinction risk metrics (structured thresholds + criterion semantics; “quasi-extinction” terminology)

### Practitioner workflows (CLI)

Stable core workflows:

- `pva run` → one deterministic run folder with standardized artefacts + plots
- `pva compare` → multi-scenario “manager workflow” report folder (variance-reduced by default)
- `pva sweep` → 1D parameter sweep into one report folder + plot
- `pva gsa` → global sensitivity analysis (LHS + PRCC)
- `pva report` → regenerate derived plots/tables from an existing output folder (no re-simulation)
- `pva pdf` / `pva html` → offline report packs from output folders

Experimental workflows (useful, but still converging on long-lived contracts):

- `pva project ...` → multi-scenario studies defined by a GUI-friendly project file
- `pva gis ...` → offline GIS ingestion helpers (spike)
- `pva score ...` → compare run outputs to an observed time series (offline utilities)
- `pva fit ...` → derive/estimate inputs from simple data sources (offline utilities)
- `pva-desktop` → Tkinter desktop runner/viewer (experimental UI)

### Management actions (interventions)

Actions can be scheduled or trigger-based, and are logged to `interventions_applied.csv`:

- harvest (quota / proportional; sex- and class-selective; patch targeting in metapop runs)
- supplementation (stocking / captive release / head-start cohorts)
- translocation / reintroduction (move among patches or from an external source)

### Plugins / extension points

py-pva supports a small plugin surface via Python entry points (advanced use; arbitrary code execution):

- density multipliers (`pypva.density_multipliers`)
- management actions (`pypva.management_actions`)
- catastrophe types (`pypva.catastrophe_types`)

See `docs/plugins.md` and `examples/plugins/`.

## Install (recommended: from source with uv)

py-pva targets **Python 3.14**.

1) Create a deterministic dev environment:

```bash
python -m pip install uv
bash bootstrap_env.sh
source .venv/bin/activate
```

2) Confirm the editable install is available:

```bash
pva --help
```

The bootstrap script runs `uv sync --frozen --dev --group desktop --python 3.14`, so the CLI, test tooling, docs
tooling, and local desktop packaging tooling are installed in `.venv`.

3) Run the full local gates:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest -q
uv run mkdocs build --strict
uv run python -m build
```

## Quickstart demo

Run the canonical example config into a fresh output folder:

```bash
pva run example_params.yaml --out results/example_run
```

Parallel replicates (deterministic):

```bash
pva run example_params.yaml --out results/example_run --workers 4
```

Then inspect:

- `results/example_run/summary.json` (key metrics)
- `results/example_run/risk_by_generation.csv` (headline “risk over time” artefact)
- `results/example_run/trajectories.csv` (rectangular export)
- `results/example_run/plots/*.png`

## Reproducibility contract (short version)

py-pva is designed so that **numeric artefacts** are deterministic given the same normalized config + seed schedule.

Important nuance (by design):

- CSV/JSON/YAML outputs are the reproducibility contract.
- Plots are derived artefacts and may not be byte-identical across OS/fonts (they should be visually consistent).

See `docs/reproducibility.md` and `docs/performance.md`.

## Development / quality gates

Run the full local gates:

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -q
uv run mkdocs build --strict
uv run python -m build
```

## License + disclaimer

MIT (see `LICENSE`).

This software is for research, education, and screening purposes. Conservation decisions should incorporate appropriate
expert judgment, sensitivity analysis, and validation.
