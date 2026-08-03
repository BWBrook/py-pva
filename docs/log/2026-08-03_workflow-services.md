# 2026-08-03 - Shared workflow services

Extracted compare, parameter sweep, GSA, compare assembly, and report-regeneration
logic into `pypva.workflows`. The CLI now owns argument parsing, user-facing output,
and exit-code translation, while project orchestration calls the same library services
directly and no longer re-enters `pypva.cli.main`.

The configuration compatibility boundary remains intentionally frozen: current schema
v11 is canonical and the existing v1-v11 migration adapter policy is unchanged. This
tranche changes orchestration boundaries only; output schema versions, file names,
seed strategies, and simulation math remain unchanged.

The canonical `example_params.yaml` run was rechecked through the packaged workflow:
the normalized config is schema v11, trajectory rows match `replicates * (time_steps + 1)`,
and all generated totals are finite and non-negative.
