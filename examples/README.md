# Examples

This directory contains small, human-readable example configurations intended for:

- quick sanity runs during development
- documentation snippets
- reproducible “canonical” runs as part of the Artefact Review Cycle (`docs/workflow.md`)

Notes:

- The repo root `example_params.yaml` remains the canonical **single-population age-structured**
  example used by the core workflow.
- Files here may cover additional features (stage structure, metapopulation, habitat dynamics).

Current example configs:

- `stage_params.yaml` — minimal stage-structured (Lefkovitch-like) example.
- `metapop_params.yaml` — minimal metapopulation example with dispersal, synchrony, regional catastrophes,
  and habitat enable/disable + K updates.
