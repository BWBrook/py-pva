from __future__ import annotations

from typing import Any

from pypva.plugins import CatastropheEffect


def extra_mortality(
    *,
    params: dict[str, Any],
    base_effect: CatastropheEffect,
    **kwargs,
) -> CatastropheEffect:
    # Minimal example catastrophe plugin.
    #
    # Adds `extra` mortality to the configured `mortality_rate`.
    extra = float(params.get("extra", 0.0))
    m = float(base_effect.mortality_rate) + extra
    m = max(0.0, min(1.0, m))
    return CatastropheEffect(
        survival_multiplier=float(base_effect.survival_multiplier),
        fertility_multiplier=float(base_effect.fertility_multiplier),
        carrying_capacity_multiplier=float(base_effect.carrying_capacity_multiplier),
        mortality_rate=m,
    )
