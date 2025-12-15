# Roadmap — Autonomous Work Packages (toward an open-source Vortex/RAMAS-class PVA)

This roadmap is written to enable **long autonomous agentic cycles**. When the human maintainer says:

> “Follow the roadmap.”

…the engineer agent must pick the **highest-priority unchecked Work Package (WP)** in the **Priority Queue**, implement it **end-to-end** (code + tests + docs + artefacts), and then mark it complete.

This file is intended to be *living*: the agent may reorder priorities only with a recorded rationale in `docs/decisions.md` and a log entry in `docs/log/`.

---

## Operating mode: “Follow the roadmap”

When instructed to follow the roadmap:

1) Pick the **first unchecked WP** in the **Priority Queue**.
2) Implement it end-to-end:
   - design decisions recorded (only if non-trivial)
   - code + tests
   - docs updates (config reference + interpretation + any user-facing changes)
   - artefact review cycle (run outputs, inspect, note interpretation)
3) Keep CI green at all times.
4) Mark the WP checkbox as complete and add a short log entry.
5) Do **not** ask the human questions unless blocked. If blocked, propose a default and record it.

If the Priority Queue is empty (all checked), stop and report that the roadmap needs more work promoted.

---

## Work Package Definition of Done (WP-DoD)

A WP is “done” only when:

- Acceptance criteria are met and tested.
- Docs are updated (at minimum):
  - `docs/config_reference.md` (schema + defaults + examples)
  - `docs/interpretation.md` (how to interpret outputs/assumptions)
- Artefact Review Cycle is completed and logged:
  - build artefacts (wheel/sdist, docs)
  - at least one canonical run artefact folder under `artefacts/`
  - sanity inspection notes in `docs/log/`
- If the WP changes config schema: bump `schema_version`, implement/extend migration, and add migration tests.
- If the WP changes outputs: document output schema and add regression/sanity tests.

---

## Strategic capability targets (north-star)

The long-run goal is a credible open-source replacement for mainstream PVA workflows, including:

- Single-pop and metapop PVA
- Age- or stage-structured models (matrix-based), with an optional individual-based backend later
- Density dependence options, catastrophes, trends, environmental variability (including correlations)
- Management actions (harvest, supplementation, translocation/reintroduction)
- Genetics/inbreeding (optional module) and inbreeding depression
- Sensitivity/uncertainty workflows and decision-ready reporting
- Offline-first, reproducible results, and transparent assumptions

---

# Priority Queue (do these in order)

## Analysis workbench + credibility (0.3.x line)

- [x] **WP-001**: Parameter sweep workflow (`pva sweep`) with decision-ready sweep report artefacts
- [x] **WP-002**: Parameter uncertainty (epistemic) as distributions, cleanly separated from process variability
- [x] **WP-003**: Fair comparisons by default (common random numbers) for `pva compare` + compare metadata
- [x] **WP-004**: Validation pack v1 (toy matrix equivalence + edge-case sanity battery + documented assumptions)
- [x] **WP-005**: “Results reader” workflow (`pva report`) that regenerates plots/reports from an output folder
- [x] **WP-006**: Global sensitivity analysis (GSA) workflow (seeded, offline) with a single report folder

## Metapopulation + stage structure core (RAMAS-class foundations) (0.4.x line)

- [x] **WP-010**: Stage-structured support (Lefkovitch) alongside age-structured (Leslie); unify internals
- [x] **WP-011**: Metapopulation engine v1 (patches + dispersal + recolonization + patch-specific K)
- [x] **WP-012**: Spatial environmental correlation + regional catastrophes (synchrony across patches)
- [x] **WP-013**: Habitat dynamics v1 (time-varying K per patch; optional patch enable/disable schedule)
- [x] **WP-014**: Metapop outputs v1 (occupancy risk, per-patch extinction, metapop abundance summaries)

## Management actions (Vortex-class workflow) (0.5.x line)

- [x] **WP-020**: Action schedule framework (apply interventions by time step and/or triggers)
- [x] **WP-021**: Harvest module (quota, proportional, age/sex selective)
- [x] **WP-022**: Supplementation module (stocking, captive release, head-start cohorts)
- [x] **WP-023**: Translocation/reintroduction module (move individuals among patches; staged releases)

## Advanced stochasticity + density dependence (0.6.x line)

- [x] **WP-040**: Density dependence library (multiple functions; stage/age-specific; documented)
- [x] **WP-041**: Environmental covariance (correlated vital-rate variation; correlation matrices)
- [x] **WP-042**: Time trends and regime shifts (K trends, vital-rate trends, step-change scenarios)
- [x] **WP-043**: Catastrophe system v2 (multiple types, duration, bonanzas, correlation across patches)
- [x] **WP-044**: Allee effects / depensation options (simple, documented, tested)

## Genetics (optional module, off by default) (0.7.x line)

- [x] **WP-050**: Genetics module v1 (track heterozygosity/gene diversity + inbreeding coefficient proxy)
- [x] **WP-051**: Inbreeding depression v1 (configurable effect on juvenile survival and/or reproduction)
- [x] **WP-052**: Genetic management actions (genetic rescue via introductions; report genetic metrics)

## Data + estimation helpers (0.8.x line)

- [x] **WP-060**: Observation error simulation + “compare to observed” utilities (basic; offline)
- [x] **WP-061**: Fit helpers v1 (estimate matrix/vital rates from simple inputs; reproducible)
- [x] **WP-062**: Mark–recapture import helper (minimal viable pipeline; documented, tested)

## Reporting + packaging polish (0.9.x line)

- [ ] **WP-070**: PDF report pack (single file export for managers; includes assumptions + plots + key tables)
- [ ] **WP-071**: Shareable HTML report pack (static; no server) with embedded plots/tables
- [ ] **WP-072**: Example library expansion (multiple species archetypes + teaching-ready examples)

## Performance + scaling (still deterministic) (0.9.x line)

- [ ] **WP-080**: Deterministic parallel replicates (stable RNG spawning; reproducibility tests)
- [ ] **WP-081**: Benchmarks + profiling harness (documented performance envelope; regression guardrails)

## 1.0 stabilization (1.0.0 line)

- [ ] **WP-090**: Public API freeze + backwards compatibility policy (documented and enforced)
- [ ] **WP-091**: Config schema stability policy (migration guarantees; deprecation notes)
- [ ] **WP-092**: Extension/plugin points v1 (user-defined functions / model components) with examples
- [ ] **WP-093**: Release engineering for 1.0 (tags, changelog discipline, docs publish recipe)

## Phase 2 (post-1.0): point-and-click wrapper

- [ ] **WP-100**: Desktop wrapper spike (local GUI that runs configs and views outputs)
- [ ] **WP-101**: “Project” files (multi-scenario studies; GUI-friendly) + migration story
- [ ] **WP-102**: GIS ingestion spike (raster habitat suitability → patches → K time series; offline)

---

# Work Packages (detailed specs)

## WP-001 — Parameter sweep workflow (`pva sweep`)
**Outcome:** A practitioner can vary one parameter over a range/grid and receive one report folder summarizing risk metrics and curves.

**Scope:**
- One-at-a-time sweep (OAT) as MVP.
- Support at least numeric scalar parameters; optionally array parameters (advanced).

**Acceptance criteria:**
- CLI: `pva sweep <config.yaml> --param <path> --values <list/range> --out <dir>`
- Outputs: `sweep_summary.csv`, `sweep_summary.json`, at least one plot (risk vs parameter).
- Reproducible (seeded); records seed strategy used.
- Docs: config path notation (how to target parameters), examples, interpretation.

**Artefact evidence:**
- A canonical sweep run folder under `artefacts/` with ≥5 sweep points.
- Tests: CLI integration test + deterministic snapshot/sanity checks.

**Stop condition:** A user can run a sweep from docs example and interpret results without reading code.

---

## WP-002 — Parameter uncertainty (epistemic) as distributions
**Outcome:** Users can represent uncertain vital rates/parameters as distributions (or ranges) and propagate that uncertainty separately from process variability.

**Scope:**
- Support distribution specs for a minimum set (e.g., survival, fecundity, K).
- Sampling is deterministic given seed; sampling strategy recorded.

**Acceptance criteria:**
- Config supports distribution definitions (documented).
- Outputs clearly distinguish:
  - process stochasticity
  - parameter uncertainty (epistemic)
- Adds uncertainty summary outputs (e.g., between-parameter-sample variance).

**Artefact evidence:**
- Canonical uncertainty-enabled run folder under `artefacts/`.
- Tests cover: determinism, schema migration, output presence.

**Stop condition:** Docs include a “uncertainty vs variability” section with an end-to-end example.

---

## WP-003 — Fair comparisons by default for `pva compare`
**Outcome:** Scenario comparisons are variance-reduced by default using common random numbers (CRN), unless user opts out.

**Acceptance criteria:**
- If user does not specify seeds (or seeds differ), `pva compare` chooses and records one base seed and applies it consistently.
- Writes `compare_metadata.json` documenting seed policy and scenario list.
- Tests confirm identical base seeds across scenarios unless explicitly disabled.

**Stop condition:** The default behavior matches “fair comparison” expectations for practitioners.

---

## WP-004 — Validation pack v1
**Outcome:** Increase scientific credibility via documented assumptions and validation tests.

**Acceptance criteria:**
- Deterministic toy-model equivalence:
  - matrix update equivalence for a toy Leslie/Lefkovich case.
- Edge-case battery:
  - K < N0
  - catastrophe prob = 1
  - time_steps = 0
  - replicates = 1
  - q_threshold = 0 and >0
- Documentation page: “Model assumptions and validation” linked in docs nav.

**Stop condition:** Validation tests run in CI and are stable; docs explain what they do and do not prove.

---

## WP-005 — Results reader (`pva report`)
**Outcome:** Given an output folder, users can regenerate plots and summaries without rerunning simulations.

**Acceptance criteria:**
- CLI: `pva report <run_dir> [--out <dir>]`
- Reads `summary.json`, `trajectories.csv`, `risk_by_generation.csv` and rebuilds plots consistently.
- Produces either a refreshed `plots/` folder or a report folder.

**Stop condition:** A manager can be sent the run folder and regenerate visuals offline.

---

## WP-006 — Global sensitivity analysis (GSA) workflow
**Outcome:** A seeded, offline, global sensitivity workflow (not just OAT).

**Acceptance criteria:**
- CLI produces a single report folder with:
  - sensitivity indices table
  - at least one plot
  - recorded sampling method and seed
- Clear docs warning about computational cost and interpretation.

**Stop condition:** One canonical GSA example exists and runs in reasonable time in CI “smoke” mode (small settings).

---

## WP-010 — Stage-structured support (Lefkovich) + internal unification
**Outcome:** Support both age-based (Leslie) and stage-based (Lefkovich) models under one engine.

**Acceptance criteria:**
- Config can declare either age structure or stage structure.
- Internals unify on a common “state vector” representation.
- Tests include a stage-structured toy case and determinism checks.

**Stop condition:** Docs include a stage-structured example.

---

## WP-011 — Metapopulation engine v1 (patches + dispersal + recolonization)
**Outcome:** A RAMAS-class core: multiple patches with dispersal and patch-specific dynamics.

**Acceptance criteria:**
- Config defines patches, K per patch, and a dispersal specification.
- Simulation outputs:
  - per-patch trajectories
  - metapop totals
  - per-patch quasi-extinction risk
- Dispersal can be age/stage-specific (at least via a simple mechanism).

**Stop condition:** `pva run` supports both single-pop and metapop configs with consistent output structure.

---

## WP-012 — Spatial environmental correlation + regional catastrophes
**Outcome:** Support synchrony across patches via correlated environment and/or correlated catastrophes.

**Acceptance criteria:**
- Config supports correlation structures (simple first).
- Documented semantics and limitations.
- Tests confirm determinism and qualitatively expected synchrony behavior.

---

## WP-013 — Habitat dynamics v1 (time-varying K)
**Outcome:** Time series of K (and optionally patch enable/disable) to represent habitat change.

**Acceptance criteria:**
- Config supports K-by-time (per patch).
- Outputs include the K series used and clear plots/summary.

---

## WP-014 — Metapop outputs v1 (occupancy and risk)
**Outcome:** Decision-ready metapop metrics.

**Acceptance criteria:**
- Exports occupancy by time (fraction of patches occupied / above threshold).
- Exports patch extinction probability and colonization events (if modeled).
- Documentation includes how to interpret occupancy vs abundance vs risk.

---

## WP-020 — Action schedule framework
**Outcome:** A general mechanism to apply interventions by time step and/or triggers.

**Acceptance criteria:**
- Config supports an ordered list of actions with:
  - time step OR trigger condition
  - action type + parameters
- Actions are logged into outputs as “applied interventions.”

---

## WP-021 — Harvest module
**Outcome:** Harvest is a first-class action (quota/proportional/selective).

**Acceptance criteria:**
- Harvest can target age/stage/sex and/or patches.
- Tests cover at least one selective harvest scenario.
- Documentation includes caveats and interpretation.

---

## WP-022 — Supplementation module
**Outcome:** Add individuals to population(s) as a scheduled/triggered action.

**Acceptance criteria:**
- Add cohorts by age/stage/sex, optionally per patch.
- Outputs record the supplementation events.

---

## WP-023 — Translocation/reintroduction module
**Outcome:** Move individuals among patches and/or reintroduce to empty patches.

**Acceptance criteria:**
- Translocation respects donor constraints and records events.
- Tests cover conservation translocation scenarios (simple).

---

## WP-040 — Density dependence library
**Outcome:** Multiple density dependence options beyond caps, documented and test-backed.

**Acceptance criteria:**
- At least 3 new density dependence forms (e.g., Beverton–Holt-like, Ricker-like, theta-logistic-like) implemented in a clear, modular way.
- Works with single-pop and metapop.
- Docs specify semantics: which vital rates are modified, when, and why.

---

## WP-041 — Environmental covariance among vital rates
**Outcome:** Correlated variation among vital rates (e.g., survival-fecundity covariance).

**Acceptance criteria:**
- Config supports covariance/correlation specification.
- Deterministic given seed; output records matrices used.

---

## WP-042 — Time trends and regime shifts
**Outcome:** Represent directional change (climate trends) and step changes.

**Acceptance criteria:**
- Config supports time-dependent modifiers for K and/or vital rates.
- Documentation includes an example and interpretation warnings.

---

## WP-043 — Catastrophe system v2
**Outcome:** Multiple catastrophe types, duration, and correlation.

**Acceptance criteria:**
- Support multi-year catastrophes (duration distribution).
- Support “bonanza” (positive multipliers) as the same mechanism.
- Support correlation across patches (regional events).
- Outputs include event logs.

---

## WP-044 — Allee effects / depensation
**Outcome:** Optional Allee effect mechanism.

**Acceptance criteria:**
- At least one Allee model implemented (simple and documented).
- Tests demonstrate qualitative effect.

---

## WP-050 — Genetics module v1 (optional)
**Outcome:** Optional genetics/inbreeding tracking and reporting.

**Acceptance criteria:**
- Config toggle turns genetics on/off (default off).
- Reports include at least:
  - an inbreeding coefficient proxy
  - heterozygosity/gene diversity proxy
- Deterministic given seed (important).

---

## WP-051 — Inbreeding depression v1
**Outcome:** Optional inbreeding depression affecting survival and/or reproduction.

**Acceptance criteria:**
- Configurable effect size and target (juvenile survival minimum).
- Docs include warnings about parameterization and interpretation.

---

## WP-052 — Genetic management actions
**Outcome:** Genetic rescue scenarios via introductions are representable and reported.

---

## WP-060 — Observation error + observed-data utilities
**Outcome:** Simulate observation error and provide basic comparison utilities.

**Acceptance criteria:**
- Config supports observation error model for “observed N.”
- Outputs include observed vs true summaries.

---

## WP-061 — Fit helpers v1
**Outcome:** Fit/derive model inputs from common practitioner inputs (simple, transparent).

**Acceptance criteria:**
- At least one helper that builds a matrix model from life table-style inputs.
- Outputs include a reproducible summary of derived parameters.

---

## WP-062 — Mark–recapture import helper (minimal viable)
**Outcome:** Provide an on-ramp from marked-individual data to model configuration.

**Acceptance criteria:**
- Minimal import format + example dataset.
- Offline and reproducible; clear documentation.

---

## WP-070 — PDF report pack
**Outcome:** One-click manager report.

**Acceptance criteria:**
- Generates a PDF containing:
  - key metrics
  - plots
  - assumptions and config summary
  - scenario comparison (if applicable)
- Works offline.

---

## WP-071 — Shareable HTML report pack (static)
**Outcome:** A static report folder with an index page summarizing results.

---

## WP-072 — Example library expansion
**Outcome:** A library of archetypal models (teaching + practical) with documentation.

**Acceptance criteria:**
- ≥6 example configs covering:
  - short-lived vs long-lived
  - low vs high fecundity
  - metapop vs single-pop
  - management actions example
- Each example has a short interpretation note.

---

## WP-080 — Deterministic parallel replicates
**Outcome:** Faster runs without breaking determinism.

**Acceptance criteria:**
- Parallel replicates option produces bitwise-identical outputs to serial mode for the same seed/config (or a documented, testable equivalence if bitwise identity is infeasible).
- Clear docs on reproducibility policy.

---

## WP-081 — Benchmarks + profiling harness
**Outcome:** Guardrails on performance regressions.

---

## WP-090 — Public API freeze + compatibility policy (1.0 hardening)
**Outcome:** Clearly define what is stable for external callers.

---

## WP-091 — Config schema stability policy
**Outcome:** Clear migration/deprecation story for long-lived practitioner configs.

---

## WP-092 — Extension/plugin points v1
**Outcome:** “User-defined functions” / plug-in components in a controlled way.

**Acceptance criteria:**
- A documented mechanism to add:
  - new density dependence
  - new catastrophe types
  - new actions
- Example plugin included in-repo.

---

## WP-093 — Release engineering for 1.0
**Outcome:** Make tagging/publishing routine and safe.

---

## WP-100 — Desktop wrapper spike (Phase 2)
**Outcome:** A minimal point-and-click wrapper that can:
- select config
- run
- open results and plots

Keep scope small and reversible.

---

## WP-101 — “Project” files (multi-scenario studies)
**Outcome:** A single project file that defines:
- scenarios
- sweeps
- uncertainty settings
- outputs location
…for GUI friendliness.

---

## WP-102 — GIS ingestion spike (habitat suitability → patches)
**Outcome:** A minimal offline pipeline:
- ingest raster-like grids (simple formats first)
- derive patches and patch metrics
- generate K time series inputs

Keep it a spike until validated by user needs.

---

# Milestone map (non-binding, for orientation)

- 0.3.x: Analysis workbench + credibility (WP-001..006)
- 0.4.x: Metapopulation + stage structure (WP-010..014)
- 0.5.x: Management actions (WP-020..023)
- 0.6.x: Advanced stochasticity + density dependence (WP-040..044)
- 0.7.x: Genetics (WP-050..052)
- 0.8.x: Data + estimation helpers (WP-060..062)
- 0.9.x: Reporting + performance (WP-070..081)
- 1.0.0: API/schema/plugin stabilization (WP-090..093)
- Post-1.0: Desktop/GIS (WP-100..102)

---

# Backlog (not promoted; add to Priority Queue only when ready)

- Individual-based simulation backend (IBM) as an alternative engine (opt-in)
- Multi-species aggregated risk workflows
- IUCN Red List-oriented reporting pack (criteria-aligned outputs)
- Spatially explicit habitat suitability modeling beyond patch-based abstraction
- Bayesian parameter estimation or integration with external statistical tooling
- Advanced adaptive management (policy search, robust decision-making)
- Import/export compatibility bridges for common legacy tools (where feasible and legal)
