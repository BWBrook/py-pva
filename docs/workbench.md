# Local Woodhen workbench

The optional browser workbench is a small, local instrument for inspecting and
reproducing the locked Woodhen reference translation, making one bounded
exploratory fork, and comparing the corresponding `no_mgmt` outputs.

Install and launch it from the repository checkout:

```bash
uv sync --extra workbench
uv run pva-workbench --study studies/woodhen \
  --workspace /absolute/path/to/workbench-work \
  --port 8080 --no-open
```

The server binds to `127.0.0.1` only. The workspace must be outside the locked
study and is the only location where fork bundles, run outputs, comparison
receipts, and progress state are written. The source bundle is manifest
verified and is never edited.

The journey is deliberately constrained:

1. Reproduce the five-scenario canonical reference translation with seed 8727.
2. Edit only `configs/01_no_mgmt.yaml` → cyclone annual probability, labelled
   an exploratory sensitivity assumption and constrained to `[0, 1]`.
3. Run the resulting working revision and compare only the matched `no_mgmt`
   scenario (1,000 replicates, 40 years, literal extinction `total: 0`).

Results are configuration reproduction and within-model sensitivity evidence.
The Woodhen translation remains **PROVISIONAL**: calibration/reconstruction is
not independent validation, and no screen implies rPVA parity, a forecast,
causal effect, or policy superiority. Receipts retain study, revision, parent,
seed, config hashes, output schema, and key output hashes so a completed local
journey can be reopened after a server restart.

This slice intentionally defers arbitrary YAML editing, multiple simultaneous
changes, sweeps, fitting, promotion/locking, cloud operation, and general
desktop replacement.
