# WP-304 — Expand plugin categories (actions + catastrophes)

Date: 2025-12-18

## What changed

Expanded the plugin/entry-point system beyond density multipliers to support:

- **Management action plugins** (`model.actions[].kind`) via entry-point group `pypva.management_actions`
- **Catastrophe type plugins** (`model.catastrophe.events[].kind`) via entry-point group
  `pypva.catastrophe_types`

Key implementation points:

- Config schema bumped to **v11** (new optional fields; no semantic drift for existing configs).
- Added `PluginActionConfig` (`model.actions[].params`) for plugin-defined action kinds.
- Added `kind` + `params` to catastrophe events; plugin catastrophes sample their effects **at event start** and keep
  them constant across the event duration.
- Runtime dispatch:
  - `ActionRunner` calls action plugins in-place and normalizes returned event dicts into
    `interventions_applied.csv`.
  - `CatastropheEngine` calls catastrophe plugins at event start to produce a `CatastropheEffect` that is stored in
    engine state and applied for the remaining duration.

## Evidence / verification

Quality gates:

- `uv run ruff format .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (142 passed)
- `uv run mkdocs build --strict`
- `uv run python -m build`

Plugin integration tests:

- `tests/test_plugins_actions_catastrophes.py`
  - action plugin toggles a metapop patch enabled/disabled at `time_step=0`
  - catastrophe plugin produces an event with mortality=1.0 and forces extinction by `generation=1`

## Artefact review (sanity)

Demo run folder (local, ignored by git):

- `artefacts/wp304_plugin_demo/run_outputs/`

What I inspected:

- `interventions_applied.csv` contains an action row for `toggle_patch` targeting `patch_b`.
- `patch_trajectories.csv` shows `patch_b` disabled with `total=0` from `generation=0`.
- `catastrophe_events.csv` includes `shock` start events; mortality rate reflects the plugin effect.
- Plots look coherent:
  - per-patch extinction shows `patch_b` extinct immediately, `patch_a` mostly persists.

## Notes / follow-ups

- Plugins remain **arbitrary code execution**; docs emphasize this and the deterministic RNG contract.
- The demo uses programmatic registration (not entry points) because `examples/` is not importable as a package; this
  keeps the repository offline-first and avoids packaging examples into the wheel.

