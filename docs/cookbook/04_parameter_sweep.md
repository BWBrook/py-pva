# 4) Parameter sweep: “what lever matters?”

## Goal

Vary one parameter over a small grid and produce a single sweep report folder:

- one row per parameter value (CSV + JSON),
- plus a quick plot of risk vs parameter.

## Config used

- `examples/cookbook/baseline_single.yaml`

## One command

Sweep carrying capacity (`K`) over four values:

```bash
pva sweep examples/cookbook/baseline_single.yaml \
  --param model.population.carrying_capacity \
  --values 200 300 400 500 \
  --seed 12345 \
  --out results/cookbook/04_sweep_k \
  --overwrite
```

## What to inspect

- `sweep_summary.csv` / `sweep_summary.json`
- `plots/quasi_extinction_probability_vs_param.png`
- `points/<value>/...` (each point is a standard run folder)

## Interpretation (what this means)

- Use sweeps for **screening**: which knobs change risk meaningfully?
- Sweeps are most useful when you keep seeds shared (`--seed ...`) so differences reflect the parameter, not random
  noise.

