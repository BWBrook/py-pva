# Strict-v1 study bundles

`pypva.study.StudyBundle` wraps a `PVAProject` recipe in a relocatable,
content-addressed directory. A bundle contains `study_manifest.json`, the
declared project recipe, configs, and provenance notes. Every non-manifest file
is declared with a SHA-256 digest; absolute paths, traversal, undeclared files,
missing files, and digest changes fail verification.

```bash
pva study validate studies/woodhen
pva study run studies/woodhen --out artefacts/woodhen --seed 8727
pva study fork studies/woodhen --out /tmp/woodhen-working
pva study refresh /tmp/woodhen-working
```

Locked revisions are immutable by contract. A fork creates a `working`
revision with `parent_revision` equal to the exact locked revision hash. Run
metadata records `study_id`, `study_revision`, `study_parent_revision`,
`study_status`, and `study_lineage`.

After editing a working fork, `pva study refresh` reseals only that working
revision and keeps its exact locked parent hash. `pva study run` prints the
provisional study status and binds current revision metadata even when
numerically identical scenario outputs are reused.

## Woodhen reference bundle

`studies/woodhen` transcribes rPVA `main` commit `c8bf708` and its five
calibrated scenarios. Its status is **provisional**. The
`provenance/assumption_crosswalk.yaml` file identifies mapped, approximate, and
unsupported semantics, including mating/monogamy, environmental draw family,
annual Normal K with a stages-2+ ceiling, intervention timing, dynamic
lethal-equivalent purging, RNG streams, and heterogeneous observation records.
Calibration/reconstruction is not independent validation, and no parity claim
is made here.
