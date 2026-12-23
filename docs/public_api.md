# Public API

This page defines the **supported public API surface** for py-pva.

The CLI (`pva ...`) is built on top of these functions; if you are integrating py-pva into a larger workflow
(e.g., notebooks, pipelines, or a future GUI wrapper), prefer the library API.

## Stability promise (1.0 stabilization line)

py-pva is moving toward `1.0.0`. As part of that stabilization line:

- The items listed below are treated as the **supported interface**.
- Other modules, functions, and dataclasses are considered **internal** and may change.

The compatibility policy below is written to be meaningful for 1.0+.

## Compatibility policy (SemVer)

### Patch releases (X.Y.Z → X.Y.Z+1)

Allowed:

- bug fixes that preserve documented semantics,
- performance improvements that preserve outputs,
- docs improvements.

Not allowed:

- breaking changes to documented API signatures/behavior,
- breaking changes to the **output contract** (see `docs/roadmap.md` WP-092).

### Minor releases (X.Y.Z → X.(Y+1).0)

Allowed:

- new features that are backward compatible,
- adding new optional keyword parameters with sensible defaults,
- adding new keys to JSON outputs (never removing/renaming without deprecation).

### Major releases (X.Y.Z → (X+1).0.0)

Breaking changes are allowed only with:

- a changelog entry,
- documented migration guidance,
- (where practical) deprecation warnings in the prior major line.

### Deprecations

For 1.0+ we aim to:

- keep deprecated features for **at least one minor release**, and
- emit a clear warning message pointing to the replacement.

## Supported symbols

### Stable import path (recommended)

The stable import path is:

```python
import pypva
```

### Version identifiers

- `pypva.__version__` (package version)
- `pypva.__api_version__` (public API contract version; bumped only on intentional breaking API changes)

### Exceptions

- `pypva.ConfigError` (configuration/validation failures)

### Core datatypes

- `pypva.PVAConfig`
- `pypva.PVAResult`
- `pypva.RunMetadata`

### Core functions

- `pypva.load_config(path) -> PVAConfig`
- `pypva.validate_config(config) -> None`
- `pypva.expected_growth_rate(config) -> float` (average yearly multiplier for a small population; no simulation)
- `pypva.run(config, *, seed=None, workers=None) -> PVAResult`
- `pypva.write_outputs(config, result, out_dir, *, overwrite=False, make_plots=None) -> pathlib.Path`

### Extension points (advanced)

py-pva also exposes a small set of supported extension points for advanced users:

- `pypva.plugins.register_density_multiplier(name, fn, *, overwrite=False) -> None`
- `pypva.plugins.list_density_multipliers() -> list[str]`

See `docs/plugins.md` for the plugin interface and security stance.

## Minimal example (library use)

```python
from pathlib import Path

import pypva

cfg = pypva.load_config("example_params.yaml")
pypva.validate_config(cfg)

result = pypva.run(cfg, seed=12345, workers=4)
out_dir = pypva.write_outputs(cfg, result, Path("results/example_run"), overwrite=True)

print("Wrote:", out_dir)
print("Config hash:", result.metadata.config_hash)
print("Base seed:", result.metadata.base_seed)
```
