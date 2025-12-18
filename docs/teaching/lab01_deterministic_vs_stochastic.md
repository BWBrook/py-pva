# Lab 1 — Deterministic vs stochastic dynamics

## Learning goals

- Understand the difference between **deterministic** dynamics and **stochastic** dynamics.
- See how stochasticity can create quasi-extinction risk even when the deterministic trajectory looks stable.

## Configs used

- Deterministic: `examples/teaching/lab01_deterministic.yaml`
- Stochastic: `examples/teaching/lab01_stochastic.yaml`

## Run command

```bash
pva compare examples/teaching/lab01_deterministic.yaml examples/teaching/lab01_stochastic.yaml \
  --names deterministic stochastic \
  --out results/teaching/lab01_compare \
  --overwrite
```

## What to inspect

- `plots/risk_over_time.png` in the compare folder
- `scenarios/deterministic/plots/trajectories.png`
- `scenarios/stochastic/plots/trajectories.png`
- `scenarios/*/risk_by_generation.csv`

## Expected qualitative outcomes

- The deterministic scenario should show smooth, repeatable dynamics (replicates are identical if `demo_noise=false` and
  `env_noise=false`).
- The stochastic scenario should show variability across replicates, and may show non-zero quasi-extinction risk by the
  horizon.

## Prompts / questions

1) In the deterministic scenario, does the population approach a stable level (or K)?
2) In the stochastic scenario, what time horizon makes the risk curve start to rise?
3) If you double `simulation.replicates`, does your estimated horizon risk change noticeably? Why?

