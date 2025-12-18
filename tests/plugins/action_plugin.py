from __future__ import annotations

from typing import Any


def toggle_patch_enabled(*, params: dict[str, Any], pops, enabled, patch_index, **kwargs):
    # Minimal example management-action plugin.
    #
    # This plugin toggles a metapopulation patch enabled/disabled state and (when disabling)
    # zeros the patch counts.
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
        pops[idx].female[:] = 0
        pops[idx].male[:] = 0

    return [
        {
            "patch": patch,
            "note": f"toggle_patch_enabled enabled={desired}",
        }
    ]
