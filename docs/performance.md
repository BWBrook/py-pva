# Performance + scaling (deterministic)

py-pva is designed to stay **deterministic** even as it scales to larger replicate counts.

This page documents:

- how to enable parallel replicates safely, and
- the built-in benchmark/profiling harness used to track performance over time.

## Deterministic parallel replicates

You can parallelize replicates at run time using the `--workers` CLI flag:

```bash
pva run example_params.yaml --out results/example_run --workers 4
```

Key reproducibility policy:

- Parallelization **must not change results**.
- With a fixed seed and config, `--workers 1` and `--workers N` (N>1) should produce **byte-identical** core outputs
  (all CSV/JSON/YAML artefacts written by `pva run` when plots are disabled).

Notes:

- `--workers` is an **execution setting** (it is not included in the config hash).
- For strict byte identity tests, run with `--no-plots` to avoid plot files:
  - plots are *derived artefacts* and are not guaranteed to be bit-identical across machines (fonts/backends/metadata),
  - numeric exports (CSV/JSON/YAML) are the reproducibility source of truth.

## Benchmark harness

The repo includes a minimal offline harness:

```bash
uv run python scripts/benchmark.py --config example_params.yaml --out artefacts/benchmarks --workers 1 2 4 --repeats 3
```

This writes:

- `benchmark.json` with per-worker timing summaries and speedups vs `workers=1`.

Optional profiling (cProfile):

```bash
uv run python scripts/benchmark.py --config example_params.yaml --out artefacts/benchmarks --workers 1 --repeats 1 --profile
```

This additionally writes:

- `profile_workers_1.pstats`
- `profile_workers_1.txt` (human-readable top functions by cumulative time)

## Guardrails (what we enforce in CI)

CI focuses on correctness and determinism:

- `pytest` includes a bitwise identity test comparing `pva run --workers 1` vs `--workers 2` for a small deterministic
  config.

Performance itself is tracked via the benchmark harness and engineering logs, rather than a hard CI runtime threshold
(CI hardware is too variable for stable timing gates).
