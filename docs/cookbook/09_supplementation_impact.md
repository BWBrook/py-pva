# 9) Supplementation impact (stocking / release)

## Goal

Model a supplementation (“stocking”) action and see its effect on trajectories and risk.

In real management settings, supplementation is often considered as:

- periodic releases, or
- one-time rescue releases triggered by low abundance.

This vignette uses a **scheduled** supplementation for clarity.

## Config used

- `examples/cookbook/supplementation_scheduled.yaml`

## One command

```bash
pva run examples/cookbook/supplementation_scheduled.yaml --out results/cookbook/09_supplementation --overwrite
```

## What to inspect

- `plots/trajectories.png` (look for an upward “pulse” at the supplementation year)
- `interventions_applied.csv` (what was released, when)
- `summary.json` and `risk_by_generation.csv`

## Interpretation (what this means)

- Supplementation changes the state directly; it does not “fix” the underlying vital rates. If risk remains high, the
  system may still be declining after the pulse.
- Use scenario comparison (`pva compare`) to compare “with releases” vs “without releases” under common random numbers.

