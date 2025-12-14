from __future__ import annotations

import dataclasses
import json
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


CURRENT_SCHEMA_VERSION = 2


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


@dataclass(frozen=True, slots=True)
class VitalRatesConfig:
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


@dataclass(frozen=True, slots=True)
class PopulationConfig:
    initial_females: list[int]
    initial_males: list[int]
    carrying_capacity: int | None = None
    density_dependence: str = "posthoc_cap"
    reproduction_age: int = 1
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
class ModelConfig:
    vital_rates: VitalRatesConfig
    population: PopulationConfig
    catastrophe: CatastropheConfig = dataclasses.field(default_factory=CatastropheConfig)

    def validate(self) -> None:
        self.vital_rates.validate()
        self.catastrophe.validate()
        self.population.validate(age_classes=len(self.vital_rates.female_survival))


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    time_steps: int = 100
    replicates: int = 100
    q_threshold: int = 50
    demo_noise: bool = True
    env_noise: bool = True
    seed: int | None = None

    def validate(self) -> None:
        _require(self.time_steps >= 0, "simulation: time_steps must be >= 0")
        _require(self.replicates > 0, "simulation: replicates must be > 0")
        _require(self.q_threshold >= 0, "simulation: q_threshold must be >= 0")
        if self.seed is not None:
            _require(0 <= self.seed <= 2**32 - 1, "simulation: seed must fit in uint32")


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
            cap = self.model.population.carrying_capacity
            dist = self.uncertainty.carrying_capacity_multiplier.dist
            value = float(self.uncertainty.carrying_capacity_multiplier.value)
            if cap is None and (dist != "fixed" or value != 1.0):
                raise ConfigError(
                    "uncertainty.carrying_capacity_multiplier is set, but "
                    "model.population.carrying_capacity is null"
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
        return {
            "schema_version": int(self.schema_version),
            "simulation": dataclasses.asdict(self.simulation),
            "model": {
                "vital_rates": dataclasses.asdict(self.model.vital_rates),
                "population": dataclasses.asdict(self.model.population),
                "catastrophe": dataclasses.asdict(self.model.catastrophe),
            },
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
    vital = VitalRatesConfig(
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
    sim = SimulationConfig(time_steps=100, replicates=100, q_threshold=50, seed=12345)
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

    vital = VitalRatesConfig(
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
        q_threshold=int(data.get("q_threshold", 50)),
        demo_noise=not bool(data.get("no_demo_noise", False)),
        env_noise=not bool(data.get("no_env_noise", False)),
        seed=data.get("seed"),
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
    - If missing, assume the current schema *unless* we detect legacy v1 uncertainty keys.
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
    return CURRENT_SCHEMA_VERSION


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

    if schema_version == 1 and CURRENT_SCHEMA_VERSION == 2:
        data = _migrate_v1_to_v2(data)
        schema_version = 2

    sim_raw = data.get("simulation", {})
    if not isinstance(sim_raw, dict):
        raise ConfigError("simulation: expected a mapping")
    _require_keys(
        sim_raw,
        {"time_steps", "replicates", "q_threshold", "demo_noise", "env_noise", "seed"},
        context="simulation",
    )
    sim = SimulationConfig(
        time_steps=int(sim_raw.get("time_steps", 100)),
        replicates=int(sim_raw.get("replicates", 100)),
        q_threshold=int(sim_raw.get("q_threshold", 50)),
        demo_noise=bool(sim_raw.get("demo_noise", True)),
        env_noise=bool(sim_raw.get("env_noise", True)),
        seed=sim_raw.get("seed"),
    )

    model_raw = data.get("model", {})
    if not isinstance(model_raw, dict):
        raise ConfigError("model: expected a mapping")
    _require_keys(model_raw, {"vital_rates", "population", "catastrophe"}, context="model")

    vital_raw = model_raw.get("vital_rates", {})
    if not isinstance(vital_raw, dict):
        raise ConfigError("model.vital_rates: expected a mapping")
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
    vital = VitalRatesConfig(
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
        male_birth_prop=float(pop_raw.get("male_birth_prop", 0.5)),
    )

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
        model=ModelConfig(vital_rates=vital, population=pop, catastrophe=cat),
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
