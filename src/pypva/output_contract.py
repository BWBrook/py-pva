from __future__ import annotations

"""Output contract (run/compare/sweep/gsa folders).

This module defines a stable, versioned "data product" interface for py-pva output folders.

Rationale:
- Config schema versioning describes *inputs*.
- Output schema versioning describes the on-disk artefacts emitted by commands like `pva run`.
"""

# Output schema versions:
# - v0: legacy outputs that predate explicit output contract versioning.
# - v1: first explicit contract (run_metadata.json includes output_schema_version).
CURRENT_OUTPUT_SCHEMA_VERSION = 1
MIN_SUPPORTED_OUTPUT_SCHEMA_VERSION = 0


def required_run_files(output_schema_version: int) -> list[str]:
    """Return required run artefact filenames for a given output schema version."""
    v = int(output_schema_version)
    if v == 0:
        return ["run_metadata.json", "summary.json", "trajectories.csv"]
    if v == 1:
        return [
            "config.normalized.yaml",
            "run_metadata.json",
            "summary.json",
            "trajectories.csv",
            "risk_by_generation.csv",
        ]
    raise ValueError(f"Unsupported output_schema_version: {v}")
