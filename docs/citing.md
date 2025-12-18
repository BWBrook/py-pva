# Citing py-pva

If you use **py-pva** in a report, publication, or internal decision memo, please cite the software version and record
the exact inputs used.

## Recommended citation practice

1) **Cite the software** (versioned).

- GitHub and many reference managers can read `CITATION.cff` at the repo root.
- If you are sharing results internally, citing the version still matters for auditability.

2) **Record the run provenance** for reproducibility.

Every `pva run` output folder includes:

- `run_metadata.json` (package version, config hash, seed schedule, platform info)
- `config.normalized.yaml` (the exact config used, after migration/normalization)

For defensible methods writeups, include at least:

- `package_version` (from `run_metadata.json`)
- `config_hash` (from `run_metadata.json`)
- `base_seed` (from `run_metadata.json`)
- `schema_version` + `output_schema_version`

## How to capture “what exactly did you run?”

Use:

```bash
pva doctor --config <config.yaml> --output-dir <run_dir>
```

And (for a human-readable semantics summary):

```bash
pva explain <config.yaml>
```

## What to cite for stable outputs

For cross-machine reproducibility, treat **numeric artefacts** as the contract:

- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`

Plots (`plots/*.png`, PDF bytes) are derived artefacts and are not guaranteed to be bit-identical across platforms.

