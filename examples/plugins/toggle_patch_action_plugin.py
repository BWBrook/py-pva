from __future__ import annotations

from typing import Any


def toggle_patch_enabled(*, params: dict[str, Any], pops, enabled, patch_index, **kwargs):
    """Example management action plugin: toggle a patch enabled/disabled.

    This is an illustrative plugin for the `pypva.management_actions` entry-point group.

    Parameters (in `params`)
    -----------------------
    patch: str
        Patch name to toggle (metapopulation configs only).
    enabled: bool
        Desired enabled state.
    """
    patch = str(params.get("patch", "")).strip()
    if patch == "":
        raise ValueError("toggle_patch_enabled: params.patch must be non-empty")
    desired = bool(params.get("enabled", True))

    if pops is None or enabled is None or patch_index is None:
        raise ValueError("toggle_patch_enabled: requires metapopulation context")
    if patch not in patch_index:
        raise ValueError(f"toggle_patch_enabled: unknown patch: {patch}")

    idx = int(patch_index[patch])
    enabled[idx] = desired
    if not desired:
        # Convention used by py-pva: disabled patches have zero individuals.
        pops[idx].female[:] = 0
        pops[idx].male[:] = 0

    return [{"patch": patch, "note": f"toggle_patch_enabled enabled={desired}"}]
