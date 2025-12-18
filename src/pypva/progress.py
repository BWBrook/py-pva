from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

ProgressKind = Literal[
    "simulation_start",
    "simulation_replicate_done",
    "simulation_done",
    "project_start",
    "project_scenario_start",
    "project_scenario_done",
    "project_done",
]


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    kind: ProgressKind
    message: str | None = None
    current: int | None = None
    total: int | None = None
    replicate: int | None = None
    scenario: str | None = None


ProgressCallback = Callable[[ProgressEvent], None]
