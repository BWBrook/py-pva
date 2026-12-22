# Woodhen reference study provenance

This bundle translates the five calibrated Woodhen scenarios in rPVA `main`
commit `c8bf708`, read from `inst/extdata/woodhen/_woodhen_base.yaml` and
scenarios `01`-`05`. The first revision cited `8727caa`, which is no longer in
the public rPVA history; the parameter values are the same. rPVA is the
reference for this case. It was tuned to the historical record, so agreement
with it is not independent validation, and the translation stays
**provisional**.

`assumption_crosswalk.yaml` lists how each rPVA mechanism is represented.
`rpva_reference.yaml` compares the results. With the sex-ratio limit on
breeding switched off in both models and class-specific inbreeding load in
both, extinction risks agree to within 0.03. The remaining differences come
from how each model limits breeding when the sexes are unbalanced and from how
rPVA purges inbreeding load.

The common comparison seed is `8727`, with per-replicate streams derived by
Py-PVA's explicit `SeedSequence` policy. Scenario-specific seeds are therefore
not used. Source `reps: 1000` and horizons are retained.

Scenario 3 keeps the source removal vector `[0, 1, 1, 0, 0, 0, 0]` as capture
attempts of up to one female and one male in each of classes 1 and 2, in source
years 1 and 2. Realized removals are availability-limited (floor-at-zero) and
are recorded in intervention outputs. The source narrative calls this four
pairs in total, while the code vector is ambiguous. It releases 13 females and
13 males in class 1 in source years 2-4. rPVA applies both at the end of a
year, so they appear here at the start of the next time step (2-3 and 3-5).

The 2019/2024 source comments and vectors contain heterogeneous census and
stage accounting conventions (for example, the vector total does not equal
the prose bird count). Values are transcribed, and no reconciliation is
claimed.
