# WP-302 — Desktop packaging (PyInstaller) (2025-12-18)

## Summary

- Added PyInstaller-based desktop+CLI bundling so non-Python users can run py-pva without installing Python.
- Added a dedicated GitHub Actions workflow for Windows/macOS bundle builds (manual + tag-triggered).
- Updated desktop docs with build/release notes and current UI behavior (determinate progress bar).

## Evidence

- Local build script:
  - `uv sync --frozen --group desktop`
  - `uv run python scripts/build_desktop_bundle.py --out artefacts/wp302_desktop_bundle_linux --overwrite`
- Local smoke checks from the produced bundle:
  - `artefacts/wp302_desktop_bundle_linux/bundle/pva/pva --help`
  - `artefacts/wp302_desktop_bundle_linux/bundle/pva-desktop/pva-desktop --help`
  - `artefacts/wp302_desktop_bundle_linux/bundle/pva/pva run example_params.yaml --out artefacts/wp302_desktop_bundle_linux/smoke_run --overwrite --no-plots --seed 123 --workers 1`

## Interpretation / sanity checks

- The built `pva` binary runs and produces the standard output artefacts in `smoke_run/` (config/summary/CSV outputs).
- The built `pva-desktop` binary starts and prints `--help` without importing Tk (important for headless smoke checks).
- Bundle size is large (scientific Python stack), but reduced by avoiding `--collect-all` (which pulled in test suites).
  The bundle remains suitable for “download-and-run” lab/manager workflows.

## Notes / limitations

- Windows/macOS bundles are produced via CI workflow `.github/workflows/desktop-build.yml` (not executed locally here).
- macOS bundles are expected to be unsigned/not notarized (Gatekeeper friction is documented for later hardening).

