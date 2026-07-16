# Desktop wrapper (spike)

py-pva includes a minimal desktop runner intended as a **spike** toward non-technical workflows.

The desktop wrapper is:

- **offline-first** (no network required),
- based on the **output contract** (it writes standard run folders and then builds reports from those folders),
- deliberately small (Tkinter UI; no new dependencies).

## Run it

After installing py-pva, launch:

```bash
pva-desktop
```

You can also prefill fields:

```bash
pva-desktop --config example_params.yaml --out results/example_run_desktop
```

## What it does

The UI lets you:

- select a YAML config,
- select an output directory,
- run the simulation (with a determinate progress bar driven by simulation events),
- open the output folder,
- optionally build and open a static HTML report.

Outputs are the same standardized artefacts produced by `pva run`:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`
- `plots/*.png` (when enabled)

## Limitations (spike)

- The UI is intentionally minimal (no advanced validation wizard, no scenario builder yet).
- It uses Tkinter; on some Linux installs you may need to install the system Tk package (e.g., `python3-tk`).
- Desktop packaging is experimental (see below); binaries are produced for convenience, not as a long-term installer
  strategy.

## Desktop packaging (experimental; PyInstaller)

WP-302 turns the desktop spike into a **download-and-run** app bundle so that non-Python users can run py-pva without
installing Python.

### Build locally

Prerequisites:

- Python 3.14
- `uv`
- A Python build that includes Tk (Linux users may need the system package `python3-tk`)

Steps:

```bash
uv sync --frozen --group desktop --python 3.14
uv run python scripts/build_desktop_bundle.py --out artefacts/wp302_desktop_bundle_local --overwrite
```

This writes:

- a `py-pva_desktop_<os>_v<version>_g<sha>_<date>.zip` bundle under the output folder
- `bundle_metadata.json` describing what was built

The ZIP contains both:

- `pva` (CLI executable folder)
- `pva-desktop` (desktop executable folder or `.app` bundle on macOS)

### CI artefacts (Windows/macOS/Linux)

The repo includes a dedicated workflow: `.github/workflows/desktop-build.yml`.

It runs on:

- manual trigger (`workflow_dispatch`)
- version tags (`v*`)

and uploads the built bundles as GitHub Action artefacts.

Notes:

- Linux bundles are “portable folders in a ZIP”, not a distro-native installer. This is intentional for now (fast,
  offline-first, minimal ceremony).
- Linux binary compatibility depends on the runner/glibc baseline (we currently build on Ubuntu in CI). If we need
  broader distro compatibility, we can move to an older baseline runner or adopt AppImage packaging later.
