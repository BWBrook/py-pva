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
- `metapop_params.yaml` — minimal metapopulation example with dispersal, synchrony, catastrophe events (including
  `scope: regional`), and habitat enable/disable + K updates.
- `advanced_stochasticity.yaml` — density dependence library, Allee effects, environmental covariance, trends, and
  catastrophe system v2 (single-pop).
- `genetics_drift_single.yaml` — genetics proxy tracking (drift only; single-pop).
- `genetics_rescue_single.yaml` — inbreeding depression + a supplementation “genetic rescue” pulse (single-pop).
- `genetics_metapop_rescue.yaml` — metapop genetics outputs + external reintroduction with a low-`F` source.
- `observation_error_single.yaml` — observation error model producing `observed_*.csv` outputs for “observed N”.
- `life_table_toy.yaml` — input file for `pva fit life-table` (derive age-structured vital rates from lx/mx).
- `data/mark_recapture_toy.csv` — toy capture-history dataset for `pva fit mark-recapture`.
