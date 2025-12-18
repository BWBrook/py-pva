# Lab 3 — Metapopulation persistence (dispersal vs no dispersal)

## Learning goals

- Understand how dispersal and recolonization can affect patch occupancy and persistence.
- Compare per-patch extinction risk across scenarios.

## Configs used

- Dispersal ON: `examples/teaching/lab03_metapop_dispersal_on.yaml`
- Dispersal OFF: `examples/teaching/lab03_metapop_dispersal_off.yaml`

## Run command

```bash
pva compare examples/teaching/lab03_metapop_dispersal_off.yaml examples/teaching/lab03_metapop_dispersal_on.yaml \
  --names no_dispersal dispersal \
  --out results/teaching/lab03_metapop_compare \
  --overwrite
```

## What to inspect

- `scenarios/*/plots/occupancy_over_time.png`
- `scenarios/*/plots/patch_extinction_risk_over_time.png`
- `scenarios/*/occupancy_by_generation.csv`

## Expected qualitative outcomes

- With dispersal enabled, occupancy should tend to be higher due to recolonization of empty patches.
- Without dispersal, empty patches should remain empty, reducing occupancy and potentially increasing metapop risk.

## Prompts / questions

1) How does occupancy differ between scenarios over time?
2) Do any patches have high extinction risk even when the metapop total looks stable?
3) How sensitive are results to the destination matrix structure?

