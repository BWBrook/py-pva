from __future__ import annotations

import platform as _platform
import sys
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .output_contract import CURRENT_OUTPUT_SCHEMA_VERSION


@dataclass(frozen=True, slots=True)
class RunMetadata:
    schema_version: int
    output_schema_version: int
    package_version: str
    config_hash: str
    base_seed: int
    replicate_seeds: list[int]
    python_version: str
    platform: str
    numpy_version: str
    pandas_version: str
    study_id: str | None = None
    study_revision: str | None = None
    study_parent_revision: str | None = None
    study_status: str | None = None
    study_lineage: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "output_schema_version": self.output_schema_version,
            "package_version": self.package_version,
            "config_hash": self.config_hash,
            "base_seed": self.base_seed,
            "replicate_seeds": list(self.replicate_seeds),
            "python_version": self.python_version,
            "platform": self.platform,
            "numpy_version": self.numpy_version,
            "pandas_version": self.pandas_version,
            "study_id": self.study_id,
            "study_revision": self.study_revision,
            "study_parent_revision": self.study_parent_revision,
            "study_status": self.study_status,
            "study_lineage": list(self.study_lineage),
        }

    @staticmethod
    def from_dict(payload: dict[str, Any]) -> RunMetadata:
        def _req(key: str) -> Any:
            if key not in payload:
                raise ValueError(f"run_metadata.json is missing required key: {key}")
            return payload[key]

        seeds_raw = _req("replicate_seeds")
        if not isinstance(seeds_raw, list):
            raise ValueError("run_metadata.json: replicate_seeds must be a list")

        output_schema_version_raw = payload.get("output_schema_version", 0)
        try:
            output_schema_version = int(output_schema_version_raw)
        except (TypeError, ValueError) as exc:
            raise ValueError("run_metadata.json: output_schema_version must be an integer") from exc

        return RunMetadata(
            schema_version=int(_req("schema_version")),
            output_schema_version=output_schema_version,
            package_version=str(_req("package_version")),
            config_hash=str(_req("config_hash")),
            base_seed=int(_req("base_seed")),
            replicate_seeds=[int(x) for x in seeds_raw],
            python_version=str(_req("python_version")),
            platform=str(_req("platform")),
            numpy_version=str(_req("numpy_version")),
            pandas_version=str(_req("pandas_version")),
            study_id=(str(payload["study_id"]) if payload.get("study_id") is not None else None),
            study_revision=(
                str(payload["study_revision"])
                if payload.get("study_revision") is not None
                else None
            ),
            study_parent_revision=(
                str(payload["study_parent_revision"])
                if payload.get("study_parent_revision") is not None
                else None
            ),
            study_status=(
                str(payload["study_status"]) if payload.get("study_status") is not None else None
            ),
            study_lineage=[str(x) for x in payload.get("study_lineage", [])],
        )


@dataclass(frozen=True, slots=True)
class PVAResult:
    trajectories: list[pd.DataFrame]
    quasi_extinction_times: list[float]
    summary: dict[str, Any]
    metadata: RunMetadata
    patch_trajectories: list[pd.DataFrame] | None = None
    observed_trajectories: list[pd.DataFrame] | None = None
    genetics_trajectories: list[pd.DataFrame] | None = None
    patch_genetics_trajectories: list[pd.DataFrame] | None = None
    patch_observed_trajectories: list[pd.DataFrame] | None = None
    action_events: list[dict[str, Any]] = field(default_factory=list)
    catastrophe_events: list[dict[str, Any]] = field(default_factory=list)

    @staticmethod
    def build_metadata(
        *,
        schema_version: int,
        package_version: str,
        config_hash: str,
        base_seed: int,
        replicate_seeds: list[int],
        output_schema_version: int = CURRENT_OUTPUT_SCHEMA_VERSION,
        study_id: str | None = None,
        study_revision: str | None = None,
        study_parent_revision: str | None = None,
        study_status: str | None = None,
        study_lineage: list[str] | None = None,
    ) -> RunMetadata:
        return RunMetadata(
            schema_version=int(schema_version),
            output_schema_version=int(output_schema_version),
            package_version=package_version,
            config_hash=config_hash,
            base_seed=base_seed,
            replicate_seeds=replicate_seeds,
            python_version=sys.version.split()[0],
            platform=_platform.platform(),
            numpy_version=np.__version__,
            pandas_version=pd.__version__,
            study_id=study_id,
            study_revision=study_revision,
            study_parent_revision=study_parent_revision,
            study_status=study_status,
            study_lineage=list(study_lineage or []),
        )
