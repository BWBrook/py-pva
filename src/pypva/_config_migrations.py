"""Frozen adapter for historical configuration schemas.

The current schema parser lives in :mod:`pypva._config_impl`.  This module is
deliberately limited to inferring and migrating pre-current configuration
dicts; it is not part of the public API and should only grow through an
explicit compatibility decision.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


def _require_keys(dct: dict[str, Any], allowed: set[str], context: str) -> None:
    unknown = set(dct) - allowed
    if unknown:
        unknown_str = ", ".join(sorted(unknown))
        allowed_str = ", ".join(sorted(allowed))
        raise ConfigError(f"{context}: unknown keys: {unknown_str}. Allowed keys: {allowed_str}")


def from_legacy_dict(data: dict[str, Any]) -> Any:
    """Build the current config object from the pre-schema flat dictionary.

    The dataclass definitions remain in ``_config_impl``.  They are imported
    lazily so this adapter can be imported by the canonical parser without an
    import cycle; the call occurs only after that module has initialized.
    """
    from ._config_impl import (
        AgeVitalRatesConfig,
        CatastropheConfig,
        CatastropheEventConfig,
        DurationDistributionConfig,
        ModelConfig,
        OutputsConfig,
        PopulationConfig,
        PVAConfig,
        QuasiExtinctionConfig,
        SimulationConfig,
        _as_list_floats,
        _as_list_ints,
    )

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
    legacy_prob = float(data.get("catastrophe_prob", 0.0))
    legacy_mort = float(data.get("catastrophe_mort", 0.0))
    events: list[Any] = []
    if legacy_prob > 0.0 or legacy_mort > 0.0:
        events.append(
            CatastropheEventConfig(
                id="legacy_catastrophe",
                probability=legacy_prob,
                duration=DurationDistributionConfig(dist="fixed", value=1),
                scope="global",
                mortality_rate=legacy_mort,
            )
        )
    cat = CatastropheConfig(events=events)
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
    """Infer a historical schema version when ``schema_version`` is missing."""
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
        # v7 introduced quasi-extinction struct + time-step labelling.
        return 7
    if isinstance(sim_raw, dict) and "q_threshold" in sim_raw:
        # Pre-v7 configs used a flat `q_threshold` field. Even if users have added newer sections
        # (e.g., genetics) without `schema_version`, treat this as v6 so we can migrate forward.
        return 6

    model_raw = data.get("model")
    if isinstance(model_raw, dict):
        # v9 introduced `model.genetics`.
        if "genetics" in model_raw:
            return 9

        # v8 introduced `model.trends`, `model.catastrophe.events`, and more structured
        # model components. Treat presence of any v8-only keys as v8.
        if "trends" in model_raw:
            return 8
        cat_raw = model_raw.get("catastrophe")
        if isinstance(cat_raw, dict) and "events" in cat_raw:
            return 8
        pop_raw = model_raw.get("population")
        if isinstance(pop_raw, dict) and ("density_dependence" in pop_raw or "allee" in pop_raw):
            dd = pop_raw.get("density_dependence")
            allee = pop_raw.get("allee")
            if isinstance(dd, dict) or isinstance(allee, dict):
                return 8
        vital_raw = model_raw.get("vital_rates")
        if isinstance(vital_raw, dict) and "env_correlation" in vital_raw:
            return 8

        # v7 introduced management actions.
        if "actions" in model_raw:
            return 7

    # Default to the most recent pre-actions schema so configs without `schema_version`
    # get migrated forward rather than treated as already-upgraded.
    return 6


def _migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v1 -> v2."""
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
    """Migrate schema v2 -> v3."""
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
    """Migrate schema v3 -> v4."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 4
    return out


def _migrate_v4_to_v5(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v4 -> v5."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 5
    return out


def _migrate_v5_to_v6(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v5 -> v6."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 6
    return out


def _migrate_v6_to_v7(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v6 -> v7."""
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


def _migrate_v7_to_v8(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v7 -> v8."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 8

    model = out.get("model", {})
    if model is None:
        model = {}
    if not isinstance(model, dict):
        raise ConfigError("model: expected a mapping")
    model = dict(model)

    meta = model.get("metapopulation")
    if isinstance(meta, dict) and "regional_catastrophes" in meta:
        regional_raw = meta.get("regional_catastrophes", [])
        if regional_raw is None:
            regional_raw = []
        if not isinstance(regional_raw, list):
            raise ConfigError("model.metapopulation.regional_catastrophes: expected a list")

        cat = model.get("catastrophe", {})
        if cat is None:
            cat = {}
        if not isinstance(cat, dict):
            raise ConfigError("model.catastrophe: expected a mapping")
        cat = dict(cat)

        events_raw = cat.get("events", [])
        if events_raw is None:
            events_raw = []
        if not isinstance(events_raw, list):
            raise ConfigError("model.catastrophe.events: expected a list")
        events = list(events_raw)

        existing_ids = {str(e.get("id")) for e in events if isinstance(e, dict)}
        for i, rc_raw in enumerate(regional_raw):
            if not isinstance(rc_raw, dict):
                raise ConfigError(
                    f"model.metapopulation.regional_catastrophes[{i}]: expected a mapping"
                )
            name = str(rc_raw.get("name", f"region_{i + 1}")).strip() or f"region_{i + 1}"
            base_id = f"regional_{name}"
            event_id = base_id
            suffix = 2
            while event_id in existing_ids:
                event_id = f"{base_id}_{suffix}"
                suffix += 1
            existing_ids.add(event_id)

            events.append(
                {
                    "id": event_id,
                    "probability": float(rc_raw.get("probability", 0.0)),
                    "duration": {"dist": "fixed", "value": 1},
                    "scope": "regional",
                    "patches": rc_raw.get("patches", []),
                    "survival_multiplier": 1.0,
                    "fertility_multiplier": 1.0,
                    "carrying_capacity_multiplier": 1.0,
                    "mortality_rate": float(rc_raw.get("mortality_rate", 0.0)),
                }
            )

        cat["events"] = events
        model["catastrophe"] = cat

        meta2 = dict(meta)
        meta2.pop("regional_catastrophes", None)
        model["metapopulation"] = meta2

    out["model"] = model
    return out


def _migrate_v8_to_v9(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v8 -> v9."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 9

    model = out.get("model", {})
    if model is None:
        model = {}
    if not isinstance(model, dict):
        raise ConfigError("model: expected a mapping")
    model = dict(model)
    model.setdefault("genetics", {})
    out["model"] = model

    return out


def _migrate_v9_to_v10(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v9 -> v10."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 10
    out.setdefault("observation", {})
    return out


def _migrate_v10_to_v11(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v10 -> v11."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 11
    return out


def _migrate_v11_to_v12(data: dict[str, Any]) -> dict[str, Any]:
    """Migrate schema v11 -> v12 (new optional fields only; no semantic change)."""
    out: dict[str, Any] = dict(data)
    out["schema_version"] = 12
    return out


_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    1: _migrate_v1_to_v2,
    2: _migrate_v2_to_v3,
    3: _migrate_v3_to_v4,
    4: _migrate_v4_to_v5,
    5: _migrate_v5_to_v6,
    6: _migrate_v6_to_v7,
    7: _migrate_v7_to_v8,
    8: _migrate_v8_to_v9,
    9: _migrate_v9_to_v10,
    10: _migrate_v10_to_v11,
    11: _migrate_v11_to_v12,
}


def migrate_config_dict(
    data: dict[str, Any],
    *,
    current_schema_version: int,
    minimum_schema_version: int,
) -> dict[str, Any]:
    """Return a migrated copy of a structured config dictionary.

    ``current_schema_version`` and ``minimum_schema_version`` are supplied by
    the canonical parser so this adapter cannot silently define a second
    compatibility window.
    """
    migrated = dict(data)
    schema_version = _infer_schema_version(migrated)
    if schema_version < minimum_schema_version:
        raise ConfigError(
            f"schema_version {schema_version} is older than supported "
            f"({minimum_schema_version}); please migrate with a newer py-pva"
        )
    if schema_version > current_schema_version:
        raise ConfigError(
            f"schema_version {schema_version} is newer than supported "
            f"({current_schema_version}); please upgrade py-pva"
        )

    while schema_version < current_schema_version:
        migrate = _MIGRATIONS.get(schema_version)
        if migrate is None:
            raise ConfigError(f"Unsupported schema migration path from {schema_version}")
        migrated = migrate(migrated)
        schema_version += 1

    return migrated


__all__ = ["ConfigError", "migrate_config_dict"]
