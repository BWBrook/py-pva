# 3) Scenario comparison: intervention vs baseline

## Goal

Compare two scenarios in one command and produce a single “comparison report” folder suitable for sharing.

## Configs used

- Baseline: `examples/cookbook/baseline_single.yaml`
- Intervention: `examples/cookbook/intervention_high_k.yaml`

*(This intervention is intentionally simple: higher carrying capacity.)*

## One command

```bash
pva compare examples/cookbook/baseline_single.yaml examples/cookbook/intervention_high_k.yaml \
  --names baseline higher_K \
  --out results/cookbook/03_compare \
  --overwrite
```

## What to inspect

- `comparison_summary.csv` / `comparison_summary.json`
  - look at `quasi_extinction_probability` and time-to-event summaries per scenario
- `plots/risk_over_time.png` (comparative risk curve)
- `scenarios/<scenario>/...` (each scenario is a standard run folder)

## Interpretation (what this means)

- `pva compare` defaults to **fair comparisons** (common random numbers), reducing Monte Carlo noise when comparing
  scenarios.
- Differences in risk curves are decision-relevant: if curves overlap heavily, the intervention may be weak or the
  horizon too short to see effects.
- In this cookbook pair, the “higher_K” scenario is intentionally constructed to reduce risk vs the baseline so the
  plot is visually informative.
