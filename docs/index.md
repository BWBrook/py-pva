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

## Where to go next

- `docs/config_reference.md` — YAML config fields and validation rules
- `docs/interpretation.md` — how to interpret outputs (quasi-extinction)
- `docs/roadmap.md` — what is in-scope for the current milestone
- `docs/architecture.md` — how the package is structured
- `docs/workflow.md` — required verification (tests + artefact inspection)
- `docs/decisions.md` — non-trivial engineering decisions and rationale
