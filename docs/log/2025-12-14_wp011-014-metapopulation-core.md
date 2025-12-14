# 2025-12-14 — WP-011..WP-014: Metapopulation core (patches, dispersal, synchrony, habitat, outputs)

## What changed

- Implemented metapopulation runs via `model.metapopulation`:
  - multiple patches with patch-specific population configs (including per-patch `K`)
  - dispersal via per-class emigration + destination matrix
- Added synchrony mechanisms:
  - spatial environmental correlation (`env_correlation`) for environmental noise multipliers across patches
  - regional catastrophes (shared event draw per region)
- Added habitat dynamics:
  - per-patch update schedule for `enabled` and/or `carrying_capacity` by generation (applied at generation start)
- Added metapop outputs v1:
  - `patch_trajectories.csv` now includes `enabled` and `carrying_capacity`
  - `patch_risk_by_generation.csv`, `occupancy_by_generation.csv`, `patch_colonization_events.csv`
  - `summary.json` includes metapop summary keys (per-patch extinction by end, mean occupied patches, colonizations)
- Extended `pva report` to regenerate/copy metapop plots and artefacts when `patch_trajectories.csv` is present.

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (44 passing)

## Artefacts produced + inspected

Canonical metapop example run (including synchrony + regional catastrophes + habitat updates):

- `examples/metapop_params.yaml`
- `artefacts/wp011_metapop_run_2025-12-14/`
- `artefacts/wp011_metapop_run_2025-12-14_repeat/` (byte-identical repeats for key outputs)

### What I saw (sanity)

- `plots/patch_extinction_risk_over_time.png` shows:
  - `patch_b` colonizes immediately (risk drops from 1 → 0 at generation 1 across replicates).
  - `patch_c` is disabled initially, then enables at generation 10 and colonizes around generation 10–12.
  - `patch_a` remains occupied throughout (risk stays ~0).
- `plots/patch_carrying_capacity_over_time.png` shows the scheduled habitat updates:
  - `patch_a` increases from 200 → 250 at generation 20.
  - `patch_b` decreases from 80 → 50 at generation 25.
  - `patch_c` stays at 60 once enabled.
- `plots/occupancy_over_time.png` matches expectations:
  - occupancy starts at 1 (only `patch_a` occupied),
  - rises to 2 immediately (colonization of `patch_b`),
  - rises to 3 after `patch_c` enables and is colonized.
- `patch_colonization_events.csv` contains one colonization per replicate for:
  - `patch_b` at generation 1
  - `patch_c` around generation 10–12 (minor variability due to stochastic dispersal + regional catastrophes)

## Next

- Start the next roadmap block after WP-010..WP-014 (metapop + stage foundations) is committed and pushed.

