# Example plugins (in-repo)

This folder contains small, **illustrative** plugins for py-pva extension points.

Security note: plugins are arbitrary code execution. Install only trusted packages.

## Density multiplier example

`linear_density_plugin.py` implements a simple bounded multiplier function:

- signature: `fn(ratio, alpha, theta) -> m`
- returns `m` in `[0, 1]`

To publish this as an installable plugin package, add an entry point to your plugin's `pyproject.toml`:

```toml
[project.entry-points."pypva.density_multipliers"]
linear = "my_plugin_pkg.linear_density_plugin:linear_density_multiplier"
```

Then reference it in a py-pva config:

```yaml
model:
  population:
    carrying_capacity: 200
    density_dependence:
      kind: linear
      apply_to: survival
      alpha: 2.0
      theta: 1.0
```

## Management action example

`toggle_patch_action_plugin.py` implements a simple management action plugin that toggles a patch enabled/disabled
(metapopulation only).

To publish this as an installable plugin package, add an entry point:

```toml
[project.entry-points."pypva.management_actions"]
toggle_patch = "my_plugin_pkg.actions:toggle_patch_enabled"
```

Then reference it in a py-pva config:

```yaml
model:
  actions:
    - kind: toggle_patch
      id: disable_patch_b
      at_time_step: 0
      params:
        patch: patch_b
        enabled: false
```

## Catastrophe type example

`extra_mortality_catastrophe_plugin.py` implements a catastrophe type plugin that adds extra post-demography mortality.

To publish this as an installable plugin package:

```toml
[project.entry-points."pypva.catastrophe_types"]
extra_mortality = "my_plugin_pkg.catastrophe:extra_mortality"
```

Then reference it in a py-pva config:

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
