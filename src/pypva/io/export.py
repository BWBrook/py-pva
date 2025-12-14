from __future__ import annotations

import csv
import json
from pathlib import Path

from ..config import PVAConfig
from ..result import PVAResult


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def write_run_outputs(
    config: PVAConfig,
    result: PVAResult,
    out_dir: Path,
    *,
    overwrite: bool = False,
    make_plots: bool = True,
) -> Path:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ValueError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise ValueError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)

    cfg_hash = config.config_hash()
    if cfg_hash != result.metadata.config_hash:
        raise ValueError(
            "Config hash mismatch between the provided config and the result metadata. "
            "This usually means the config used to generate the result differs from the "
            "config you are exporting. Re-run with the intended config, or export using "
            "the normalized config that matches the result."
        )

    (out_dir / "config.normalized.yaml").write_text(config.normalized_yaml(), encoding="utf-8")
    _write_json(out_dir / "run_metadata.json", result.metadata.to_dict())
    _write_json(out_dir / "summary.json", result.summary)

    traj_path = out_dir / "trajectories.csv"
    with traj_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["replicate", "generation", "female", "male", "total"])
        for replicate, df in enumerate(result.trajectories):
            for row in df.itertuples(index=False):
                writer.writerow(
                    [replicate, int(row.generation), int(row.female), int(row.male), int(row.total)]
                )

    if make_plots:
        plots_dir = out_dir / "plots"
        plots_dir.mkdir(parents=True, exist_ok=True)
        from ..reporting import Reporter

        reporter = Reporter(result)
        reporter.plot_trajectories(plots_dir / "trajectories.png")
        reporter.plot_extinction_hist(plots_dir / "extinction_hist.png")

    return out_dir
