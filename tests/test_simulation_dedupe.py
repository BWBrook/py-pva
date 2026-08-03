from __future__ import annotations

import dataclasses

import pypva._simulation_impl as simulation_impl
from pypva.config import template_config


def test_serial_execution_uses_shared_replicate_engine(monkeypatch) -> None:
    base = template_config()
    cfg = dataclasses.replace(
        base,
        simulation=dataclasses.replace(
            base.simulation,
            time_steps=2,
            replicates=3,
            seed=123,
            demo_noise=False,
            env_noise=False,
            quasi_extinction=dataclasses.replace(
                base.simulation.quasi_extinction,
                total=0,
            ),
        ),
        outputs=dataclasses.replace(base.outputs, make_plots=False),
    )
    original = simulation_impl._run_one_replicate
    calls: list[tuple[int, int]] = []

    def spy(cfg, *, vital_rates, replicate, seed):
        calls.append((replicate, seed))
        return original(cfg, vital_rates=vital_rates, replicate=replicate, seed=seed)

    monkeypatch.setattr(simulation_impl, "_run_one_replicate", spy)

    result = simulation_impl.run_simulation(cfg, workers=1)

    assert len(calls) == cfg.simulation.replicates
    assert [replicate for replicate, _seed in calls] == list(range(cfg.simulation.replicates))
    assert len(result.trajectories) == cfg.simulation.replicates
