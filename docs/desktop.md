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
- run the simulation (with an indeterminate progress indicator),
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
- “Progress” is currently an indeterminate spinner because the simulation core does not expose per-replicate progress
  callbacks yet.

