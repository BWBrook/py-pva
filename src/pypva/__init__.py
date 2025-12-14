"""py-pva: Population Viability Analysis (PVA) in Python.

Public API (MVP):
- `pypva.load_config(path)` -> `pypva.config.PVAConfig`
- `pypva.run(config)` -> `pypva.result.PVAResult`
- `pypva.write_outputs(config, result, out_dir)` -> `pathlib.Path`
"""

from __future__ import annotations

from ._version import __version__
from .api import load_config, run, validate_config, write_outputs

__all__ = [
    "__version__",
    "load_config",
    "run",
    "validate_config",
    "write_outputs",
]
