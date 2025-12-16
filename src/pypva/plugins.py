"""Plugin/extension points for py-pva.

Security stance (important):
  Plugins are **arbitrary code execution**. Installing a plugin package and enabling
  it is equivalent to running that package's Python code. Offline-first does not
  imply safe.

This module provides a minimal registry + entry-point loader for extension points.
The initial supported category is density-dependence multipliers.
"""

from __future__ import annotations

import importlib.metadata
import math
from collections.abc import Callable
from typing import Any


class PluginError(RuntimeError):
    """Raised when plugin discovery or loading fails."""


# Entry point group used for density-dependence multiplier functions.
#
# Plugins should expose callables with signature:
#   fn(ratio: float, alpha: float, theta: float) -> float
# and return a multiplier in [0, 1].
DENSITY_MULTIPLIER_ENTRYPOINT_GROUP = "pypva.density_multipliers"


DensityMultiplierFn = Callable[..., float]

_density_multipliers: dict[str, DensityMultiplierFn] = {}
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

        register_density_multiplier(ep.name, obj, overwrite=False)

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


def _reset_for_tests() -> None:  # pragma: no cover
    _density_multipliers.clear()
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
