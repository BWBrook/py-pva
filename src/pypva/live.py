"""Run a model while streaming its trajectories to a live display.

Written for the browser page in `web/`, where this module runs inside Pyodide, but it has no
browser dependency. Every number the page shows is computed here or by the engine.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from .api import load_config, run
from .progress import ProgressEvent
from .result import PVAResult


def result_digest(result: PVAResult) -> str:
    """SHA-256 of every female and male count, for comparing runs across platforms."""
    digest = hashlib.sha256()
    for trajectory in result.trajectories:
        counts = trajectory[["female", "male"]].to_numpy(dtype="<i8")
        digest.update(counts.tobytes(order="C"))
    return digest.hexdigest()


def run_live(
    config_yaml: str,
    replicates: int,
    send: Callable[[str], object],
    *,
    interval_seconds: float = 0.06,
) -> str:
    """Run `config_yaml` and return the final results as JSON.

    While running, `send` receives JSON batches of newly finished trajectories with the running
    median and running count of extinct replicates.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "config.yaml"
        path.write_text(config_yaml, encoding="utf-8")
        config = load_config(path)
    config = dataclasses.replace(
        config, simulation=dataclasses.replace(config.simulation, replicates=int(replicates))
    )

    totals = np.zeros((int(replicates), config.simulation.time_steps + 1), dtype=np.int64)
    done = 0
    sent = 0
    extinct: list[bool] = []
    last_sent = time.perf_counter()

    def on_progress(event: ProgressEvent) -> None:
        nonlocal done, sent, last_sent
        if event.kind != "simulation_replicate_done" or event.totals is None:
            return
        totals[done] = event.totals
        done += 1
        extinct.append(bool(event.quasi_extinct))
        now = time.perf_counter()
        if done < len(totals) and now - last_sent < interval_seconds:
            return
        send(
            json.dumps(
                {
                    "done": done,
                    "replicates": len(totals),
                    "lines": totals[sent:done].tolist(),
                    "extinct": extinct[sent:done],
                    "extinct_count": sum(extinct),
                    "median": np.median(totals[:done], axis=0).tolist(),
                }
            )
        )
        sent = done
        last_sent = now

    started = time.perf_counter()
    result = run(config, progress=on_progress)
    seconds = time.perf_counter() - started

    times = np.asarray(result.quasi_extinction_times, dtype=float)
    low, median, high = np.percentile(totals, [10, 50, 90], axis=0)
    payload: dict[str, Any] = {
        "replicates": len(totals),
        "years": config.simulation.time_steps,
        "extinct_count": int(result.summary["quasi_extinct"]),
        "extinction_probability": float(result.summary["quasi_extinction_probability"]),
        "yearly": {
            "low": low.tolist(),
            "median": median.tolist(),
            "high": high.tolist(),
            "extinct": [float(np.mean(times <= year)) for year in range(totals.shape[1])],
        },
        "seconds": seconds,
        "seed": result.metadata.base_seed,
        "config_hash": result.metadata.config_hash,
        "package_version": result.metadata.package_version,
        "digest": result_digest(result),
    }
    return json.dumps(payload, allow_nan=False)
