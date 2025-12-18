"""Plugin/extension points for py-pva.

Security stance (important):
  Plugins are **arbitrary code execution**. Installing a plugin package and enabling
  it is equivalent to running that package's Python code. Offline-first does not
  imply safe.

This module provides a minimal registry + entry-point loader for extension points.
The initial supported category was density-dependence multipliers; the plugin surface
now also supports management actions and catastrophe types.
"""

from __future__ import annotations

import importlib.metadata
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


class PluginError(RuntimeError):
    """Raised when plugin discovery or loading fails."""


# Entry point group used for density-dependence multiplier functions.
#
# Plugins should expose callables with signature:
#   fn(ratio: float, alpha: float, theta: float) -> float
# and return a multiplier in [0, 1].
DENSITY_MULTIPLIER_ENTRYPOINT_GROUP = "pypva.density_multipliers"

# Entry point group used for management action plugins.
#
# Plugins should expose callables that mutate the simulation state *in place*.
MANAGEMENT_ACTION_ENTRYPOINT_GROUP = "pypva.management_actions"

# Entry point group used for catastrophe-type plugins.
#
# Plugins should expose callables that return a `CatastropheEffect` sampled/determined
# at event start time (using only the provided RNG, if any randomness is required).
CATASTROPHE_TYPE_ENTRYPOINT_GROUP = "pypva.catastrophe_types"


DensityMultiplierFn = Callable[..., float]
ManagementActionFn = Callable[..., list[dict[str, Any]]]
CatastropheTypeFn = Callable[..., "CatastropheEffect"]

_density_multipliers: dict[str, DensityMultiplierFn] = {}
_management_actions: dict[str, ManagementActionFn] = {}
_catastrophe_types: dict[str, CatastropheTypeFn] = {}
_loaded_groups: set[str] = set()


def _entry_points() -> importlib.metadata.EntryPoints:
    # Small indirection for tests to monkeypatch.
    return importlib.metadata.entry_points()


def _load_entry_points_once(*, group: str) -> None:
    if group in _loaded_groups:
        return

    eps = _entry_points()
    selected = eps.select(group=group)
    for ep in selected:
        try:
            obj = ep.load()
        except Exception as exc:  # pragma: no cover
            raise PluginError(
                f"Failed to load entry point {ep.name!r} from {group!r}: {exc}"
            ) from exc

        if not callable(obj):
            raise PluginError(
                f"Entry point {ep.name!r} from {group!r} is not callable (got {type(obj).__name__})"
            )

        if group == DENSITY_MULTIPLIER_ENTRYPOINT_GROUP:
            register_density_multiplier(ep.name, obj, overwrite=False)
        elif group == MANAGEMENT_ACTION_ENTRYPOINT_GROUP:
            register_management_action(ep.name, obj, overwrite=False)
        elif group == CATASTROPHE_TYPE_ENTRYPOINT_GROUP:
            register_catastrophe_type(ep.name, obj, overwrite=False)
        else:  # pragma: no cover
            raise PluginError(f"Unsupported plugin entry-point group: {group!r}")

    _loaded_groups.add(group)


def register_density_multiplier(
    name: str, fn: DensityMultiplierFn, *, overwrite: bool = False
) -> None:
    """Register a density-dependence multiplier function.

    Parameters
    ----------
    name:
        The identifier users will put in `model.population.density_dependence.kind`.
    fn:
        Callable with signature `fn(ratio, alpha, theta) -> multiplier` where:
          - `ratio` is `N/K` (clipped to >=0),
          - `alpha` and `theta` are parameters from the config,
          - return value must be a finite float in [0, 1].
    overwrite:
        If False (default), re-registering an existing name raises `PluginError`.
    """

    if str(name).strip() == "":
        raise PluginError("Density multiplier name must be non-empty")
    if not callable(fn):
        raise PluginError(f"Density multiplier must be callable (got {type(fn).__name__})")

    if not overwrite and name in _density_multipliers:
        raise PluginError(f"Density multiplier already registered: {name!r}")

    _density_multipliers[str(name)] = fn


def list_density_multipliers() -> list[str]:
    """List known density multiplier functions (built-ins are separate)."""

    _load_entry_points_once(group=DENSITY_MULTIPLIER_ENTRYPOINT_GROUP)
    return sorted(_density_multipliers)


def get_density_multiplier(name: str) -> DensityMultiplierFn | None:
    """Return a registered density multiplier, loading entry points on demand."""

    _load_entry_points_once(group=DENSITY_MULTIPLIER_ENTRYPOINT_GROUP)
    return _density_multipliers.get(str(name))


def register_management_action(
    name: str, fn: ManagementActionFn, *, overwrite: bool = False
) -> None:
    """Register a management action plugin.

    Parameters
    ----------
    name:
        The identifier users will put in `model.actions[].kind`.
    fn:
        Callable that applies the action in-place and returns a list of event-log dicts.
        See `docs/plugins.md` for the expected interface contract.
    overwrite:
        If False (default), re-registering an existing name raises `PluginError`.
    """

    if str(name).strip() == "":
        raise PluginError("Management action name must be non-empty")
    if not callable(fn):
        raise PluginError(f"Management action must be callable (got {type(fn).__name__})")
    if not overwrite and name in _management_actions:
        raise PluginError(f"Management action already registered: {name!r}")
    _management_actions[str(name)] = fn


def list_management_actions() -> list[str]:
    """List known management action plugins (built-ins are separate)."""

    _load_entry_points_once(group=MANAGEMENT_ACTION_ENTRYPOINT_GROUP)
    return sorted(_management_actions)


def get_management_action(name: str) -> ManagementActionFn | None:
    """Return a registered management action plugin, loading entry points on demand."""

    _load_entry_points_once(group=MANAGEMENT_ACTION_ENTRYPOINT_GROUP)
    return _management_actions.get(str(name))


@dataclass(frozen=True, slots=True)
class CatastropheEffect:
    """Per-step catastrophe effect (multipliers + additive mortality)."""

    survival_multiplier: float = 1.0
    fertility_multiplier: float = 1.0
    carrying_capacity_multiplier: float = 1.0
    mortality_rate: float = 0.0


def register_catastrophe_type(name: str, fn: CatastropheTypeFn, *, overwrite: bool = False) -> None:
    """Register a catastrophe-type plugin.

    Parameters
    ----------
    name:
        The identifier users will put in `model.catastrophe.events[].kind`.
    fn:
        Callable that returns a `CatastropheEffect` describing the event's effects.
        See `docs/plugins.md` for the expected interface contract.
    overwrite:
        If False (default), re-registering an existing name raises `PluginError`.
    """

    if str(name).strip() == "":
        raise PluginError("Catastrophe type name must be non-empty")
    if not callable(fn):
        raise PluginError(f"Catastrophe type must be callable (got {type(fn).__name__})")
    if not overwrite and name in _catastrophe_types:
        raise PluginError(f"Catastrophe type already registered: {name!r}")
    _catastrophe_types[str(name)] = fn


def list_catastrophe_types() -> list[str]:
    """List known catastrophe-type plugins (built-ins are separate)."""

    _load_entry_points_once(group=CATASTROPHE_TYPE_ENTRYPOINT_GROUP)
    return sorted(_catastrophe_types)


def get_catastrophe_type(name: str) -> CatastropheTypeFn | None:
    """Return a registered catastrophe type, loading entry points on demand."""

    _load_entry_points_once(group=CATASTROPHE_TYPE_ENTRYPOINT_GROUP)
    return _catastrophe_types.get(str(name))


def _reset_for_tests() -> None:  # pragma: no cover
    _density_multipliers.clear()
    _management_actions.clear()
    _catastrophe_types.clear()
    _loaded_groups.clear()


def _validate_multiplier(value: Any, *, context: str) -> float:
    try:
        m = float(value)
    except (TypeError, ValueError) as exc:  # pragma: no cover
        raise PluginError(f"{context}: multiplier must be a number") from exc
    if not math.isfinite(m):
        raise PluginError(f"{context}: multiplier must be finite")
    if not (0.0 <= m <= 1.0):
        raise PluginError(f"{context}: multiplier must be in [0, 1] (got {m})")
    return m


def _validate_non_negative_float(value: Any, *, context: str) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError) as exc:  # pragma: no cover
        raise PluginError(f"{context}: expected a number") from exc
    if not math.isfinite(v):
        raise PluginError(f"{context}: must be finite")
    if v < 0.0:
        raise PluginError(f"{context}: must be >= 0 (got {v})")
    return v


def _validate_positive_float(value: Any, *, context: str) -> float:
    v = _validate_non_negative_float(value, context=context)
    if v <= 0.0:
        raise PluginError(f"{context}: must be > 0 (got {v})")
    return v


def _validate_probability(value: Any, *, context: str) -> float:
    v = _validate_non_negative_float(value, context=context)
    if not (0.0 <= v <= 1.0):
        raise PluginError(f"{context}: must be in [0, 1] (got {v})")
    return v
