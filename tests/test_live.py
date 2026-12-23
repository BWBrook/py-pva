from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np

from pypva.api import load_config, run
from pypva.live import result_digest, run_live

CONFIG = Path("studies/woodhen/configs/02_pig_control.yaml")


def test_live_run_streams_every_trajectory_and_matches_a_normal_run() -> None:
    updates: list[dict] = []
    final = json.loads(
        run_live(
            CONFIG.read_text(encoding="utf-8"),
            25,
            lambda text: updates.append(json.loads(text)),
            interval_seconds=0.0,
        )
    )

    config = load_config(CONFIG)
    config = dataclasses.replace(
        config, simulation=dataclasses.replace(config.simulation, replicates=25)
    )
    expected = run(config)
    totals = np.array([t["total"] for t in expected.trajectories])

    assert [line for u in updates for line in u["lines"]] == totals.tolist()
    assert updates[-1]["done"] == 25
    assert updates[-1]["median"] == np.median(totals, axis=0).tolist()
    assert updates[-1]["extinct_count"] == final["extinct_count"]
    assert final["digest"] == result_digest(expected)
    assert final["extinction_probability"] == expected.summary["quasi_extinction_probability"]
    assert final["yearly"]["extinct"][-1] == final["extinction_probability"]


def test_batched_updates_still_deliver_everything() -> None:
    updates: list[dict] = []
    run_live(
        CONFIG.read_text(encoding="utf-8"),
        12,
        lambda text: updates.append(json.loads(text)),
        interval_seconds=3600.0,
    )
    assert len(updates) == 1
    assert len(updates[0]["lines"]) == 12
