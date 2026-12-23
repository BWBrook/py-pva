"""Engine behaviour the guided builder relies on."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from pypva import expected_growth_rate, load_config, run, write_outputs
from pypva.config import PVAConfig, QuasiExtinctionConfig, from_dict
from pypva.metrics import risk_by_generation_from_result
from pypva.model.population import Population

WOODHEN = Path("studies/woodhen/configs")


def _declining(*, actions: list[dict], threshold: int) -> PVAConfig:
    return from_dict(
        {
            "schema_version": 12,
            "simulation": {
                "time_steps": 8,
                "replicates": 3,
                "seed": 1,
                "demo_noise": False,
                "env_noise": False,
                "quasi_extinction": {"total": threshold},
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.5, 0.5],
                    "male_survival": [0.5, 0.5],
                    "female_fertility": [0.0, 0.0],
                    "male_fertility": [0.0, 0.0],
                },
                "population": {
                    "initial_females": [0, 40],
                    "initial_males": [0, 40],
                    "carrying_capacity": None,
                },
                "actions": actions,
            },
            "outputs": {"make_plots": False},
        }
    )


RESCUE = {
    "kind": "supplementation",
    "id": "rescue",
    "trigger": {"metric": "total", "op": "<=", "value": 10},
    "female_by_class": [0, 30],
    "male_by_class": [0, 30],
}


def test_crossing_the_threshold_is_recorded_and_the_run_continues() -> None:
    result = run(_declining(actions=[], threshold=20))
    totals = result.trajectories[0]["total"].tolist()
    assert totals[:4] == [80, 40, 20, 10]
    assert result.quasi_extinction_times == [2.0, 2.0, 2.0]
    assert result.summary["quasi_extinction_probability"] == 1.0
    assert result.summary["quasi_extinct_recovered_by_end"] == 0


def test_a_rescue_below_the_threshold_happens_and_counts_as_a_recovery() -> None:
    config = _declining(actions=[RESCUE], threshold=20)
    config = dataclasses.replace(
        config, simulation=dataclasses.replace(config.simulation, time_steps=4)
    )
    result = run(config)
    assert [e["time_step"] for e in result.action_events] == [4, 4, 4]
    # 5 + 30 of each sex, of which half (17 whole animals) survive the year.
    assert result.trajectories[0]["total"].tolist() == [80, 40, 20, 10, 34]
    # The crossing still counts towards risk.
    assert result.summary["quasi_extinction_probability"] == 1.0
    assert result.summary["quasi_extinct_recovered_by_end"] == 3

    risk = risk_by_generation_from_result(result)
    assert risk["fraction_at_or_below_threshold"].tolist() == [0, 0, 1, 1, 0]
    assert risk["fraction_ever_at_or_below_threshold"].tolist() == [0, 0, 1, 1, 1]


def test_metapopulation_continues_below_the_threshold() -> None:
    config = load_config("examples/metapop_params.yaml")
    start = run(config).trajectories[0]["total"].iloc[0]
    config = dataclasses.replace(
        config,
        simulation=dataclasses.replace(
            config.simulation,
            replicates=2,
            time_steps=5,
            quasi_extinction=QuasiExtinctionConfig(total=int(start)),
        ),
    )
    result = run(config)
    assert result.quasi_extinction_times == [0.0, 0.0]
    assert all((t["total"].iloc[1:] > 0).all() for t in result.trajectories)
    assert all(len(t) == 6 for t in result.trajectories)


def test_trimming_never_adds_animals_to_a_class() -> None:
    rng = np.random.default_rng(3)
    kept_single = 0
    for _ in range(2000):
        population = Population(
            female=np.array([1, 60]), male=np.array([40, 60]), carrying_capacity=80
        )
        population.enforce_carrying_capacity(rng=rng)
        assert population.total_population() == 80
        assert (population.female <= [1, 60]).all() and (population.male <= [40, 60]).all()
        kept_single += int(population.female[0])
    # Everyone has the same 80 in 161 chance of being kept.
    assert kept_single / 2000 == pytest.approx(80 / 161, abs=0.04)


@pytest.mark.parametrize("timing", ["after_survival", "before_survival"])
def test_growth_rate_matches_a_large_simulated_population(timing: str) -> None:
    config = from_dict(
        {
            "schema_version": 12,
            "simulation": {
                "time_steps": 30,
                "replicates": 1,
                "seed": 1,
                "demo_noise": False,
                "env_noise": False,
                "quasi_extinction": {"total": 0},
            },
            "model": {
                "vital_rates": {
                    "female_survival": [0.4, 0.7, 0.8],
                    "male_survival": [0.4, 0.7, 0.8],
                    "female_fertility": [0.0, 1.0, 1.6],
                    "male_fertility": [0.0, 0.0, 0.0],
                },
                "population": {
                    "initial_females": [2_000_000, 1_000_000, 1_000_000],
                    "initial_males": [2_000_000, 1_000_000, 1_000_000],
                    "carrying_capacity": None,
                    "birth_timing": timing,
                },
            },
            "outputs": {"make_plots": False},
        }
    )
    totals = run(config).trajectories[0]["total"].to_numpy(dtype=float)
    assert expected_growth_rate(config) == pytest.approx(totals[-1] / totals[-2], rel=1e-4)


def test_inbreeding_lowers_the_growth_rate() -> None:
    config = load_config(WOODHEN / "02_pig_control.yaml")
    outbred = dataclasses.replace(
        config,
        model=dataclasses.replace(
            config.model, genetics=dataclasses.replace(config.model.genetics, enabled=False)
        ),
    )
    assert expected_growth_rate(config) < expected_growth_rate(outbred)


def test_result_files_are_standard_json(tmp_path: Path) -> None:
    config = load_config(WOODHEN / "04_rodent_eradication.yaml")
    config = dataclasses.replace(
        config, simulation=dataclasses.replace(config.simulation, replicates=5)
    )
    write_outputs(config, run(config), tmp_path / "run")

    def refuse(token: str) -> None:
        raise AssertionError(f"non-standard JSON value: {token}")

    for path in (tmp_path / "run").glob("*.json"):
        json.loads(path.read_text(encoding="utf-8"), parse_constant=refuse)
    summary = json.loads((tmp_path / "run" / "summary.json").read_text(encoding="utf-8"))
    assert summary["quasi_extinct"] == 0
    assert summary["median_time_to_quasi_extinction"] is None
