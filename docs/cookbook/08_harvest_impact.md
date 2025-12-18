# 8) Harvest impact (quota / selective removal)

## Goal

Model a harvest/removal action and see how it changes:

- trajectories,
- risk over time,
- and time-to-quasi-extinction distribution.

## Config used

- `examples/cookbook/harvest_quota.yaml`

## One command

```bash
pva run examples/cookbook/harvest_quota.yaml --out results/cookbook/08_harvest --overwrite
```

## What to inspect

- `plots/trajectories.png` (look for a step change at the harvest year)
- `interventions_applied.csv` (what was removed, when)
- `summary.json` and `risk_by_generation.csv`

## Interpretation (what this means)

- A quota harvest is a direct negative pulse. If it targets adults, it may have a disproportionate effect on
  persistence, especially in “slow life history” systems.
- The event log makes the run auditable: you can show exactly what was removed and when.

