# 6) Metapopulation with dispersal (patches + recolonization)

## Goal

Run a metapopulation PVA with:

- multiple patches,
- dispersal among patches,
- patch-specific carrying capacities (K),
- and patch enable/disable via habitat schedules.

## Config used

- `examples/cookbook/metapop_with_dispersal.yaml`

## One command

```bash
pva run examples/cookbook/metapop_with_dispersal.yaml --out results/cookbook/06_metapop --overwrite
```

## What to inspect

- `summary.json` (metapop fields)
  - `mean_occupied_patches_by_end`
  - `patch_extinction_probability_by_end`
- `patch_trajectories.csv`
- `occupancy_by_generation.csv`
- `plots/occupancy_over_time.png`
- `plots/patch_extinction_risk_over_time.png`
- `plots/patch_carrying_capacity_over_time.png`

## Interpretation (what this means)

- Occupancy can increase via dispersal + recolonization when empty patches receive immigrants.
- Patch-level outcomes can diverge strongly even when the regional total looks stable.
- Always check both:
  - overall quasi-extinction risk (global threshold), and
  - per-patch extinction risk and occupancy (metapop persistence).

