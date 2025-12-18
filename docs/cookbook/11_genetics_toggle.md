# 11) Genetics toggle (proxy module) + interpretation caveats

## Goal

Enable the optional genetics proxy module to track:

- inbreeding coefficient (`F` proxy)
- gene diversity (`H` proxy)

and (optionally) apply inbreeding depression effects on survival/fertility.

## Configs used

- Genetics disabled: `examples/cookbook/genetics_off.yaml`
- Genetics enabled (with mild inbreeding depression): `examples/cookbook/genetics_on.yaml`

## One command

```bash
pva compare examples/cookbook/genetics_off.yaml examples/cookbook/genetics_on.yaml \
  --names genetics_off genetics_on \
  --out results/cookbook/11_genetics \
  --overwrite
```

## What to inspect

- `scenarios/genetics_on/genetics_by_generation.csv`
- `scenarios/genetics_on/plots/genetics_over_time.png`
- `comparison_summary.csv` (does risk change meaningfully in this toy setup?)

## Interpretation caveats (important)

- This genetics system is **proxy-based** (matrix-friendly) and is meant for screening/teaching, not a full population
  genetics simulator.
- `F` and `H` are treated as *summary proxies* driven by an effective-size approximation; they are not locus-level
  models.
- When using inbreeding depression, document the chosen lethal equivalents and how they map (or do not map) to your
  species.

