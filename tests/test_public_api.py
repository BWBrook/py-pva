from __future__ import annotations

import json
from pathlib import Path

import yaml

import pypva


def _write_small_config(path: Path) -> None:
    cfg = {
        "simulation": {
            "time_steps": 3,
            "replicates": 2,
            "q_threshold": 0,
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
                "initial_females": [10, 0],
                "initial_males": [10, 0],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def test_public_api_smoke(tmp_path) -> None:
    assert isinstance(pypva.__version__, str)
    for name in ["load_config", "validate_config", "run", "write_outputs"]:
        assert hasattr(pypva, name)

    cfg_path = tmp_path / "config.yaml"
    _write_small_config(cfg_path)

    cfg = pypva.load_config(cfg_path)
    pypva.validate_config(cfg)

    result = pypva.run(cfg)
    out_dir = tmp_path / "out"
    wrote = pypva.write_outputs(cfg, result, out_dir, overwrite=True, make_plots=False)
    assert wrote.exists()

    for filename in [
        "config.normalized.yaml",
        "run_metadata.json",
        "summary.json",
        "trajectories.csv",
        "risk_by_generation.csv",
    ]:
        assert (out_dir / filename).exists()

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    assert int(meta.get("output_schema_version", 0)) >= 1
    assert meta["config_hash"] == result.metadata.config_hash
    assert int(meta["base_seed"]) == int(result.metadata.base_seed)
