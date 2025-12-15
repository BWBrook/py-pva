from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

from ..config import PVAConfig
from ..metrics import (
    genetics_by_generation_from_result,
    observed_by_generation_from_result,
    observed_vs_true_by_generation_from_result,
    occupancy_by_generation,
    patch_colonization_events_from_result,
    patch_genetics_by_generation_from_result,
    patch_observed_by_generation_from_result,
    patch_risk_by_generation_from_result,
    risk_by_generation_from_result,
)
from ..result import PVAResult


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def _fmt_float(value: float) -> str:
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "Inf" if value > 0 else "-Inf"
    return f"{value:.6f}"


def write_run_outputs(
    config: PVAConfig,
    result: PVAResult,
    out_dir: Path,
    *,
    overwrite: bool = False,
    make_plots: bool = True,
) -> Path:
    out_dir = out_dir.resolve()
    patch_names: list[str] | None = None
    if config.model.metapopulation is not None:
        patch_names = [p.name for p in config.model.metapopulation.patches]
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

    if result.observed_trajectories is not None:
        obs_path = out_dir / "observed_trajectories.csv"
        with obs_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["replicate", "generation", "observed_total"])
            for replicate, df in enumerate(result.observed_trajectories):
                for row in df.itertuples(index=False):
                    writer.writerow(
                        [
                            replicate,
                            int(row.generation),
                            int(row.observed_total),
                        ]
                    )

    if result.genetics_trajectories is not None:
        g_path = out_dir / "genetics_trajectories.csv"
        with g_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "replicate",
                    "generation",
                    "inbreeding_coefficient",
                    "gene_diversity",
                    "ne_proxy",
                ]
            )
            for replicate, df in enumerate(result.genetics_trajectories):
                for row in df.itertuples(index=False):
                    writer.writerow(
                        [
                            replicate,
                            int(row.generation),
                            _fmt_float(float(row.inbreeding_coefficient)),
                            _fmt_float(float(row.gene_diversity)),
                            int(getattr(row, "ne_proxy", 0)),
                        ]
                    )

    if config.model.actions or result.action_events:
        actions_path = out_dir / "interventions_applied.csv"
        with actions_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "replicate",
                    "time_step",
                    "action_id",
                    "kind",
                    "patch",
                    "from_patch",
                    "to_patch",
                    "female_by_class",
                    "male_by_class",
                    "note",
                ]
            )
            for ev in result.action_events:
                writer.writerow(
                    [
                        int(ev.get("replicate", 0)),
                        int(ev.get("time_step", 0)),
                        str(ev.get("action_id", "")),
                        str(ev.get("kind", "")),
                        str(ev.get("patch", "")),
                        str(ev.get("from_patch", "")),
                        str(ev.get("to_patch", "")),
                        str(ev.get("female_by_class", "[]")),
                        str(ev.get("male_by_class", "[]")),
                        str(ev.get("note", "")),
                    ]
                )

    if config.model.catastrophe.is_enabled() or result.catastrophe_events:
        cat_path = out_dir / "catastrophe_events.csv"
        with cat_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "replicate",
                    "time_step",
                    "event_id",
                    "scope",
                    "patch",
                    "duration",
                    "probability",
                    "survival_multiplier",
                    "fertility_multiplier",
                    "carrying_capacity_multiplier",
                    "mortality_rate",
                ]
            )
            for ev in result.catastrophe_events:
                writer.writerow(
                    [
                        int(ev.get("replicate", 0)),
                        int(ev.get("time_step", 0)),
                        str(ev.get("event_id", "")),
                        str(ev.get("scope", "")),
                        str(ev.get("patch", "")),
                        int(ev.get("duration", 0)),
                        _fmt_float(float(ev.get("probability", float("nan")))),
                        _fmt_float(float(ev.get("survival_multiplier", float("nan")))),
                        _fmt_float(float(ev.get("fertility_multiplier", float("nan")))),
                        _fmt_float(float(ev.get("carrying_capacity_multiplier", float("nan")))),
                        _fmt_float(float(ev.get("mortality_rate", float("nan")))),
                    ]
                )

    if result.patch_trajectories is not None:
        patch_path = out_dir / "patch_trajectories.csv"
        with patch_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "replicate",
                    "generation",
                    "patch",
                    "enabled",
                    "carrying_capacity",
                    "female",
                    "male",
                    "total",
                ]
            )
            for replicate, df in enumerate(result.patch_trajectories):
                for row in df.itertuples(index=False):
                    enabled = 1
                    if hasattr(row, "enabled"):
                        enabled = 1 if bool(row.enabled) else 0

                    cap = None
                    if hasattr(row, "carrying_capacity"):
                        cap = row.carrying_capacity
                    writer.writerow(
                        [
                            replicate,
                            int(row.generation),
                            str(row.patch),
                            enabled,
                            "" if cap is None else int(cap),
                            int(row.female),
                            int(row.male),
                            int(row.total),
                        ]
                    )

    if result.patch_observed_trajectories is not None:
        patch_obs_path = out_dir / "patch_observed_trajectories.csv"
        with patch_obs_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["replicate", "generation", "patch", "observed_total"])
            for replicate, df in enumerate(result.patch_observed_trajectories):
                for row in df.itertuples(index=False):
                    writer.writerow(
                        [
                            replicate,
                            int(row.generation),
                            str(row.patch),
                            int(row.observed_total),
                        ]
                    )

    if result.patch_genetics_trajectories is not None:
        patch_g_path = out_dir / "patch_genetics_trajectories.csv"
        with patch_g_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "replicate",
                    "generation",
                    "patch",
                    "inbreeding_coefficient",
                    "gene_diversity",
                    "ne_proxy",
                ]
            )
            for replicate, df in enumerate(result.patch_genetics_trajectories):
                for row in df.itertuples(index=False):
                    writer.writerow(
                        [
                            replicate,
                            int(row.generation),
                            str(row.patch),
                            _fmt_float(float(row.inbreeding_coefficient)),
                            _fmt_float(float(row.gene_diversity)),
                            int(getattr(row, "ne_proxy", 0)),
                        ]
                    )

    risk_df = risk_by_generation_from_result(result)
    risk_path = out_dir / "risk_by_generation.csv"
    with risk_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(list(risk_df.columns))
        for row in risk_df.itertuples(index=False):
            risk_row: list[object] = []
            for value in row:
                if isinstance(value, (float, np.floating)):
                    risk_row.append(_fmt_float(float(value)))
                else:
                    risk_row.append(value)
            writer.writerow(risk_row)

    if result.observed_trajectories is not None:
        obs_df = observed_by_generation_from_result(result)
        obs_out = out_dir / "observed_by_generation.csv"
        with obs_out.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(list(obs_df.columns))
            for row in obs_df.itertuples(index=False):
                out_row: list[object] = []
                for value in row:
                    if isinstance(value, (float, np.floating)):
                        out_row.append(_fmt_float(float(value)))
                    else:
                        out_row.append(value)
                writer.writerow(out_row)

        joined_df = observed_vs_true_by_generation_from_result(result)
        if not joined_df.empty:
            joined_out = out_dir / "observed_vs_true_by_generation.csv"
            with joined_out.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(list(joined_df.columns))
                for row in joined_df.itertuples(index=False):
                    out_row = []
                    for value in row:
                        if isinstance(value, (float, np.floating)):
                            out_row.append(_fmt_float(float(value)))
                        else:
                            out_row.append(value)
                    writer.writerow(out_row)

    if result.genetics_trajectories is not None:
        g_df = genetics_by_generation_from_result(result)
        g_out = out_dir / "genetics_by_generation.csv"
        with g_out.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(list(g_df.columns))
            for row in g_df.itertuples(index=False):
                g_row: list[object] = []
                for value in row:
                    if isinstance(value, (float, np.floating)):
                        g_row.append(_fmt_float(float(value)))
                    else:
                        g_row.append(value)
                    writer.writerow(g_row)

    if result.patch_trajectories is not None and patch_names is not None:
        patch_risk_df = patch_risk_by_generation_from_result(result, patch_names=patch_names)
        patch_risk_path = out_dir / "patch_risk_by_generation.csv"
        with patch_risk_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(list(patch_risk_df.columns))
            for row in patch_risk_df.itertuples(index=False):
                patch_row: list[object] = []
                for value in row:
                    if isinstance(value, (float, np.floating)):
                        patch_row.append(_fmt_float(float(value)))
                    else:
                        patch_row.append(value)
                writer.writerow(patch_row)

        if result.patch_genetics_trajectories is not None:
            pg_df = patch_genetics_by_generation_from_result(result, patch_names=patch_names)
            pg_out = out_dir / "patch_genetics_by_generation.csv"
            with pg_out.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(list(pg_df.columns))
                for row in pg_df.itertuples(index=False):
                    pg_row: list[object] = []
                    for value in row:
                        if isinstance(value, (float, np.floating)):
                            pg_row.append(_fmt_float(float(value)))
                        else:
                            pg_row.append(value)
                    writer.writerow(pg_row)

        if result.patch_observed_trajectories is not None:
            po_df = patch_observed_by_generation_from_result(result, patch_names=patch_names)
            if not po_df.empty:
                po_out = out_dir / "patch_observed_by_generation.csv"
                with po_out.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(list(po_df.columns))
                    for row in po_df.itertuples(index=False):
                        po_row: list[object] = []
                        for value in row:
                            if isinstance(value, (float, np.floating)):
                                po_row.append(_fmt_float(float(value)))
                            else:
                                po_row.append(value)
                        writer.writerow(po_row)

        occ_df = occupancy_by_generation(result.patch_trajectories, patch_names=patch_names)
        occ_path = out_dir / "occupancy_by_generation.csv"
        with occ_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(list(occ_df.columns))
            for row in occ_df.itertuples(index=False):
                occ_row: list[object] = []
                for value in row:
                    if isinstance(value, (float, np.floating)):
                        occ_row.append(_fmt_float(float(value)))
                    else:
                        occ_row.append(value)
                writer.writerow(occ_row)

        col_df = patch_colonization_events_from_result(result, patch_names=patch_names)
        col_path = out_dir / "patch_colonization_events.csv"
        with col_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(list(col_df.columns))
            for row in col_df.itertuples(index=False):
                writer.writerow([int(row.replicate), str(row.patch), int(row.generation)])

    if make_plots:
        plots_dir = out_dir / "plots"
        plots_dir.mkdir(parents=True, exist_ok=True)
        from ..reporting import Reporter

        reporter = Reporter(result)
        reporter.plot_trajectories(plots_dir / "trajectories.png")
        reporter.plot_extinction_hist(plots_dir / "extinction_hist.png")
        reporter.plot_risk_over_time(plots_dir / "risk_over_time.png")
        if result.observed_trajectories is not None:
            reporter.plot_observed_vs_true_over_time(plots_dir / "observed_vs_true.png")
        if result.genetics_trajectories is not None:
            reporter.plot_genetics_over_time(plots_dir / "genetics_over_time.png")
        if result.patch_trajectories is not None and patch_names is not None:
            reporter.plot_patch_extinction_risk_over_time(
                plots_dir / "patch_extinction_risk_over_time.png",
                patch_names=patch_names,
            )
            reporter.plot_occupancy_over_time(
                plots_dir / "occupancy_over_time.png",
                patch_names=patch_names,
            )
            reporter.plot_patch_carrying_capacity_over_time(
                plots_dir / "patch_carrying_capacity_over_time.png",
                patch_names=patch_names,
            )
            if result.patch_genetics_trajectories is not None:
                reporter.plot_patch_genetics_over_time(
                    plots_dir / "patch_genetics_over_time.png",
                    patch_names=patch_names,
                )

    return out_dir
