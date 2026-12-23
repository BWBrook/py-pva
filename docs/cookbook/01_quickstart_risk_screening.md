# 1) Quickstart: single‑population risk screening

## Goal

Run a basic single‑population PVA and answer:

- “What is the quasi‑extinction probability by the horizon?”
- “How quickly do we tend to hit the threshold?”
- “What does the risk‑over‑time curve look like?”

## Config used

- `examples/cookbook/baseline_single.yaml`

## One command

```bash
pva run examples/cookbook/baseline_single.yaml --out results/cookbook/01_quickstart --overwrite
```

## What to inspect

- `summary.json`
  - `quasi_extinction_probability`
  - `median_time_to_quasi_extinction`
- `risk_by_generation.csv`
  - `fraction_ever_at_or_below_threshold` (risk curve)
- `plots/risk_over_time.png`
- `plots/trajectories.png`
- `plots/extinction_hist.png`

## Interpretation (what this means)

- The risk curve is an “absorbing” curve: once a replicate has crossed the threshold, it remains counted as “at/under”
  for later time steps.
- The horizon probability (from `summary.json`) is simply the last row of `risk_by_generation.csv`.
- Use this as a **screening** output: it tells you whether the system looks robust vs fragile under the assumed
  stochasticity, not why.

