# Lab 4 — Management actions + audit trails

## Learning goals

- Understand how interventions are applied over time and how they are recorded.
- Use event logs to make a run auditable.

## Configs used

- No action: `examples/teaching/lab04_no_actions.yaml`
- Harvest action: `examples/teaching/lab04_harvest.yaml`

## Run command

```bash
pva compare examples/teaching/lab04_no_actions.yaml examples/teaching/lab04_harvest.yaml \
  --names baseline harvest \
  --out results/teaching/lab04_actions_compare \
  --overwrite
```

## What to inspect

- `scenarios/harvest/interventions_applied.csv`
- `scenarios/*/plots/trajectories.png`
- `plots/risk_over_time.png` (compare folder)

## Expected qualitative outcomes

- The harvest scenario should show a visible step-change around the harvest time step (especially if adults are
  targeted).
- `interventions_applied.csv` should show one event per replicate at the scheduled time step.

## Prompts / questions

1) Which classes were removed? How might that change long-term dynamics?
2) Does the harvest increase risk at short horizons more than long horizons?
3) Change the harvest quota and re-run; how sensitive is risk to harvest magnitude?

