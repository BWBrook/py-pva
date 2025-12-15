from __future__ import annotations

import dataclasses
import json
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import yaml

if TYPE_CHECKING:  # pragma: no cover
    from .model.vital_rates import VitalRates


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


CURRENT_SCHEMA_VERSION = 7


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigError(message)


def _require_keys(dct: dict[str, Any], allowed: set[str], context: str) -> None:
    unknown = set(dct) - allowed
    if unknown:
        unknown_str = ", ".join(sorted(unknown))
        allowed_str = ", ".join(sorted(allowed))
        raise ConfigError(f"{context}: unknown keys: {unknown_str}. Allowed keys: {allowed_str}")


def _as_list_floats(value: Any, *, context: str) -> list[float]:
    if not isinstance(value, list):
        raise ConfigError(f"{context}: expected a list, got {type(value).__name__}")
    try:
        return [float(x) for x in value]
    except (TypeError, ValueError) as exc:  # pragma: no cover
        raise ConfigError(f"{context}: list must contain numbers") from exc


def _as_list_ints(value: Any, *, context: str) -> list[int]:
    if not isinstance(value, list):
        raise ConfigError(f"{context}: expected a list, got {type(value).__name__}")
    try:
        return [int(x) for x in value]
    except (TypeError, ValueError) as exc:  # pragma: no cover
        raise ConfigError(f"{context}: list must contain integers") from exc


def _as_list_strs(value: Any, *, context: str) -> list[str]:
    if not isinstance(value, list):
        raise ConfigError(f"{context}: expected a list, got {type(value).__name__}")
    try:
        return [str(x) for x in value]
    except (TypeError, ValueError) as exc:  # pragma: no cover
        raise ConfigError(f"{context}: list must contain strings") from exc


@dataclass(frozen=True, slots=True)
class AgeVitalRatesConfig:
    female_survival: list[float]
    male_survival: list[float]
    female_fertility: list[float]
    male_fertility: list[float]
    env_sd_survival: float = 0.0
    env_sd_fertility: float = 0.0

    def validate(self) -> None:
        n = len(self.female_survival)
        _require(n > 0, "model.vital_rates: must have at least 1 age class")
        _require(len(self.male_survival) == n, "model.vital_rates: male_survival length mismatch")
        _require(
            len(self.female_fertility) == n, "model.vital_rates: female_fertility length mismatch"
        )
        _require(len(self.male_fertility) == n, "model.vital_rates: male_fertility length mismatch")
        _require(self.env_sd_survival >= 0.0, "model.vital_rates: env_sd_survival must be >= 0")
        _require(self.env_sd_fertility >= 0.0, "model.vital_rates: env_sd_fertility must be >= 0")
        for i, p in enumerate(self.female_survival):
            _require(0.0 <= p <= 1.0, f"model.vital_rates: female_survival[{i}] must be in [0, 1]")
        for i, p in enumerate(self.male_survival):
            _require(0.0 <= p <= 1.0, f"model.vital_rates: male_survival[{i}] must be in [0, 1]")
        for i, r in enumerate(self.female_fertility):
            _require(r >= 0.0, f"model.vital_rates: female_fertility[{i}] must be >= 0")
        for i, r in enumerate(self.male_fertility):
            _require(r >= 0.0, f"model.vital_rates: male_fertility[{i}] must be >= 0")

    def to_vital_rates(self) -> VitalRates:
        from .model.vital_rates import VitalRates

        return VitalRates.from_age_survival(
            female_survival=np.asarray(self.female_survival, dtype=float),
            male_survival=np.asarray(self.male_survival, dtype=float),
            female_fertility=np.asarray(self.female_fertility, dtype=float),
            male_fertility=np.asarray(self.male_fertility, dtype=float),
            env_sd_survival=float(self.env_sd_survival),
            env_sd_fertility=float(self.env_sd_fertility),
        )

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def _as_matrix_floats(value: Any, *, context: str) -> list[list[float]]:
    if not isinstance(value, list):
        raise ConfigError(f"{context}: expected a list of lists, got {type(value).__name__}")
    out: list[list[float]] = []
    for i, row in enumerate(value):
        if not isinstance(row, list):
            raise ConfigError(f"{context}[{i}]: expected a list, got {type(row).__name__}")
        try:
            out.append([float(x) for x in row])
        except (TypeError, ValueError) as exc:  # pragma: no cover
            raise ConfigError(f"{context}[{i}]: row must contain numbers") from exc
    return out


@dataclass(frozen=True, slots=True)
class StageVitalRatesConfig:
    """Stage-structured transition matrices + fertility.

    The transition matrices are *unconditional* survival+transition probabilities:

    - `T[i][j]` is the probability an individual in stage `j` survives and ends in stage `i`.
    - Each column sum must be in `[0, 1]` (death prob is `1 - colsum`).
    """

    female_transition_matrix: list[list[float]]
    male_transition_matrix: list[list[float]]
    female_fertility: list[float]
    male_fertility: list[float]
    env_sd_survival: float = 0.0
    env_sd_fertility: float = 0.0

    def validate(self) -> None:
        n = len(self.female_transition_matrix)
        _require(n > 0, "model.vital_rates: transition matrices must have at least 1 stage")
        _require(
            all(len(row) == n for row in self.female_transition_matrix),
            "model.vital_rates: female_transition_matrix must be square (n x n)",
        )
        _require(
            len(self.male_transition_matrix) == n
            and all(len(row) == n for row in self.male_transition_matrix),
            "model.vital_rates: male_transition_matrix must be square (n x n) and match size",
        )
        _require(
            len(self.female_fertility) == n,
            "model.vital_rates: female_fertility length mismatch",
        )
        _require(
            len(self.male_fertility) == n,
            "model.vital_rates: male_fertility length mismatch",
        )
        _require(self.env_sd_survival >= 0.0, "model.vital_rates: env_sd_survival must be >= 0")
        _require(self.env_sd_fertility >= 0.0, "model.vital_rates: env_sd_fertility must be >= 0")

        f_T = np.asarray(self.female_transition_matrix, dtype=float)
        m_T = np.asarray(self.male_transition_matrix, dtype=float)
        _require(
            bool(np.isfinite(f_T).all()) and bool(np.isfinite(m_T).all()),
            "model.vital_rates: transition matrices must be finite",
        )
        _require(
            bool((f_T >= 0.0).all()) and bool((m_T >= 0.0).all()),
            "model.vital_rates: matrix entries must be >= 0",
        )
        _require(
            bool((f_T <= 1.0).all()) and bool((m_T <= 1.0).all()),
            "model.vital_rates: matrix entries must be <= 1",
        )

        f_cols = f_T.sum(axis=0)
        m_cols = m_T.sum(axis=0)
        _require(
            bool((f_cols <= 1.0 + 1e-9).all()) and bool((m_cols <= 1.0 + 1e-9).all()),
            "model.vital_rates: each transition-matrix column sum must be <= 1",
        )

        for i, r in enumerate(self.female_fertility):
            _require(r >= 0.0, f"model.vital_rates: female_fertility[{i}] must be >= 0")
        for i, r in enumerate(self.male_fertility):
            _require(r >= 0.0, f"model.vital_rates: male_fertility[{i}] must be >= 0")

    def to_vital_rates(self) -> VitalRates:
        from .model.vital_rates import VitalRates

        return VitalRates(
            female_transition_matrix=np.asarray(self.female_transition_matrix, dtype=float),
            male_transition_matrix=np.asarray(self.male_transition_matrix, dtype=float),
            female_fertility=np.asarray(self.female_fertility, dtype=float),
            male_fertility=np.asarray(self.male_fertility, dtype=float),
            env_sd_survival=float(self.env_sd_survival),
            env_sd_fertility=float(self.env_sd_fertility),
        )

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass(frozen=True, slots=True)
class StructureConfig:
    kind: str = "age"  # "age" | "stage"
    stages: list[str] | None = None

    def validate(self) -> None:
        _require(self.kind in {"age", "stage"}, "model.structure: kind must be one of: age, stage")
        if self.stages is not None:
            _require(len(self.stages) > 0, "model.structure: stages must be a non-empty list")
            for i, name in enumerate(self.stages):
                _require(str(name).strip() != "", f"model.structure: stages[{i}] must be non-empty")


@dataclass(frozen=True, slots=True)
class PopulationConfig:
    initial_females: list[int]
    initial_males: list[int]
    carrying_capacity: int | None = None
    density_dependence: str = "posthoc_cap"
    reproduction_age: int = 1
    reproduction_stages: list[int] | None = None
    male_birth_prop: float = 0.5

    def validate(self, *, age_classes: int) -> None:
        _require(
            len(self.initial_females) == age_classes,
            "model.population: initial_females length mismatch",
        )
        _require(
            len(self.initial_males) == age_classes,
            "model.population: initial_males length mismatch",
        )
        for i, v in enumerate(self.initial_females):
            _require(v >= 0, f"model.population: initial_females[{i}] must be >= 0")
        for i, v in enumerate(self.initial_males):
            _require(v >= 0, f"model.population: initial_males[{i}] must be >= 0")
        if self.carrying_capacity is not None:
            _require(self.carrying_capacity > 0, "model.population: carrying_capacity must be > 0")
        _require(
            self.density_dependence in {"posthoc_cap", "births_cap"},
            "model.population: density_dependence must be one of: posthoc_cap, births_cap",
        )
        _require(
            self.reproduction_stages is None or len(self.reproduction_stages) > 0,
            "model.population: reproduction_stages must be a non-empty list when provided",
        )
        if self.reproduction_stages is not None:
            for i in self.reproduction_stages:
                _require(
                    0 <= int(i) < age_classes,
                    "model.population: reproduction_stages contains an out-of-range index",
                )
        else:
            _require(
                0 <= self.reproduction_age < age_classes,
                "model.population: reproduction_age out of range",
            )
        _require(
            0.0 <= self.male_birth_prop <= 1.0,
            "model.population: male_birth_prop must be in [0, 1]",
        )


@dataclass(frozen=True, slots=True)
class CatastropheConfig:
    probability: float = 0.0
    mortality_rate: float = 0.0

    def validate(self) -> None:
        _require(0.0 <= self.probability <= 1.0, "model.catastrophe: probability must be in [0, 1]")
        _require(
            0.0 <= self.mortality_rate <= 1.0, "model.catastrophe: mortality_rate must be in [0, 1]"
        )

    def is_enabled(self) -> bool:
        return self.probability > 0.0 and self.mortality_rate > 0.0


@dataclass(frozen=True, slots=True)
class RegionalCatastropheConfig:
    name: str
    patches: list[str]
    probability: float
    mortality_rate: float

    def validate(self, *, available_patches: set[str]) -> None:
        _require(
            str(self.name).strip() != "",
            "model.metapopulation.regional_catastrophes: name must be non-empty",
        )
        _require(
            len(self.patches) > 0,
            "model.metapopulation.regional_catastrophes: patches must be a non-empty list",
        )
        if len(set(self.patches)) != len(self.patches):
            raise ConfigError(
                "model.metapopulation.regional_catastrophes: patches must not repeat within a "
                "region"
            )
        missing = set(self.patches) - set(available_patches)
        if missing:
            missing_str = ", ".join(sorted(missing))
            raise ConfigError(
                f"model.metapopulation.regional_catastrophes: unknown patch names: {missing_str}"
            )
        _require(
            0.0 <= self.probability <= 1.0,
            "regional catastrophe: probability must be in [0, 1]",
        )
        _require(
            0.0 <= self.mortality_rate <= 1.0,
            "regional catastrophe: mortality_rate must be in [0, 1]",
        )


@dataclass(frozen=True, slots=True)
class HabitatUpdateConfig:
    generation: int
    carrying_capacity: int | None = None
    enabled: bool | None = None

    def validate(self) -> None:
        _require(self.generation >= 0, "habitat update: generation must be >= 0")
        _require(
            self.carrying_capacity is not None or self.enabled is not None,
            "habitat update: must set carrying_capacity and/or enabled",
        )
        if self.carrying_capacity is not None:
            _require(self.carrying_capacity > 0, "habitat update: carrying_capacity must be > 0")


@dataclass(frozen=True, slots=True)
class HabitatDynamicsConfig:
    updates: list[HabitatUpdateConfig] = dataclasses.field(default_factory=list)

    def validate(self) -> None:
        seen: set[int] = set()
        for u in self.updates:
            u.validate()
            if u.generation in seen:
                raise ConfigError("habitat: duplicate update generation")
            seen.add(u.generation)


@dataclass(frozen=True, slots=True)
class PatchConfig:
    name: str
    population: PopulationConfig
    enabled: bool = True
    habitat: HabitatDynamicsConfig = dataclasses.field(default_factory=HabitatDynamicsConfig)

    def validate(self, *, age_classes: int) -> None:
        _require(
            str(self.name).strip() != "",
            "model.metapopulation.patches: patch name must be non-empty",
        )
        self.population.validate(age_classes=age_classes)
        self.habitat.validate()


@dataclass(frozen=True, slots=True)
class DispersalConfig:
    """Dispersal configuration for metapopulation runs.

    Semantics:

    - `emigration_rate_by_class[c]` is the probability an individual of class `c`
      attempts to disperse in a given time step.
    - Dispersers from origin patch `i` choose a destination patch according to
      `destination_matrix[i]` (a row-stochastic vector of length `n_patches`).
    """

    emigration_rate_by_class: list[float]
    destination_matrix: list[list[float]]

    def validate(self, *, age_classes: int, n_patches: int) -> None:
        _require(
            len(self.emigration_rate_by_class) == age_classes,
            "model.metapopulation.dispersal: emigration_rate_by_class length mismatch",
        )
        for i, p in enumerate(self.emigration_rate_by_class):
            _require(
                0.0 <= float(p) <= 1.0,
                f"model.metapopulation.dispersal: emigration_rate_by_class[{i}] must be in [0, 1]",
            )

        n = int(n_patches)
        _require(n > 0, "model.metapopulation.dispersal: destination_matrix must have >=1 patch")
        _require(
            len(self.destination_matrix) == n
            and all(len(row) == n for row in self.destination_matrix),
            "model.metapopulation.dispersal: destination_matrix must be n_patches x n_patches",
        )
        mat = np.asarray(self.destination_matrix, dtype=float)
        _require(
            bool(np.isfinite(mat).all()),
            "model.metapopulation.dispersal: matrix must be finite",
        )
        _require(
            bool((mat >= 0.0).all()),
            "model.metapopulation.dispersal: matrix entries must be >= 0",
        )

        row_sums = mat.sum(axis=1)
        for i, s in enumerate(row_sums):
            _require(
                abs(float(s) - 1.0) <= 1e-6,
                f"model.metapopulation.dispersal: destination_matrix row {i} must sum to 1",
            )


@dataclass(frozen=True, slots=True)
class MetapopulationConfig:
    patches: list[PatchConfig]
    dispersal: DispersalConfig
    env_correlation: float = 0.0
    regional_catastrophes: list[RegionalCatastropheConfig] = dataclasses.field(default_factory=list)

    def validate(self, *, age_classes: int) -> None:
        _require(len(self.patches) > 0, "model.metapopulation: must define at least one patch")
        names = [p.name for p in self.patches]
        _require(
            len(set(names)) == len(names),
            "model.metapopulation.patches: patch names must be unique",
        )
        for p in self.patches:
            p.validate(age_classes=age_classes)
        self.dispersal.validate(age_classes=age_classes, n_patches=len(self.patches))
        _require(
            0.0 <= float(self.env_correlation) <= 1.0,
            "model.metapopulation.env_correlation must be in [0, 1]",
        )
        available = {p.name for p in self.patches}
        used: set[str] = set()
        for rc in self.regional_catastrophes:
            rc.validate(available_patches=available)
            overlap = used.intersection(set(rc.patches))
            if overlap:
                overlap_str = ", ".join(sorted(overlap))
                raise ConfigError(
                    "model.metapopulation.regional_catastrophes: regions must not overlap; "
                    f"overlap: {overlap_str}"
                )
            used.update(rc.patches)


@dataclass(frozen=True, slots=True)
class ActionTriggerConfig:
    """Trigger condition for an action.

    Triggers are evaluated at the **start** of a time step, before demography.
    """

    metric: str
    op: str
    value: float
    patch: str | None = None

    def validate(self, *, available_patches: set[str] | None) -> None:
        allowed_metrics = {"total", "female", "male", "occupied_patches", "enabled_patches"}
        _require(
            self.metric in allowed_metrics,
            f"action trigger: metric must be one of {sorted(allowed_metrics)}",
        )
        allowed_ops = {"<", "<=", ">", ">=", "==", "!="}
        _require(self.op in allowed_ops, f"action trigger: op must be one of {sorted(allowed_ops)}")
        _require(np.isfinite(float(self.value)), "action trigger: value must be finite")
        if self.patch is not None:
            _require(
                self.metric in {"total", "female", "male"},
                "action trigger: patch is only valid for metric total/female/male",
            )
            _require(
                available_patches is not None,
                "action trigger: patch is only valid for metapopulation configs",
            )
            assert available_patches is not None
            _require(
                self.patch in available_patches,
                "action trigger: patch must be a known patch name",
            )


@dataclass(frozen=True, slots=True)
class HarvestActionConfig:
    """Harvest action specification."""

    kind: str
    id: str
    at_time_step: int | None = None
    trigger: ActionTriggerConfig | None = None
    max_applications: int = 1

    # Scope.
    patches: list[str] | None = None
    sex: str = "both"
    classes: list[int] | None = None

    # Amount.
    mode: str = "proportional"
    quota: int | None = None
    proportion: float | None = None

    def validate(self, *, classes: int, available_patches: set[str] | None) -> None:
        _require(str(self.id).strip() != "", "actions: id must be non-empty")
        _require(self.max_applications >= 1, "actions: max_applications must be >= 1")
        _require(
            (self.at_time_step is None) ^ (self.trigger is None),
            "actions: must specify exactly one of at_time_step or trigger",
        )
        if self.at_time_step is not None:
            _require(self.at_time_step >= 0, "actions: at_time_step must be >= 0")
        if self.trigger is not None:
            self.trigger.validate(available_patches=available_patches)

        _require(self.sex in {"female", "male", "both"}, "harvest: sex must be female|male|both")
        if self.classes is not None:
            _require(len(self.classes) > 0, "harvest: classes must be non-empty if provided")
            for i in self.classes:
                _require(0 <= int(i) < classes, "harvest: class indices out of range")
        if self.patches is not None:
            _require(
                available_patches is not None, "harvest: patches is only valid for metapopulation"
            )
            assert available_patches is not None
            for p in self.patches:
                _require(p in available_patches, "harvest: unknown patch name")

        _require(self.mode in {"quota", "proportional"}, "harvest: mode must be quota|proportional")
        if self.mode == "quota":
            _require(self.quota is not None, "harvest: quota mode requires quota")
            assert self.quota is not None
            _require(self.quota >= 0, "harvest: quota must be >= 0")
            _require(self.proportion is None, "harvest: quota mode must not set proportion")
        else:
            _require(self.proportion is not None, "harvest: proportional mode requires proportion")
            assert self.proportion is not None
            _require(0.0 <= self.proportion <= 1.0, "harvest: proportion must be in [0,1]")
            _require(self.quota is None, "harvest: proportional mode must not set quota")


@dataclass(frozen=True, slots=True)
class SupplementationActionConfig:
    """Add (stock/release) cohorts into one or more populations."""

    kind: str
    id: str
    at_time_step: int | None = None
    trigger: ActionTriggerConfig | None = None
    max_applications: int = 1

    patches: list[str] | None = None
    female_by_class: list[int] | None = None
    male_by_class: list[int] | None = None

    def validate(self, *, classes: int, available_patches: set[str] | None) -> None:
        _require(str(self.id).strip() != "", "actions: id must be non-empty")
        _require(self.max_applications >= 1, "actions: max_applications must be >= 1")
        _require(
            (self.at_time_step is None) ^ (self.trigger is None),
            "actions: must specify exactly one of at_time_step or trigger",
        )
        if self.at_time_step is not None:
            _require(self.at_time_step >= 0, "actions: at_time_step must be >= 0")
        if self.trigger is not None:
            self.trigger.validate(available_patches=available_patches)

        if self.patches is not None:
            _require(
                available_patches is not None,
                "supplementation: patches is only valid for metapopulation",
            )
            assert available_patches is not None
            for p in self.patches:
                _require(p in available_patches, "supplementation: unknown patch name")

        _require(
            self.female_by_class is not None or self.male_by_class is not None,
            "supplementation: must set female_by_class and/or male_by_class",
        )
        if self.female_by_class is not None:
            _require(
                len(self.female_by_class) == classes,
                "supplementation: female_by_class length mismatch",
            )
            _require(
                all(int(x) >= 0 for x in self.female_by_class),
                "supplementation: female_by_class values must be >= 0",
            )
        if self.male_by_class is not None:
            _require(
                len(self.male_by_class) == classes,
                "supplementation: male_by_class length mismatch",
            )
            _require(
                all(int(x) >= 0 for x in self.male_by_class),
                "supplementation: male_by_class values must be >= 0",
            )


@dataclass(frozen=True, slots=True)
class TranslocationMoveConfig:
    from_patch: str | None
    to_patch: str
    female_by_class: list[int] | None = None
    male_by_class: list[int] | None = None
    strict: bool = False

    def validate(self, *, classes: int, available_patches: set[str] | None) -> None:
        _require(str(self.to_patch).strip() != "", "translocation: to_patch must be non-empty")
        _require(
            available_patches is not None,
            "translocation: moves are only valid for metapopulation configs",
        )
        assert available_patches is not None
        _require(self.to_patch in available_patches, "translocation: unknown to_patch name")
        if self.from_patch is not None:
            _require(self.from_patch in available_patches, "translocation: unknown from_patch name")
            _require(self.from_patch != self.to_patch, "translocation: from_patch must differ")

        _require(
            self.female_by_class is not None or self.male_by_class is not None,
            "translocation: must set female_by_class and/or male_by_class",
        )
        if self.female_by_class is not None:
            _require(len(self.female_by_class) == classes, "translocation: female length mismatch")
            _require(
                all(int(x) >= 0 for x in self.female_by_class),
                "translocation: female_by_class values must be >= 0",
            )
        if self.male_by_class is not None:
            _require(len(self.male_by_class) == classes, "translocation: male length mismatch")
            _require(
                all(int(x) >= 0 for x in self.male_by_class),
                "translocation: male_by_class values must be >= 0",
            )


@dataclass(frozen=True, slots=True)
class TranslocationActionConfig:
    """Move cohorts among patches; `from_patch: null` represents an external source."""

    kind: str
    id: str
    at_time_step: int | None = None
    trigger: ActionTriggerConfig | None = None
    max_applications: int = 1

    moves: list[TranslocationMoveConfig] = dataclasses.field(default_factory=list)

    def validate(self, *, classes: int, available_patches: set[str] | None) -> None:
        _require(str(self.id).strip() != "", "actions: id must be non-empty")
        _require(self.max_applications >= 1, "actions: max_applications must be >= 1")
        _require(
            (self.at_time_step is None) ^ (self.trigger is None),
            "actions: must specify exactly one of at_time_step or trigger",
        )
        if self.at_time_step is not None:
            _require(self.at_time_step >= 0, "actions: at_time_step must be >= 0")
        if self.trigger is not None:
            self.trigger.validate(available_patches=available_patches)

        _require(len(self.moves) > 0, "translocation: must define at least one move")
        for m in self.moves:
            m.validate(classes=classes, available_patches=available_patches)


ActionConfig = HarvestActionConfig | SupplementationActionConfig | TranslocationActionConfig


@dataclass(frozen=True, slots=True)
class QuasiExtinctionConfig:
    """Quasi-extinction threshold definition.

    Thresholds are evaluated as:

    - `total <= total` when `total` is set
    - `female <= female` when `female` is set
    - `male <= male` when `male` is set

    The `criterion` then combines these conditions:

    - `any` (default): any specified threshold breach triggers quasi-extinction
    - `all`: all specified thresholds must be breached
    """

    criterion: str = "any"
    total: int | None = 50
    female: int | None = None
    male: int | None = None

    def validate(self) -> None:
        _require(self.criterion in {"any", "all"}, "quasi_extinction.criterion must be any|all")
        _require(
            self.total is not None or self.female is not None or self.male is not None,
            "quasi_extinction: must specify at least one threshold",
        )
        for name, v in [("total", self.total), ("female", self.female), ("male", self.male)]:
            if v is not None:
                _require(int(v) >= 0, f"quasi_extinction.{name} must be >= 0")

    def is_met(self, *, female: int, male: int) -> bool:
        f = int(female)
        m = int(male)
        total = int(f + m)
        conds: list[bool] = []
        if self.total is not None:
            conds.append(total <= int(self.total))
        if self.female is not None:
            conds.append(f <= int(self.female))
        if self.male is not None:
            conds.append(m <= int(self.male))

        if not conds:
            return False
        if self.criterion == "all":
            return all(conds)
        return any(conds)

    def is_literal_extinction(self) -> bool:
        return self.total == 0 and self.female is None and self.male is None


@dataclass(frozen=True, slots=True)
class ModelConfig:
    vital_rates: AgeVitalRatesConfig | StageVitalRatesConfig
    population: PopulationConfig | None = None
    metapopulation: MetapopulationConfig | None = None
    structure: StructureConfig = dataclasses.field(default_factory=StructureConfig)
    catastrophe: CatastropheConfig = dataclasses.field(default_factory=CatastropheConfig)
    actions: list[ActionConfig] = dataclasses.field(default_factory=list)

    def validate(self) -> None:
        self.structure.validate()
        self.vital_rates.validate()
        self.catastrophe.validate()
        if self.structure.kind == "age":
            if not isinstance(self.vital_rates, AgeVitalRatesConfig):
                raise ConfigError(
                    "model.vital_rates must be age-style arrays when structure.kind=age"
                )
            classes = len(self.vital_rates.female_survival)
        else:
            if not isinstance(self.vital_rates, StageVitalRatesConfig):
                raise ConfigError(
                    "model.vital_rates must be stage-style matrices when structure.kind=stage"
                )
            classes = len(self.vital_rates.female_transition_matrix)

        self._validate_population_mode(classes=classes)
        self._validate_actions(classes=classes)

    def classes(self) -> int:
        if self.structure.kind == "age":
            assert isinstance(self.vital_rates, AgeVitalRatesConfig)
            return len(self.vital_rates.female_survival)
        assert isinstance(self.vital_rates, StageVitalRatesConfig)
        return len(self.vital_rates.female_transition_matrix)

    def _validate_population_mode(self, *, classes: int) -> None:
        if (self.population is None) == (self.metapopulation is None):
            raise ConfigError(
                "model: exactly one of 'population' (single-pop) or 'metapopulation' must be set"
            )
        if self.population is not None:
            self.population.validate(age_classes=classes)
            return
        assert self.metapopulation is not None
        self.metapopulation.validate(age_classes=classes)

    def _validate_actions(self, *, classes: int) -> None:
        available_patches: set[str] | None = None
        if self.metapopulation is not None:
            available_patches = {p.name for p in self.metapopulation.patches}

        seen: set[str] = set()
        for a in self.actions:
            _require(a.id not in seen, "model.actions: action ids must be unique")
            seen.add(a.id)
            a.validate(classes=classes, available_patches=available_patches)


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    time_steps: int = 100
    replicates: int = 100
    quasi_extinction: QuasiExtinctionConfig = dataclasses.field(
        default_factory=QuasiExtinctionConfig
    )
    demo_noise: bool = True
    env_noise: bool = True
    seed: int | None = None
    time_step_unit: str = "years"
    time_step_length: float | None = 1.0

    def validate(self) -> None:
        _require(self.time_steps >= 0, "simulation: time_steps must be >= 0")
        _require(self.replicates > 0, "simulation: replicates must be > 0")
        self.quasi_extinction.validate()
        if self.seed is not None:
            _require(0 <= self.seed <= 2**32 - 1, "simulation: seed must fit in uint32")
        _require(
            str(self.time_step_unit).strip() != "", "simulation: time_step_unit must be non-empty"
        )
        if self.time_step_length is not None:
            _require(
                float(self.time_step_length) > 0.0,
                "simulation: time_step_length must be > 0 when set",
            )


@dataclass(frozen=True, slots=True)
class OutputsConfig:
    make_plots: bool = True


@dataclass(frozen=True, slots=True)
class MultiplierDistributionConfig:
    """Distribution spec for a positive multiplier around 1.0.

    Supported distributions:
    - `fixed`: return `value`
    - `normal`: Normal(1.0, sd) truncated at >= 0
    - `lognormal`: LogNormal(mu=-0.5*sigma^2, sigma) (E[multiplier]=1.0)
    - `uniform`: Uniform(low, high)
    """

    dist: str = "fixed"
    value: float = 1.0
    sd: float = 0.0
    sigma: float = 0.0
    low: float = 1.0
    high: float = 1.0

    def validate(self, *, context: str) -> None:
        _require(
            self.dist in {"fixed", "normal", "lognormal", "uniform"},
            f"{context}: dist must be one of: fixed, normal, lognormal, uniform",
        )
        _require(self.value >= 0.0, f"{context}: value must be >= 0")
        _require(self.sd >= 0.0, f"{context}: sd must be >= 0")
        _require(self.sigma >= 0.0, f"{context}: sigma must be >= 0")
        _require(self.low >= 0.0, f"{context}: low must be >= 0")
        _require(self.high >= self.low, f"{context}: high must be >= low")


@dataclass(frozen=True, slots=True)
class ParameterUncertaintyConfig:
    """Epistemic uncertainty (parameter uncertainty) configuration.

    This is distinct from `simulation.env_noise`, which applies environmental noise
    per time step. Parameter uncertainty represents uncertainty about the *mean*
    parameters and is sampled once per replicate.
    """

    enabled: bool = False
    survival_multiplier: MultiplierDistributionConfig = dataclasses.field(
        default_factory=MultiplierDistributionConfig
    )
    fertility_multiplier: MultiplierDistributionConfig = dataclasses.field(
        default_factory=MultiplierDistributionConfig
    )
    carrying_capacity_multiplier: MultiplierDistributionConfig = dataclasses.field(
        default_factory=MultiplierDistributionConfig
    )

    def validate(self) -> None:
        self.survival_multiplier.validate(context="uncertainty.survival_multiplier")
        self.fertility_multiplier.validate(context="uncertainty.fertility_multiplier")
        self.carrying_capacity_multiplier.validate(
            context="uncertainty.carrying_capacity_multiplier"
        )


@dataclass(frozen=True, slots=True)
class PVAConfig:
    simulation: SimulationConfig
    model: ModelConfig
    schema_version: int = CURRENT_SCHEMA_VERSION
    outputs: OutputsConfig = dataclasses.field(default_factory=OutputsConfig)
    uncertainty: ParameterUncertaintyConfig = dataclasses.field(
        default_factory=ParameterUncertaintyConfig
    )

    def validate(self) -> None:
        _require(
            self.schema_version == CURRENT_SCHEMA_VERSION,
            (
                f"schema_version {self.schema_version} is not supported by this build "
                f"(expected {CURRENT_SCHEMA_VERSION})"
            ),
        )
        self.simulation.validate()
        self.model.validate()
        self.uncertainty.validate()
        if self.uncertainty.enabled:
            caps: list[int | None] = []
            if self.model.population is not None:
                caps = [self.model.population.carrying_capacity]
            elif self.model.metapopulation is not None:
                caps = [p.population.carrying_capacity for p in self.model.metapopulation.patches]

            dist = self.uncertainty.carrying_capacity_multiplier.dist
            value = float(self.uncertainty.carrying_capacity_multiplier.value)
            if all(c is None for c in caps) and (dist != "fixed" or value != 1.0):
                raise ConfigError(
                    "uncertainty.carrying_capacity_multiplier is set, but "
                    "no carrying capacity is configured"
                )

    def resolved_seed(self) -> PVAConfig:
        """Return a copy of this config with an explicit seed set.

        If `simulation.seed` is `None`, a random 32-bit seed is generated and
        included in the returned config.
        """
        if self.simulation.seed is not None:
            return self
        seed = secrets.randbits(32)
        return dataclasses.replace(self, simulation=dataclasses.replace(self.simulation, seed=seed))

    def to_dict(self) -> dict[str, Any]:
        model: dict[str, Any] = {
            "structure": dataclasses.asdict(self.model.structure),
            "vital_rates": self.model.vital_rates.to_dict(),
            "catastrophe": dataclasses.asdict(self.model.catastrophe),
            "actions": [dataclasses.asdict(a) for a in self.model.actions],
        }
        if self.model.population is not None:
            model["population"] = dataclasses.asdict(self.model.population)
        if self.model.metapopulation is not None:
            model["metapopulation"] = dataclasses.asdict(self.model.metapopulation)

        return {
            "schema_version": int(self.schema_version),
            "simulation": dataclasses.asdict(self.simulation),
            "model": model,
            "outputs": dataclasses.asdict(self.outputs),
            "uncertainty": dataclasses.asdict(self.uncertainty),
        }

    def normalized_yaml(self) -> str:
        """Return a stable, normalized YAML serialization."""
        data = self.to_dict()
        return yaml.safe_dump(data, sort_keys=True)

    def config_hash(self) -> str:
        """Hash of the normalized config (sha256 of canonical JSON)."""
        data = self.to_dict()
        payload = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        import hashlib

        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def template_config() -> PVAConfig:
    vital = AgeVitalRatesConfig(
        female_survival=[0.5, 0.7, 0.6, 0.4, 0.2],
        male_survival=[0.5, 0.7, 0.6, 0.4, 0.2],
        female_fertility=[0.0, 2.0, 2.0, 1.0, 0.0],
        male_fertility=[0.0, 0.0, 0.0, 0.0, 0.0],
        env_sd_survival=0.0,
        env_sd_fertility=0.0,
    )
    pop = PopulationConfig(
        initial_females=[10, 10, 0, 0, 0],
        initial_males=[10, 10, 0, 0, 0],
        carrying_capacity=None,
        reproduction_age=1,
        male_birth_prop=0.5,
    )
    model = ModelConfig(vital_rates=vital, population=pop, catastrophe=CatastropheConfig())
    sim = SimulationConfig(
        time_steps=100,
        replicates=100,
        quasi_extinction=QuasiExtinctionConfig(total=50),
        seed=12345,
        time_step_unit="years",
        time_step_length=1.0,
    )
    return PVAConfig(
        simulation=sim,
        model=model,
        outputs=OutputsConfig(make_plots=True),
        uncertainty=ParameterUncertaintyConfig(
            enabled=False,
            survival_multiplier=MultiplierDistributionConfig(dist="fixed", value=1.0),
            fertility_multiplier=MultiplierDistributionConfig(dist="fixed", value=1.0),
            carrying_capacity_multiplier=MultiplierDistributionConfig(dist="fixed", value=1.0),
        ),
    )


def _from_legacy_dict(data: dict[str, Any]) -> PVAConfig:
    allowed = {
        "years",
        "n_sim",
        "q_threshold",
        "carrying_capacity",
        "env_sd_survival",
        "env_sd_fertility",
        "no_demo_noise",
        "no_env_noise",
        "catastrophe_prob",
        "catastrophe_mort",
        "seed",
        "plot_dir",
        "female_survival",
        "male_survival",
        "female_fertility",
        "male_fertility",
        "initial_females",
        "initial_males",
    }
    _require_keys(data, allowed, context="legacy config")

    vital = AgeVitalRatesConfig(
        female_survival=_as_list_floats(data.get("female_survival", []), context="female_survival"),
        male_survival=_as_list_floats(data.get("male_survival", []), context="male_survival"),
        female_fertility=_as_list_floats(
            data.get("female_fertility", []), context="female_fertility"
        ),
        male_fertility=_as_list_floats(data.get("male_fertility", []), context="male_fertility"),
        env_sd_survival=float(data.get("env_sd_survival", 0.0)),
        env_sd_fertility=float(data.get("env_sd_fertility", 0.0)),
    )
    pop = PopulationConfig(
        initial_females=_as_list_ints(data.get("initial_females", []), context="initial_females"),
        initial_males=_as_list_ints(data.get("initial_males", []), context="initial_males"),
        carrying_capacity=data.get("carrying_capacity"),
    )
    cat = CatastropheConfig(
        probability=float(data.get("catastrophe_prob", 0.0)),
        mortality_rate=float(data.get("catastrophe_mort", 0.0)),
    )
    model = ModelConfig(vital_rates=vital, population=pop, catastrophe=cat)
    sim = SimulationConfig(
        time_steps=int(data.get("years", 100)),
        replicates=int(data.get("n_sim", 100)),
        quasi_extinction=QuasiExtinctionConfig(total=int(data.get("q_threshold", 50))),
        demo_noise=not bool(data.get("no_demo_noise", False)),
        env_noise=not bool(data.get("no_env_noise", False)),
        seed=data.get("seed"),
        time_step_unit="years",
        time_step_length=1.0,
    )
    return PVAConfig(
        simulation=sim,
        model=model,
        outputs=OutputsConfig(make_plots=data.get("plot_dir") is not None),
    )


def _infer_schema_version(data: dict[str, Any]) -> int:
    """Infer schema version when `schema_version` is missing.

    Policy:
    - If explicitly provided, honor it.
    - If missing, infer from presence/absence of newer keys; otherwise fall back to older supported
      schemas.
    """
    if "schema_version" in data:
        raw = data.get("schema_version")
        try:
            return int(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ConfigError("schema_version: expected an integer") from exc

    unc_raw = data.get("uncertainty")
    if isinstance(unc_raw, dict) and ("sd_survival" in unc_raw or "sd_fertility" in unc_raw):
        return 1

    sim_raw = data.get("simulation")
    if isinstance(sim_raw, dict) and (
        "quasi_extinction" in sim_raw
        or "time_step_unit" in sim_raw
        or "time_step_length" in sim_raw
    ):
        return 7

    model_raw = data.get("model")
    if isinstance(model_raw, dict) and "actions" in model_raw:
        return 7

    # Default to the most recent pre-actions schema so configs without `schema_version`
    # get migrated forward rather than treated as already-upgraded.
    return 6


def _migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v1 -> v2.

    v1 uncertainty shape:
      uncertainty: { enabled, sd_survival, sd_fertility }

    v2 uncertainty shape:
      uncertainty:
        enabled: bool
        survival_multiplier: { dist, ... }
        fertility_multiplier: { dist, ... }
        carrying_capacity_multiplier: { dist, ... }
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 2

    unc_raw = data.get("uncertainty", {})
    if unc_raw is None:
        unc_raw = {}
    if not isinstance(unc_raw, dict):
        raise ConfigError("uncertainty: expected a mapping")

    enabled = bool(unc_raw.get("enabled", False))
    sd_survival = float(unc_raw.get("sd_survival", 0.0))
    sd_fertility = float(unc_raw.get("sd_fertility", 0.0))

    out["uncertainty"] = {
        "enabled": enabled,
        "survival_multiplier": {"dist": "normal", "sd": sd_survival},
        "fertility_multiplier": {"dist": "normal", "sd": sd_fertility},
        "carrying_capacity_multiplier": {"dist": "fixed", "value": 1.0},
    }
    return out


def _migrate_v2_to_v3(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v2 -> v3.

    v3 adds `model.structure` (age vs stage), and `model.population.reproduction_stages`.
    Existing v2 configs are treated as `structure.kind = age`.
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 3

    model = out.get("model", {})
    if model is None:
        model = {}
    if not isinstance(model, dict):
        raise ConfigError("model: expected a mapping")

    if "structure" not in model:
        model = dict(model)
        model["structure"] = {"kind": "age"}
        out["model"] = model

    return out


def _migrate_v3_to_v4(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v3 -> v4.

    v4 adds optional `model.metapopulation` support. Existing configs remain valid
    as single-population models.
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 4
    return out


def _migrate_v4_to_v5(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v4 -> v5.

    v5 adds metapopulation synchrony controls (environment correlation and regional catastrophes).
    Existing configs remain valid and default to independent patches.
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 5
    return out


def _migrate_v5_to_v6(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v5 -> v6.

    v6 adds habitat dynamics fields (`patches[].habitat.updates`) for metapopulation runs.
    Existing configs remain valid and default to static K/enable state.
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 6
    return out


def _migrate_v6_to_v7(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v6 -> v7.

    v7 introduces:

    - `simulation.quasi_extinction` (structured thresholds + criterion)
    - `simulation.time_step_unit` / `simulation.time_step_length` (labelling metadata)
    - `model.actions` (management actions framework)

    Legacy v6 `simulation.q_threshold` is migrated into:

    - `simulation.quasi_extinction.total`
    """
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 7

    sim = out.get("simulation", {})
    if sim is None:
        sim = {}
    if not isinstance(sim, dict):
        raise ConfigError("simulation: expected a mapping")
    sim = dict(sim)

    if "quasi_extinction" not in sim:
        q_threshold = int(sim.get("q_threshold", 50))
        sim["quasi_extinction"] = {
            "criterion": "any",
            "total": q_threshold,
            "female": None,
            "male": None,
        }
    sim.pop("q_threshold", None)

    sim.setdefault("time_step_unit", "years")
    sim.setdefault("time_step_length", 1.0)

    out["simulation"] = sim

    model = out.get("model", {})
    if model is None:
        model = {}
    if not isinstance(model, dict):
        raise ConfigError("model: expected a mapping")
    model = dict(model)
    model.setdefault("actions", [])
    out["model"] = model

    return out


def _parse_multiplier_distribution(
    raw: object,
    *,
    context: str,
) -> MultiplierDistributionConfig:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{context}: expected a mapping")
    _require_keys(raw, {"dist", "value", "sd", "sigma", "low", "high"}, context=context)
    return MultiplierDistributionConfig(
        dist=str(raw.get("dist", "fixed")),
        value=float(raw.get("value", 1.0)),
        sd=float(raw.get("sd", 0.0)),
        sigma=float(raw.get("sigma", 0.0)),
        low=float(raw.get("low", 1.0)),
        high=float(raw.get("high", 1.0)),
    )


def from_dict(data: dict[str, Any]) -> PVAConfig:
    if "simulation" not in data and "model" not in data:
        return _from_legacy_dict(data)

    _require_keys(
        data, {"schema_version", "simulation", "model", "outputs", "uncertainty"}, context="config"
    )

    schema_version = _infer_schema_version(data)
    _require(schema_version >= 1, "schema_version must be >= 1")
    _require(
        schema_version <= CURRENT_SCHEMA_VERSION,
        (
            f"schema_version {schema_version} is newer than supported "
            f"({CURRENT_SCHEMA_VERSION}); please upgrade py-pva"
        ),
    )

    while schema_version < CURRENT_SCHEMA_VERSION:
        if schema_version == 1:
            data = _migrate_v1_to_v2(data)
            schema_version = 2
            continue
        if schema_version == 2:
            data = _migrate_v2_to_v3(data)
            schema_version = 3
            continue
        if schema_version == 3:
            data = _migrate_v3_to_v4(data)
            schema_version = 4
            continue
        if schema_version == 4:
            data = _migrate_v4_to_v5(data)
            schema_version = 5
            continue
        if schema_version == 5:
            data = _migrate_v5_to_v6(data)
            schema_version = 6
            continue
        if schema_version == 6:
            data = _migrate_v6_to_v7(data)
            schema_version = 7
            continue
        raise ConfigError(f"Unsupported schema migration path from {schema_version}")

    sim_raw = data.get("simulation", {})
    if not isinstance(sim_raw, dict):
        raise ConfigError("simulation: expected a mapping")
    _require_keys(
        sim_raw,
        {
            "time_steps",
            "replicates",
            "quasi_extinction",
            "demo_noise",
            "env_noise",
            "seed",
            "time_step_unit",
            "time_step_length",
        },
        context="simulation",
    )
    qx_raw = sim_raw.get("quasi_extinction", {})
    if qx_raw is None:
        qx_raw = {}
    if not isinstance(qx_raw, dict):
        raise ConfigError("simulation.quasi_extinction: expected a mapping")
    _require_keys(
        qx_raw, {"criterion", "total", "female", "male"}, context="simulation.quasi_extinction"
    )
    qx = QuasiExtinctionConfig(
        criterion=str(qx_raw.get("criterion", "any")),
        total=qx_raw.get("total"),
        female=qx_raw.get("female"),
        male=qx_raw.get("male"),
    )
    sim = SimulationConfig(
        time_steps=int(sim_raw.get("time_steps", 100)),
        replicates=int(sim_raw.get("replicates", 100)),
        quasi_extinction=qx,
        demo_noise=bool(sim_raw.get("demo_noise", True)),
        env_noise=bool(sim_raw.get("env_noise", True)),
        seed=sim_raw.get("seed"),
        time_step_unit=str(sim_raw.get("time_step_unit", "years")),
        time_step_length=sim_raw.get("time_step_length", 1.0),
    )

    model_raw = data.get("model", {})
    if not isinstance(model_raw, dict):
        raise ConfigError("model: expected a mapping")
    _require_keys(
        model_raw,
        {"structure", "vital_rates", "population", "metapopulation", "catastrophe", "actions"},
        context="model",
    )

    structure_raw = model_raw.get("structure", {})
    if structure_raw is None:
        structure_raw = {}
    if not isinstance(structure_raw, dict):
        raise ConfigError("model.structure: expected a mapping")
    _require_keys(structure_raw, {"kind", "stages"}, context="model.structure")
    structure = StructureConfig(
        kind=str(structure_raw.get("kind", "age")),
        stages=structure_raw.get("stages"),
    )
    structure.validate()

    vital_raw = model_raw.get("vital_rates", {})
    if not isinstance(vital_raw, dict):
        raise ConfigError("model.vital_rates: expected a mapping")

    if structure.kind == "age":
        _require_keys(
            vital_raw,
            {
                "female_survival",
                "male_survival",
                "female_fertility",
                "male_fertility",
                "env_sd_survival",
                "env_sd_fertility",
            },
            context="model.vital_rates",
        )
        vital: AgeVitalRatesConfig | StageVitalRatesConfig = AgeVitalRatesConfig(
            female_survival=_as_list_floats(
                vital_raw.get("female_survival", []), context="model.vital_rates.female_survival"
            ),
            male_survival=_as_list_floats(
                vital_raw.get("male_survival", []), context="model.vital_rates.male_survival"
            ),
            female_fertility=_as_list_floats(
                vital_raw.get("female_fertility", []), context="model.vital_rates.female_fertility"
            ),
            male_fertility=_as_list_floats(
                vital_raw.get("male_fertility", []), context="model.vital_rates.male_fertility"
            ),
            env_sd_survival=float(vital_raw.get("env_sd_survival", 0.0)),
            env_sd_fertility=float(vital_raw.get("env_sd_fertility", 0.0)),
        )
    else:
        _require_keys(
            vital_raw,
            {
                "female_transition_matrix",
                "male_transition_matrix",
                "female_fertility",
                "male_fertility",
                "env_sd_survival",
                "env_sd_fertility",
            },
            context="model.vital_rates",
        )
        vital = StageVitalRatesConfig(
            female_transition_matrix=_as_matrix_floats(
                vital_raw.get("female_transition_matrix", []),
                context="model.vital_rates.female_transition_matrix",
            ),
            male_transition_matrix=_as_matrix_floats(
                vital_raw.get("male_transition_matrix", []),
                context="model.vital_rates.male_transition_matrix",
            ),
            female_fertility=_as_list_floats(
                vital_raw.get("female_fertility", []), context="model.vital_rates.female_fertility"
            ),
            male_fertility=_as_list_floats(
                vital_raw.get("male_fertility", []), context="model.vital_rates.male_fertility"
            ),
            env_sd_survival=float(vital_raw.get("env_sd_survival", 0.0)),
            env_sd_fertility=float(vital_raw.get("env_sd_fertility", 0.0)),
        )

    pop: PopulationConfig | None = None
    if model_raw.get("population") is not None:
        pop_raw = model_raw.get("population", {})
        if not isinstance(pop_raw, dict):
            raise ConfigError("model.population: expected a mapping")
        _require_keys(
            pop_raw,
            {
                "initial_females",
                "initial_males",
                "carrying_capacity",
                "density_dependence",
                "reproduction_age",
                "reproduction_stages",
                "male_birth_prop",
            },
            context="model.population",
        )
        pop = PopulationConfig(
            initial_females=_as_list_ints(
                pop_raw.get("initial_females", []), context="model.population.initial_females"
            ),
            initial_males=_as_list_ints(
                pop_raw.get("initial_males", []), context="model.population.initial_males"
            ),
            carrying_capacity=pop_raw.get("carrying_capacity"),
            density_dependence=str(pop_raw.get("density_dependence", "posthoc_cap")),
            reproduction_age=int(pop_raw.get("reproduction_age", 1)),
            reproduction_stages=pop_raw.get("reproduction_stages"),
            male_birth_prop=float(pop_raw.get("male_birth_prop", 0.5)),
        )

    metapop: MetapopulationConfig | None = None
    if model_raw.get("metapopulation") is not None:
        meta_raw = model_raw.get("metapopulation", {})
        if not isinstance(meta_raw, dict):
            raise ConfigError("model.metapopulation: expected a mapping")
        _require_keys(
            meta_raw,
            {"patches", "dispersal", "env_correlation", "regional_catastrophes"},
            context="model.metapopulation",
        )

        patches_raw = meta_raw.get("patches", [])
        if not isinstance(patches_raw, list):
            raise ConfigError("model.metapopulation.patches: expected a list")
        patches: list[PatchConfig] = []
        for i, p_raw in enumerate(patches_raw):
            if not isinstance(p_raw, dict):
                raise ConfigError(f"model.metapopulation.patches[{i}]: expected a mapping")
            _require_keys(
                p_raw,
                {"name", "population", "enabled", "habitat"},
                context=f"model.metapopulation.patches[{i}]",
            )
            pop2_raw = p_raw.get("population", {})
            if not isinstance(pop2_raw, dict):
                raise ConfigError(
                    f"model.metapopulation.patches[{i}].population: expected a mapping"
                )
            _require_keys(
                pop2_raw,
                {
                    "initial_females",
                    "initial_males",
                    "carrying_capacity",
                    "density_dependence",
                    "reproduction_age",
                    "reproduction_stages",
                    "male_birth_prop",
                },
                context=f"model.metapopulation.patches[{i}].population",
            )
            pop2 = PopulationConfig(
                initial_females=_as_list_ints(
                    pop2_raw.get("initial_females", []),
                    context=f"model.metapopulation.patches[{i}].population.initial_females",
                ),
                initial_males=_as_list_ints(
                    pop2_raw.get("initial_males", []),
                    context=f"model.metapopulation.patches[{i}].population.initial_males",
                ),
                carrying_capacity=pop2_raw.get("carrying_capacity"),
                density_dependence=str(pop2_raw.get("density_dependence", "posthoc_cap")),
                reproduction_age=int(pop2_raw.get("reproduction_age", 1)),
                reproduction_stages=pop2_raw.get("reproduction_stages"),
                male_birth_prop=float(pop2_raw.get("male_birth_prop", 0.5)),
            )
            habitat_raw = p_raw.get("habitat", {})
            if habitat_raw is None:
                habitat_raw = {}
            if not isinstance(habitat_raw, dict):
                raise ConfigError(f"model.metapopulation.patches[{i}].habitat: expected a mapping")
            _require_keys(
                habitat_raw,
                {"updates"},
                context=f"model.metapopulation.patches[{i}].habitat",
            )
            updates_raw = habitat_raw.get("updates", [])
            if updates_raw is None:
                updates_raw = []
            if not isinstance(updates_raw, list):
                raise ConfigError(
                    f"model.metapopulation.patches[{i}].habitat.updates: expected a list"
                )
            updates: list[HabitatUpdateConfig] = []
            for k, u_raw in enumerate(updates_raw):
                if not isinstance(u_raw, dict):
                    raise ConfigError(
                        f"model.metapopulation.patches[{i}].habitat.updates[{k}]: expected a "
                        "mapping"
                    )
                _require_keys(
                    u_raw,
                    {"generation", "carrying_capacity", "enabled"},
                    context=f"model.metapopulation.patches[{i}].habitat.updates[{k}]",
                )
                cap_raw = u_raw.get("carrying_capacity")
                cap_val: int | None
                if cap_raw is None:
                    cap_val = None
                else:
                    try:
                        cap_val = int(cap_raw)
                    except (TypeError, ValueError) as exc:  # pragma: no cover
                        base_ctx = f"model.metapopulation.patches[{i}].habitat.updates[{k}]"
                        ctx = f"{base_ctx}.carrying_capacity"
                        raise ConfigError(f"{ctx}: expected int or null") from exc

                enabled_raw = u_raw.get("enabled")
                enabled_val = None if enabled_raw is None else bool(enabled_raw)

                updates.append(
                    HabitatUpdateConfig(
                        generation=int(u_raw.get("generation", 0)),
                        carrying_capacity=cap_val,
                        enabled=enabled_val,
                    )
                )
            habitat = HabitatDynamicsConfig(updates=updates)
            patches.append(
                PatchConfig(
                    name=str(p_raw.get("name", "")),
                    population=pop2,
                    enabled=bool(p_raw.get("enabled", True)),
                    habitat=habitat,
                )
            )

        disp_raw = meta_raw.get("dispersal", {})
        if not isinstance(disp_raw, dict):
            raise ConfigError("model.metapopulation.dispersal: expected a mapping")
        _require_keys(
            disp_raw,
            {"emigration_rate_by_class", "destination_matrix"},
            context="model.metapopulation.dispersal",
        )
        dispersal = DispersalConfig(
            emigration_rate_by_class=_as_list_floats(
                disp_raw.get("emigration_rate_by_class", []),
                context="model.metapopulation.dispersal.emigration_rate_by_class",
            ),
            destination_matrix=_as_matrix_floats(
                disp_raw.get("destination_matrix", []),
                context="model.metapopulation.dispersal.destination_matrix",
            ),
        )
        regional_raw = meta_raw.get("regional_catastrophes", [])
        if regional_raw is None:
            regional_raw = []
        if not isinstance(regional_raw, list):
            raise ConfigError("model.metapopulation.regional_catastrophes: expected a list")
        regional: list[RegionalCatastropheConfig] = []
        for j, rc_raw in enumerate(regional_raw):
            if not isinstance(rc_raw, dict):
                raise ConfigError(
                    f"model.metapopulation.regional_catastrophes[{j}]: expected a mapping"
                )
            _require_keys(
                rc_raw,
                {"name", "patches", "probability", "mortality_rate"},
                context=f"model.metapopulation.regional_catastrophes[{j}]",
            )
            regional.append(
                RegionalCatastropheConfig(
                    name=str(rc_raw.get("name", "")),
                    patches=_as_list_strs(
                        rc_raw.get("patches", []),
                        context=f"model.metapopulation.regional_catastrophes[{j}].patches",
                    ),
                    probability=float(rc_raw.get("probability", 0.0)),
                    mortality_rate=float(rc_raw.get("mortality_rate", 0.0)),
                )
            )

        metapop = MetapopulationConfig(
            patches=patches,
            dispersal=dispersal,
            env_correlation=float(meta_raw.get("env_correlation", 0.0)),
            regional_catastrophes=regional,
        )

    actions_raw = model_raw.get("actions", [])
    if actions_raw is None:
        actions_raw = []
    if not isinstance(actions_raw, list):
        raise ConfigError("model.actions: expected a list")
    actions: list[ActionConfig] = []
    for i, a_raw in enumerate(actions_raw):
        if not isinstance(a_raw, dict):
            raise ConfigError(f"model.actions[{i}]: expected a mapping")
        kind = str(a_raw.get("kind", "")).strip()
        if kind == "":
            raise ConfigError(f"model.actions[{i}].kind: must be non-empty")
        action_id = str(a_raw.get("id", f"{kind}_{i + 1}"))

        trigger_raw = a_raw.get("trigger")
        trigger = None
        if trigger_raw is not None:
            if not isinstance(trigger_raw, dict):
                raise ConfigError(f"model.actions[{i}].trigger: expected a mapping")
            _require_keys(
                trigger_raw,
                {"metric", "op", "value", "patch"},
                context=f"model.actions[{i}].trigger",
            )
            trigger = ActionTriggerConfig(
                metric=str(trigger_raw.get("metric", "")),
                op=str(trigger_raw.get("op", "")),
                value=float(trigger_raw.get("value", 0.0)),
                patch=trigger_raw.get("patch"),
            )

        max_applications = int(a_raw.get("max_applications", 1))
        at_time_step = a_raw.get("at_time_step")
        at_val: int | None = None if at_time_step is None else int(at_time_step)

        if kind == "harvest":
            _require_keys(
                a_raw,
                {
                    "kind",
                    "id",
                    "at_time_step",
                    "trigger",
                    "max_applications",
                    "patches",
                    "sex",
                    "classes",
                    "mode",
                    "quota",
                    "proportion",
                },
                context=f"model.actions[{i}]",
            )
            patches_val = a_raw.get("patches")
            patches_filter = (
                None
                if patches_val is None
                else _as_list_strs(patches_val, context=f"model.actions[{i}].patches")
            )
            classes_val = a_raw.get("classes")
            classes_list = (
                None
                if classes_val is None
                else _as_list_ints(classes_val, context=f"model.actions[{i}].classes")
            )
            actions.append(
                HarvestActionConfig(
                    kind=kind,
                    id=action_id,
                    at_time_step=at_val,
                    trigger=trigger,
                    max_applications=max_applications,
                    patches=patches_filter,
                    sex=str(a_raw.get("sex", "both")),
                    classes=classes_list,
                    mode=str(a_raw.get("mode", "proportional")),
                    quota=a_raw.get("quota"),
                    proportion=a_raw.get("proportion"),
                )
            )
            continue

        if kind == "supplementation":
            _require_keys(
                a_raw,
                {
                    "kind",
                    "id",
                    "at_time_step",
                    "trigger",
                    "max_applications",
                    "patches",
                    "female_by_class",
                    "male_by_class",
                },
                context=f"model.actions[{i}]",
            )
            patches_val = a_raw.get("patches")
            patches_filter = (
                None
                if patches_val is None
                else _as_list_strs(patches_val, context=f"model.actions[{i}].patches")
            )
            f_raw = a_raw.get("female_by_class")
            m_raw = a_raw.get("male_by_class")
            f_by = (
                None
                if f_raw is None
                else _as_list_ints(f_raw, context=f"model.actions[{i}].female_by_class")
            )
            m_by = (
                None
                if m_raw is None
                else _as_list_ints(m_raw, context=f"model.actions[{i}].male_by_class")
            )
            actions.append(
                SupplementationActionConfig(
                    kind=kind,
                    id=action_id,
                    at_time_step=at_val,
                    trigger=trigger,
                    max_applications=max_applications,
                    patches=patches_filter,
                    female_by_class=f_by,
                    male_by_class=m_by,
                )
            )
            continue

        if kind == "translocation":
            _require_keys(
                a_raw,
                {
                    "kind",
                    "id",
                    "at_time_step",
                    "trigger",
                    "max_applications",
                    "moves",
                },
                context=f"model.actions[{i}]",
            )
            moves_raw = a_raw.get("moves", [])
            if not isinstance(moves_raw, list):
                raise ConfigError(f"model.actions[{i}].moves: expected a list")
            moves: list[TranslocationMoveConfig] = []
            for j, m_raw in enumerate(moves_raw):
                if not isinstance(m_raw, dict):
                    raise ConfigError(f"model.actions[{i}].moves[{j}]: expected a mapping")
                _require_keys(
                    m_raw,
                    {"from_patch", "to_patch", "female_by_class", "male_by_class", "strict"},
                    context=f"model.actions[{i}].moves[{j}]",
                )
                f_raw = m_raw.get("female_by_class")
                m2_raw = m_raw.get("male_by_class")
                f_by = (
                    None
                    if f_raw is None
                    else _as_list_ints(
                        f_raw, context=f"model.actions[{i}].moves[{j}].female_by_class"
                    )
                )
                m_by = (
                    None
                    if m2_raw is None
                    else _as_list_ints(
                        m2_raw, context=f"model.actions[{i}].moves[{j}].male_by_class"
                    )
                )
                moves.append(
                    TranslocationMoveConfig(
                        from_patch=m_raw.get("from_patch"),
                        to_patch=str(m_raw.get("to_patch", "")),
                        female_by_class=f_by,
                        male_by_class=m_by,
                        strict=bool(m_raw.get("strict", False)),
                    )
                )
            actions.append(
                TranslocationActionConfig(
                    kind=kind,
                    id=action_id,
                    at_time_step=at_val,
                    trigger=trigger,
                    max_applications=max_applications,
                    moves=moves,
                )
            )
            continue

        raise ConfigError(f"model.actions[{i}].kind: unsupported action kind: {kind!r}")

    cat_raw = model_raw.get("catastrophe", {})
    if not isinstance(cat_raw, dict):
        raise ConfigError("model.catastrophe: expected a mapping")
    _require_keys(cat_raw, {"probability", "mortality_rate"}, context="model.catastrophe")
    cat = CatastropheConfig(
        probability=float(cat_raw.get("probability", 0.0)),
        mortality_rate=float(cat_raw.get("mortality_rate", 0.0)),
    )

    outputs_raw = data.get("outputs", {})
    if not isinstance(outputs_raw, dict):
        raise ConfigError("outputs: expected a mapping")
    _require_keys(outputs_raw, {"make_plots"}, context="outputs")
    outputs = OutputsConfig(make_plots=bool(outputs_raw.get("make_plots", True)))

    uncertainty_raw = data.get("uncertainty", {})
    if not isinstance(uncertainty_raw, dict):
        raise ConfigError("uncertainty: expected a mapping")
    _require_keys(
        uncertainty_raw,
        {"enabled", "survival_multiplier", "fertility_multiplier", "carrying_capacity_multiplier"},
        context="uncertainty",
    )
    uncertainty = ParameterUncertaintyConfig(
        enabled=bool(uncertainty_raw.get("enabled", False)),
        survival_multiplier=_parse_multiplier_distribution(
            uncertainty_raw.get("survival_multiplier", {}),
            context="uncertainty.survival_multiplier",
        ),
        fertility_multiplier=_parse_multiplier_distribution(
            uncertainty_raw.get("fertility_multiplier", {}),
            context="uncertainty.fertility_multiplier",
        ),
        carrying_capacity_multiplier=_parse_multiplier_distribution(
            uncertainty_raw.get("carrying_capacity_multiplier", {}),
            context="uncertainty.carrying_capacity_multiplier",
        ),
    )

    cfg = PVAConfig(
        schema_version=CURRENT_SCHEMA_VERSION,
        simulation=sim,
        model=ModelConfig(
            vital_rates=vital,
            population=pop,
            metapopulation=metapop,
            structure=structure,
            catastrophe=cat,
            actions=actions,
        ),
        outputs=outputs,
        uncertainty=uncertainty,
    )
    cfg.validate()
    return cfg


def load_config(path: str | Path) -> PVAConfig:
    p = Path(path)
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except OSError as exc:
        raise ConfigError(f"Could not read config file: {p}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Config root must be a mapping")
    cfg = from_dict(raw)
    cfg.validate()
    return cfg


def write_yaml(config: PVAConfig, path: str | Path) -> None:
    Path(path).write_text(config.normalized_yaml(), encoding="utf-8")
