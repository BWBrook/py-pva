"""Legacy entrypoint.

This repository is transitioning from a script-first prototype (`python main.py`)
to a packaged CLI (`pva`). This file remains as a convenience shim so that:

  python main.py --help

behaves similarly to:

  pva --help
"""

from __future__ import annotations

from pypva.cli import main

if __name__ == "__main__":
    main()
