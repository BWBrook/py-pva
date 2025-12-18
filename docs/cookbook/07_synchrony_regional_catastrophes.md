# 7) Synchrony: spatially correlated environment + regional catastrophes

## Goal

Demonstrate *synchrony* across patches:

- **Spatial environmental correlation**: patches experience correlated “good vs bad years”.
- **Regional catastrophes**: a single catastrophe event affects multiple patches together.

Synchrony increases the chance that multiple patches decline at the same time, reducing the “portfolio effect” that
often stabilizes metapopulations.

## Config used

- `examples/cookbook/metapop_synchrony.yaml`

## One command

```bash
pva run examples/cookbook/metapop_synchrony.yaml --out results/cookbook/07_synchrony --overwrite
```

## What to inspect

- `catastrophe_events.csv` (which events started, when, and where)
- `plots/patch_extinction_risk_over_time.png`
- `plots/occupancy_over_time.png`

## Interpretation (what this means)

- If catastrophes are regional and/or environment is correlated, patch risks can move together.
- In real conservation decisions, synchrony often dominates “best-case” intuition: it reduces the value of dispersal and
  spatial spread because failures are shared.

