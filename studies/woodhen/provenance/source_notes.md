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
ceiling interpretation is represented by Py-PVA's strict total-population
`posthoc_cap`; this is an approximation because Py-PVA does not yet expose a
territory-pair plus-group ceiling.

Scenario 3 captures two pairs at time steps 1 and 2 and releases 13 adult
pairs at time steps 2–4. These are explicit scheduled harvest/supplementation
actions, with the engine's documented start-of-step timing. Counts are
represented as sex-specific individuals (13 females + 13 males per release).
The source's monogamy constraint is not silently assumed: Py-PVA's mating
implementation is a mapped approximation and requires a parity study before
interpretation.

The 2019/2024 source comments and vectors contain heterogeneous census and
stage accounting conventions (for example, the vector total does not equal
the prose bird count). Values are transcribed, and no reconciliation is
claimed.
