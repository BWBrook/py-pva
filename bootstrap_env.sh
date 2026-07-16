#!/bin/bash
# Create and configure the Python virtual environment for py-pva.
#
# This repo uses `pyproject.toml` + `uv.lock` for deterministic installs.
#
# Usage:
#   bash bootstrap_env.sh
#   source .venv/bin/activate
set -euo pipefail

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required. Install with: python -m pip install uv" >&2
  exit 2
fi

# Install project + dependencies reproducibly, including dev and desktop tooling.
uv sync --frozen --dev --group desktop --python 3.14

echo "Virtual environment created and synced (Python 3.14)."
