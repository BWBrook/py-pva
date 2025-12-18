from __future__ import annotations

from pathlib import Path

import pytest

from pypva.api import ConfigError, load_config, validate_config
from pypva.config import CURRENT_SCHEMA_VERSION


@pytest.mark.parametrize(
    "path",
    sorted(
        [
            *[
                p
                for p in (Path(__file__).resolve().parents[1] / "examples").glob("*.yaml")
                if p.name not in {"life_table_toy.yaml"}
            ],
            *list((Path(__file__).resolve().parents[1] / "examples" / "cookbook").glob("*.yaml")),
            *list((Path(__file__).resolve().parents[1] / "examples" / "teaching").glob("*.yaml")),
        ]
    ),
)
def test_example_configs_load_and_validate(path: Path) -> None:
    """Keep the example library from silently drifting out of sync with schema/validation."""
    try:
        cfg = load_config(path)
    except ConfigError as exc:
        raise AssertionError(f"Failed to load example config {path.name}: {exc}") from exc

    validate_config(cfg)
    assert cfg.schema_version == CURRENT_SCHEMA_VERSION
