# py-pva — Population Viability Analysis in Python

py-pva is an offline-first, reproducible Population Viability Analysis (PVA) toolkit aimed at conservation practitioners and ecologists. The near-term goal is a robust **library + CLI** for extinction-risk screening and scenario exploration.

This project is intended to become an open-source, extensible alternative to proprietary PVA tools over time. Early versions focus on a reliable core workflow rather than feature parity.

## Status

This repository currently contains a working simulator and tests. Packaging into a pip-installable library and a stable CLI is in progress.

## What it does (current core model)

* Discrete-time, **age-structured, two-sex** population model
* Demographic stochasticity (optional)
* Environmental stochasticity (optional)
* Catastrophes (optional)
* Carrying capacity / density feedback (optional)
* Replicate simulations and quasi-extinction metrics
* Summary tables and basic plots

## Quickstart (from source; current snapshot)

1. Install dependencies (recommended: use an isolated environment).
2. Run the simulator:

   * `python main.py`
3. Run with a YAML config:

   * `python main.py --config example_params.yaml`
4. Run tests:

   * `pytest -q`

## Planned CLI (post-packaging)

Once packaged, the intended workflow is:

* Initialize a template config:

  * `pva init --out config.yaml`
* Validate a config:

  * `pva validate config.yaml`
* Run a simulation:

  * `pva run config.yaml --out results/`

## Reproducibility

py-pva is designed to be deterministic given the same configuration and seed. Output folders will include run metadata (version, config hash, seed schedule) to support auditability.

## License

MIT (see `LICENSE`).

## Disclaimer

This software is provided for research and screening purposes. Conservation decisions should incorporate appropriate expert judgment, sensitivity analysis, and model validation.
