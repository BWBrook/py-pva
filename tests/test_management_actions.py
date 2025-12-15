from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from pypva import run, write_outputs
from pypva.config import CURRENT_SCHEMA_VERSION, from_dict


def test_migrate_v6_q_threshold_to_quasi_extinction_total() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 0,
                "replicates": 1,
                "q_threshold": 17,
                "demo_noise": False,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [1.0],
                    "male_survival": [1.0],
                    "female_fertility": [0.0],
                    "male_fertility": [0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10],
                    "initial_males": [10],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    assert cfg.schema_version == CURRENT_SCHEMA_VERSION
    assert cfg.simulation.quasi_extinction.total == 17
    assert cfg.simulation.quasi_extinction.criterion == "any"
    assert cfg.simulation.time_step_unit == "years"
    assert cfg.model.actions == []

    # The normalized dict should not re-emit legacy q_threshold.
    sim = cfg.to_dict()["simulation"]
    assert "q_threshold" not in sim
    assert "quasi_extinction" in sim


def test_harvest_selective_quota_deterministic() -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 0,
                "replicates": 1,
                "quasi_extinction": {"criterion": "any", "total": 0},
                "demo_noise": False,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [1.0, 1.0],
                    "male_survival": [1.0, 1.0],
                    "female_fertility": [0.0, 0.0],
                    "male_fertility": [0.0, 0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10, 20],
                    "initial_males": [5, 15],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 1,
                    "male_birth_prop": 0.5,
                },
                "actions": [
                    {
                        "kind": "harvest",
                        "id": "harvest_adult_females",
                        "at_time_step": 0,
                        "max_applications": 1,
                        "sex": "female",
                        "classes": [1],
                        "mode": "quota",
                        "quota": 5,
                    }
                ],
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = run(cfg)
    df0 = result.trajectories[0]
    assert df0.loc[df0["generation"] == 0, "female"].item() == 25
    assert df0.loc[df0["generation"] == 0, "male"].item() == 20
    assert df0.loc[df0["generation"] == 0, "total"].item() == 45

    assert len(result.action_events) == 1
    ev = result.action_events[0]
    assert ev["action_id"] == "harvest_adult_females"
    assert ev["kind"] == "harvest"
    assert ev["replicate"] == 0
    assert ev["time_step"] == 0
    assert json.loads(ev["female_by_class"]) == [0, 5]
    assert json.loads(ev["male_by_class"]) == [0, 0]


def test_supplementation_trigger_applies_once(tmp_path: Path) -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 2,
                "replicates": 1,
                "quasi_extinction": {"criterion": "any", "total": 0},
                "demo_noise": False,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [1.0],
                    "male_survival": [1.0],
                    "female_fertility": [0.0],
                    "male_fertility": [0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10],
                    "initial_males": [10],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "actions": [
                    {
                        "kind": "supplementation",
                        "id": "release",
                        "trigger": {"metric": "total", "op": "<=", "value": 20.0},
                        "max_applications": 1,
                        "female_by_class": [5],
                        "male_by_class": [0],
                    }
                ],
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    result = run(cfg)
    assert len(result.action_events) == 1
    assert result.action_events[0]["action_id"] == "release"
    assert result.action_events[0]["time_step"] == 0

    df0 = result.trajectories[0]
    assert df0.loc[df0["generation"] == 0, "total"].item() == 25
    assert df0.loc[df0["generation"] == 1, "total"].item() == 25
    assert df0.loc[df0["generation"] == 2, "total"].item() == 25

    out_dir = tmp_path / "out"
    wrote = write_outputs(cfg, result, out_dir, overwrite=True, make_plots=False)
    path = wrote / "interventions_applied.csv"
    assert path.exists()

    with path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["action_id"] == "release"
    assert rows[0]["kind"] == "supplementation"
    assert json.loads(rows[0]["female_by_class"]) == [5]
    assert json.loads(rows[0]["male_by_class"]) == [0]


def test_management_actions_outputs_reproducible(tmp_path: Path) -> None:
    cfg = from_dict(
        {
            "simulation": {
                "time_steps": 1,
                "replicates": 2,
                "quasi_extinction": {"criterion": "any", "total": 0},
                "demo_noise": False,
                "env_noise": False,
                "seed": 123,
            },
            "model": {
                "vital_rates": {
                    "female_survival": [1.0],
                    "male_survival": [1.0],
                    "female_fertility": [0.0],
                    "male_fertility": [0.0],
                    "env_sd_survival": 0.0,
                    "env_sd_fertility": 0.0,
                },
                "population": {
                    "initial_females": [10],
                    "initial_males": [10],
                    "carrying_capacity": None,
                    "density_dependence": "posthoc_cap",
                    "reproduction_age": 0,
                    "male_birth_prop": 0.5,
                },
                "actions": [
                    {
                        "kind": "harvest",
                        "id": "h",
                        "at_time_step": 0,
                        "max_applications": 1,
                        "sex": "both",
                        "mode": "quota",
                        "quota": 3,
                    }
                ],
                "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
            },
            "outputs": {"make_plots": False},
        }
    )

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"

    result_a = run(cfg)
    result_b = run(cfg)
    write_outputs(cfg, result_a, out_a, overwrite=True, make_plots=False)
    write_outputs(cfg, result_b, out_b, overwrite=True, make_plots=False)

    for filename in [
        "summary.json",
        "trajectories.csv",
        "risk_by_generation.csv",
        "interventions_applied.csv",
    ]:
        assert (out_a / filename).read_bytes() == (out_b / filename).read_bytes()


def _metapop_base_dict(*, strict: bool) -> dict[str, object]:
    return {
        "simulation": {
            "time_steps": 0,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "metapopulation": {
                "patches": [
                    {
                        "name": "patch_a",
                        "enabled": True,
                        "population": {
                            "initial_females": [2],
                            "initial_males": [0],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                    {
                        "name": "patch_b",
                        "enabled": True,
                        "population": {
                            "initial_females": [0],
                            "initial_males": [0],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                ],
                "dispersal": {
                    "emigration_rate_by_class": [0.0],
                    "destination_matrix": [[1.0, 0.0], [0.0, 1.0]],
                },
            },
            "actions": [
                {
                    "kind": "translocation",
                    "id": "move",
                    "at_time_step": 0,
                    "moves": [
                        {
                            "from_patch": "patch_a",
                            "to_patch": "patch_b",
                            "female_by_class": [5],
                            "male_by_class": [0],
                            "strict": strict,
                        }
                    ],
                }
            ],
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }


def test_translocation_caps_donor_when_not_strict() -> None:
    cfg = from_dict(_metapop_base_dict(strict=False))
    result = run(cfg)

    assert result.patch_trajectories is not None
    df0 = result.patch_trajectories[0]
    a0 = df0.loc[(df0["patch"] == "patch_a") & (df0["generation"] == 0), "female"].item()
    b0 = df0.loc[(df0["patch"] == "patch_b") & (df0["generation"] == 0), "female"].item()
    assert a0 == 0
    assert b0 == 2

    assert len(result.action_events) == 1
    ev = result.action_events[0]
    assert ev["from_patch"] == "patch_a"
    assert ev["to_patch"] == "patch_b"
    assert json.loads(ev["female_by_class"]) == [2]


def test_translocation_strict_raises_on_donor_shortfall() -> None:
    cfg = from_dict(_metapop_base_dict(strict=True))
    with pytest.raises(ValueError, match="strict move exceeds donor availability"):
        run(cfg)
