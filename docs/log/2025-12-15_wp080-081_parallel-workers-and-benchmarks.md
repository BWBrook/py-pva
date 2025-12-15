# 2025-12-15 — WP-080..081: Deterministic parallel replicates + benchmark harness

## Summary

Implemented deterministic parallel execution for replicate simulations (`--workers`) and added an offline benchmark/profiling harness.

This completes:

* **WP-080** — deterministic parallel replicates (stable RNG spawning; reproducibility evidence)
* **WP-081** — benchmark + profiling harness, documented and usable offline

## What changed

* Added `workers` plumbing through the library and CLI:
  * CLI: `pva run|compare|sweep|gsa --workers N`
  * API: `pypva.run(..., workers=N)`
* Implemented a parallel replicate path using `concurrent.futures.ProcessPoolExecutor` while preserving byte-identical outputs.
* Added `scripts/benchmark.py` to produce `benchmark.json` and optional `cProfile` outputs (no CI timing gates; correctness is what CI enforces).
* Added docs page: `docs/performance.md`.

## Verification (quality gates)

All gates passed locally:

* `uv run ruff format .`
* `uv run ruff check .`
* `uv run mypy`
* `uv run pytest`

## Artefact evidence produced

Determinism across worker counts (byte-identical output folders):

* `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp080-081_workers1_noplots`
* `artefacts/example_run_2025-12-15_v0.3.0.dev2_wp080-081_workers4_noplots`

Verified with:

* `diff -qr <workers1> <workers4>` → **no differences**

Benchmark + profile outputs:

* `artefacts/benchmarks_2025-12-15_v0.3.0.dev2_wp080-081/benchmark.json`
* `artefacts/benchmarks_2025-12-15_v0.3.0.dev2_wp080-081/profile_workers_1.pstats`
* `artefacts/benchmarks_2025-12-15_v0.3.0.dev2_wp080-081/profile_workers_1.txt`

Build artefacts:

* `uv run python -m build` → `dist/py_pva-0.3.0.dev2.tar.gz`, `dist/py_pva-0.3.0.dev2-py3-none-any.whl`
* `uv run mkdocs build --strict` → `site/`

## Interpretation / sanity notes

* The quasi-extinction summary statistics printed by `pva run` were identical for `--workers 1` and `--workers 4` (same config + seed).
* `diff -qr` over the two output folders reported no differences, indicating deterministic exports independent of worker count (for `--no-plots` runs).
* The benchmark run (example config, 100 replicates × 100 time steps) showed a clear speedup:
  * ~2.23s mean at `workers=1`
  * ~1.15s mean at `workers=2` (~1.95×)
  * ~0.64s mean at `workers=4` (~3.49×)
* Profiling indicates the runtime is dominated by per-generation population updates and environmental noise application (expected hot spots).

## Notes / follow-ups

* MkDocs strict build warned that two existing log pages were not in the nav; this was corrected in `mkdocs.yml` so the docs site includes a complete engineering log trail.

