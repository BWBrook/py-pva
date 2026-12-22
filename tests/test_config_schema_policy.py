from __future__ import annotations

import json
from pathlib import Path

import pytest

import pypva


def _fixture_path(name: str) -> Path:
    return Path(__file__).parent / "fixtures" / "configs" / name


@pytest.mark.parametrize(
    "fixture_name",
    [
        "schema_v1.yaml",
        "schema_v2.yaml",
        "schema_v3.yaml",
        "schema_v4.yaml",
        "schema_v5.yaml",
        "schema_v6.yaml",
        "schema_v7.yaml",
        "schema_v8.yaml",
        "schema_v9.yaml",
        "schema_v10.yaml",
        "schema_v11.yaml",
    ],
)
def test_supported_schema_versions_migrate_forward(fixture_name: str) -> None:
    cfg = pypva.load_config(_fixture_path(fixture_name))
    assert cfg.schema_version == pypva.config.CURRENT_SCHEMA_VERSION

    # Sanity: key policy-aligned fields exist after migration.
    assert cfg.simulation.time_step_unit == "years"
    assert float(cfg.simulation.time_step_length or 0.0) > 0.0
    assert int(cfg.simulation.quasi_extinction.total or 0) == 7

    # v1 uncertainty migration creates normal multipliers (even if uncertainty is disabled).
    assert cfg.uncertainty.survival_multiplier.dist == "normal"
    assert cfg.uncertainty.fertility_multiplier.dist == "normal"
    assert cfg.uncertainty.survival_multiplier.sd == pytest.approx(0.12)
    assert cfg.uncertainty.fertility_multiplier.sd == pytest.approx(0.34)


def test_current_schema_migration_is_idempotent(tmp_path: Path) -> None:
    cfg = pypva.load_config(_fixture_path("schema_v12.yaml"))
    out_path = tmp_path / "migrated.yaml"
    out_path.write_text(cfg.normalized_yaml(), encoding="utf-8")

    cfg2 = pypva.load_config(out_path)
    assert cfg2.schema_version == pypva.config.CURRENT_SCHEMA_VERSION
    assert cfg2.config_hash() == cfg.config_hash()


def test_newer_schema_is_rejected(tmp_path: Path) -> None:
    # Minimal current-shaped config with a schema_version that is too new.
    data = {
        "schema_version": 999,
        "simulation": {"time_steps": 1, "replicates": 1, "q_threshold": 0, "seed": 1},
        "model": {
            "vital_rates": {
                "female_survival": [1.0, 1.0],
                "male_survival": [1.0, 1.0],
                "female_fertility": [0.0, 0.0],
                "male_fertility": [0.0, 0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {"initial_females": [1, 0], "initial_males": [1, 0]},
        },
        "outputs": {"make_plots": False},
        "uncertainty": {"enabled": False},
    }
    path = tmp_path / "too_new.yaml"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(pypva.ConfigError):
        _ = pypva.load_config(path)
