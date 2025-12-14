# Getting Started with py-pva

This guide walks you through setting up and using the **py-pva** package
and its `pva` command-line interface.

1. **Setup the environment**

   This repo uses `pyproject.toml` + `uv.lock` for deterministic installs.
   Run the bootstrap script to create a virtual environment and install the
   project (including dev tooling):

   ```bash
   bash bootstrap_env.sh
   source .venv/bin/activate
   ```

2. **Run a simple simulation**

   Run the canonical example config into a fresh output directory:

   ```bash
   pva run example_params.yaml --out results/example_run
   ```

   This prints a summary table and writes standardized artefacts under
   `results/example_run/` (config, metadata, summary, trajectories, plots).

3. **Customise the model**

   Create a template config and edit it:

   ```bash
   pva init --out my_config.yaml
   ```

   Validate a config before running:

   ```bash
   pva validate my_config.yaml
   ```

   Then run:

   ```bash
   pva run my_config.yaml --out results/my_run
   ```

4. **Outputs**

   A `pva run` produces a standard output folder containing:

   - `config.normalized.yaml`
   - `run_metadata.json` (version, config hash, seed schedule, environment)
   - `summary.json`
   - `trajectories.csv`
   - `plots/trajectories.png`
   - `plots/extinction_hist.png`

## Tips

- For reproducibility, set `simulation.seed` in the YAML config (and keep the
  output folder’s `run_metadata.json`).
- If you want faster toy runs during debugging, reduce `simulation.replicates`
  and `simulation.time_steps`.
