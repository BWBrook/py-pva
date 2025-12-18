from __future__ import annotations

import csv
import importlib.metadata

import yaml

import pypva.plugins as plugins
from pypva import cli
from pypva.config import CURRENT_SCHEMA_VERSION, load_config
from pypva.plugins import CATASTROPHE_TYPE_ENTRYPOINT_GROUP, MANAGEMENT_ACTION_ENTRYPOINT_GROUP


def test_management_action_plugin_via_entry_points(tmp_path, monkeypatch) -> None:
    plugins._reset_for_tests()  # type: ignore[attr-defined]

    def fake_entry_points() -> importlib.metadata.EntryPoints:
        return importlib.metadata.EntryPoints(
            [
                importlib.metadata.EntryPoint(
                    name="toggle_patch",
                    value="tests.plugins.action_plugin:toggle_patch_enabled",
                    group=MANAGEMENT_ACTION_ENTRYPOINT_GROUP,
                )
            ]
        )

    monkeypatch.setattr(importlib.metadata, "entry_points", fake_entry_points)

    cfg = {
        "schema_version": int(CURRENT_SCHEMA_VERSION),
        "simulation": {
            "time_steps": 0,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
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
                            "initial_females": [5],
                            "initial_males": [5],
                            "carrying_capacity": 100,
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                    },
                    {
                        "name": "patch_b",
                        "enabled": True,
                        "population": {
                            "initial_females": [5],
                            "initial_males": [5],
                            "carrying_capacity": 100,
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                    },
                ],
                "dispersal": {
                    "emigration_rate_by_class": [0.0],
                    "destination_matrix": [[1.0, 0.0], [0.0, 1.0]],
                },
                "env_correlation": 0.0,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0, "events": []},
            "actions": [
                {
                    "kind": "toggle_patch",
                    "id": "disable_patch_b",
                    "at_time_step": 0,
                    "max_applications": 1,
                    "params": {"patch": "patch_b", "enabled": False},
                }
            ],
        },
        "outputs": {"make_plots": False},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    loaded = load_config(cfg_path)
    assert loaded.model.actions[0].kind == "toggle_patch"

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    actions_csv = out_dir / "interventions_applied.csv"
    assert actions_csv.exists()
    rows = list(csv.DictReader(actions_csv.open(encoding="utf-8", newline="")))
    assert len(rows) == 1
    assert rows[0]["kind"] == "toggle_patch"
    assert rows[0]["patch"] == "patch_b"

    patch_traj_csv = out_dir / "patch_trajectories.csv"
    patch_rows = list(csv.DictReader(patch_traj_csv.open(encoding="utf-8", newline="")))
    b0 = [r for r in patch_rows if r["generation"] == "0" and r["patch"] == "patch_b"]
    assert len(b0) == 1
    assert b0[0]["enabled"] == "0"
    assert b0[0]["total"] == "0"


def test_catastrophe_type_plugin_via_entry_points(tmp_path, monkeypatch) -> None:
    plugins._reset_for_tests()  # type: ignore[attr-defined]

    def fake_entry_points() -> importlib.metadata.EntryPoints:
        return importlib.metadata.EntryPoints(
            [
                importlib.metadata.EntryPoint(
                    name="extra_mortality",
                    value="tests.plugins.catastrophe_plugin:extra_mortality",
                    group=CATASTROPHE_TYPE_ENTRYPOINT_GROUP,
                )
            ]
        )

    monkeypatch.setattr(importlib.metadata, "entry_points", fake_entry_points)

    cfg = {
        "schema_version": int(CURRENT_SCHEMA_VERSION),
        "simulation": {
            "time_steps": 1,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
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
                "carrying_capacity": 100,
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {
                "probability": 0.0,
                "mortality_rate": 0.0,
                "events": [
                    {
                        "id": "shock",
                        "kind": "extra_mortality",
                        "params": {"extra": 1.0},
                        "probability": 1.0,
                        "duration": {"dist": "fixed", "value": 1},
                        "scope": "global",
                        "survival_multiplier": 1.0,
                        "fertility_multiplier": 1.0,
                        "carrying_capacity_multiplier": 1.0,
                        "mortality_rate": 0.0,
                    }
                ],
            },
        },
        "outputs": {"make_plots": False},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    loaded = load_config(cfg_path)
    assert loaded.model.catastrophe.events[0].kind == "extra_mortality"

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    cat_csv = out_dir / "catastrophe_events.csv"
    assert cat_csv.exists()
    cat_rows = list(csv.DictReader(cat_csv.open(encoding="utf-8", newline="")))
    assert len(cat_rows) >= 1
    assert cat_rows[0]["event_id"] == "shock"
    assert float(cat_rows[0]["mortality_rate"]) == 1.0

    traj_csv = out_dir / "trajectories.csv"
    traj_rows = list(csv.DictReader(traj_csv.open(encoding="utf-8", newline="")))
    t1 = [r for r in traj_rows if r["replicate"] == "0" and r["generation"] == "1"]
    assert len(t1) == 1
    assert t1[0]["total"] == "0"
