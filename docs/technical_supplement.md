# Py‑PVA Technical Supplement (Draft)

This supplement is for ecologists and analysts who want to integrate py‑pva into
Python workflows (notebooks, pipelines, reproducible studies).

It assumes you are comfortable with:
- Python environments (venv/uv)
- pandas/numpy basics
- reading/writing YAML/JSON/CSV

---

## 1. Library API (stable surface)

py‑pva’s CLI is built on top of the library API.

Typical pattern:

```python
from pathlib import Path
import pypva

cfg = pypva.load_config("my_config.yaml")  # loads + migrates + validates
result = pypva.run(cfg, workers=4)         # deterministic given seed/config
pypva.write_outputs(cfg, result, Path("results/my_run"), overwrite=True)
````

Principles:

* configs are migrated forward and validated before run
* results are written using the output contract
* reproducibility relies on:

  * `config.normalized.yaml`
  * `run_metadata.json` (seed schedule + config hash)

---

## 2. Determinism model (what is guaranteed)

Numeric artefacts are the determinism contract:

* YAML/JSON/CSV outputs should be reproducible for a given config+seed.

Plots are **derived** and not guaranteed byte-identical across OS/font stacks.

Parallel replicates:

* the seed schedule is fixed per replicate
* changing `workers` should not change numeric results (the run order is allowed to differ)

---

## 3. Progress events (simulation → project → desktop)

py‑pva exposes a structured progress callback interface.

Conceptually:

```python
from pypva.progress import ProgressEvent

def on_progress(ev: ProgressEvent) -> None:
    if ev.kind == "simulation_replicate_done":
        print(ev.current, "/", ev.total)

result = pypva.run(cfg, workers=4, progress=on_progress)
```

Design rule:

> progress reporting must not alter the simulation result (best‑effort, exception‑shielded).

---

## 4. Project runner as a reproducible study harness

`pva project run` is the preferred way to run multi-scenario studies.

Project outputs are treated as versioned data products:

* `project_output_schema_version` in `project_metadata.json`

Caching/resume rules:

* scenario folders are reused if they match expected config hash and required artefacts
* reuse is recorded explicitly (`scenario_runs[].reused`)

This is the foundation for GUIs and “study objects”.

---

## 5. Reading outputs programmatically

Run outputs are designed to be read with pandas directly.

Examples:

* `trajectories.csv` contains replicate trajectories
* `risk_by_generation.csv` contains risk-over-time summaries

For metapop runs:

* `patch_trajectories.csv`, `patch_risk_by_generation.csv`, occupancy and colonization logs

Recommended workflow:

* treat numeric outputs as source-of-truth
* regenerate plots with `pva report` rather than re-implementing plot code in notebooks

---

## 6. Parameter sweeps and path notation

Sweep parameter paths are dot-paths with optional list indices:

* `model.population.carrying_capacity`
* `model.vital_rates.female_survival[0]`

This path mechanism is deliberately strict:

* it must exist in the config
* indices must be valid
* type constraints are validated after mutation

---

## 7. Plugins (density multipliers)

py‑pva supports an entry-point based plugin mechanism for density multiplier functions.

Concept:

* a plugin provides a named multiplier function
* the config refers to the plugin by name
* py‑pva loads it via Python package entry points

Safety posture:

* plugins are code execution
* “offline” does not mean “safe”
* treat plugins as trusted extensions

See `docs/plugins.md` and the in-repo examples/tests.

---

## 8. GIS ingestion semantics (for people who will publish methods)

The GIS helper is intentionally conservative and explicit:

* only ESRI ASCII grids
* strict alignment enforcement
* explicit K aggregation modes (sum/mean/area-weighted)
* dispersal is not inferred (defaults to “none”)

This is a spike until validated on real workflows.
If you publish results using GIS ingestion, include `gis_metadata.json` in your provenance bundle.

---

## 9. Versioning and compatibility for long-lived studies

There are three distinct versioning layers:

1. **Config schema version** (`schema_version` in YAML)
2. **Output schema version** (`output_schema_version` in run metadata)
3. **Project output schema version** (`project_output_schema_version` in project metadata)

Best practice for defensible runs:

* archive the full output folder
* at minimum keep:

  * normalized config(s)
  * metadata JSON
  * numeric CSV artefacts
  * the package version and git hash (if from source)

---

## 10. Practical “expert mode” tips

* Use `pva compare` as your default intervention workflow (CRN variance reduction is your friend).
* Use projects when runs get expensive; caching/resume will save hours.
* Treat genetics and observation models as explicitly optional layers:

  * run baseline without them first
  * then turn them on and interpret changes as *conditional on assumptions*.
