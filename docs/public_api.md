# Public API

This page defines the **supported public API surface** for py-pva.

The CLI (`pva ...`) is built on top of these functions; if you are integrating py-pva into a larger workflow
(e.g., notebooks, pipelines, or a future GUI wrapper), prefer the library API.

## Stability promise

py-pva is still pre-1.0, but we treat the API documented on this page as the **stable interface**.
Other modules, functions, and dataclasses are considered internal and may change without notice.

## Supported symbols

Import package:

- `import pypva`

Stable functions:

- `pypva.load_config(path) -> pypva.config.PVAConfig`
- `pypva.validate_config(config) -> None`
- `pypva.run(config, *, seed=None) -> pypva.result.PVAResult`
- `pypva.write_outputs(config, result, out_dir, *, overwrite=False, make_plots=None) -> pathlib.Path`

Key dataclasses:

- `pypva.config.PVAConfig`
- `pypva.result.PVAResult`

Errors:

- `pypva.api.ConfigError` (raised for configuration/validation failures)

## Minimal example (library use)

```python
from pathlib import Path

import pypva

cfg = pypva.load_config("example_params.yaml")
pypva.validate_config(cfg)

result = pypva.run(cfg, seed=12345)
out_dir = pypva.write_outputs(cfg, result, Path("results/example_run"), overwrite=True)

print("Wrote:", out_dir)
print("Config hash:", result.metadata.config_hash)
print("Base seed:", result.metadata.base_seed)
```

