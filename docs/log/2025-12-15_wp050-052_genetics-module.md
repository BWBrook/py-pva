# 2025-12-15 — WP-050..WP-052 Genetics module v1 (proxy genetics + inbreeding depression + rescue)

## What changed

- Added an optional genetics proxy module (`model.genetics`, schema v9) tracking:
  - inbreeding coefficient proxy `F` (0..1),
  - gene diversity proxy `H` (0..1),
  - `ne_proxy` (effective size proxy).
- Implemented optional inbreeding depression as multiplicative penalties (`exp(-B*F)`) on selected survival/fertility
  classes.
- Enabled genetic rescue workflows via action source genetics:
  - supplementation can specify `source_genetics`,
  - metapop translocation supports external sources (`from_patch: null`) with `source_genetics`,
  - patch-to-patch translocation uses donor patch genetics automatically.
- Standardized genetics outputs + plots for `pva run` and supported regeneration via `pva report`.

## Verification (quality gates)

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest`
- `uv run python -m build` (wheel+sdist)
- `uv run mkdocs build`

## Artefacts produced (and inspected)

### Single-pop rescue example (with inbreeding depression)

- `artefacts/genetics_rescue_single_run_2025-12-15_v0.3.0.dev2_wp050-052/`
- Repeat run for byte-identical reproducibility:
  `artefacts/genetics_rescue_single_run_2025-12-15_v0.3.0.dev2_wp050-052_repeat/`

Interpretation notes:

- `plots/genetics_over_time.png` shows `F` increasing and `H` decreasing over time, consistent with drift in a small
  population under demographic/environmental noise.
- A rescue pulse at year 10 produces a visible discontinuity (drop in `F`, increase in `H`) in the mean curves, but
  the effect is partially masked because some replicates reach quasi-extinction before the rescue and are padded with
  `F=1, H=0` thereafter (by design to avoid NaNs).

### Metapop rescue example (external reintroduction + dispersal mixing)

- `artefacts/genetics_metapop_rescue_run_2025-12-15_v0.3.0.dev2_wp050-052/`
- Repeat run for byte-identical reproducibility:
  `artefacts/genetics_metapop_rescue_run_2025-12-15_v0.3.0.dev2_wp050-052_repeat/`

Interpretation notes:

- `plots/patch_genetics_over_time.png` shows a clear `F` drop / `H` jump in `patch_b` at year 5, consistent with the
  configured external reintroduction from a low-`F` / high-`H` source.
- After the reintroduction, patch genetics trajectories gradually reconverge due to ongoing drift and low dispersal.

## Output sanity checks

- No NaNs/Infs observed in genetics CSVs/plots (extinct populations use stable sentinel values).
- Runs are byte-identical on repeat for fixed seed/config (`diff -r` clean for both example runs).

## Next

- Consider adding “conditional-on-persistence” genetics summaries (e.g., mean `F` among non-quasi-extinct replicates at
  horizon) if practitioners find end-of-horizon means confusing when many replicates go extinct.
