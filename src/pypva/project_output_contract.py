from __future__ import annotations

"""Project output contract (versioned `pva project run` folders).

Project folders produced by `pva project run` are treated as versioned data products so that
GUIs and reporting tools can consume them reliably.

This is separate from:
- config schema versioning (inputs)
- run/compare/sweep/gsa output contract versioning (single-workflow outputs)

Project output schema version is stored in `project_metadata.json` under
`project_output_schema_version`.
"""

# Project output schema versions:
# - v0: legacy project folders that predate an explicit project output schema version field.
# - v1: first explicit contract (`project_metadata.json` contains project_output_schema_version).
CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION = 1
MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION = 0


def required_project_root_files(project_output_schema_version: int) -> list[str]:
    """Return required filenames at the project output root for a given schema version."""
    v = int(project_output_schema_version)
    if v == 0:
        # Legacy: `project_metadata.json` may exist but may not include an explicit version field.
        # We still require the core project outputs to be present.
        return ["project_metadata.json", "project.normalized.yaml", "project_scenarios.json"]
    if v == 1:
        return ["project_metadata.json", "project.normalized.yaml", "project_scenarios.json"]
    raise ValueError(f"Unsupported project_output_schema_version: {v}")
