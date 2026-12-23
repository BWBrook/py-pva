"""py-pva: Population Viability Analysis (PVA) in Python.

Public API contract:
- The supported library surface is defined in `docs/public_api.md`.
- The stable entrypoint import path is `import pypva`.
"""

from __future__ import annotations

from ._version import __version__
from .api import ConfigError, PVAConfig, load_config, run, validate_config, write_outputs
from .growth import expected_growth_rate
from .result import PVAResult, RunMetadata

# Public API contract version (bumped only on intentionally breaking API changes).
__api_version__ = 1

__all__ = [
    "ConfigError",
    "PVAConfig",
    "PVAResult",
    "RunMetadata",
    "__api_version__",
    "__version__",
    "expected_growth_rate",
    "load_config",
    "run",
    "validate_config",
    "write_outputs",
]
