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

