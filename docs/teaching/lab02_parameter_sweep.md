# Lab 2 — Parameter sweep (“what lever matters?”)

## Learning goals

- Use a sweep to examine how quasi-extinction risk changes across a parameter grid.
- Understand Monte Carlo noise and how replicates affect the smoothness of the curve.

## Config used

- `examples/teaching/lab02_sweep_base.yaml`

## Run command

Sweep carrying capacity:

```bash
pva sweep examples/teaching/lab02_sweep_base.yaml \
  --param model.population.carrying_capacity \
  --values 200 300 400 500 \
  --seed 12345 \
  --out results/teaching/lab02_sweep_k \
  --overwrite
```

## What to inspect

- `sweep_summary.csv`
- `plots/quasi_extinction_probability_vs_param.png`
- `points/<value>/risk_by_generation.csv`

## Expected qualitative outcomes

- Higher carrying capacity should tend to **reduce** quasi-extinction risk (all else equal), but small replicate counts
  may show some non-monotone noise.

## Prompts / questions

1) Does the risk curve look monotone? If not, try increasing `simulation.replicates` and rerun.
2) Which K value looks like a “threshold” where risk changes quickly?
3) What happens if you sweep a different parameter (e.g., environmental variance)?

