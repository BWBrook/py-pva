# Woodhen reference study provenance

This bundle transcribes the five calibrated scenarios and baseline parameter
surface from rPVA `main` commit `8727caa`, read from
`inst/extdata/woodhen/_woodhen_base.yaml` and scenarios `01`–`05`. The source
study is an investigation/calibration workflow, not independent validation;
its observation records are heterogeneous. This Py-PVA translation is
**provisional** and must not be reported as validated or published parity.

The common comparison seed is `8727`, with per-replicate streams derived by
Py-PVA's explicit `SeedSequence` policy. Scenario-specific seeds are therefore
not used. Source `reps: 1000` and horizons are retained. The source's stage-2+
territory-pair K is represented by a deliberately explicit provisional `2*K`
total-individual cap in Py-PVA. This avoids silently reusing pair counts as
individual counts, but remains an approximation because Py-PVA does not expose
annual Normal-K variation or the territory-pair plus-group ceiling.

Scenario 3 preserves the source removal vector `[0, 1, 1, 0, 0, 0, 0]` as
scheduled capture attempts of up to one female and one male in each of classes
1 and 2 at time steps 1 and 2. Realized removals are availability-limited
(floor-at-zero) and are recorded in intervention outputs; they are not claimed
to be exact captures in every replicate. The source narrative calls this four
pairs in total, while the code vector is ambiguous; this explicit-sex mapping
is provisional. It releases 13 females + 13 males in source class 1 at each of
time steps 2–4. These are scheduled actions with the engine's documented
start-of-step timing.
The source's monogamy constraint is not silently assumed: Py-PVA's mating
implementation is a mapped approximation and requires a parity study before
interpretation.

Scenarios 04 and 05 inherit the baseline `env_sd=0.2`, cyclone frequency and
effects (`0.04/0.5/0.75`), and `B_on_fec=0.1`; these inherited values are mapped
in their configs and retained in the source-parameter inventory.

The 2019/2024 source comments and vectors contain heterogeneous census and
stage accounting conventions (for example, the vector total does not equal
the prose bird count). Values are transcribed, and no reconciliation is
claimed.
