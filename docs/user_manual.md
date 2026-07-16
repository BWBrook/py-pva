# Py‑PVA User’s Manual (Draft)

**py‑pva** is an offline‑first, reproducible toolkit for **Population Viability Analysis (PVA)** aimed at
conservation practitioners, students, and ecologists.

It provides:
- a command‑line tool: `pva …`
- a Python library: `import pypva`
- an experimental minimal desktop runner: `pva-desktop` (requires Python)

This manual is written for non‑specialist users first. A technical supplement is provided separately.

---

## 0. What py‑pva is (and isn’t)

### What it’s for
py‑pva is for **risk screening and scenario exploration**, including:
- quasi‑extinction risk over time,
- comparing management interventions vs baseline,
- identifying sensitive parameters (sweep / global sensitivity),
- exploring uncertainty and variability,
- metapopulation workflows (patches, dispersal, habitat change),
- producing manager‑friendly PDF/HTML reports.

### What it isn’t
py‑pva is **not** a magic “extinction oracle”. PVAs are only as good as:
- your demographic inputs,
- your assumptions,
- the time horizon you care about,
- and whether the model structure matches the system.

py‑pva is designed to be **explicit and auditable**, so you can defend what you did.

---

## 1. Key terminology (in py‑pva language)

### Time steps (usually “years”)
Internally py‑pva simulates in **time steps** `t = 0..T`.
By default the user‑facing unit is **years**, but the math is unit‑agnostic.

Your config typically declares:
- `simulation.time_steps` (how many steps),
- `simulation.time_step_unit` (label, e.g. `years`),
- `simulation.time_step_length` (labeling metadata, e.g. `1.0`).

### Replicates
A PVA is run many times with stochasticity turned on.
- One run = one replicate.
- A typical PVA uses 100–10,000 replicates depending on noise level and required precision.

### Quasi‑extinction (not literal extinction)
py‑pva focuses on **quasi‑extinction**, meaning:
> “The population falls to (or below) a threshold that is practically unsustainable.”

You specify thresholds in the config, e.g.:
- `total <= 50` (default)
- optionally also `female <= X` and/or `male <= Y`

And a criterion:
- `criterion: any` → breach of *any* specified threshold counts
- `criterion: all` → breach of *all* specified thresholds counts

### Variability vs uncertainty
py‑pva distinguishes:
- **stochasticity / variability**: demographic + environmental noise within a scenario
- **parameter uncertainty**: your ignorance of the “true” rates (handled via uncertainty sampling)

---

## 2. Installation

py‑pva targets **Python 3.14+**.

### Verify the install
After installation, these should work:

```bash
pva --help
pva doctor
```

`pva doctor` is the first thing to run if anything seems odd.

---

## 3. Your first run (single population)

### Step 1 — Start from a known-good example

From the repo checkout, you can run:

```bash
pva run example_params.yaml --out results/example_run --overwrite
```

### Step 2 — What you get in the output folder

A standard run folder contains (at minimum):

* `config.normalized.yaml`
  The exact config used *after* normalization and migration.
* `run_metadata.json`
  Version, config hash, seed schedule, platform and package versions.
* `summary.json`
  Headline metrics for the run.
* `trajectories.csv`
  Replicate trajectories.
* `risk_by_generation.csv`
  Quasi‑extinction risk over time.
* `plots/`
  Derived figures (useful, but not guaranteed byte‑identical across OS).

### Step 3 — Generate a manager report

From a completed run folder:

```bash
pva pdf results/example_run --out results/example_run_report.pdf
pva html results/example_run --out results/example_run_report_html
```

---

## 4. Understanding the YAML configuration (what you actually control)

A run config is a YAML file with these main blocks:

* `schema_version`
  Input schema version (py‑pva migrates older schemas forward).
* `simulation: …`
  Time horizon, replicates, stochasticity switches, quasi‑extinction thresholds, seed.
* `model: …`
  Demography, carrying capacity, density dependence, catastrophes, actions, metapopulation.
* `outputs: …`
  Plot/report controls.
* `uncertainty: …`
  Parameter uncertainty (if enabled).
* `observation: …`
  Observation error model (if enabled).

### Minimal mental model of a run

If you remember nothing else:

* set your **time horizon** and **replicates**
* set your **quasi‑extinction threshold**
* enter plausible **vital rates** and **initial population**
* define **K** (and how density dependence works)
* turn on the noise sources you believe exist

### Seeds and reproducibility

Set:

```yaml
simulation:
  seed: 12345
```

That seed drives a deterministic, per‑replicate seed schedule. Keeping:

* `config.normalized.yaml`
* `run_metadata.json`

is enough to reproduce the numeric artefacts.

---

## 5. Core workflows (CLI)

### 5.1 `pva init` — create a template config

```bash
pva init --out my_config.yaml
```

### 5.2 `pva validate` — check a config without running

```bash
pva validate my_config.yaml
```

### 5.3 `pva explain` — “what does this config mean?”

```bash
pva explain my_config.yaml
```

Use this when you inherit someone else’s YAML or you’re not sure what will happen.

### 5.4 `pva run` — run one scenario

```bash
pva run my_config.yaml --out results/my_run
```

Useful flags:

* `--overwrite` (clobber an existing output folder)
* `--workers N` (parallel replicates)
* `--progress` (emit progress events; does not affect determinism)

### 5.5 `pva report` — rebuild derived artefacts from an existing run folder

```bash
pva report results/my_run
```

This is intentionally **no re-simulation**. It reads the outputs and regenerates plots/derived tables.

### 5.6 `pva compare` — compare baseline vs intervention (variance-reduced by default)

```bash
pva compare baseline.yaml intervention.yaml --out results/compare_baseline_vs_int
```

By default, py‑pva uses **common random numbers** to reduce Monte Carlo noise.
Use `--independent-seeds` only if you have a reason to decouple runs.

The compare output folder contains:

* `scenarios/<scenario_id>/` (standard run folders)
* `comparison_summary.csv` and `.json`
* `plots/risk_over_time.png` (derived)

### 5.7 `pva sweep` — one-parameter sweep

```bash
pva sweep my_config.yaml \
  --param model.population.carrying_capacity \
  --values 100:500:100 \
  --out results/sweep_K
```

Parameter paths are dot-paths, optionally with list indices:

* `model.vital_rates.female_survival[0]`

### 5.8 `pva gsa` — global sensitivity analysis (LHS + PRCC)

```bash
pva gsa my_config.yaml --spec examples/specs/gsa_spec_toy.yaml --out results/gsa_demo
```

### 5.9 `pva score` — compare simulated counts to observed data

```bash
pva score results/my_run --observed observed.csv --out results/score_demo
```

This is for model checking against time series counts, using the observation model where configured.

### 5.10 `pva fit` — derive inputs from data (helpers)

```bash
pva fit life-table my_life_table.csv --out derived_rates.yaml
pva fit mark-recapture my_mr.csv --out derived_survival.yaml
```

These are deliberately conservative helpers; you are still responsible for scientific judgment.

### 5.11 `pva doctor` — offline environment and compatibility check

```bash
pva doctor --config my_config.yaml
pva doctor --output-dir results/my_run
```

Use this when:

* a config won’t validate,
* a run folder won’t report,
* you upgraded py‑pva and old outputs behave oddly.

---

## 6. Model features you will actually use (practitioner view)

### Age vs stage structure

* **Age structure**: survival/fertility arrays by age class.
* **Stage structure**: transition matrices (Lefkovitch-like).

Pick the one that matches the data you have.

### Carrying capacity (K) and density dependence

K is the capacity bound. py‑pva supports multiple density dependence modes.
For most screening workflows:

* start with a conservative cap (guarantees `N ≤ K`)
* then test alternative density feedback forms if you have justification

### Catastrophes and synchrony

You can schedule catastrophe types and (in metapop runs) specify correlated/regional events.
Use this when:

* bad years exist,
* and/or patches are environmentally synchronized.

### Management actions

Actions are configured in `model.actions` and can be:

* scheduled (by generation)
* trigger-based (e.g., release animals when `N` falls below a threshold)

py‑pva writes an audit trail of applied actions to `interventions_applied.csv`.

### Genetics (optional)

Genetics are **off by default** and should be treated cautiously:

* it can be useful for relative comparisons (e.g., rescue vs no rescue),
* but you should be explicit about how parameters map to biology.

### Observation error (optional)

If you have count data, observation error lets you:

* simulate “observed” counts from “true” counts,
* and score fits in a more honest way.

---

## 7. Project files (multi-scenario studies you can resume)

For real work, prefer **project files** over ad-hoc command sequences.

### Create a project template

```bash
pva project init --out my_project.yaml
```

### Validate and migrate project files

```bash
pva project validate my_project.yaml
pva project migrate my_project.yaml --out migrated_project.yaml
```

### Run the project

```bash
pva project run my_project.yaml --out results/my_study --progress
```

Project outputs are structured and versioned:

* `project_metadata.json`
* `project.normalized.yaml`
* `project_scenarios.json`
* `scenarios/<id>/` (each scenario is a standard run folder)

Caching/resume behavior:

* If `scenarios/<id>/` already exists and matches the expected config hash + required artefacts,
  it is **reused**.
* Reuse status is recorded in `project_metadata.json`.

This is how you avoid re-running expensive scenarios unnecessarily.

---

## 8. Desktop runner (experimental)

py‑pva includes a minimal Tk desktop runner:

```bash
pva-desktop
```

It:

* selects a config and output directory,
* runs a standard `pva run` job,
* optionally generates HTML reports,
* shows progress.

Limitations:

* it is intentionally minimal (not a full modelling GUI),
* it requires a working Python environment and Tk support.

---

## 9. GIS ingestion (experimental)

py‑pva provides an offline ingestion helper for **ESRI ASCII grids**:

```bash
pva gis ascii \
  --patch-id patch_id.asc \
  --k 0:k0.asc \
  --k 10:k10.asc \
  --base-config example_params.yaml \
  --out results/gis_study \
  --overwrite
```

Outputs include:

* `patches.csv` and `k_by_patch.csv`
* `gis_metadata.json` (assumptions + provenance)
* `generated_metapop_config.yaml`
* `generated_project.yaml`

K aggregation modes are explicit:

* `sum` (default)
* `mean`
* `area_weighted`

py‑pva enforces strict grid alignment to avoid silent misalignment.

---

## 10. How to interpret outputs (the short version)

Start with:

* `summary.json`
  Headline metrics (quasi‑extinction probability, time-to-threshold stats, etc.)
* `risk_by_generation.csv`
  The risk curve: fraction at/below threshold by time step.
* `trajectories.csv`
  What happened in the replicates.

Then, if relevant:

* metapop: `patch_trajectories.csv`, `patch_risk_by_generation.csv`, occupancy and colonization logs
* actions: `interventions_applied.csv`
* catastrophes: `catastrophe_events.csv`
* genetics: `genetics_*` outputs
* observation: `observed_*` outputs

Important: plots are derived from numeric artefacts. Trust the CSV/JSON for reproducibility.

---

## 11. Citing and auditability

Every run folder contains enough provenance to cite precisely:

* `package_version` (from `run_metadata.json`)
* `config_hash`
* base seed and replicate seed schedule

Keep the output folder (or at least the metadata + normalized config) for any decision that matters.

---

## Appendix A — Quick command reference

* Config lifecycle:

  * `pva init`
  * `pva validate`
  * `pva migrate`
  * `pva explain`
  * `pva doctor`

* Run workflows:

  * `pva run`
  * `pva compare`
  * `pva sweep`
  * `pva gsa`
  * `pva report`
  * `pva pdf`
  * `pva html`

* Data helpers:

  * `pva score`
  * `pva fit life-table`
  * `pva fit mark-recapture`

* Multi-scenario studies:

  * `pva project init|validate|migrate|run`

* Experimental:

  * `pva gis ascii`
  * `pva-desktop`
