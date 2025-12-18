from __future__ import annotations

import dataclasses
from pathlib import Path

from ._version import __version__
from .config import ConfigError, PVAConfig
from .config import load_config as _load_config
from .io.export import write_run_outputs
from .progress import ProgressCallback
from .result import PVAResult
from .simulation import run_simulation


def load_config(path: str | Path) -> PVAConfig:
    return _load_config(path)


def validate_config(config: PVAConfig) -> None:
    config.validate()


def run(
    config: PVAConfig,
    *,
    seed: int | None = None,
    workers: int | None = None,
    progress: ProgressCallback | None = None,
) -> PVAResult:
    cfg = config.resolved_seed()
    if seed is not None:
        cfg = dataclasses.replace(cfg, simulation=dataclasses.replace(cfg.simulation, seed=seed))
    cfg.validate()

    cfg_hash = cfg.config_hash()
    base_seed = int(cfg.simulation.seed) if cfg.simulation.seed is not None else 0

    sim = run_simulation(cfg, workers=workers, progress=progress)
    metadata = PVAResult.build_metadata(
        schema_version=cfg.schema_version,
        package_version=__version__,
        config_hash=cfg_hash,
        base_seed=base_seed,
        replicate_seeds=sim.replicate_seeds,
    )
    return PVAResult(
        trajectories=sim.trajectories,
        patch_trajectories=sim.patch_trajectories,
        observed_trajectories=sim.observed_trajectories,
        genetics_trajectories=sim.genetics_trajectories,
        patch_genetics_trajectories=sim.patch_genetics_trajectories,
        patch_observed_trajectories=sim.patch_observed_trajectories,
        quasi_extinction_times=sim.quasi_extinction_times,
        summary=sim.summary_dict(),
        metadata=metadata,
        action_events=sim.action_events,
        catastrophe_events=sim.catastrophe_events,
    )


def write_outputs(
    config: PVAConfig,
    result: PVAResult,
    out_dir: str | Path,
    *,
    overwrite: bool = False,
    make_plots: bool | None = None,
) -> Path:
    """Write standardized artefacts for a run into `out_dir`."""
    cfg = dataclasses.replace(
        config, simulation=dataclasses.replace(config.simulation, seed=result.metadata.base_seed)
    )
    cfg.validate()

    plots = cfg.outputs.make_plots if make_plots is None else make_plots
    return write_run_outputs(cfg, result, Path(out_dir), overwrite=overwrite, make_plots=plots)


__all__ = ["ConfigError", "PVAConfig", "load_config", "run", "validate_config", "write_outputs"]
