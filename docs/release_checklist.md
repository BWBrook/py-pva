# Release checklist

This checklist defines what must be true before tagging a release (e.g., `v0.1.0`).

## 1. Quality gates

* Linting/formatting pass (ruff)
* Type checks pass (mypy)
* Test suite passes (pytest)
* CI is green on supported Python versions (at minimum Python 3.12)

## 2. Packaging

* Wheel and sdist build successfully
* `pip install` from the wheel works in a clean environment
* The CLI entrypoint works from an installed environment (`pva --help`)

## 3. Reproducibility

* Canonical example run is reproducible with a fixed seed
* Output folder contains:

  * normalized config
  * run metadata (including version and config hash)
  * summary + trajectories exports
  * risk-by-generation export
  * plots (if enabled)

## 4. Documentation

* README quickstart is accurate and tested
* Docs site builds successfully
* Config reference is complete for all supported fields
* Interpretation guidance exists for key outputs (quasi-extinction probability, quasi-extinction threshold, time-to-quasi-extinction)

## 5. Versioning + changelog

* Version number updated following semantic versioning
* CHANGELOG updated with:

  * Added / Changed / Fixed
  * any breaking changes and migration notes
* Tag name matches version (`vX.Y.Z`)

## 6. Final artefact review

* Artefact Review Cycle completed for this release candidate
* `docs/decisions.md` and `docs/log/` reflect the final state
