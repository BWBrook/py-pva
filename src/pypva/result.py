from __future__ import annotations

import platform as _platform
import sys
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class RunMetadata:
    schema_version: int
    package_version: str
    config_hash: str
    base_seed: int
    replicate_seeds: list[int]
    python_version: str
    platform: str
    numpy_version: str
    pandas_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "package_version": self.package_version,
            "config_hash": self.config_hash,
            "base_seed": self.base_seed,
            "replicate_seeds": list(self.replicate_seeds),
            "python_version": self.python_version,
            "platform": self.platform,
            "numpy_version": self.numpy_version,
            "pandas_version": self.pandas_version,
        }


@dataclass(frozen=True, slots=True)
class PVAResult:
    trajectories: list[pd.DataFrame]
    quasi_extinction_times: list[float]
    summary: dict[str, Any]
    metadata: RunMetadata

    @staticmethod
    def build_metadata(
        *,
        package_version: str,
        config_hash: str,
        base_seed: int,
        replicate_seeds: list[int],
    ) -> RunMetadata:
        return RunMetadata(
            schema_version=1,
            package_version=package_version,
            config_hash=config_hash,
            base_seed=base_seed,
            replicate_seeds=replicate_seeds,
            python_version=sys.version.split()[0],
            platform=_platform.platform(),
            numpy_version=np.__version__,
            pandas_version=pd.__version__,
        )
