from __future__ import annotations

from pathlib import Path

import yaml

from pypva._config_migrations import migrate_config_dict
from pypva.config import CURRENT_SCHEMA_VERSION, MIN_SUPPORTED_SCHEMA_VERSION


def test_migration_adapter_infers_and_migrates_schema_v6_fixture() -> None:
    fixture = Path(__file__).parent / "fixtures" / "configs" / "schema_v6.yaml"
    raw = yaml.safe_load(fixture.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)

    migrated = migrate_config_dict(
        raw,
        current_schema_version=CURRENT_SCHEMA_VERSION,
        minimum_schema_version=MIN_SUPPORTED_SCHEMA_VERSION,
    )

    assert migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    assert migrated["simulation"]["quasi_extinction"]["total"] == 7
    assert "q_threshold" not in migrated["simulation"]
