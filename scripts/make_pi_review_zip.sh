#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

OUT_DIR="."
if [[ "${1:-}" == "--out" ]]; then
  OUT_DIR="${2:-}"
  shift 2
fi

# Remove common caches so they never end up in the review bundle.
# (We keep `.venv/` untouched and exclude it via `zip -x` below.)
find . -type d -name '__pycache__' -not -path './.venv/*' -prune -exec rm -rf '{}' +
find . -type f -name '*.pyc' -not -path './.venv/*' -delete
rm -rf .pytest_cache .ruff_cache .mypy_cache

DATE_UTC="$(date -u +%Y-%m-%d)"

VERSION=""
if command -v uv >/dev/null 2>&1; then
  VERSION="$(uv run python -c 'from pypva import __version__; print(__version__)')"
else
  VERSION="$(
    python -c 'import pathlib, re; m=re.search(r"__version__\\s*=\\s*\\\"([^\\\"]+)\\\"", pathlib.Path("src/pypva/_version.py").read_text()); print(m.group(1) if m else "0.0.0")'
  )"
fi

GIT_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"

NAME_BASE="py-pva_pi-review_v${VERSION}_g${GIT_SHA}_${DATE_UTC}"
if ! git diff --quiet || ! git diff --cached --quiet; then
  NAME_BASE="${NAME_BASE}_dirty"
fi

mkdir -p "${OUT_DIR}"

ZIP_PATH="${OUT_DIR}/${NAME_BASE}.zip"
counter=1
while [[ -e "${ZIP_PATH}" ]]; do
  counter="$((counter + 1))"
  ZIP_PATH="${OUT_DIR}/${NAME_BASE}_${counter}.zip"
done

zip -r "${ZIP_PATH}" . \
  -x '.git/*' \
  -x '.venv/*' \
  -x '__pycache__/*' \
  -x '*/__pycache__/*' \
  -x '*/__pycache__/' \
  -x '*.pyc' \
  -x '.pytest_cache/*' \
  -x '.ruff_cache/*' \
  -x '.mypy_cache/*' \
  -x '.coverage' \
  -x 'htmlcov/*' \
  -x 'build/*' \
  -x '*.egg-info/*' \
  -x '*.DS_Store' \
  -x 'py-pva_pi-review_*.zip' \
  -x 'py-pva_pi-review_*.zip.sha256'

SHA_PATH="${ZIP_PATH}.sha256"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${ZIP_PATH}" > "${SHA_PATH}"
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "${ZIP_PATH}" > "${SHA_PATH}"
else
  echo "Warning: sha256 tool not found; skipping ${SHA_PATH}" >&2
  SHA_PATH=""
fi

echo "Wrote: ${ZIP_PATH}"
if [[ -n "${SHA_PATH}" ]]; then
  echo "SHA256 file: ${SHA_PATH}"
fi
