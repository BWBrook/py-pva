# ruff: noqa
"""py-pva command-line interface (public module).

Console script: `pva` → `pypva.cli:main`

Implementation details live in `pypva._cli_impl` and may be refactored further during
the 1.0 stabilization line.
"""

from __future__ import annotations

from ._cli_impl import *  # noqa: F403
