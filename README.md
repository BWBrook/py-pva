# py-pva — Population Viability Analysis in Python

py-pva is an offline-first, reproducible Population Viability Analysis (PVA) toolkit aimed at conservation practitioners and ecologists. The near-term goal is a robust **library + CLI** for extinction-risk screening and scenario exploration.

This project is intended to become an open-source, extensible alternative to proprietary PVA tools over time. Early versions focus on a reliable core workflow rather than feature parity.

## Status

The `pypva` package is pip-installable and provides a practitioner-facing `pva` CLI.
See `docs/roadmap.md` for current milestone scope (MVP → Beta).

## What it does (current core model)

* Discrete-time, **age-structured, two-sex** population model
* Demographic stochasticity (optional)
* Environmental stochasticity (optional)
* Catastrophes (optional)
* Carrying capacity / density feedback (optional)
* Replicate simulations and quasi-extinction metrics
* Risk-over-time summaries (`risk_by_generation.csv`)
* Scenario comparison workflow (`pva compare`)
* Parameter sweeps (`pva sweep`)
* Summary tables and basic plots

## Quickstart (from source)

1. Create a deterministic dev environment (recommended):

   ```bash
   python -m pip install uv
   bash bootstrap_env.sh
   source .venv/bin/activate
   ```

2. Run the canonical example config:

   ```bash
   pva run example_params.yaml --out results/example_run
   ```

3. Validate or create configs:

   ```bash
   pva init --out my_config.yaml
   pva validate my_config.yaml
   pva run my_config.yaml --out results/my_run
   ```

   If you have an older config from the early prototype (flat keys like `years`, `n_sim`), rewrite it into the
   current schema with:

   ```bash
   pva migrate legacy.yaml --out migrated.yaml
   ```

4. Run tests:

   ```bash
   pytest -q
   ```

## Reproducibility

py-pva is designed to be deterministic given the same configuration and seed. Output folders will include run metadata (version, config hash, seed schedule) to support auditability.

## License

MIT (see `LICENSE`).

## Disclaimer

This software is provided for research and screening purposes. Conservation decisions should incorporate appropriate expert judgment, sensitivity analysis, and model validation.
