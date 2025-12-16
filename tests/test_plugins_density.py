from __future__ import annotations

import importlib.metadata
import json

import yaml

import pypva.plugins as plugins
from pypva import cli
from pypva.config import load_config
from pypva.plugins import DENSITY_MULTIPLIER_ENTRYPOINT_GROUP


def test_density_multiplier_plugin_via_entry_points(tmp_path, monkeypatch) -> None:
    # Ensure this test is independent of other tests that may import the plugins module.
    plugins._reset_for_tests()  # type: ignore[attr-defined]

    def fake_entry_points() -> importlib.metadata.EntryPoints:
        return importlib.metadata.EntryPoints(
            [
                importlib.metadata.EntryPoint(
                    name="linear",
                    value="tests.plugins.density_plugin:linear",
                    group=DENSITY_MULTIPLIER_ENTRYPOINT_GROUP,
                )
            ]
        )

    monkeypatch.setattr(importlib.metadata, "entry_points", fake_entry_points)

    fn = plugins.get_density_multiplier("linear")
    assert fn is not None
    m = float(fn(ratio=0.5, alpha=1.0, theta=1.0))
    assert 0.0 <= m <= 1.0

    cfg = {
        "simulation": {
            "time_steps": 2,
            "replicates": 1,
            "q_threshold": 0,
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
                "carrying_capacity": 20,
                "density_dependence": {"kind": "linear", "apply_to": "survival", "alpha": 2.0},
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")

    loaded = load_config(cfg_path)
    assert loaded.model.population.density_dependence.kind == "linear"

    out_dir = tmp_path / "out"
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert "quasi_extinction_probability" in summary
