# Getting Started with py-pva

This guide is the “first successful run” path for **py-pva**.

If you want deeper tutorials and interpretation guidance, jump to:

- `docs/cookbook/` (short vignettes)
- `docs/teaching/` (labs/exercises)
- `docs/config_reference.md` (full schema)
- `docs/interpretation.md` (what outputs mean)

---

## 0) Prerequisites

- Python **3.12** recommended
- Offline-first runtime: py-pva does not require network access for simulations and reporting

This repo uses `pyproject.toml` + `uv.lock` for deterministic installs.

---

## 1) Install (recommended dev setup)

Create an isolated environment and install the project (including dev tooling):

```bash
python -m pip install uv
bash bootstrap_env.sh
source .venv/bin/activate
uv pip install -e .
```

Confirm:

```bash
pva --help
```

---

## 2) Run your first simulation (canonical example)

Run the canonical example config into a fresh output directory:

```bash
pva run example_params.yaml --out results/example_run
```

For larger replicate counts you can parallelize deterministically:

```bash
pva run example_params.yaml --out results/example_run --workers 4
```

---

## 3) What to look at in the output folder

A `pva run` output folder is a **versioned data product** (see `docs/output_contract.md`).

Key artefacts:

- `config.normalized.yaml` — the resolved config actually used (migrated + normalized)
- `run_metadata.json` — run metadata (package version, config hash, base seed, seed schedule, platform)
- `summary.json` — headline metrics for screening and reporting
- `risk_by_generation.csv` — **headline practitioner artefact** (risk over time + distribution summaries)
- `trajectories.csv` — rectangular replicate-by-time export (female/male/total)
- `plots/*.png` — derived plots for quick inspection

Terminology note:

- py-pva reports **quasi-extinction** based on the configured threshold criterion
  (see `simulation.quasi_extinction` in `docs/config_reference.md`).

---

## 4) Make/validate/migrate configs

Create a template config:

```bash
pva init --out my_config.yaml
```

Validate before running:

```bash
pva validate my_config.yaml
```

Run:

```bash
pva run my_config.yaml --out results/my_run
```

Migrate older configs into the current schema:

```bash
pva migrate legacy.yaml --out migrated.yaml
```

Explain a config in plain language (no simulation):

```bash
pva explain my_config.yaml
```

---

## 5) Scenario comparison (one folder for managers)

Compare multiple scenarios into a single report folder:

```bash
pva compare example_params.yaml examples/actions_single.yaml --out results/compare_demo
```

By default, `pva compare` aims for fair comparisons (common random numbers where feasible).

---

## 6) Parameter sweep (what lever matters?)

Sweep one parameter over a grid:

```bash
pva sweep example_params.yaml \
  --param model.population.carrying_capacity \
  --values 100:500:100 \
  --out results/sweep_demo
```

---

## 7) Reports (shareable, offline)

Regenerate plots from an existing run folder (no re-simulation):

```bash
pva report results/example_run
```

Build a single-file PDF manager report:

```bash
pva pdf results/example_run --out results/example_run_report.pdf
```

Build a static HTML report folder:

```bash
pva html results/example_run --out results/example_run_report_html
```

---

## 8) Desktop app (experimental)

If installed, the experimental desktop runner is:

```bash
pva-desktop
```

Desktop packaging recipes (PyInstaller bundles) are documented in `docs/desktop.md`.

---

## 9) Troubleshooting / sanity checks

Check environment compatibility (offline; no simulation):

```bash
pva doctor
```

Tips:

- For reproducibility, set `simulation.seed` explicitly and keep the output folder’s metadata.
- For faster toy runs during debugging, reduce `simulation.replicates` and `simulation.time_steps`.
