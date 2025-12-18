from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from pypva import cli
from pypva.api import load_config, validate_config
from pypva.project import load_project


def _fixture_path(name: str) -> Path:
    return (Path(__file__).resolve().parent / "fixtures" / "gis" / name).resolve()


def _write_base_config(path: Path) -> None:
    cfg = {
        "simulation": {
            "time_steps": 5,
            "replicates": 3,
            "q_threshold": 1,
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
                "initial_females": [4, 0],
                "initial_males": [4, 0],
                "carrying_capacity": 100,
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


@pytest.mark.parametrize(
    ("k_aggregation", "expected_k0_p1", "expected_k0_p2"),
    [
        ("sum", 30, 60),
        ("mean", 10, 20),
        ("area_weighted", 120, 240),
    ],
)
def test_gis_ascii_generates_config_and_project(
    tmp_path, capsys, k_aggregation, expected_k0_p1, expected_k0_p2
) -> None:
    patch_grid = _fixture_path("synthetic_patch_id_cellsize2.asc")
    k0 = _fixture_path("synthetic_k0_cellsize2.asc")
    k5 = _fixture_path("synthetic_k5_cellsize2.asc")

    base_cfg = tmp_path / "base.yaml"
    _write_base_config(base_cfg)

    out_dir = tmp_path / "out"
    cli.main(
        [
            "gis",
            "ascii",
            "--patch-id",
            str(patch_grid),
            "--k",
            f"0:{k0}",
            "--k",
            f"5:{k5}",
            "--base-config",
            str(base_cfg),
            "--out",
            str(out_dir),
            "--overwrite",
            "--patch-prefix",
            "p_",
            "--scenario-id",
            "demo",
            "--copy-inputs",
            "--k-aggregation",
            str(k_aggregation),
        ]
    )
    captured = capsys.readouterr()
    assert "Wrote GIS outputs to:" in captured.out

    assert (out_dir / "patches.csv").exists()
    assert (out_dir / "k_by_patch.csv").exists()
    assert (out_dir / "gis_metadata.json").exists()
    assert (out_dir / "generated_metapop_config.yaml").exists()
    assert (out_dir / "generated_project.yaml").exists()
    assert (out_dir / "inputs" / patch_grid.name).exists()
    assert (out_dir / "inputs" / k0.name).exists()
    assert (out_dir / "inputs" / k5.name).exists()

    patches = pd.read_csv(out_dir / "patches.csv")
    assert set(patches["patch_name"]) == {"p_1", "p_2"}
    k0_by = dict(zip(patches["patch_name"], patches["k0"], strict=True))
    assert int(k0_by["p_1"]) == int(expected_k0_p1)
    assert int(k0_by["p_2"]) == int(expected_k0_p2)

    # cellsize=2 => cell_area=4, each patch has 3 cells => area=12.
    area_by = dict(zip(patches["patch_name"], patches["area"], strict=True))
    assert float(area_by["p_1"]) == 12.0
    assert float(area_by["p_2"]) == 12.0

    meta = json.loads((out_dir / "gis_metadata.json").read_text(encoding="utf-8"))
    expected_meta = {
        "sum": "sum_over_cells",
        "mean": "mean_over_cells",
        "area_weighted": "area_weighted_sum",
    }[str(k_aggregation)]
    assert meta["assumptions"]["k_aggregation"] == expected_meta

    # Generated config should load and validate.
    cfg = load_config(out_dir / "generated_metapop_config.yaml")
    validate_config(cfg)

    # And the generated project should be loadable (schema/paths valid).
    proj = load_project(out_dir / "generated_project.yaml")
    assert proj.scenarios[0].id == "demo"

    raw_cfg = yaml.safe_load(
        (out_dir / "generated_metapop_config.yaml").read_text(encoding="utf-8")
    )
    patches_cfg = raw_cfg["model"]["metapopulation"]["patches"]
    p1 = next(p for p in patches_cfg if p["name"] == "p_1")
    assert int(p1["population"]["carrying_capacity"]) == int(expected_k0_p1)
    assert any(int(u["generation"]) == 5 for u in p1.get("habitat", {}).get("updates", []))


def test_gis_ascii_realistic_fixture_generates_expected_patch_k(tmp_path, capsys) -> None:
    patch_grid = _fixture_path("realistic_patch_id_cellsize10.asc")
    k0 = _fixture_path("realistic_k0_cellsize10.asc")
    k10 = _fixture_path("realistic_k10_cellsize10.asc")

    base_cfg = tmp_path / "base.yaml"
    _write_base_config(base_cfg)

    out_dir = tmp_path / "out"
    cli.main(
        [
            "gis",
            "ascii",
            "--patch-id",
            str(patch_grid),
            "--k",
            f"0:{k0}",
            "--k",
            f"10:{k10}",
            "--base-config",
            str(base_cfg),
            "--out",
            str(out_dir),
            "--overwrite",
            "--patch-prefix",
            "patch_",
            "--scenario-id",
            "realistic",
        ]
    )
    captured = capsys.readouterr()
    assert "Wrote GIS outputs to:" in captured.out

    patches = pd.read_csv(out_dir / "patches.csv")
    k0_by = dict(zip(patches["patch_name"], patches["k0"], strict=True))
    assert int(k0_by["patch_1"]) == 63
    assert int(k0_by["patch_2"]) == 86
    assert int(k0_by["patch_3"]) == 46

    raw_cfg = yaml.safe_load(
        (out_dir / "generated_metapop_config.yaml").read_text(encoding="utf-8")
    )
    patches_cfg = raw_cfg["model"]["metapopulation"]["patches"]
    p2 = next(p for p in patches_cfg if p["name"] == "patch_2")
    assert any(
        int(u["generation"]) == 10 and int(u["carrying_capacity"]) == 50
        for u in p2.get("habitat", {}).get("updates", [])
    )


def test_gis_ascii_rejects_misaligned_cellsize(tmp_path, capsys) -> None:
    patch_grid = tmp_path / "patch_id.asc"
    patch_grid.write_text(
        "\n".join(
            [
                "ncols 1",
                "nrows 1",
                "xllcorner 0",
                "yllcorner 0",
                "cellsize 1",
                "NODATA_value -9999",
                "1",
                "",
            ]
        ),
        encoding="utf-8",
    )

    k0 = tmp_path / "k0.asc"
    k0.write_text(
        "\n".join(
            [
                "ncols 1",
                "nrows 1",
                "xllcorner 0",
                "yllcorner 0",
                "cellsize 2",
                "NODATA_value -9999",
                "10",
                "",
            ]
        ),
        encoding="utf-8",
    )

    base_cfg = tmp_path / "base.yaml"
    _write_base_config(base_cfg)

    out_dir = tmp_path / "out"
    with pytest.raises(SystemExit) as excinfo:
        cli.main(
            [
                "gis",
                "ascii",
                "--patch-id",
                str(patch_grid),
                "--k",
                f"0:{k0}",
                "--base-config",
                str(base_cfg),
                "--out",
                str(out_dir),
            ]
        )
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert "cellsize" in captured.err
