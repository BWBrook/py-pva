from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from pypva import cli
from pypva.api import load_config, validate_config
from pypva.project import load_project


def _write_ascii_grid(path: Path, grid: list[list[float]], *, nodata: float = -9999.0) -> None:
    nrows = len(grid)
    ncols = len(grid[0]) if nrows else 0
    lines = [
        f"ncols {ncols}",
        f"nrows {nrows}",
        "xllcorner 0",
        "yllcorner 0",
        "cellsize 1",
        f"NODATA_value {nodata}",
    ]
    for row in grid:
        lines.append(" ".join(str(x) for x in row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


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


def test_gis_ascii_generates_config_and_project(tmp_path, capsys) -> None:
    patch_grid = tmp_path / "patch_id.asc"
    _write_ascii_grid(
        patch_grid,
        [
            [0, 1, 1],
            [0, 1, 2],
            [0, 2, 2],
        ],
    )

    k0 = tmp_path / "k0.asc"
    _write_ascii_grid(
        k0,
        [
            [0, 10, 10],
            [0, 10, 20],
            [0, 20, 20],
        ],
    )
    k5 = tmp_path / "k5.asc"
    _write_ascii_grid(
        k5,
        [
            [0, 5, 5],
            [0, 5, 10],
            [0, 10, 10],
        ],
    )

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
        ]
    )
    captured = capsys.readouterr()
    assert "Wrote GIS outputs to:" in captured.out

    assert (out_dir / "patches.csv").exists()
    assert (out_dir / "k_by_patch.csv").exists()
    assert (out_dir / "gis_metadata.json").exists()
    assert (out_dir / "generated_metapop_config.yaml").exists()
    assert (out_dir / "generated_project.yaml").exists()
    assert (out_dir / "inputs" / "patch_id.asc").exists()

    patches = pd.read_csv(out_dir / "patches.csv")
    assert set(patches["patch_name"]) == {"p_1", "p_2"}
    k0_by = dict(zip(patches["patch_name"], patches["k0"], strict=True))
    assert int(k0_by["p_1"]) == 30
    assert int(k0_by["p_2"]) == 60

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
    assert int(p1["population"]["carrying_capacity"]) == 30
    assert any(int(u["generation"]) == 5 for u in p1.get("habitat", {}).get("updates", []))
