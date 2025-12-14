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

uv venv --python 3.12 .venv
source .venv/bin/activate

# Install project + dependencies (including the 'dev' dependency group).
uv sync --dev

echo "Virtual environment created and synced (Python 3.12)."
