# Plugins / extension points

py-pva supports a small set of extension points intended for advanced users who want to add new model components
without editing the core repository.

## Security stance (important)

Plugins are **arbitrary code execution**.

- Installing a plugin package and enabling it is equivalent to running that package’s Python code.
- Offline-first does **not** imply safe.
- Only install plugins you trust and can audit.

## Supported plugin category (v1): density multipliers

You can add new density-dependence multiplier functions to be used by:

`model.population.density_dependence.kind`

This is the “multiplier-based” density dependence family: a deterministic function of `ratio = N/K` that returns
a multiplier `m` applied to survival and/or fertility.

### Interface

Plugins must expose a callable with signature:

```python
def my_multiplier(ratio: float, alpha: float, theta: float) -> float:
    ...
```

Requirements:

- must return a **finite** float in **[0, 1]**
- must be **deterministic** (no hidden RNG)
- should be fast (called once per time step)

py-pva calls the function as:

- `ratio = max(0, N/K)` (clipped to non-negative)
- `alpha` and `theta` come from the config

### Entry point registration (recommended)

In the plugin package’s `pyproject.toml`, add:

```toml
[project.entry-points."pypva.density_multipliers"]
my_density = "my_plugin_pkg.density:my_density"
```

The entry point name (`my_density`) becomes the value users put in:

```yaml
model:
  population:
    carrying_capacity: 200
    density_dependence:
      kind: my_density
      apply_to: survival
      alpha: 2.0
      theta: 1.0
```

### Programmatic registration (notebook use)

For ad-hoc use (e.g., notebooks), you can register directly:

```python
from pypva import plugins

plugins.register_density_multiplier("my_density", my_multiplier)
```

This does not require packaging entry points, but it does require that your registration happens before the config is
validated or the simulation is run.

## Supported plugin category (v1): management actions

You can add new management action kinds to be used by:

`model.actions[].kind`

This is intended for **advanced** workflows where you want to apply interventions that are not covered by the built-in
actions (`harvest`, `supplementation`, `translocation`).

### Config shape

Plugin actions use the same scheduling/trigger fields as built-ins, plus a free-form `params` mapping:

```yaml
model:
  actions:
    - kind: toggle_patch
      id: disable_patch_b
      at_time_step: 0
      max_applications: 1
      params:
        patch: patch_b
        enabled: false
```

### Interface

Plugins must expose a callable that applies the action **in-place** and returns a list of event-log dicts.

py-pva calls the plugin with keyword arguments (plugin may accept a subset via `**kwargs`):

- `action_id` (str)
- `action_kind` (str)
- `params` (dict)
- `replicate` (int), `time_step` (int)
- `rng` (`numpy.random.Generator`) — the only RNG the plugin should use
- `demo_noise` (bool)
- Population state (exactly one of these contexts is provided):
  - single-pop: `pop` is a `pypva.model.population.Population` and `pops` is `None`
  - metapop: `pops` is `list[Population]`, `enabled` is `list[bool]`, and `patch_index` is `dict[str, int]`
- `target_patches` (list[str] | None) — metapop only; derived from `action.patches` or “all patches”
- `genetics` — `None`, or genetics state (single-pop: `GeneticsState`; metapop: `list[GeneticsState]`)
- `external_source` — `GeneticsSourceConfig` (may be `None`)

Return value:

- `list[dict]` (or a single dict) describing applied events.
- py-pva fills missing base fields and writes these rows to `interventions_applied.csv`.

Minimal event dict fields you may set:

- `patch`, `from_patch`, `to_patch`
- `female_by_class`, `male_by_class` (either a JSON string, a `list[int]`, or a `numpy` array)
- `note` (str)

### Entry point registration (recommended)

In the plugin package’s `pyproject.toml`, add:

```toml
[project.entry-points."pypva.management_actions"]
toggle_patch = "my_plugin_pkg.actions:toggle_patch"
```

### Programmatic registration (notebook use)

```python
from pypva import plugins

plugins.register_management_action("toggle_patch", toggle_patch)
```

## Supported plugin category (v1): catastrophe types

You can add new catastrophe effect types to be used by:

`model.catastrophe.events[].kind`

Built-in catastrophe events use:

- `kind: standard` (default)

Plugin catastrophe types let you sample/compute event effects at the moment an event starts, while py-pva continues to
control:

- the event start draw (`probability`)
- the duration draw (`duration`)
- the spatial scope (`scope`, `patches`)

### Config shape

```yaml
model:
  catastrophe:
    events:
      - id: shock
        kind: extra_mortality
        params:
          extra: 0.25
        probability: 0.1
        duration: {dist: fixed, value: 1}
        scope: global
        survival_multiplier: 1.0
        fertility_multiplier: 1.0
        carrying_capacity_multiplier: 1.0
        mortality_rate: 0.0
```

### Interface

Plugins must expose a callable returning a `pypva.plugins.CatastropheEffect`.

py-pva calls the plugin at **event start** with keyword arguments (plugin may accept a subset via `**kwargs`):

- `rng` (`numpy.random.Generator`) — the only RNG the plugin should use
- `params` (dict)
- `replicate` (int), `time_step` (int)
- `event_id` (str)
- `scope` (str), `patch` (str, empty for non-local scopes)
- `duration` (int)
- `base_effect` (`CatastropheEffect`) — the effect specified in the config (may be used as a baseline)

The returned `CatastropheEffect` must satisfy:

- `survival_multiplier >= 0`
- `fertility_multiplier >= 0`
- `carrying_capacity_multiplier > 0`
- `mortality_rate in [0, 1]`
- all fields finite

### Entry point registration (recommended)

```toml
[project.entry-points."pypva.catastrophe_types"]
extra_mortality = "my_plugin_pkg.catastrophe:extra_mortality"
```

### Programmatic registration (notebook use)

```python
from pypva import plugins

plugins.register_catastrophe_type("extra_mortality", extra_mortality)
```

## Failure modes

- If a config references an unknown density multiplier name, validation fails with a clear error.
- If a plugin returns a value outside `[0, 1]` or returns `NaN/Inf`, the run fails with a runtime error.
- If a config references an unknown action kind / catastrophe type plugin, validation fails with a clear error.
