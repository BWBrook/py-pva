# Cookbook (practitioner vignettes)

This cookbook is a set of short, offline-first “recipes” for common PVA workflows.

Each vignette includes:

- a plain-language goal,
- the config(s) used (from `examples/cookbook/`),
- **one command** to run,
- what artefacts to look at (CSV/JSON + plots),
- and a short interpretation section.

If you are new to py-pva, start with:

1) **Quickstart risk screening**
2) **Manager workflow (PDF/HTML reports)**
3) **Scenario comparison**

Before running vignettes, ensure you can run `pva --help` (see `docs/index.md` and `GETTING_STARTED.md`).

## How to regenerate the cookbook artefacts (optional)

The repo may include pre-generated cookbook outputs under `artefacts/` in PI review bundles.
You can regenerate them deterministically on your machine with:

```bash
uv run python scripts/run_cookbook_v1.py --out artefacts/cookbook_v1 --overwrite
```

## Output contract reminder (what you should see)

Every `pva run` output directory contains:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`
- `plots/*.png` (unless you ran with `--no-plots`)

See `docs/output_contract.md` for full details.

