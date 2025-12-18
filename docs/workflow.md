# Workflow — Artefact Review Cycle for py-pva

This workflow defines how engineering work is verified in this repository.
Key principle: **passing unit tests is necessary but not sufficient**. Simulation software must also produce coherent, interpretable outputs.

## 1. When to use this workflow

Use this workflow whenever you:

* add or change simulation/model logic,
* change configuration parsing/validation,
* change output/export formats,
* change packaging/CLI behavior,
* prepare a release.

## 2. Step 1 — Plan

* Update `docs/roadmap.md` to reflect what you will deliver next.
* If you are making a non-trivial choice, record it in `docs/decisions.md`.

## 3. Step 2 — Implement

* Make changes in small, reviewable increments.
* Prefer library-first design: core logic should be callable without the CLI.

## 4. Step 3 — Verify (quality gates)

Run and pass:

* formatter + lint (ruff)
* type checking (mypy)
* unit/integration tests (pytest)

Do not proceed to “done” without these passing.

## (Optional) Diagnose (offline)

If you are debugging confusing failures (especially on someone else’s machine), start with:

```bash
pva doctor
pva doctor --config example_params.yaml --output-dir results/example_run
pva explain example_params.yaml
```

## 5. Step 4 — Build artefacts

Produce and inspect:

* wheel + sdist build outputs
* docs site build output
* at least one canonical example run output folder

Artefacts must be generated locally before declaring a milestone item complete.

## 6. Step 5 — Domain sanity checks (mandatory)

For the canonical example (and at least one toy case), confirm:

* No negative population counts occur.
* No NaNs/Infs are produced.
* Deterministic mode (noise off) produces stable, explainable behavior.
* Catastrophe and carrying capacity settings have the expected qualitative effects.
* Same seed + same config produces identical outputs across repeated runs.

Encode as tests where feasible. Otherwise, encode as deterministic scripts checked into `tests/` and invoked by CI.

## 7. Step 6 — Interpretation notes (engineering log)

After inspecting artefacts:

* write 3–7 bullets in the latest `docs/log/*.md` describing:

  * what artefacts were produced,
  * what they show,
  * any surprises or concerns,
  * what you will do next if needed.

## 8. Step 7 — Iterate

If any artefact looks inconsistent or confusing:

* fix the underlying issue,
* regenerate artefacts,
* repeat sanity + interpretation.

This loop ends only when:

* gates pass, and
* outputs are coherent and documented.

## 9. (Optional) PI review snapshot ZIP

When preparing a repo snapshot for PI review, create a ZIP whose filename is traceable
to a specific code state.

Use:

```bash
bash scripts/make_pi_review_zip.sh
```

This produces a uniquely named file of the form:

* `py-pva_pi-review_v{version}_g{gitsha}_{YYYY-MM-DD}.zip`
* plus a sidecar checksum file: `...zip.sha256`

Rationale:

* the version tells the PI what milestone the bundle targets,
* the git hash makes it easy to correlate the bundle with a specific commit,
* the checksum makes it easy to confirm the file arrived intact.

## 10. Reproducibility policy (what we actually guarantee)

py-pva is deterministic by design, but “deterministic” needs to be stated precisely.

### Guarantees

- **Numeric artefacts are the source of truth.**
  For a fixed *normalized config* (`config.normalized.yaml`) and base seed, the core numeric outputs written by
  `pva run` (CSV/JSON/YAML) are expected to be reproducible.
- **Plots are derived artefacts.**
  We do *not* guarantee that PNG/PDF bytes are bit-identical across machines or matplotlib/font backends.
  We guarantee that plots can be regenerated from the numeric exports and should be *visually/semantically equivalent*.
- **Parallel replicates must not change results.**
  `--workers` is an execution knob: with the same config+seed, `--workers 1` and `--workers N` must produce identical
  *numeric* outputs when plots are disabled (`--no-plots`).
- **Progress reporting must not change results.**
  Progress output (e.g. `pva run --progress`) is purely diagnostic; it must not affect RNG usage, ordering, or numeric
  artefacts.

### Cross-platform policy

- We run a tiny cross-platform CLI smoke test (Linux/macOS/Windows) to ensure:
  - the package installs,
  - the CLI runs,
  - a minimal `pva run` completes and writes the required artefacts.
- CI smoke checks use **sanity ranges** for numeric summaries rather than assuming float-string identity across all OS
  and dependency builds.
