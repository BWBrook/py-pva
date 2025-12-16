# ruff: noqa
"""Configuration schema and loader (public module).

This module provides the stable import path `pypva.config`.

Implementation details live in `pypva._config_impl` and may be refactored further during
the 1.0 stabilization line.
"""

from __future__ import annotations

from ._config_impl import *  # noqa: F403
