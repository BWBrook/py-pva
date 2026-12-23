from __future__ import annotations

import base64
import html as _html
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .io.read import read_run_outputs
from .metrics import risk_by_generation_from_result
from .reporting import Reporter


class ReportPackError(ValueError):
    """Raised when building a report pack fails due to missing/invalid inputs."""


def _ensure_output_dir(out_dir: Path, *, overwrite: bool) -> None:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ReportPackError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise ReportPackError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)


def _ensure_output_file(path: Path, *, overwrite: bool) -> None:
    path = path.resolve()
    if path.exists() and not overwrite:
        raise ReportPackError(f"Refusing to overwrite existing file (use --overwrite): {path}")
    if path.exists() and path.is_dir():
        raise ReportPackError(f"Output path exists and is a directory: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReportPackError(f"Could not read file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ReportPackError(f"Invalid JSON: {path}") from exc


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReportPackError(f"Could not read file: {path}") from exc


def _copy_if_exists(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _infer_kind(input_dir: Path) -> str:
    if (input_dir / "run_metadata.json").exists() and (input_dir / "summary.json").exists():
        return "run"
    if (input_dir / "compare_metadata.json").exists() and (
        input_dir / "comparison_summary.csv"
    ).exists():
        return "compare"
    raise ReportPackError(
        "Input directory does not look like a run folder or a comparison folder. "
        "Expected run artefacts (run_metadata.json, summary.json) or compare artefacts "
        "(compare_metadata.json, comparison_summary.csv)."
    )


def _patch_names_from_patch_trajectories(result_dir: Path) -> list[str]:
    path = result_dir / "patch_trajectories.csv"
    if not path.exists():
        return []
    try:
        df = pd.read_csv(path)
    except OSError as exc:
        raise ReportPackError(str(exc)) from exc
    if df.empty:
        return []
    gen0 = int(df["generation"].min())
    return [str(x) for x in df.loc[df["generation"] == gen0, "patch"].tolist()]


def _write_html(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _as_data_uri_png(path: Path) -> str:
    data = path.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _html_table(df: pd.DataFrame, *, max_rows: int = 50) -> str:
    if df.empty:
        return "<p><em>No data.</em></p>"
    out = df.copy()
    if out.shape[0] > max_rows:
        out = out.head(max_rows)
    return out.to_html(index=False, border=0, classes="table")


def _flatten_summary(summary: dict[str, Any]) -> pd.DataFrame:
    """Extract a small, manager-friendly key metrics table from summary.json."""
    keys: list[tuple[str, str]] = [
        ("replicates", "replicates"),
        ("quasi_extinction_probability", "quasi_extinction_probability"),
        ("median_time_to_quasi_extinction", "median_time_to_quasi_extinction"),
        ("mean_time_to_quasi_extinction", "mean_time_to_quasi_extinction"),
        ("is_literal_extinction", "is_literal_extinction"),
        ("metapopulation_enabled", "metapopulation_enabled"),
        ("genetics_enabled", "genetics_enabled"),
        ("observation_enabled", "observation_enabled"),
        ("time_step_unit", "time_step_unit"),
        ("time_step_length", "time_step_length"),
    ]
    rows: list[dict[str, object]] = []
    for label, key in keys:
        if key in summary:
            value = summary.get(key)
            rows.append({"metric": label, "value": "not reached" if value is None else value})
    return pd.DataFrame(rows)


@dataclass(frozen=True, slots=True)
class _PlotSpec:
    key: str
    title: str
    filename: str


def _run_plot_specs(
    result_dir: Path, *, patch_names: list[str], has_genetics: bool, has_obs: bool
) -> list[_PlotSpec]:
    specs: list[_PlotSpec] = [
        _PlotSpec("trajectories", "Population trajectories", "trajectories.png"),
        _PlotSpec("risk_over_time", "Quasi-extinction risk over time", "risk_over_time.png"),
        _PlotSpec("extinction_hist", "Time to quasi-extinction", "extinction_hist.png"),
    ]
    if has_obs:
        specs.append(
            _PlotSpec(
                "observed_vs_true", "Observed vs true totals over time", "observed_vs_true.png"
            )
        )
    if has_genetics:
        specs.append(_PlotSpec("genetics", "Genetics proxies over time", "genetics_over_time.png"))
    if patch_names:
        specs.extend(
            [
                _PlotSpec(
                    "patch_extinction",
                    "Per-patch extinction risk over time",
                    "patch_extinction_risk_over_time.png",
                ),
                _PlotSpec(
                    "occupancy", "Metapopulation occupancy over time", "occupancy_over_time.png"
                ),
                _PlotSpec(
                    "patch_k",
                    "Patch carrying capacity over time (replicate 0)",
                    "patch_carrying_capacity_over_time.png",
                ),
            ]
        )
        if has_genetics:
            specs.append(
                _PlotSpec(
                    "patch_genetics", "Patch genetics over time", "patch_genetics_over_time.png"
                )
            )
    return specs


def _generate_run_plots(result_dir: Path, *, plots_dir: Path, no_plots: bool) -> list[Path]:
    if no_plots:
        return []

    result = read_run_outputs(result_dir)
    patch_names = _patch_names_from_patch_trajectories(result_dir)
    reporter = Reporter(result)

    plots_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    reporter.plot_trajectories(plots_dir / "trajectories.png")
    paths.append(plots_dir / "trajectories.png")
    reporter.plot_extinction_hist(plots_dir / "extinction_hist.png")
    paths.append(plots_dir / "extinction_hist.png")
    reporter.plot_risk_over_time(plots_dir / "risk_over_time.png")
    paths.append(plots_dir / "risk_over_time.png")

    if result.observed_trajectories is not None:
        reporter.plot_observed_vs_true_over_time(plots_dir / "observed_vs_true.png")
        paths.append(plots_dir / "observed_vs_true.png")

    if result.genetics_trajectories is not None:
        reporter.plot_genetics_over_time(plots_dir / "genetics_over_time.png")
        paths.append(plots_dir / "genetics_over_time.png")

    if result.patch_trajectories is not None:
        if not patch_names:
            raise ReportPackError("Could not infer patch names from patch_trajectories.csv")
        reporter.plot_patch_extinction_risk_over_time(
            plots_dir / "patch_extinction_risk_over_time.png",
            patch_names=patch_names,
        )
        paths.append(plots_dir / "patch_extinction_risk_over_time.png")
        reporter.plot_occupancy_over_time(
            plots_dir / "occupancy_over_time.png",
            patch_names=patch_names,
        )
        paths.append(plots_dir / "occupancy_over_time.png")
        reporter.plot_patch_carrying_capacity_over_time(
            plots_dir / "patch_carrying_capacity_over_time.png",
            patch_names=patch_names,
        )
        paths.append(plots_dir / "patch_carrying_capacity_over_time.png")

        if result.patch_genetics_trajectories is not None:
            reporter.plot_patch_genetics_over_time(
                plots_dir / "patch_genetics_over_time.png",
                patch_names=patch_names,
            )
            paths.append(plots_dir / "patch_genetics_over_time.png")

    return paths


def _generate_compare_risk_plot(compare_dir: Path, *, out_png: Path) -> None:
    scenarios_dir = compare_dir / "scenarios"
    if not scenarios_dir.exists() or not scenarios_dir.is_dir():
        raise ReportPackError(f"Missing scenarios directory: {scenarios_dir}")

    scenario_dirs = sorted([p for p in scenarios_dir.iterdir() if p.is_dir()], key=lambda p: p.name)
    if not scenario_dirs:
        raise ReportPackError(f"No scenario subdirectories found under: {scenarios_dir}")

    risk_tables: dict[str, pd.DataFrame] = {}
    units: list[str] = []
    for sd in scenario_dirs:
        res = read_run_outputs(sd)
        risk_tables[sd.name] = risk_by_generation_from_result(res)
        units.append(str(res.summary.get("time_step_unit", "years")))

    xlabel = "Time step"
    cleaned = {str(u).strip() or "time steps" for u in units}
    if len(cleaned) == 1:
        unit = next(iter(cleaned))
        xlabel = "Year" if unit.lower() in {"year", "years"} else f"Time step ({unit})"

    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 5))
    for name in sorted(risk_tables):
        risk = risk_tables[name]
        ax.plot(
            risk["generation"],
            risk["fraction_ever_at_or_below_threshold"],
            linewidth=2,
            label=name,
        )

    ax.set_xlabel(xlabel)
    ax.set_ylabel("Fraction that have reached the threshold")
    ax.set_title("Quasi-extinction risk over time")
    ax.legend()
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def build_html_report(
    input_dir: str | Path, out_dir: str | Path, *, overwrite: bool, no_plots: bool
) -> Path:
    input_path = Path(input_dir).resolve()
    kind = _infer_kind(input_path)
    out_path = Path(out_dir).resolve()
    _ensure_output_dir(out_path, overwrite=overwrite)

    assets_dir = out_path / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    css = """
    body {
      font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif;
      margin: 2rem;
      color: #222;
    }
    h1, h2, h3 { margin-top: 1.6rem; }
    .meta { color: #555; }
    .table { border-collapse: collapse; width: 100%; font-size: 0.95rem; }
    .table th, .table td { border: 1px solid #ddd; padding: 0.35rem 0.5rem; }
    .table th { background: #f6f6f6; text-align: left; }
    pre { background: #f8f8f8; padding: 1rem; overflow-x: auto; }
    img { max-width: 100%; height: auto; border: 1px solid #eee; }
    .grid { display: grid; grid-template-columns: 1fr; gap: 1.2rem; }
    @media (min-width: 1100px) { .grid { grid-template-columns: 1fr 1fr; } }
    """
    _write_html(out_path / "assets" / "style.css", css.strip() + "\n")

    if kind == "run":
        result = read_run_outputs(input_path)
        patch_names = _patch_names_from_patch_trajectories(input_path)

        config_text = ""
        config_path = input_path / "config.normalized.yaml"
        if config_path.exists():
            config_text = _read_text(config_path)

        # Generate plots into the report assets directory.
        plots_tmp = out_path / "assets" / "plots"
        _generate_run_plots(input_path, plots_dir=plots_tmp, no_plots=no_plots)

        summary_df = _flatten_summary(result.summary)
        risk_df = risk_by_generation_from_result(result)

        images: list[tuple[str, str]] = []
        has_genetics = result.genetics_trajectories is not None
        has_obs = result.observed_trajectories is not None
        for spec in _run_plot_specs(
            input_path,
            patch_names=patch_names,
            has_genetics=has_genetics,
            has_obs=has_obs,
        ):
            p = plots_tmp / spec.filename
            if p.exists():
                images.append((spec.title, str(Path("assets") / "plots" / spec.filename)))

        plot_cards: list[str] = []
        for title, src in images:
            plot_cards.append(
                f'<div><h3>{_html.escape(title)}</h3><img src="{_html.escape(src)}" /></div>'
            )
        plots_html = "".join(plot_cards)

        html_text = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>py-pva report</title>
    <link rel="stylesheet" href="assets/style.css" />
  </head>
  <body>
    <h1>py-pva report (run)</h1>
    <p class="meta">
      config_hash: <code>{_html.escape(result.metadata.config_hash)}</code><br/>
      base_seed: <code>{int(result.metadata.base_seed)}</code><br/>
      schema_version: <code>{int(result.metadata.schema_version)}</code><br/>
      package_version: <code>{_html.escape(result.metadata.package_version)}</code>
    </p>

    <h2>Key metrics</h2>
    {_html_table(summary_df, max_rows=100)}

    <h2>Risk over time (table)</h2>
    {_html_table(risk_df, max_rows=30)}
    <p class="meta">Note: table is truncated for readability (use the CSVs for full detail).</p>

    <h2>Plots</h2>
    <div class="grid">
      {plots_html}
    </div>

    <h2>Assumptions / config</h2>
    <pre>{_html.escape(config_text)}</pre>

  </body>
</html>
"""

        _write_html(out_path / "index.html", html_text)

        # Copy core raw artefacts for shareability.
        for name in [
            "config.normalized.yaml",
            "run_metadata.json",
            "summary.json",
            "trajectories.csv",
            "risk_by_generation.csv",
            "observed_trajectories.csv",
            "observed_by_generation.csv",
            "observed_vs_true_by_generation.csv",
            "genetics_trajectories.csv",
            "genetics_by_generation.csv",
            "patch_trajectories.csv",
            "patch_risk_by_generation.csv",
            "occupancy_by_generation.csv",
            "patch_colonization_events.csv",
            "patch_genetics_trajectories.csv",
            "patch_genetics_by_generation.csv",
            "patch_observed_trajectories.csv",
            "patch_observed_by_generation.csv",
            "interventions_applied.csv",
            "catastrophe_events.csv",
        ]:
            _copy_if_exists(input_path / name, out_path / "data" / name)

        return out_path

    # Compare HTML pack.
    summary_path = input_path / "comparison_summary.csv"
    meta_path = input_path / "compare_metadata.json"
    df = pd.read_csv(summary_path)
    meta = _read_json(meta_path)
    if not isinstance(meta, dict):
        raise ReportPackError("compare_metadata.json: expected a JSON object")

    plots_dir = out_path / "assets" / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    risk_png = plots_dir / "risk_over_time.png"
    _generate_compare_risk_plot(input_path, out_png=risk_png)

    html_text = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>py-pva comparison report</title>
    <link rel="stylesheet" href="assets/style.css" />
  </head>
  <body>
    <h1>py-pva report (compare)</h1>
    <p class="meta">
      seed_strategy: <code>{_html.escape(str(meta.get("seed_strategy", "unknown")))}</code><br/>
      common_base_seed: <code>{_html.escape(str(meta.get("common_base_seed", "null")))}</code>
    </p>

    <h2>Comparison summary</h2>
    {_html_table(df, max_rows=100)}

    <h2>Risk over time</h2>
    <img src="assets/plots/risk_over_time.png" />

  </body>
</html>
"""
    _write_html(out_path / "index.html", html_text)

    _copy_if_exists(summary_path, out_path / "data" / "comparison_summary.csv")
    _copy_if_exists(
        input_path / "comparison_summary.json", out_path / "data" / "comparison_summary.json"
    )
    _copy_if_exists(meta_path, out_path / "data" / "compare_metadata.json")
    return out_path


def build_pdf_report(
    input_dir: str | Path, out_pdf: str | Path, *, overwrite: bool, no_plots: bool
) -> Path:
    input_path = Path(input_dir).resolve()
    kind = _infer_kind(input_path)
    out_path = Path(out_pdf).resolve()
    _ensure_output_file(out_path, overwrite=overwrite)

    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.image import imread

    def add_text_page(pdf: PdfPages, *, title: str, text: str) -> None:
        fig = plt.figure(figsize=(8.5, 11))
        fig.suptitle(title, fontsize=16)
        fig.text(0.06, 0.94, text, family="monospace", fontsize=9, va="top")
        pdf.savefig(fig)
        plt.close(fig)

    def add_table_page(pdf: PdfPages, *, title: str, df: pd.DataFrame, max_rows: int = 30) -> None:
        fig, ax = plt.subplots(figsize=(11, 8.5))
        ax.axis("off")
        ax.set_title(title, fontsize=14, pad=12)
        tbl_df = df.copy()
        if tbl_df.shape[0] > max_rows:
            tbl_df = tbl_df.head(max_rows)
        table = ax.table(
            cellText=tbl_df.values.tolist(),
            colLabels=list(tbl_df.columns),
            loc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1.0, 1.2)
        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)

    def add_image_page(pdf: PdfPages, *, title: str, img_path: Path) -> None:
        data = imread(str(img_path))
        fig, ax = plt.subplots(figsize=(11, 8.5))
        ax.imshow(data)
        ax.axis("off")
        ax.set_title(title, fontsize=14, pad=12)
        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        plots_dir = tmp_dir / "plots"

        with PdfPages(out_path) as pdf:
            if kind == "run":
                result = read_run_outputs(input_path)
                patch_names = _patch_names_from_patch_trajectories(input_path)
                config_text = (
                    _read_text(input_path / "config.normalized.yaml")
                    if (input_path / "config.normalized.yaml").exists()
                    else ""
                )

                title = "py-pva manager report (run)"
                header = "\n".join(
                    [
                        f"config_hash: {result.metadata.config_hash}",
                        f"base_seed: {int(result.metadata.base_seed)}",
                        f"schema_version: {int(result.metadata.schema_version)}",
                        f"package_version: {result.metadata.package_version}",
                        f"run_dir: {input_path!s}",
                    ]
                )
                add_text_page(pdf, title=title, text=header)

                key_df = _flatten_summary(result.summary)
                add_table_page(pdf, title="Key metrics (from summary.json)", df=key_df, max_rows=50)

                risk_df = risk_by_generation_from_result(result)
                add_table_page(pdf, title="Risk over time (first rows)", df=risk_df, max_rows=20)

                if config_text.strip():
                    add_text_page(
                        pdf, title="Assumptions / config.normalized.yaml", text=config_text
                    )

                _generate_run_plots(input_path, plots_dir=plots_dir, no_plots=no_plots)
                has_genetics = result.genetics_trajectories is not None
                has_obs = result.observed_trajectories is not None
                for spec in _run_plot_specs(
                    input_path, patch_names=patch_names, has_genetics=has_genetics, has_obs=has_obs
                ):
                    img = plots_dir / spec.filename
                    if img.exists():
                        add_image_page(pdf, title=spec.title, img_path=img)

                return out_path

            # Compare PDF.
            df = pd.read_csv(input_path / "comparison_summary.csv")
            meta_raw = _read_json(input_path / "compare_metadata.json")
            if not isinstance(meta_raw, dict):
                raise ReportPackError("compare_metadata.json: expected a JSON object")

            title = "py-pva manager report (compare)"
            header = "\n".join(
                [
                    f"seed_strategy: {meta_raw.get('seed_strategy', 'unknown')}",
                    f"common_base_seed: {meta_raw.get('common_base_seed', None)}",
                    f"compare_dir: {input_path!s}",
                ]
            )
            add_text_page(pdf, title=title, text=header)
            add_table_page(pdf, title="Comparison summary", df=df, max_rows=50)

            risk_png = plots_dir / "risk_over_time.png"
            _generate_compare_risk_plot(input_path, out_png=risk_png)
            add_image_page(pdf, title="Quasi-extinction risk over time", img_path=risk_png)
            return out_path
