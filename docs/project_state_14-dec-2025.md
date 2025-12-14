> **Historical snapshot (2025-12-14):** This document describes the inherited repository state during initial reconnaissance.
> The project has since been refactored into a packaged library + `pva` CLI with reproducible outputs.
> For the current implementation status, see `docs/log/2025-12-14_mvp-packaging-cli-and-artefacts.md` and `docs/roadmap.md`.

## A) Repo reconnaissance summary

### What’s in the repo (current inherited state)

**Top-level structure (repo root appears to be `py-pva/`):**

* **Language:** Python
* **Core code:** `src/`

  * `vital_rates.py`, `population.py`, `catastrophe.py`, `simulation.py`, `reporter.py`
* **CLI entry script:** `main.py`
* **Example config:** `example_params.yaml`
* **Docs (light):** `README.md`, `GETTING_STARTED.md`
* **Tests:** `tests/test_simulation.py` (pytest)
* **Dependencies:** managed via `pyproject.toml` + `uv.lock` (historically `requirements.txt` / `requirements.lock`)
* **Bootstrap:** `bootstrap_env.sh`
* **License:** MIT

### What already works

* **A functional age-structured, two-sex PVA simulator** exists as a coherent “single-model” implementation:

  * Survival + reproduction by age class
  * Demographic stochasticity (binomial/Poisson)
  * Environmental stochasticity (multiplicative noise on vital rates)
  * Catastrophes (probability × mortality fraction)
  * Carrying capacity enforcement (proportional scaling)
  * Replicate simulation with quasi-extinction stopping rule
* **CLI works** via `main.py`:

  * Accepts parameters via CLI flags
  * Supports YAML config (`--config`) with simple coercion of lists to comma-separated strings
  * Optional plot output via `Reporter`
* **Tests exist and pass** (5 unit tests). They focus on deterministic behavior when noise is disabled, plus YAML parsing.

### What is stubbed / incomplete (relative to “production library + CLI”)

* **Not a pip-installable package yet**

  * No `pyproject.toml`, no build backend config, no installable module layout, no console script entrypoint.
* **Module naming/layout is “script-first,” not “library-first”**

  * A directory named `src/` is being used as a top-level Python package (works locally but is not standard for distribution).
  * `src/__init__.py` contains confusing guidance (`pva_pkg.src`) that doesn’t reflect the actual repo.
* **No CI**

  * No GitHub Actions (or equivalent) to enforce tests/lint/type checks/builds.
* **No code quality gates**

* Ruff/mypy are configured and wired via `pyproject.toml`; CI runs format/lint/type/test/build/docs. (Historical note: earlier snapshots used `requirements.lock` without wired gates.)
* **Docs are present but not “product-grade”**

  * No docs site (mkdocs/sphinx), no user guide, no config reference, no “how to interpret outputs” guidance.
* **Reproducibility is partially addressed but not robust**

  * A seed is supported; however the simulation uses global `np.random.seed` and reseeding per replicate. This is deterministic but not ideal for composability and future parallelism.
  * No run metadata stamping (version, config hash, seed schedule) in outputs.
* **Output UX is minimal**

  * Prints a summary table and optionally saves plots.
  * No standard output folder structure; no exports for trajectories/summary as CSV/JSON by default.
* **Domain validation is minimal**

  * Good unit tests for mechanics, but missing domain sanity checks (e.g., deterministic equivalence to matrix multiplication, invariants, limiting cases).

### What appears broken or risky right now

* `.gitignore` currently ignores `AGENTS.md` (the harness file we must add). That will prevent the harness from being committed unless corrected.
* ZIP contains caches (`__pycache__`, `.pytest_cache`) which should not be in source control and should be removed from the repo history going forward (not a functional issue, but a cleanliness gate).

### What’s missing for “production”

* Standard packaging (`pyproject.toml`, `src/` layout, console scripts)
* A stable public API surface + semver + changelog
* A structured CLI with subcommands (run/init/validate/report)
* A config schema with validation and helpful error messages
* CI enforcing: lint, format, type check, tests, build, docs build
* Domain sanity tests and example runs (artefact-based verification)
* User docs (tutorial, config reference, interpretation guide)
* Release pipeline/checklist and reproducible artefacts (wheel/sdist, docs build)

---

## B) Definition of Done

“Production” for **py-pva** (Phase 1: pip-installable package + CLI) means:

### 1) Functional completeness (minimum feature set)

**Core model & simulation**

* Supports **discrete-time, age-structured, two-sex** population model with:

  * Age-specific survival and fertility
  * Demographic stochasticity toggle
  * Environmental stochasticity toggle (parameterized; documented)
  * Catastrophe events (probability + severity; documented)
  * Carrying capacity / density feedback (at least one clearly defined method; documented)
* Supports **replicate simulations** and computes:

  * Quasi-extinction probability
  * Time-to-quasi-extinction distribution (mean/median + counts)
  * Trajectories output per replicate (or aggregated)

**Configuration**

* YAML config is first-class:

  * Can **load**, **validate**, and **round-trip** (save normalized config)
  * Clear defaults; any missing field gets a documented default
  * Helpful, user-oriented error messages when invalid
* Deterministic runs:

  * Given the same config + seed, the simulator produces identical outputs across runs and platforms (within floating point tolerances; stochastic draws identical when using the same RNG algorithm)

**Outputs**

* Standard output directory structure from CLI run:

  * `summary.json` (or `.yaml`) with key metrics + metadata
  * `trajectories.csv` (or `.parquet`) and/or per-replicate files
  * `plots/` containing PNGs for at least trajectories and extinction-time histogram
  * `run_metadata.json` including: package version, timestamp, config hash, seed(s), platform/python versions

### 2) API stability and UX expectations

**Library API**

* Provide a minimal stable API (semver-governed):

  * `load_config(path) -> Config`
  * `run(config: Config) -> Result`
  * `save_result(result, out_dir)`
* Public API is documented and type-annotated.
* Internal modules can change freely; public API changes require changelog + semver bump.

**CLI UX**

* Provide a console command (e.g., `pva`) with at least:

  * `pva run config.yaml --out results/`
  * `pva init --out config.yaml` (writes a template)
  * `pva validate config.yaml` (exit code nonzero on invalid)
* CLI help text is understandable by non-technical practitioners.

### 3) Testing requirements

* Unit tests cover:

  * deterministic limiting cases (noise off)
  * invariants (non-negativity, no NaNs, bounded survival, etc.)
  * config validation behavior (good errors)
* Integration tests cover:

  * CLI `run/init/validate` basic flow
  * output artefacts existence and basic sanity checks
* Domain sanity tests include at least:

  * deterministic equivalence to a known matrix update for a toy model
  * seed reproducibility test (“same seed, same outputs”)
* Tests must pass on CI for Python 3.12.

### 4) Documentation requirements

* README:

  * install instructions (pip/uv)
  * quickstart example (YAML + one command)
  * “what this is / is not” (scope + limitations)
* A docs site (mkdocs or sphinx) with:

  * tutorial walkthrough
  * configuration reference (all fields + defaults)
  * interpretation guide (“what do extinction probability and quasi-extinction mean?”)
  * developer guide (testing, linting, release)
* At least one fully worked example scenario included in-repo.

### 5) Packaging/distribution requirements

* Build system via `pyproject.toml`:

  * wheel + sdist buildable locally and in CI
  * installable via `pip install .`
* Uses Python 3.12 target; declares supported versions explicitly.
* Dependencies separated into runtime vs dev where feasible.
* Includes a `LICENSE`, `NOTICE` if needed, and package metadata.

### 6) CI quality gates

On every PR / main push:

* `ruff format` (or equivalent) clean
* `ruff` lint clean
* `mypy` (or pyright) clean at agreed strictness level
* `pytest` passes
* package build (`wheel`, `sdist`) succeeds
* docs build succeeds

### 7) Release artefacts

For each tagged release:

* Semantic version tag (`vX.Y.Z`)
* `CHANGELOG.md` updated (human-readable)
* GitHub Release (or equivalent) includes:

  * wheel + sdist
  * rendered docs artefact (or published docs)
* Example run outputs (or at least a reproducible command in release notes)

---

## C) Roadmap + milestones + risks

### Milestone roadmap

#### MVP (target: `0.1.0`) — “Installable library + usable CLI”

**Scope**

* Convert current working simulator into a **proper Python package** with a stable minimal API and CLI.
* Keep model scope essentially as-is (age-structured two-sex; current stochasticity + catastrophe + K), but make it reliable and user-friendly.

**Key tasks (outcome-oriented)**

* Package restructure and naming:

  * establish `pypva` (importable package) and a `pva` CLI entrypoint
* Config system:

  * define a validated config model and YAML loader/saver
  * provide `pva init` to generate a template config
* Reproducibility:

  * switch to explicit RNG handling (per-run/per-replicate seed schedule) and stamp metadata
* Outputs:

  * standardize output folder with summary + trajectories export + plots
* Quality gates:

  * introduce ruff + mypy + pytest in CI
  * ensure wheel/sdist builds in CI
* Docs:

  * quickstart + config reference (initial)

**Success criteria**

* A new user can:

  * install from source (and later from PyPI) and run `pva run example.yaml`
  * get consistent outputs with fixed seed
  * understand what outputs mean from docs
* CI is green with lint/type/test/build/docs checks.
* A release checklist can be satisfied and a `0.1.0` tag is feasible.

**Stop conditions (what “done” means)**

* `pip install .` works
* `pva --help`, `pva init`, `pva validate`, `pva run` all work
* Determinism test passes (same config/seed → same output files content where applicable)
* Minimum docs sections exist and are accurate
* CI gates are in place and passing

---

#### Beta (target: `0.5.0`) — “Broader PVA workflows + scenario management”

**Scope**

* Expand from “single run” to **practitioner workflows**:

  * scenario comparison
  * sensitivity / elasticity style analyses (limited, pragmatic)
  * richer output summaries geared for decision screening

**Key tasks (outcome-oriented)**

* Scenario runner:

  * run multiple configs (or config variants) and produce comparative reports
* Additional density dependence options:

  * at least one biologically common alternative to proportional scaling (documented clearly)
* Parameter uncertainty (epistemic) vs environmental stochasticity separation:

  * allow sampling vital rates across replicates (optional)
* Output/reporting improvements:

  * comparative plots and tables suitable for PDFs
* Testing:

  * more domain sanity checks; guardrail tests for regression in outputs

**Success criteria**

* Conservation practitioner can compare interventions (e.g., reduced catastrophe prob, increased juvenile survival) and see effect on extinction risk with one command.
* Documentation includes an “Interpretation for managers” section with examples.

**Stop conditions**

* Scenario comparison command exists and produces a single report folder
* At least one additional density dependence model implemented and documented
* Parameter uncertainty supported and clearly distinguished from process noise
* Expanded test suite covers new features; CI gates remain stable

---

#### 1.0 (target: `1.0.0`) — “Stable core + extension-ready”

**Scope**

* Stabilize APIs and config schema; ensure backwards compatibility guarantees.
* Make the package credible as a “core engine” that future GUI wrappers can call.

**Key tasks (outcome-oriented)**

* Public API stabilization:

  * document and freeze the core API
  * provide migration notes for any breaking changes since `0.1.x`
* Plugin/extension points:

  * structured way to add new catastrophe types, density dependence, or life-history modules without rewiring the engine
* Cross-platform robustness:

  * ensure consistent behavior and packaging on Windows/macOS/Linux
* Documentation maturity:

  * full user guide + developer guide
  * “model assumptions” clearly documented
* Reproducibility and audit trail:

  * results always include config + version + seed schedule
  * export formats stable

**Success criteria**

* Users can rely on config files remaining valid across minor versions.
* Library can be embedded into another app (future desktop UI) without hacks.

**Stop conditions**

* “Public API” section exists and is honored
* Config schema versioning is implemented (even if simple)
* Cross-platform CI (at least smoke installs) is in place
* 1.0 release checklist passes end-to-end

---

### Risk register (top 5) + mitigations

1. **Scientific credibility / validation risk**

* *Risk:* Even if code runs, outputs may be misleading or inconsistent with established PVA expectations.
* *Mitigation:* Add domain sanity tests + toy-model equivalence checks; document assumptions; include example scenarios with interpretable outcomes.

2. **Scope creep toward “Vortex replacement” too early**

* *Risk:* Attempting to match Vortex/RAMAS breadth delays a reliable core.
* *Mitigation:* Hard milestone scopes; require “extension-ready” architecture rather than feature sprawl; maintain a backlog with explicit deferrals.

3. **UX mismatch for non-technical managers**

* *Risk:* YAML + CLI still too technical; errors confusing; outputs hard to interpret.
* *Mitigation:* Provide `pva init`, `pva validate`, strong error messages, opinionated defaults, and an “interpretation guide.” Design API so a GUI wrapper can be added later without refactor.

4. **Reproducibility/performance pitfalls**

* *Risk:* Global RNG, non-deterministic parallelism, or large replicates slow runs and break determinism.
* *Mitigation:* Use explicit RNG objects; deterministic seed schedule; plan for optional parallelism only after deterministic baseline is locked.

5. **Packaging + cross-platform friction**

* *Risk:* Build/install issues (especially Windows) block adoption.
* *Mitigation:* Use modern `pyproject.toml` packaging; keep dependencies reasonable; add cross-platform CI smoke checks by Beta/1.0.
