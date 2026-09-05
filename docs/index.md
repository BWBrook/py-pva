# py-pva

py-pva is an offline-first, reproducible Population Viability Analysis (PVA) toolkit aimed at conservation practitioners and ecologists. The near-term goal is a reliable **library + CLI** for extinction-risk screening and scenario exploration.

## Quickstart

From a source checkout:

```bash
python -m pip install uv
bash bootstrap_env.sh
source .venv/bin/activate

pva run example_params.yaml --out results/example_run
```

The output directory contains:

- `config.normalized.yaml`
- `run_metadata.json`
- `summary.json`
- `trajectories.csv`
- `risk_by_generation.csv`
- `plots/trajectories.png`
- `plots/extinction_hist.png`

To generate a manager-friendly, shareable report **without re-running the simulation**:

```bash
pva pdf results/example_run --out results/example_run_report.pdf
pva html results/example_run --out results/example_run_report_html
```

## Troubleshooting / sanity checks

For quick environment and compatibility checks (offline; no simulation):

```bash
pva doctor
pva doctor --config example_params.yaml --output-dir results/example_run
```

To see the key semantics implied by a config (offline; no simulation):

```bash
pva explain example_params.yaml
```

## Where to go next

- `docs/config_reference.md` — YAML config fields and validation rules
- `docs/interpretation.md` — how to interpret outputs (quasi-extinction)
- `docs/cookbook/` — practitioner vignettes (quickstart, compare, sweep, metapop, actions, genetics)
- `docs/teaching/` — offline teaching pack (labs + glossary)
- `docs/roadmap.md` — what is in-scope for the current milestone
- `docs/architecture.md` — how the package is structured
- `docs/workflow.md` — required verification (tests + artefact inspection)
- `docs/release_process.md` — how 1.0 RC/final releases are cut (and what is stable vs experimental)
- `docs/citing.md` — how to cite py-pva (and how to record run provenance)
- `docs/decisions.md` — non-trivial engineering decisions and rationale
- `docs/study_bundles.md` — strict-v1 content-addressed studies and Woodhen reference bundle
- `docs/workbench.md` — optional local browser journey for the locked Woodhen study
