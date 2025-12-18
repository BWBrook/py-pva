# 10) Allee effects / depensation (simple example)

## Goal

Show the qualitative effect of an Allee effect:

- at low population sizes, growth can be suppressed (e.g., mate limitation),
- increasing risk and accelerating collapse once the population drops below a threshold.

## Configs used

- No Allee effect: `examples/cookbook/allee_off.yaml`
- Allee effect enabled: `examples/cookbook/allee_on.yaml`

## One command

```bash
pva compare examples/cookbook/allee_off.yaml examples/cookbook/allee_on.yaml \
  --names allee_off allee_on \
  --out results/cookbook/10_allee \
  --overwrite
```

## What to inspect

- `plots/risk_over_time.png` (risk curve separation)
- `scenarios/allee_on/plots/trajectories.png` (look for sharper collapse after crossing the Allee threshold)
- `scenarios/allee_on/risk_by_generation.csv`

## Interpretation (what this means)

- Allee effects introduce a “tipping zone”: once abundance is low, recovery can become much harder.
- The Allee implementation here is deliberately simple and deterministic (see `docs/config_reference.md`), intended for
  screening and teaching rather than fine-scale behavioral realism.

