# 2026-08-09 — Woodhen local workbench

The first browser workbench slice was implemented as an optional NiceGUI
extra. The service layer calls `StudyBundle` and the existing project runner
directly; it never shells out or creates a second simulation path.

Interpretation and evidence:

- The locked Woodhen bundle is opened only after manifest verification and the
  launch-selected workspace is rejected when it overlaps the source tree.
- Canonical reproduction and fork outputs are revision-addressed, with receipts
  recording study/revision/parent lineage, seed 8727, config hashes, output
  schema, and key output hashes.
- The only editable value is the annual cyclone probability in `no_mgmt`; the
  fork is required to have exactly one semantic diff and remains a working
  derivative of the locked revision.
- Comparison checks the matched 1,000-replicate, 40-year, literal-extinction
  design and reports risk trajectories, Monte Carlo intervals, and population
  simulated-replicate 2.5th-97.5th percentile envelopes from standard CSV outputs.
- The UI labels the result a canonical reference translation and within-model
  sensitivity comparison. It keeps the Woodhen status PROVISIONAL and states
  that calibration/reconstruction is not independent validation.
- Browser evidence was checked at desktop and approximately 390 px mobile
  widths; the mobile rail collapses and comparison tables contain horizontal
  overflow rather than clipping the workflow. The completed compare screen
  showed all matched-design checks and the one cyclone-probability diff.
- The completed compare view now puts a compact matched-design disclosure and
  final-horizon Monte Carlo table above real ECharts for extinction risk and
  simulated-replicate q025-q975 population envelopes. Long year-by-year tables
  remain in the machine-readable comparison receipt.
- Final-horizon uncertainty is shown as a 95% Wilson Monte Carlo interval,
  retaining non-zero endpoint uncertainty at observed risks of 0 or 1 rather
  than implying a degenerate estimate.
- Existing project progress events are threaded through the study service so
  the browser reports scenario and replicate progress while a 1,000-replicate
  run is active.
- Cached runs are restored only after receipt, project/scenario contract,
  lineage, configuration-hash, replicate-shape, finite-value, and per-file
  hash checks. A tampered project metadata file was rejected and the restored
  receipt was accepted again after repair; fork receipt identity is bound to
  its verified study, revision, parent, state, and bundle path.
- The workbench does not claim rPVA parity, empirical validation, forecasts,
  causal effects, or policy superiority; arbitrary editing, fitting, sweeps,
  promotion, and multi-user/cloud operation remain deferred.

The service-focused tests pass for source immutability, one-field diffs,
workspace confinement, persisted receipts, lineage, and the one-active-job
guard. Full simulation artefact checks remain a separate bounded run because
the canonical study retains its prescribed 1,000-replicate horizons.

## 2026-09-05 consolidation gate

Before consolidation into `main`, the complete workbench line was rechecked
under Python 3.14:

- frozen `uv` sync with development, desktop, and workbench dependencies;
- Ruff format and lint, mypy, and all 179 tests passed;
- strict MkDocs and wheel/sdist builds passed, with the workbench modules
  present in both package artefacts;
- `pva-workbench --help` exercised the installed entry point;
- the canonical example produced 100 replicates over 100 steps (10,100
  trajectory rows and 101 risk rows), with finite, non-negative trajectories
  and risk fractions bounded by `[0, 1]`.

The previously reviewed desktop/mobile screenshots were reproducible QA
artefacts rather than product inputs and were removed before commit. No UI code
changed after that browser review, so the browser journey was not repeated at
this closeout boundary.
