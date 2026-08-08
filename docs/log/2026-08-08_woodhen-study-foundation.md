# Woodhen study foundation — 2026-08-08

- Added strict-v1 `StudyBundle` manifests with canonical revision hashes,
  declared-file SHA-256 coverage, relocation support, tamper detection, and
  traversal/absolute-path rejection.
- Added locked-to-working fork lineage and bound study identity/lineage into
  project and per-scenario run metadata.
- Added a five-scenario Woodhen bundle transcribed from rPVA `8727caa`, with
  project recipe, configs, source notes, and machine-readable gap register.
- The translation is provisional: mating/monogamy, environmental draw family,
  annual K/stages-2+ ceiling, dynamic purging, and RNG design are not asserted
  to be statistically identical.
- Bundle tests cover hash stability, coverage, tamper, confinement, relocation,
  fork lineage, and metadata binding; Woodhen configs validate under the
  current parser.

## Repair pass

- Tightened bundle confinement: symlink payloads, external/traversal project
  dependencies, unsafe output/fork paths, and nested-manifest coverage are now
  checked; locked manifests cannot be resealed through `create`.
- Added working-fork `refresh`, preserving the exact locked parent hash, and
  cache-safe metadata rebinding when a refreshed fork reuses numerical outputs.
- Corrected Woodhen K mapping to explicit `2*K` individual caps, restored
  inherited environmental/catastrophe/B-on-fec settings in scenarios 04/05,
  and changed extinction thresholds to literal `total: 0`.
- Preserved the source removal vector ambiguity with deterministic 1F+1M
  captures in classes 1 and 2 at years 1 and 2; releases remain 13F+13M in
  source class 1. Added a hashed source-parameter inventory and expanded the
  machine-readable crosswalk.
- Repair tests: 11 focused study tests and 164 full tests passed. Canonical
  Woodhen rerun retained identical trajectory hashes, five scenarios, 1000
  replicates, horizons 40/40/40/5/75, no negative/NaN values, and visible
  provisional/current-revision metadata.

## Scientific wording repair

- Scenario-3 captures are documented as scheduled attempts of up to 1F+1M in
  each of classes 1 and 2, with floor-at-zero availability limitation and
  realized counts recorded in intervention outputs; no exact-per-replicate
  capture claim is made.
- Reviewer evidence from the 1000-replicate year-2 check was preserved:
  realized four-bird removals were `{0: 4, 1: 15, 2: 135, 3: 428, 4: 418}`.
- The machine-readable intervention crosswalk now carries the same
  availability-limited wording and remains explicitly provisional.
