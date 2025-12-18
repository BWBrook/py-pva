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

- `archetype_short_lived.yaml` — short-lived, high-fecundity (“fast life history”) single-pop toy model.
  - Interpretation: trajectories are volatile under stochasticity; risk is often sensitive to catastrophes and K.
- `archetype_long_lived.yaml` — long-lived, low-fecundity (“slow life history”) single-pop toy model.
  - Interpretation: in deterministic mode it approaches a stable age distribution; with noise, variance is typically lower
    than the short-lived archetype.
- `stage_params.yaml` — minimal stage-structured (Lefkovitch-like) example.
  - Interpretation: stable stage structure should emerge in deterministic runs; use for stage-structure sanity checks.
- `metapop_params.yaml` — minimal metapopulation example with dispersal, synchrony, catastrophe events (including
  `scope: regional`), and habitat enable/disable + K updates.
  - Interpretation: occupancy can increase via recolonization; regional catastrophes synchronize declines across patches.
- `actions_single.yaml` — single-pop management actions example (harvest + trigger-based supplementation).
  - Interpretation: expect a visible step-change at the harvest year and a rescue “pulse” when the trigger fires.
- `actions_metapop.yaml` — metapopulation management actions example (harvest/supplementation/translocation).
  - Interpretation: patch trajectories diverge; translocations can re-seed empty patches and affect occupancy risk.
- `advanced_stochasticity.yaml` — density dependence library, Allee effects, environmental covariance, trends, and
  catastrophe system v2 (single-pop).
  - Interpretation: use for stress-testing the “advanced stochasticity” surface; compare outcomes across modes.
- `genetics_drift_single.yaml` — genetics proxy tracking (drift only; single-pop).
  - Interpretation: gene diversity (H proxy) declines over time while inbreeding coefficient (F proxy) increases.
- `genetics_rescue_single.yaml` — inbreeding depression + a supplementation “genetic rescue” pulse (single-pop).
  - Interpretation: a rescue release should temporarily reduce F proxy and slow H proxy decline.
- `genetics_metapop_rescue.yaml` — metapop genetics outputs + external reintroduction with a low-`F` source.
  - Interpretation: patch-level F/H proxies can diverge; introductions can create step changes in recipient patches.
- `observation_error_single.yaml` — observation error model producing `observed_*.csv` outputs for “observed N”.
  - Interpretation: observed counts should be noisy vs truth but track the same broad trend; use for scoring utilities.
- `life_table_toy.yaml` — input file for `pva fit life-table` (derive age-structured vital rates from lx/mx).
  - Interpretation: this is not a run config; it is an example dataset for offline estimation helpers.
- `data/mark_recapture_toy.csv` — toy capture-history dataset for `pva fit mark-recapture`.
  - Interpretation: this is not a run config; it is an example dataset for offline estimation helpers.

Other example material:

- `plugins/` — small example plugin code demonstrating extension points (see `docs/plugins.md`).

Cookbook configs:

- `cookbook/` — small configs used by `docs/cookbook/` vignettes (intended to be quick to run and teaching-friendly).

Teaching configs:

- `teaching/` — configs used by `docs/teaching/` lab exercises (offline teaching pack).
