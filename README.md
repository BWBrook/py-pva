# py-pva — Population Viability Analysis in Python

py-pva is an offline-first, reproducible Population Viability Analysis (PVA) toolkit aimed at conservation
practitioners and ecologists. The goal is a robust **library + CLI** for quasi-extinction risk screening, scenario
exploration, and management action workflows.

This project is intended to become an open-source, extensible alternative to proprietary PVA tools over time. Early versions focus on a reliable core workflow rather than feature parity.

## Status

The `pypva` package is pip-installable from source and provides a practitioner-facing `pva` CLI.

See:

- `docs/roadmap.md` for milestone scope and prioritization
- `docs/config_reference.md` for the current YAML schema
- `docs/interpretation.md` for practitioner-facing output interpretation

## What it does (current core model)

Core simulation capabilities:

* Discrete-time, **two-sex** matrix model with **age structure (Leslie-like)** and **stage structure (Lefkovitch-like)**
* Single population and **metapopulation** (patches, dispersal, recolonization, patch-specific K)
* Optional demographic stochasticity and environmental stochasticity (seeded)
* Catastrophes (including correlated / regional events in metapop runs)
* Habitat dynamics (time-varying `K`, optional patch enable/disable schedules)
* Quasi-extinction metrics (structured thresholds + criterion semantics)

Practitioner workflows (CLI):

* `pva run`: deterministic run folder with standardized outputs + plots
* `pva compare`: variance-reduced scenario comparisons (common random numbers by default)
* `pva sweep`: 1D parameter sweeps with a single report folder
* `pva gsa`: global sensitivity analysis (LHS + PRCC)
* `pva report`: regenerate plots from an existing run folder (no re-simulation)
* `pva pdf`: build a single-file PDF manager report from a run or compare folder
* `pva html`: build a shareable static HTML report folder from a run or compare folder
* `pva score`: compare simulated totals to an observed time series (basic offline scoring utilities)
* `pva fit`: derive model inputs from simple data sources (life tables and minimal mark–recapture import)

Management actions (interventions):

* Scheduled and trigger-based actions (`model.actions`)
* Harvest (quota/proportional, selective by sex + class; patch targeting for metapop)
* Supplementation (stocking/head-start cohorts)
* Translocation / reintroduction (patch→patch moves, or external source releases)

## Quickstart (from source)

1. Create a deterministic dev environment (recommended):

   ```bash
   python -m pip install uv
   bash bootstrap_env.sh
   source .venv/bin/activate
   ```

2. Install from source (editable):

   ```bash
   uv pip install -e .
   ```

3. Run the canonical example config:

   ```bash
   pva run example_params.yaml --out results/example_run
   ```

   For larger replicate counts, you can parallelize replicates deterministically:

   ```bash
   pva run example_params.yaml --out results/example_run --workers 4
   ```

4. Validate or create configs:

   ```bash
   pva init --out my_config.yaml
   pva validate my_config.yaml
   pva run my_config.yaml --out results/my_run
   ```

   If you have an older config, rewrite it into the current schema with:

   ```bash
   pva migrate legacy.yaml --out migrated.yaml
   ```

5. Try analysis workflows:

   ```bash
   # Compare multiple scenarios into one report folder
   pva compare example_params.yaml examples/actions_single.yaml --out results/compare_demo

   # Sweep one parameter over a grid
   pva sweep example_params.yaml --param model.population.carrying_capacity --values 100:500:100 --out results/sweep_demo

   # Regenerate plots from an existing run folder
   pva report results/example_run

   # Share results as a single PDF or static HTML folder (offline; no server)
   pva pdf results/example_run --out results/example_run_report.pdf
   pva html results/example_run --out results/example_run_report_html

   # Compare a run to an observed total-count time series (CSV with generation, observed_total)
   pva score results/example_run --observed observed_counts.csv --out results/score_demo

   # Fit helpers (offline): derive vital rates from life-table inputs
   pva fit life-table examples/life_table_toy.yaml --out results/fit_life_table_demo
   ```

6. Run tests:

   ```bash
   pytest -q
   ```

## Reproducibility

py-pva is designed to be deterministic given the same configuration and seed.

Every `pva run` output folder includes run metadata to support auditability:

* package version
* config hash and normalized config (`config.normalized.yaml`)
* seed schedule (per replicate)
* Python/platform information

See `docs/performance.md` for the deterministic parallel replicate policy and benchmarking harness.

## License

MIT (see `LICENSE`).

## Disclaimer

This software is provided for research and screening purposes. Conservation decisions should incorporate appropriate expert judgment, sensitivity analysis, and model validation.
