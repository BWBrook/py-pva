# 2026-12-23 — Woodhen alignment with rPVA

The first Woodhen translation sent captive breeding plus pig control, the action that saved the species, extinct in
every replicate. Barry confirmed that rPVA has the correct setup. This change makes the study follow it.

## What was wrong

- Recruitment was halved. rPVA adds every recruit to a female-only vector; Py-PVA splits births by sex.
- The summed inbreeding load (1.5) was applied to each of three classes instead of 1, 0.3 and 0.2.
- Births came from survivors, juveniles counted against the carrying capacity, `Ne` used both sexes, and
  actions ran a year early.
- The survival SD of 0.2 was read as proportional, but rPVA uses it as an absolute SD.

## Result

Female extinction risk at the end of each scenario:

| Scenario | First revision | This revision | rPVA as is | rPVA, class-specific load |
| --- | --- | --- | --- | --- |
| No management | 1.00 | 0.60 | 0.67 | 0.50 |
| Pig control | 1.00 | 0.37 | 0.57 | 0.33 |
| Captive breeding + pig control | 1.00 | 0.01 | 0.08 | 0.05 |
| Rodent eradication | 0.00 | 0.00 | 0.00 | 0.00 |
| Future baseline | 0.00 | 0.00 | 0.00 | 0.00 |

The first column is total extinction. With the sex-ratio limit on breeding switched off in both models, risks agree to
within 0.03 (0.20, 0.10 and 0.002 against 0.23, 0.10 and 0.002) and median surviving females to within 5%. The
remaining gap therefore comes mainly from the two rules below.

## Two rPVA rules to review

- `genetic_update()` purges with `max(0, LE * ...)`. In R this returns one number, so from the second year every class
  carries the largest load. `pmax()` would keep the class values. The change lowers rPVA's own risks as the table shows.
- `recruit_phase()` draws the sex of recruits from the current sex ratio, so chance imbalances persist, and it reduces
  births when females are scarce.

rPVA was not changed.

## Checks

- Default behaviour is unchanged: the canonical example gives a byte-identical `trajectories.csv`.
- `scripts/woodhen_rpva_reference.R` regenerates the rPVA figures. Its `as_is` results match the values asserted in
  rPVA's own tests.
- `studies/woodhen/provenance/rpva_reference.yaml` records the figures and replicate counts.
