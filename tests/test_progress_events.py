from __future__ import annotations

import dataclasses

from pypva.api import run
from pypva.config import template_config
from pypva.progress import ProgressEvent


def test_progress_callback_does_not_change_results() -> None:
    cfg = template_config()
    cfg = dataclasses.replace(
        cfg,
        simulation=dataclasses.replace(
            cfg.simulation,
            time_steps=6,
            replicates=6,
            seed=123,
            demo_noise=False,
            env_noise=False,
        ),
        outputs=dataclasses.replace(cfg.outputs, make_plots=False),
    )

    baseline = run(cfg, workers=1)

    events: list[ProgressEvent] = []
    with_progress = run(cfg, workers=1, progress=events.append)

    assert baseline.metadata.config_hash == with_progress.metadata.config_hash
    assert baseline.metadata.replicate_seeds == with_progress.metadata.replicate_seeds
    assert baseline.quasi_extinction_times == with_progress.quasi_extinction_times

    # Spot-check one trajectory for exact equality.
    assert baseline.trajectories[0].equals(with_progress.trajectories[0])

    # Each finished replicate carries the abundances that end up in the result.
    done = [e for e in events if e.kind == "simulation_replicate_done"]
    for event, trajectory in zip(done, with_progress.trajectories, strict=True):
        assert event.totals == tuple(trajectory["total"])
    assert sum(bool(e.quasi_extinct) for e in done) == with_progress.summary["quasi_extinct"]

    kinds = [e.kind for e in events]
    assert kinds[0] == "simulation_start"
    assert kinds[-1] == "simulation_done"
    assert kinds.count("simulation_replicate_done") == int(cfg.simulation.replicates)
