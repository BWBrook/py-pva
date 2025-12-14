# Interpretation guide (MVP)

This page is written for practitioners and students. It explains what the outputs mean
and how to interpret them responsibly.

## Important terminology: quasi-extinction vs extinction

py-pva stops a replicate early when:

> `female + male <= q_threshold`

This is a **quasi-extinction threshold**, not necessarily biological extinction.

- If `q_threshold > 0`, the model is reporting **quasi-extinction** events.
- If `q_threshold == 0`, quasi-extinction is equivalent to **extinction** (no individuals remain).

## What the summary metrics mean (`summary.json`)

The output directory always contains a `summary.json` with key metrics.

### `quasi_extinction_probability`

The fraction of replicates that reached quasi-extinction within the simulated time window.

- Example: `0.25` means 25% of replicates crossed the threshold at or before the final time step.

### `quasi_extinct`

The number of replicates that reached quasi-extinction.

### `mean_time_to_quasi_extinction` and `median_time_to_quasi_extinction`

These summarize the distribution of **times-to-quasi-extinction** across replicates.

Important caveat:

- These statistics are computed **only for replicates that did reach quasi-extinction**.
- If no replicates reached quasi-extinction, these values are `NaN`.

Interpretation tip:

- A high probability with a long median time can still be serious if your management horizon is short.
- A low probability can still be concerning if quasi-extinction happens very quickly in the few runs that fail.

## Choosing a sensible `q_threshold`

`q_threshold` should represent the population level below which the population is effectively non-viable
given your study system and decision context.

Common choices:

- `q_threshold = 0`: literal extinction (most conservative definition; may understate risk when Allee effects exist).
- A small positive value (e.g., 10–50): a practical viability threshold (often more decision-relevant).

Practical approach:

1. Pick a threshold that matches your species/system (e.g., minimum viable females, or total population).
2. Run sensitivity checks by varying `q_threshold` (e.g., 0, 10, 20, 50) and see how conclusions change.

## Trajectories (`trajectories.csv`)

`trajectories.csv` is a tidy table with columns:

- `replicate`: replicate index (0-based)
- `generation`: time step index (0..time_steps)
- `female`, `male`, `total`: population counts

Notes:

- After a replicate reaches quasi-extinction, the remaining time steps are padded with zeros in exports.
- If you set a carrying capacity `K`, totals are strictly bounded: `total <= K`.

## Risk over time (`risk_by_generation.csv`)

`risk_by_generation.csv` summarizes the simulation at each time step (generation) across replicates.

It includes:

- `fraction_at_or_below_threshold`: fraction of replicates with `total <= q_threshold` at that generation
- summary statistics of `total` across replicates:
  - `mean_total`, `median_total`
  - selected quantiles (`q05_total`, `q25_total`, `q75_total`, `q95_total`)

Important interpretation note:

- Because replicates are padded with zeros after quasi-extinction, the fraction at/below threshold is typically
  a **non-decreasing** curve over time (replicates “stay” quasi-extinct once they cross the threshold).

## Parameter uncertainty vs environmental stochasticity

py-pva supports two distinct sources of variability:

1. **Parameter uncertainty** (`uncertainty.*`): uncertainty about the *mean* vital rates.
   - Sampled **once per replicate** and held constant across time steps.
   - Useful for representing epistemic uncertainty (limited data, measurement error, model uncertainty).
2. **Environmental stochasticity** (`simulation.env_noise`): time-varying environmental variation.
   - Applied **each time step** to the vital rates using `model.vital_rates.env_sd_*`.
   - Useful for representing inter-annual variation in survival/fecundity.

These are not interchangeable and should be interpreted differently in decision contexts.

## Plots (`plots/`)

If plotting is enabled, you will also see:

- `plots/trajectories.png`: replicate trajectories in grey, mean trajectory in blue.
- `plots/extinction_hist.png`: a histogram of **time to quasi-extinction** (or extinction when `q_threshold==0`).

## Scenario comparisons (`pva compare`)

`pva compare` runs multiple scenarios and writes one comparative report folder.

Interpretation tip:

- By default, `pva compare` uses **common random numbers** (a shared base seed across scenarios) to reduce Monte Carlo
  noise in differences between scenarios. This makes comparisons more stable.
- You can opt out and use independent seeds with `pva compare --independent-seeds`.

## Reproducibility (`run_metadata.json`)

To reproduce a run exactly, keep:

- the YAML config (or, preferably, `config.normalized.yaml`)
- the base seed recorded in `run_metadata.json`

The run metadata includes:

- `package_version`
- `config_hash`
- `base_seed` and `replicate_seeds`
- python/platform/numpy/pandas versions

Note:

- `config.normalized.yaml` is written in the *current* config schema and includes `schema_version`. If you have an
  older config, use `pva migrate` to rewrite it into the current schema before long-term archiving.

## Responsible use

py-pva is intended for screening and scenario exploration. It is not a substitute for:

- expert elicitation and validation against field data
- sensitivity analysis and uncertainty quantification
- careful review of model assumptions (density dependence, catastrophes, etc.)
