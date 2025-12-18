# 5) Uncertainty vs variability: epistemic vs process noise

## Goal

Distinguish two different sources of “spread” in outcomes:

- **Process variability**: stochasticity applied each time step (demographic + environmental noise).
- **Parameter uncertainty (epistemic uncertainty)**: uncertain mean vital rates sampled once per replicate and held
  constant over time.

This vignette compares a “process noise” scenario to a “parameter uncertainty” scenario.

## Configs used

- Process variability: `examples/cookbook/process_noise.yaml`
- Parameter uncertainty: `examples/cookbook/parameter_uncertainty.yaml`

## One command

```bash
pva compare examples/cookbook/process_noise.yaml examples/cookbook/parameter_uncertainty.yaml \
  --names process_noise parameter_uncertainty \
  --out results/cookbook/05_uncertainty_vs_variability \
  --overwrite
```

## What to inspect

- `plots/risk_over_time.png`
- `scenarios/process_noise/plots/trajectories.png`
- `scenarios/parameter_uncertainty/plots/trajectories.png`
- `scenarios/*/risk_by_generation.csv`

## Interpretation (what this means)

- Parameter uncertainty produces replicate-to-replicate differences that are **consistent through time** (each replicate
  has its own “true” mean rates).
- Environmental noise produces **time-varying fluctuations** around the same mean rates.
- In practice, both can matter; this comparison helps you explain “uncertainty vs variability” to stakeholders.

