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

## Failure modes

- If a config references an unknown density multiplier name, validation fails with a clear error.
- If a plugin returns a value outside `[0, 1]` or returns `NaN/Inf`, the run fails with a runtime error.

